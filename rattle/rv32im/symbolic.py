"""Generate proof terms from untrusted MIR hints, never from source text.

The driver proposes locals, concrete stack addresses, arithmetic bounds and
instruction counts. AnTT checks them against the linked MIR and loaded words.
"""

from dataclasses import dataclass, replace
import operator
import re
from textwrap import indent

IMPORTS = """from Prim.Native.Nat use bit_and, bit_or, bit_xor, ◌%◌, ◌*◌, ◌+◌, ◌-◌, ◌/◌, ◌<◌, ◌^◌
from RattleLanguage.Options use is_some
use RattleLanguage.Syntax as M
from RattleLanguage.Value use bool, unit
from RattleMemory.Memory use pointer_into
use RattleRV32.Byte as Byte
use RattleRV32.Calc as C
use RattleRV32.Calls as D
use RattleRV32.Exit as Exit
from RattleRV32.Inputs use permitted
from RattleRV32.Machine use Initial, Report, run, supply
use RattleRV32.Invert as I
use RattleRV32.Loop as L
use RattleRV32.Main as P
use RattleRV32.Route as R
use RattleRV32.Storage as A
use RattleRV32.Trace as T
from RattleRV32.Word use modulus, word
from RattleRV32.Words use Certified, agrees, generated, lower, refines, split, validate
from std.Bool use Bool, cond, false, not, true
"""

WORDS = 2**32
MAX_PATHS = 32
MAX_STATEMENTS = 2048
MAX_ITERATIONS = 100
MAX_CALLS = 32
COMPARISONS = {"eq", "ne", "lt", "gt", "le", "ge"}
REVERSE = dict(eq="eq", ne="ne", lt="gt", gt="lt", le="ge", ge="le")
COMPLEMENT = dict(eq="ne", ne="eq", lt="ge", ge="lt", le="gt", gt="le")
SLOTS = {"storage": "u32_slot", "byte_storage": "u8_slot", "bool_storage": "bool_slot",
         "unit_storage": "unit_slot", "never_storage": "unit_slot", "pointer_storage": "pointer_slot"}
KINDS = ("u32_slot", "u8_slot", "bool_slot", "unit_slot", "pointer_slot")
SCOPES = {"routine", "direct", "begin_block", "repeat_loop"} | set(SLOTS)
BINARY = {"mask", "combine", "toggle", "plus", "minus", "times", "divide", "remainder", "shl", "shr"}


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Value:
    name: str
    cap: int  # Exclusive upper bound
    constant: int | None = None
    minimum: int = 0
    loads: int = 0
    kind: str = "u32"
    encoded: str | None = None
    predicate: str | None = None
    condition: str | None = None  # Same boolean, expressed without proof parameters.
    pointer: str | None = None

    def scalar(self):
        if self.kind == "u32":
            return f"A.wide {self.name}.n (C.small {self.name})"
        if self.kind == "u8":
            return f"A.octet {self.name}.n (C.octet {self.name} omega)"
        if self.kind == "bool":
            return f"A.flag {self.predicate}"
        if self.kind == "unit":
            return "A.empty"
        if self.kind == "pointer":
            return f"A.pointer {self.pointer} omega omega"
        raise Unsupported(f"unsupported scalar type {self.kind}")

    def representation(self):
        if self.encoded:
            return self.encoded
        return f"(Exit.from_word {self.loads} {self.name}.n (C.small {self.name}))"

    def loaded(self):
        if self.kind == "pointer":
            return self
        if self.kind == "u8" or self.encoded:
            return replace(self, encoded=f"(Exit.read {self.representation()})")
        return replace(self, loads=self.loads + 1)

    def register(self):
        if self.encoded:
            return f"(Exit.loaded {self.encoded})"
        return f"(R.normalize {self.loads + 1} {self.name}.n (C.small {self.name}))"


def hints(outline):
    fields = outline.split("∷")
    if fields.pop().strip() != "[]":
        raise Unsupported("unexpected MIR plan")
    for field in fields:
        match = re.fullmatch(r"(?:RattleRV32\.Plan\.)?([a-z_]+)((?:\s+\d+)*)", field.strip())
        if not match:
            raise Unsupported("unexpected MIR hint")
        op, args = match.groups()
        args = tuple(map(int, args.split()))
        if op in BINARY | COMPARISONS | {"address"}:
            arity = 3
        elif op in {"direct", "never_storage", "save", "widen", "fetch", "literal", "signed",
                    "octet", "copy", "narrow", "predicate", "boolean", "invert"}:
            arity = 2
        elif op in {"entry", "routine", "argument", "storage", "unit_storage", "byte_storage",
                    "bool_storage", "pointer_storage", "unit_literal", "finish", "guard", "leave"}:
            arity = 1
        elif op in {"begin_block", "close", "unsupported", "repeat_loop", "addressable"}:
            arity = 0
        else:
            raise Unsupported("unknown MIR hint")
        if len(args) != arity:
            raise Unsupported("malformed MIR hint")
        yield op, args


def calculate(op, a, b, ordered):
    """Choose a range rule, its proof arguments and a readable result term."""
    x, y = a.name, b.name
    if op == "mask":
        return min(a.cap, b.cap), "", f"bit_and {x} {y}"
    if op in {"combine", "toggle"}:
        width = (max(a.cap, b.cap) - 1).bit_length()
        fn = "bit_or" if op == "combine" else "bit_xor"
        return 2**width, f" {width} omega omega omega", f"{fn} {x} {y}"
    if op in {"shr", "shl"}:
        if b.cap > 32:
            raise Unsupported("cannot prove shift count in 0..31")
        count = f"(omega {y}.below)"
        if op == "shr":
            cap = ((a.cap - 1) >> b.minimum) + 1
            bound = f"(C.shift_bound {x}.cap {y}.n {cap} {b.minimum} grind_qf omega)"
            return cap, f" {cap} {count} {bound} omega", f"{x} / 2 ^ {y}"
        return WORDS, f" {count}", f"{x} * 2 ^ {y} % modulus"
    if op in {"divide", "remainder"}:
        if not b.minimum:
            raise Unsupported("cannot prove a positive divisor")
        if op == "divide":
            cap = (a.cap - 1) // b.minimum + 1
            bound = f"(C.scale {x}.cap {y}.n {cap} {b.minimum} grind_qf omega)"
            return cap, f" {cap} grind_qf {bound} omega", f"{x} / {y}"
        return b.cap - 1, " grind_qf", f"{x} % {y}"
    if op == "plus":
        cap = a.cap + b.cap - 1
        term = f"{x} + {y}"
    elif op == "times":
        cap = (a.cap - 1) * (b.cap - 1) + 1
        term = f"{x} * {y}"
    else:
        if a.minimum < b.cap - 1 and x != y and (y, x) not in ordered:
            raise Unsupported(f"cannot establish {a.kind} subtraction without underflow")
        return a.cap - b.minimum, f" {b.minimum} grind_qf (grind_qf {b.name}.below)", f"{x} - {y}"
    if cap > WORDS:
        raise Unsupported(f"cannot establish u32 {op} without overflow")
    return cap, " omega", term


@dataclass(frozen=True)
class Statement:
    op: str
    args: tuple
    parts: tuple


def parse(outline):
    """Restore the block structure of Plan.body, including skipped suffixes."""
    stream = iter(hints(outline))

    def body(nested):
        result = []
        for op, args in stream:
            if op == "close":
                if nested:
                    return result
                raise Unsupported("unmatched MIR scope")
            count = 2 if op == "guard" else int(op in SCOPES)
            result.append(Statement(op, args, tuple(body(True) for _ in range(count))))
        if nested:
            raise Unsupported("unterminated MIR scope")
        return result

    program = body(False)
    addressed = bool(program and program[0].op == "addressable")
    if addressed:
        program = program[1:]
    if not program or program[0].op != "entry" or any(s.op != "routine" for s in program[1:]):
        raise Unsupported("expected a linked word program")
    return program[0].args[0], {s.args[0]: s.parts[0] for s in program[1:]}, addressed


def guards(functions):
    """Follow the uses of conditions back to comparisons, across direct calls.

    Other comparisons can stay symbolic, e.g. a predicate cast to a byte.
    This overapproximation only guides proof search; it is not trusted.
    """
    links, needed = {}, set()

    def visit(fid, body):
        for stmt in body:
            if stmt.op == "guard":
                needed.add((fid, stmt.args[0]))
            if stmt.op in {"fetch", "save", "copy", "invert"}:
                i, j = stmt.args
                links.setdefault((fid, i), set()).add((fid, j))
            if stmt.op == "direct":
                dst, target = stmt.args
                called = functions.get(target)
                if called and called[-1].op == "finish":
                    links.setdefault((fid, dst), set()).add((target, called[-1].args[0]))
                for i, arg in enumerate(stmt.parts[0]):
                    if arg.op == "argument":
                        links.setdefault((target, i), set()).add((fid, arg.args[0]))
            for inner in stmt.parts:
                visit(fid, inner)

    for fid, body in functions.items():
        visit(fid, body)
    pending = list(needed)
    while pending:
        for key in links.get(pending.pop(), set()) - needed:
            needed.add(key)
            pending.append(key)
    return needed


class Walk:
    """Locate ALU instructions along a candidate path through the actual image.

    Follows the backend's branch-over-JAL convention. AnTT checks the full
    fetch/decode trace, including every jump, return address and stack check.
    """
    def __init__(self, words):
        self.words = words
        self.decisions = []
        self.count = self.peak = 0
        self.instructions = self.follow()

    def follow(self):
        pc = used = branch = 0
        stack = []
        while pc != 4:  # Back at the boot stub after main's return.
            if not 0 <= pc < len(self.words) or self.count >= 100_000:
                raise Unsupported("word path does not reach the board exit")
            word = self.words[pc]
            code = word & 127
            advance = 1
            if code == 0x33:
                yield self.count, pc
            elif code == 0x6f:  # JAL: J-immediate is a signed byte offset.
                offset = ((word >> 21 & 1023) << 1 | (word >> 20 & 1) << 11 |
                          (word >> 12 & 255) << 12) - ((word >> 31) << 20)
                if word >> 7 & 31 == 1:
                    stack.append(pc + 1)
                advance = offset // 4
            elif word == 0x8067 and stack:
                advance = stack.pop() - pc
            elif code == 0x63:
                kind = word >> 12 & 7
                if kind == 7:  # BGEU sp,t0 in the prologue.
                    advance = 2
                elif kind == 1 and branch < len(self.decisions):
                    advance = 2 if self.decisions[branch] else 1
                    branch += 1
                else:
                    raise Unsupported("unexpected branch on word path")
            elif word & 0xfffff == 0x10113:  # ADDI sp,sp,imm
                used -= (word >> 20 & 2047) - ((word >> 31) << 11)
                self.peak = max(self.peak, used)
            elif word == 0:
                raise Unsupported("word path reaches a trap")
            pc += advance
            self.count += 1
        if used or stack or branch != len(self.decisions):
            raise Unsupported("incomplete word path")


class Split(Exception):
    """Request two proofs of the same program, one under each hypothesis."""


class Builder:
    def __init__(self, words, decisions, functions, guard_locals, addressed=False):
        self.functions = functions
        self.addressed = addressed
        self.guards = guard_locals
        self.callers = []
        self.env = "e"
        self.values = {0: Value("v0", WORDS, loads=1)}
        self.pointers = {}
        self.memory = {}
        self.allocations = 0
        self.decisions = decisions
        self.chosen = 0
        self.ordered = set()
        self.statements = 0
        self.words = words
        self.walk = Walk(words)
        self.instructions = self.walk.instructions
        self.executed = 0
        self.path = "(R.boot image (supply s x))"
        self.route = []
        self.math = ["  abbrev v0 : C.Number", "  v0 = C.input x hx"]
        self.answer = ["    let v0 = x in"]
        self.steps = ["    let m = P.extract (P.lookup (lower source tt)) found in",
                      "    let e = P.env m in", "    let initial = P.start x in"]
        self.state = "initial"
        self.serial = 0

    def bind(self, expr, annotation=""):
        self.serial += 1
        name = f"s{self.serial}"
        self.steps.append(f"    let {name}{annotation} = {expr} in")
        return name

    def step(self, expr):
        name = self.bind(expr)
        self.state = name + ".post"
        return name, None

    def trace(self, body, source):
        # 'source' is a projection from the linked function, used only to
        # recover skipped MIR. The complete reconstructed body must match.
        previous = []
        for stmt in body:
            name, depth = self.statement(stmt, source)
            source = f"(T.tail {source})"
            if depth is not None:
                trail = f"(T.stop {name} {source})"
                break
            previous.append(name)
        else:
            trail = f"(T.empty {self.env} {self.state})"
            depth = None
        for first in reversed(previous):
            trail = f"(T.then_do {first} {trail})"
        return trail, depth

    def statement(self, stmt, source):
        self.statements += 1
        if self.statements > MAX_STATEMENTS:
            raise Unsupported(f"word proof exceeds {MAX_STATEMENTS} MIR statements on one path")
        op, args = stmt.op, stmt.args
        start = self.state
        if op == "direct":
            return self.call(stmt)
        if op == "leave":
            name, _ = self.step(f"T.leave {self.env} {start} {args[0]}")
            return name, args[0]
        if op == "guard":
            test = self.values[args[0]].predicate
            if test not in {"true", "false"}:
                raise Unsupported("expected a boolean guard")
            self.walk.decisions.append(test == "true")
            parts = [f"(T.arm {b} {source})" for b in ("true", "false")]
            index = int(test == "false")
            parts[index], depth = self.trace(stmt.parts[index], parts[index])
            result = self.bind(parts[index])
            parts[index] = result + ".body"
            name, _ = self.step(f"T.branch {self.env} {start} {args[0]} {test} {result} "
                                f"{parts[0]} {parts[1]} refl refl")
            return name, depth
        if op == "begin_block":
            trail, depth = self.trace(stmt.parts[0], f"(T.inside {source})")
            name, _ = self.step(f"T.block {self.env} {start} {trail}")
            return name, depth - 1 if depth else None
        if op in SLOTS:
            slot = args[0]
            kind = SLOTS[op]
            ty = f"(M.generic {args[1]})" if op == "never_storage" else f"(A.ty A.{kind})"
            index = self.allocations
            self.allocations += 1
            ptr = self.bind(f"pointer_into {index} {(index + 1) * 4096}")
            self.pointers[slot] = ptr
            self.state = self.bind(f"T.opened {self.env} {start} A.{kind} {slot} {ptr}")
            trail, depth = self.trace(stmt.parts[0], f"(T.inside {source})")
            name, _ = self.step(f"T.slot {self.env} {start} A.{kind} {ty} {slot} {ptr} {trail} "
                                "refl refl (refl, refl) refl (refl, refl)")
            return name, depth
        if op == "repeat_loop":
            rounds = []
            for _ in range(MAX_ITERATIONS):
                before = self.state
                trail, depth = self.trace(stmt.parts[0], f"(T.inside {source})")
                if depth:
                    last = self.bind(f"L.done {self.env} {before} {trail}")
                    for frame, earlier in reversed(rounds):
                        last = self.bind(f"L.more {self.env} {frame} {earlier} {last} refl refl refl")
                    self.state = last + ".post"
                    return last, depth - 1
                rounds.append((before, self.bind(trail)))
            raise Unsupported(f"word proof cannot establish loop exit within {MAX_ITERATIONS} iterations")
        if op in {"unsupported", "finish"}:
            raise Unsupported(f"unsupported word MIR statement: {op}")
        return self.emit(op, args)

    def call(self, stmt):
        dst, fid = stmt.args
        args = stmt.parts[0]
        if any(arg.op != "argument" for arg in args):
            raise Unsupported("expected direct arguments in locals")
        if len(self.callers) >= MAX_CALLS:
            raise Unsupported(f"word proof exceeded {MAX_CALLS} nested calls")
        indices = [a.args[0] for a in args]
        operands = "[ " + ", ".join(f"M.copy {i}" for i in indices) + " ]" if indices else "[]"
        actual = [self.values[i] for i in indices]
        params = "[ " + ", ".join(v.scalar() for v in actual) + " ]" if actual else "[]"
        params = self.bind(params, " : List A.Cell")
        start = self.state
        callee = self.bind(f"P.extract (P.lookup_id m.app {fid}) refl")
        self.callers.append((self.env, self.values, self.pointers, self.memory, self.guard_locals))
        self.env = self.bind(f"P.env {callee}")
        self.state = self.bind(f"P.frame (D.values {params}) {start}.world")
        self.values = {i: v.loaded() for i, v in enumerate(actual)}
        self.pointers = {i: v.pointer for i, v in enumerate(actual) if v.kind == "pointer"}
        # A callee sees the same MIR memory, including its caller's borrowed
        # values. Stores through &mut must remain visible after it returns.
        trace, local, result = self.function(fid, callee)
        self.env, self.values, self.pointers, self.memory, self.guard_locals = self.callers.pop()
        out = self.bind(result.scalar())
        returned = self.bind(
            f"D.returns {callee} {fid} {params} {start}.world {out} {trace} {local}\n"
            f"      (refl, refl, refl, refl, D.accepted {callee}.base {params}, "
            f"A.typed {callee}.base {out}, refl, refl, refl)")
        self.values[dst] = result.loaded()
        if result.kind == "pointer":
            self.pointers[dst] = result.pointer
        return self.step(f"D.direct {self.env} {start} {dst} {fid} {operands} {params} {out} "
                         f"{trace}.post.world refl refl refl refl {returned} refl")

    def number(self, expr, proof):
        name = f"v{len(self.answer)}"
        self.math.extend(["", f"  abbrev {name} : C.Number", f"  {name} = {proof}"])
        self.answer.append(f"    let {name} : ℕ = {expr} in")
        return name

    def operation(self, i, j, k, calc, a, b, proof):
        result = self.values[i]
        return self.step(f"T.operation {self.env} {self.state} {i} {j} {k} {calc}.op ({a.scalar()}) "
                         f"M.{b.kind} {b.name}.n ({result.scalar()}) refl refl refl refl {proof}")

    def byte_result(self, op, a, b, raw):
        x, y, n = a.name, b.name, raw.name
        if op in {"shl", "shr"} and b.cap > 8:
            raise Unsupported("cannot prove byte shift count in 0..7")
        if op == "shl":
            # R.apply produces the 32-bit shift. The immediately following
            # ANDI keeps just the low byte, as required by the MIR shift.
            base = f"({x}.n * 2 ^ {y}.n)"
            name = self.number(f"{x} * 2 ^ {y} % 256", f"Byte.low {base}")
            constant = None if raw.constant is None else raw.constant % 256
            value = Value(name, 256, constant, kind="u8", encoded=f"(Byte.truncate {base})")
        else:
            if raw.cap > 256:
                raise Unsupported(f"cannot establish u8 {op} without overflow")
            term = f"(Byte.extend {n}.n (C.octet {n} omega))"
            value = replace(raw, kind="u8", encoded=term)
        bound = f"(C.octet {n} omega)"
        if op in {"shl", "shr"}:
            reason = f"(omega {y}.below)"
        elif op in {"mask", "combine", "toggle"}:
            reason = f"(C.octet {x} omega) (C.octet {y} omega) {bound}"
        elif op == "minus":
            reason = f"(grind_qf {y}.below) {bound}"
        elif op == "divide":
            reason = f"grind_qf {bound}"
        elif op == "remainder":
            reason = f"grind_qf (C.octet {x} omega)"
        else:
            reason = bound
        return value, f"(Byte.{op} {x}.n {y}.n {reason})"

    def binary(self, op, i, j, k):
        a, b = self.values[j], self.values[k]
        cap, extra, expr = calculate(op, a, b, self.ordered)
        calc = f"c{len(self.answer)}"
        self.math.extend(["", f"  abbrev {calc} : C.Calculation {a.name} {b.name}",
                          f"  {calc} = C.{op} {a.name} {b.name}{extra}"])
        name = self.number(expr, f"{calc}.value")
        constant = None
        if a.constant is not None and b.constant is not None:
            fn = {"mask": operator.and_, "combine": operator.or_, "toggle": operator.xor,
                  "plus": operator.add, "minus": operator.sub, "times": operator.mul,
                  "divide": operator.floordiv, "remainder": operator.mod,
                  "shl": operator.lshift, "shr": operator.rshift}
            constant = fn[op](a.constant, b.constant) % WORDS
        if constant is not None and cap != constant + 1:  # The kernel reduces the operation.
            name = self.number(name, f"C.literal {constant} omega")
            cap = constant + 1
        raw = Value(name, cap, constant, minimum=constant or 0)
        if a.kind == "u8":
            self.values[i], proof = self.byte_result(op, a, b, raw)
        else:
            self.values[i], proof = raw, f"{calc}.correct"
        args = f"{a.name}.n {b.name}.n {name}.n"
        step = self.operation(i, j, k, calc, a, b, proof)

        count, pc = next(self.instructions)
        inst = self.words[pc]
        start, end = f"before{calc}", f"after{calc}"
        self.route.extend([
            f"    let {start} = R.forward {self.path} {count - self.executed} refl in",
            f"    let {end} = R.apply {start} {calc}.op {inst} {args} refl refl",
            f"        {a.register()} {b.register()}",
            f"        (C.small {a.name}) (C.small {b.name}) (C.small {name}) {calc}.correct refl in",
        ])
        self.executed = count + 1
        self.path = end

        return step

    def condition(self, op, a, b):
        term = f"C.{op} {a.name} {b.name}"
        if a.constant is not None and b.constant is not None:
            return str(getattr(operator, op)(a.constant, b.constant)).lower(), "refl"
        # A proved disjoint range or singleton can decide a later loop
        # guard. The comparison still executes in both the MIR and the ELF.
        if op in {"eq", "ne"}:
            known = a.cap <= b.minimum or b.cap <= a.minimum or (
                a.minimum + 1 == a.cap and b.minimum + 1 == b.cap)
        else:
            compare = getattr(operator, op)
            known = compare(a.minimum, b.cap - 1) == compare(a.cap - 1, b.minimum)
        if known or a.name == b.name:
            result = getattr(operator, op)(a.minimum, b.minimum)
            return str(result).lower(), f"(grind_qf ({a.name}.below, {b.name}.below))"
        if self.chosen == len(self.decisions):
            raise Split("\n".join(self.answer + ["    " + term]))
        guard, result = self.decisions[self.chosen]
        self.chosen += 1
        proof = f"h{guard}"
        # Use the comparison as a range fact for every alias of its operand,
        # including values subsequently reloaded through a stack address.
        for x, y, relation in [(a, b, op), (b, a, REVERSE[op])]:
            if not result:
                relation = COMPLEMENT[relation]
            if relation in {"lt", "le", "eq"}:
                self.ordered.add((x.name, y.name))
            if y.constant is None:
                continue
            limit, minimum = x.cap, x.minimum
            if relation in {"lt", "le", "eq"}:
                limit = min(limit, y.constant + int(relation != "lt"))
            if relation in {"gt", "ge", "eq"}:
                minimum = max(minimum, y.constant + int(relation == "gt"))
            if relation == "ne" and y.constant == minimum:
                minimum += 1
            if relation == "ne" and y.constant + 1 == limit:
                limit -= 1
            name = x.name
            if limit < x.cap:
                name = self.number(name, f"C.tighten {name} {limit} (grind_qf {name}.below) omega")
            # A callee can establish bounds for an argument still live in
            # the caller (e.g. if fits(x) { x as u8 }).
            tables = [self.memory, self.values]
            for _, values, _, memory, _ in self.callers:
                tables.extend((values, memory))
            for table in tables:
                for i, v in table.items():
                    if v.name == x.name:
                        table[i] = replace(v, name=name, cap=limit, minimum=minimum)
        return str(result).lower(), proof

    def compare(self, op, i, j, k):
        a, b = self.values[j], self.values[k]
        calc = f"c{len(self.answer)}"
        self.math.extend(["", f"  abbrev {calc} : C.Comparison {a.name} {b.name}",
                          f"  {calc} = C.compare_{op} {a.name} {b.name}"])
        test, proof = f"{calc}.test", f"{calc}.correct"
        condition = f"(C.{op} {a.name} {b.name})"
        if i in self.guard_locals or self.addressed:
            test, reason = self.condition(op, a, b)
            if reason.startswith("(grind_qf"):
                self.math.extend(["", f"  fixed{calc} : {calc}.test ≡ {test}",
                                  f"  fixed{calc} = {reason}"])
                reason = f"fixed{calc}"
            proof = f"(C.decide {calc} {test} {reason})"
            condition = test
        name = self.number(f"RattleRV32.Word.bit {condition}", f"C.flag {test}")
        self.values[i] = Value(name, 2, kind="bool", predicate=test, condition=condition,
                               encoded=f"(Exit.predicate {test})")
        args = f"{a.name}.n {b.name}.n {test}"
        step = self.operation(i, j, k, calc, a, b, proof)

        count, pc = next(self.instructions)
        length = 1 if op in {"lt", "gt"} else 2
        instructions = "[ " + ", ".join(map(str, self.words[pc:pc + length])) + " ]"
        if op == "ne":  # XOR and SLTU are both OP instructions.
            next(self.instructions)
        loaded = "(refl, tt)" if length == 1 else "(refl, (refl, tt))"
        start, end = f"before{calc}", f"after{calc}"
        self.route.extend([
            f"    let {start} = R.forward {self.path} {count - self.executed} refl in",
            f"    let {end} = R.compare {start} {calc}.op {instructions} {args} refl {loaded}",
            f"        {a.register()} {b.register()}",
            f"        (C.small {a.name}) (C.small {b.name}) {proof} refl in",
        ])
        self.executed = count + length
        self.path = end
        return step

    def invert(self, i, j):
        v = self.values[j]
        if v.kind == "bool":
            pred = {"true": "false", "false": "true"}.get(v.predicate, f"(not {v.predicate})")
            condition = f"(not {v.condition})"
            name = self.number(f"RattleRV32.Word.bit {condition}", f"C.flag {pred}")
            value = Value(name, 2, kind="bool", predicate=pred, condition=condition,
                          encoded=f"(I.flag {v.predicate} {v.representation()})")
            proof = "refl"
        else:
            byte = v.kind == "u8"
            limit = 256 if byte else WORDS
            name = self.number(f"{limit - 1} - {v.name}", f"I.flipped {limit} {v.name}.n omega omega")
            if byte:
                encoding = f"(I.narrow {v.representation()} (C.octet {v.name} omega))"
                proof = f"(I.octet {v.name}.n (C.octet {v.name} omega))"
            else:
                encoding = f"(I.invert {v.representation()})"
                proof = f"(I.wide {v.name}.n (C.small {v.name}))"
            value = Value(name, limit, kind=v.kind, encoded=encoding)
        self.values[i] = value
        return self.step(f"T.invert {self.env} {self.state} {i} {j} ({v.scalar()}) "
                         f"({value.scalar()}) refl refl {proof}")

    def emit(self, op, args):
        if op == "address":
            i, j, k = args
            if not 0 <= k < len(KINDS):
                raise Unsupported("unknown borrowed scalar type")
            p = self.pointers[j]
            self.values[i] = Value(p, WORDS, kind="pointer", pointer=p)
            self.pointers[i] = p
            return self.step(f"T.address {self.env} {self.state} {i} {j} {p} A.{KINDS[k]} "
                             f"refl refl (A.typed {self.env}.base ({self.values[i].scalar()}))")
        if op == "invert":
            return self.invert(*args)
        if op in COMPARISONS:
            return self.compare(op, *args)
        if op in BINARY:
            return self.binary(op, *args)
        if op == "unit_literal":
            self.values[args[0]] = Value("", 1, kind="unit")
            return self.step(f"T.unit_literal {self.env} {self.state} {args[0]} refl")

        i, j = args
        args = f"{self.env} {self.state} {i} {j}"
        if op == "boolean":
            test = "true" if j else "false"
            name = self.number(str(j), f"C.flag {test}")
            self.values[i] = Value(name, 2, j, kind="bool", predicate=test, condition=test,
                                   encoded=f"(Exit.predicate {test})")
            return self.step(f"T.boolean {args} {test} refl refl")
        if op in {"literal", "signed", "octet"}:
            kind = {"literal": "u32", "signed": "i32", "octet": "u8"}[op]
            name = self.number(str(j), f"C.literal {j} omega")
            self.values[i] = Value(name, j + 1, j, minimum=j, kind=kind)
            return self.step(f"T.literal {args} M.{kind} refl refl refl")
        elif op == "save":
            v = self.values[j]
            stored = v.loaded()
            if self.addressed and v.kind in {"u8", "bool"}:
                stored = replace(v, encoded=f"(Exit.byte_store {v.representation()} (C.octet {v.name} omega))")
            self.memory[self.pointers[i]] = stored
            return self.step(f"T.save {args} {self.pointers[i]} ({v.scalar()}) refl refl (refl, refl)")
        elif op == "fetch":
            v = self.memory[self.pointers[j]]
            self.values[i] = v.loaded()
            if v.kind == "pointer":
                self.pointers[i] = v.pointer
            agree = {"u32": "(A.agree _ _ refl refl refl refl)", "unit": "(A.agree_empty _ _)",
                     "pointer": "(A.agree _ _ refl refl refl refl)"}
            same = agree.get(v.kind, "(A.agree_one _ _ refl)")
            return self.step(f"T.fetch {args} {self.pointers[j]} ({v.scalar()}) refl refl (refl, refl) {same}")
        elif op == "widen":
            v = self.values[j]
            self.values[i] = replace(v.loaded(), kind="u32")
            return self.step(f"T.widen {args} {v.name}.n (C.octet {v.name} omega) refl refl")
        elif op == "predicate":
            v = self.values[j]
            if v.predicate is None:
                raise Unsupported("expected a comparison before the boolean cast")
            self.values[i] = replace(v, kind="u8", encoded=f"(Exit.narrow {v.representation()} (C.octet {v.name} omega))")
            return self.step(f"T.predicate {args} {v.predicate} refl refl")
        elif op == "narrow":
            v = self.values[j]
            if v.cap > 256:
                raise Unsupported(f"cannot prove u8 cast for all words: upper bound is {v.cap - 1}")
            self.values[i] = replace(v, kind="u8", encoded=f"(Exit.narrow {v.representation()} (C.octet {v.name} omega))")
            return self.step(f"T.narrow {args} {v.name}.n (C.octet {v.name} omega) refl refl")
        else:
            v = self.values.get(j)
            if v is None and j in self.pointers:
                p = self.pointers[j]
                v = Value(p, WORDS, kind="pointer", pointer=p)
            if v is None:
                raise KeyError(j)
            if v.kind == "pointer":
                self.values[i] = v
                self.pointers[i] = v.pointer
                return self.step(f"T.copy {args} ({v.scalar()}).v M.non_null refl refl "
                                 f"(A.typed {self.env}.base ({v.scalar()}))")
            if v.kind == "bool":
                encoding = f"(Exit.mask_bit {v.representation()} (C.is_bit {v.predicate}))"
                self.values[i] = replace(v, encoded=encoding)
                return self.step(f"T.copy {args} (bool {v.predicate}) M.bool refl refl refl")
            if v.kind == "unit":
                self.values[i] = v
                return self.step(f"T.copy {args} unit M.unit refl refl refl")
            if v.kind == "u8":
                self.values[i] = replace(v, encoded=f"(Exit.narrow {v.representation()} (C.octet {v.name} omega))")
                term = f"(A.byte {v.name}.n) (M.int M.u8) refl refl"
                proof = f"A.typed_byte {self.env}.base {v.name}.n (C.octet {v.name} omega)"
            else:
                self.values[i] = v.loaded()
                term = f"(word {v.name}.n) (M.int M.u32) refl refl"
                proof = f"A.typed_word {self.env}.base {v.name}.n (C.small {v.name})"
            return self.step(f"T.copy {args} {term} ({proof})")

    def function(self, fid, frame):
        body = self.functions[fid]
        self.guard_locals = {i for f, i in self.guards if f == fid}
        if len(body) != 2 or body[0].op != "begin_block" or body[1].op != "finish":
            raise Unsupported("expected a function ending in a return")
        trace, depth = self.statement(body[0], f"{frame}.f.body")
        local, = body[1].args
        if depth is not None:
            raise Unsupported("exit beyond the outer function block")
        return trace, local, self.values[local]

    def finish(self, entry):
        trace, local, v = self.function(entry, "m")
        if v.kind != "u8" or next(self.instructions, None) is not None:
            raise Unsupported("expected a word program returning one byte")
        count, peak = self.walk.count, self.walk.peak
        self.zero = v.constant == 0
        self.steps.extend([
            f"    P.sound m x {v.name}.n hx (C.octet {v.name} omega) {trace} {local}",
            "      (lower source tt) refl (refl, refl, refl, refl, refl, refl, refl, refl, refl, refl, refl)",
        ])
        returned = f"(Exit.read {v.representation()}).same"
        self.route.extend([
            f"    let last = R.forward {self.path} {count - self.executed} refl in",
            f"    let h = C.octet {v.name} omega in",
            f"    Exit.returns last {v.name}.n h refl ({returned}) refl",
        ])
        self.answer.append(f"    {v.name}")
        answer, math, source, target = ("\n".join(xs) for xs in
                                        [self.answer, self.math, self.steps, self.route])
        requires = "".join(f" (h{g} : {g} x ≡ {str(b).lower()})" for g, b in self.decisions)
        contract_facts = ", ".join(
            [f"C.octet {v.name} omega"] +
            [name + ".below" for name in re.findall(r"abbrev (v\d+) : C.Number", math)])
        return f"""abbrev pub answer : ℕ → ℕ
answer x =
{answer}

abbrev pub profile : ℕ → Report
profile x = Exit.report {count} {peak} (answer x)

mod _ (x : ℕ) (hx : x < modulus){requires} where
{math}

  mir : permitted (lower source tt) x (answer x)
  unfolding parser
  mir =
{source}

  rv : (s : Initial) → run (supply s x) image (Exit.cost (answer x) + {count})
      ≡ some (profile x)
  rv s =
{target}

  pub certified : Certified source image x (profile x)
  certified = (mir, rv)

  pub contract : K.Requires source x → K.Ensures source x (answer x)
  unfolding parser
  contract given = grind_qf ({contract_facts})
"""


@dataclass(frozen=True)
class Proof:
    source: str
    instructions: int
    stack: int


def derivation(outline, words):
    entry, functions, addressed = parse(outline)
    guard_locals = guards(functions)
    limits = []
    parts = ["""found : is_some (P.lookup (lower source tt)) ≡ true
unfolding parser
found = refl
"""]

    paths = 1

    def explore(decisions):
        nonlocal paths
        try:
            builder = Builder(words, decisions, functions, guard_locals, addressed)
            leaf = builder.finish(entry)
        except Split as branch:
            paths += 1
            if paths > MAX_PATHS:
                raise Unsupported(f"word proof exceeds {MAX_PATHS} symbolic paths") from None
            condition = branch.args[0]
        except (KeyError, StopIteration):
            raise Unsupported("cannot construct a word proof for this MIR") from None
        else:
            count, peak = builder.walk.count, builder.walk.peak
            limits.append((count + (6 if builder.zero else 8), peak))
            scope = f"Path{len(parts)}" if decisions else ""
            answer = scope + ".answer" if scope else "answer"
            bound = ("(omega, omega)" if builder.zero else
                     f"(B.path instructions stack {count} {peak} ({answer} x) omega omega)")
            if not decisions:
                parts.append(leaf)
                return "profile", "certified", bound, "contract"
            parts.append(f"pub mod {scope} where\n" + indent(leaf, "  "))
            return f"{scope}.profile", f"{scope}.certified", bound, f"{scope}.contract"

        guard = f"g{len(parts)}"
        parts.append(f"abbrev pub {guard} : ℕ → Bool\n{guard} x =\n{condition}\n")
        left, left_proof, left_bound, left_contract = explore(decisions + [(guard, True)])
        right, right_proof, right_bound, right_contract = explore(decisions + [(guard, False)])
        suffix = guard if decisions else ""
        profile, proof = "profile" + suffix, "certified" + suffix
        contract = "contract" + suffix
        requires = "".join(f"{g} x ≡ {str(b).lower()} → " for g, b in decisions)
        args = "".join(f" h{g}" for g, b in decisions)
        parts.append(f"""abbrev pub {profile} : ℕ → Report
{profile} x = cond ({guard} x) ({left} x) ({right} x)

{proof} : (x : ℕ) → x < modulus → {requires}Certified source image x ({profile} x)
{proof} x hx{args} =
    split {{P = Certified source image x}} ({guard} x) ({left} x) ({right} x)
      ({left_proof} x hx{args}) ({right_proof} x hx{args})

pub {contract} : (x : ℕ) → x < modulus → {requires}
    K.Requires source x → K.Ensures source x ({profile} x).0
{contract} x hx{args} given =
    split {{P = λ r. K.Ensures source x r.0}} ({guard} x) ({left} x) ({right} x)
      (λ choice. {left_contract} x hx{args} choice given)
      (λ choice. {right_contract} x hx{args} choice given)
""")
        if not decisions:
            parts.append("abbrev pub answer : ℕ → ℕ\nanswer x = (profile x).0\n")
        bound = (f"(B.choose instructions stack ({guard} x) ({left} x) ({right} x)\n"
                 f"      {left_bound} {right_bound})")
        return profile, proof, bound, contract

    _, _, bound, _ = explore([])
    parts.append("""pub valid : agrees source image binary elf profile
valid = validate source image binary elf profile emitted segment decoded certified

pub correct_answer : (s : Initial) (x : ℕ) → x < modulus
    → permitted (lower source tt) x (answer x) × Boots elf (supply s x) (answer x)
correct_answer s x h = ((valid.3 s x h).0, (valid.3 s x h).2)

pub refinement : (s : Initial) (x : ℕ) → x < modulus
    → (n : ℕ) → Boots elf (supply s x) n → permitted (lower source tt) x n
refinement = refines source image binary elf profile valid

pub satisfies : (s : Initial) (x : ℕ) → x < modulus
    → (n : ℕ) → K.Requires source x → Boots elf (supply s x) n → K.Ensures source x n
satisfies s x h n given other =
    subst (K.Ensures source x)
      (same_result {elf = elf} {initial = supply s x} (valid.3 s x h).2 other) (contract x h given)
""")
    parts.append(f"""pub resources : (s : Initial) (x : ℕ) → x < modulus
    → B.Ran instructions stack (supply s x) image (profile x)
resources s x h = ((valid.3 s x h).1,
    {bound})
""")
    return Proof("\n".join(parts), max(c for c, _ in limits), max(p for _, p in limits))
