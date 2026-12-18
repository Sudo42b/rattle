"""Generate proof terms from untrusted MIR hints, never from source text.

The driver proposes locals, concrete stack addresses, arithmetic bounds and
instruction counts. AnTT checks them against the linked MIR and loaded words.
"""

from dataclasses import dataclass, replace
import re

IMPORTS = """from Prim.Native.Nat use bit_and, bit_or, bit_xor, ◌%◌, ◌*◌, ◌+◌, ◌-◌, ◌/◌, ◌<◌, ◌^◌
from RattleLanguage.Options use is_some
use RattleLanguage.Syntax as M
from RattleMemory.Memory use pointer_into
use RattleRV32.Calc as C
use RattleRV32.Exit as Exit
from RattleRV32.Inputs use permitted
from RattleRV32.Machine use Initial, run, supply
use RattleRV32.Main as P
use RattleRV32.Route as R
use RattleRV32.Storage as A
use RattleRV32.Trace as T
from RattleRV32.Word use modulus, word
from RattleRV32.Words use agrees, generated, lower, refines, validate
from RattleReference.Prelude use true
"""

WORDS = 2**32
COMPARISONS = {"eq", "ne", "lt", "gt", "le", "ge"}
BINARY = {"mask", "combine", "toggle", "plus", "minus", "times", "divide", "remainder", "shl", "shr"}


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Value:
    name: str
    cap: int  # Exclusive upper bound
    constant: int | None = None
    loads: int = 0
    kind: str = "u32"
    copies: int = 0
    predicate: str | None = None

    def loaded(self):
        return replace(self, loads=self.loads + 1)

    def register(self):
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
        if op == "unsupported":
            raise Unsupported("word proof supports straight-line u32 expressions ending in a u8 cast")
        if op in BINARY | COMPARISONS:
            arity = 3
        elif op in {"save", "save_unit", "fetch", "literal", "signed", "copy", "narrow", "predicate"}:
            arity = 2
        elif op in {"storage", "unit_storage", "unit_literal", "finish"}:
            arity = 1
        elif op in {"begin_block", "close", "binding"}:
            arity = 0
        else:
            raise Unsupported("unknown MIR hint")
        if len(args) != arity:
            raise Unsupported("malformed MIR hint")
        yield op, args


def calculate(op, a, b):
    """Choose a range rule, its proof arguments and a readable result term."""
    x, y = a.name, b.name
    if op == "mask":
        return min(a.cap, b.cap), "", f"bit_and {x} {y}"
    if op in {"combine", "toggle"}:
        width = (max(a.cap, b.cap) - 1).bit_length()
        fn = "bit_or" if op == "combine" else "bit_xor"
        return 2**width, f" {width} omega omega omega", f"{fn} {x} {y}"
    if op in {"shr", "shl"}:
        if b.constant is None or b.constant >= 32:
            raise Unsupported("word proof requires a constant shift in 0..31")
        if op == "shr":
            cap = ((a.cap - 1) >> b.constant) + 1
            return cap, f" {cap} omega omega omega", f"{x} / 2 ^ {y}"
        return WORDS, " omega", f"{x} * 2 ^ {y} % modulus"
    if op in {"divide", "remainder"}:
        if not b.constant:
            raise Unsupported("word proof requires a positive constant divisor")
        if op == "divide":
            cap = (a.cap - 1) // b.constant + 1
            return cap, f" {cap} omega omega omega", f"{x} / {y}"
        return b.constant, " omega", f"{x} % {y}"
    if op == "plus":
        cap = a.cap + b.cap - 1
        term = f"{x} + {y}"
    elif op == "times":
        cap = (a.cap - 1) * (b.cap - 1) + 1
        term = f"{x} * {y}"
    else:
        if not (b.constant == 0 or a.name == b.name or
                (a.constant is not None and a.constant >= b.cap - 1)):
            raise Unsupported("cannot establish u32 subtraction without underflow")
        return a.cap, f" (omega {b.name}.below)", f"{x} - {y}"
    if cap > WORDS:
        raise Unsupported(f"cannot establish u32 {op} without overflow")
    return cap, " omega", term


def operators(words):
    """Locate OP instructions in the entry function; the proof checks each PC."""
    # The boot stub executes four words through jal ra,main. The prologue
    # skips the overflow trap. Within this fragment control is then linear.
    if len(words) < 4 or words[3] & 0xfff != 0xef:
        raise Unsupported("unexpected word entry stub")
    jal = words[3]
    offset = ((jal >> 21 & 1023) << 1 | (jal >> 20 & 1) << 11 |
              (jal >> 12 & 255) << 12 | (jal >> 31) << 20)
    entry = 3 + offset // 4
    # Each successful let skips one additional jump to the trap.
    skipped = 0
    for pc in range(entry, len(words)):
        inst = words[pc]
        if inst == 0x8067:  # ret
            return
        if inst & 127 == 0x6f and inst & (1 << 31):
            skipped += 1
        if inst & 127 == 0x33:
            yield pc - entry + 4 - skipped, pc


class Builder:
    def __init__(self, words):
        self.values = {0: Value("v0", WORDS, loads=1)}
        self.pointers = {}
        self.memory = {}
        self.words = words
        self.instructions = operators(words)
        self.executed = 0
        self.path = "(R.boot image (supply s x))"
        self.route = []
        self.math = ["  abbrev v0 : C.Number", "  v0 = C.input x hx"]
        self.answer = ["    let v0 = x in"]
        self.steps = ["    let m = P.extract (P.lookup (lower source tt)) found in",
                      "    let e = P.env m in", "    let initial = P.start x in"]
        self.state = "initial"
        self.scopes = []
        self.body = []
        self.root = None
        self.serial = 0

    def bind(self, expr):
        self.serial += 1
        name = f"s{self.serial}"
        self.steps.append(f"    let {name} = {expr} in")
        return name

    def step(self, expr):
        name = self.bind(expr)
        self.body.append(name)
        self.state = name + ".post"

    def open(self, slot, kind="u32_slot"):
        self.scopes.append((self.state, self.body, slot, kind))
        self.body = []
        if slot is not None:
            index = len(self.pointers)
            ptr = self.bind(f"pointer_into {index} {(index + 1) * 4096}")
            self.pointers[slot] = ptr
            self.state = self.bind(f"T.opened e {self.state} A.{kind} {slot} {ptr}")

    def close(self):
        if not self.scopes:
            raise Unsupported("unmatched MIR scope")
        trace = f"(T.empty e {self.state})"
        for name in reversed(self.body):
            trace = f"(T.then_do {name} {trace})"
        self.state, self.body, slot, kind = self.scopes.pop()
        if slot is None and not self.scopes:
            self.root = trace
        elif slot is None:
            self.step(f"T.block e {self.state} {trace}")
        else:
            self.step(f"T.slot e {self.state} A.{kind} {slot} {self.pointers[slot]} {trace} "
                      "(refl, refl) refl (refl, refl)")

    def number(self, expr, proof):
        name = f"v{len(self.answer)}"
        self.math.extend(["", f"  abbrev {name} : C.Number", f"  {name} = {proof}"])
        self.answer.append(f"    let {name} : ℕ = {expr} in")
        return name

    def binary(self, op, i, j, k):
        a, b = self.values[j], self.values[k]
        cap, extra, expr = calculate(op, a, b)
        calc = f"c{len(self.answer)}"
        self.math.extend(["", f"  abbrev {calc} : C.Calculation {a.name} {b.name}",
                          f"  {calc} = C.{op} {a.name} {b.name}{extra}"])
        name = self.number(expr, f"{calc}.value")
        self.values[i] = Value(name, cap)
        args = f"{a.name}.n {b.name}.n {name}.n"
        self.step(f"T.binary e {self.state} {i} {j} {k} {calc}.op M.{b.kind} {args} "
                  f"refl refl refl (C.small {a.name}) (C.small {name}) refl refl {calc}.correct")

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

    def compare(self, op, i, j, k):
        a, b = self.values[j], self.values[k]
        calc = f"c{len(self.answer)}"
        self.math.extend(["", f"  abbrev {calc} : C.Comparison {a.name} {b.name}",
                          f"  {calc} = C.compare_{op} {a.name} {b.name}"])
        test = f"{calc}.test"
        name = self.number(f"RattleRV32.Word.bit (C.{op} {a.name} {b.name})", f"C.flag {test}")
        self.values[i] = Value(name, 2, kind="bool", predicate=test)
        args = f"{a.name}.n {b.name}.n {test}"
        self.step(f"T.compare e {self.state} {i} {j} {k} {calc}.op {args} "
                  f"refl refl refl (C.small {a.name}) refl {calc}.correct")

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
            f"        (C.small {a.name}) (C.small {b.name}) {calc}.correct refl in",
        ])
        self.executed = count + length
        self.path = end

    def emit(self, op, args):
        if op in COMPARISONS:
            return self.compare(op, *args)
        if op in BINARY:
            return self.binary(op, *args)
        if op == "unit_storage":
            return self.open(args[0], "unit_slot")
        if op == "unit_literal":
            return self.step(f"T.unit_literal e {self.state} {args[0]} refl")
        if op == "save_unit":
            i, j = args
            return self.step(f"T.save_unit e {self.state} {i} {j} {self.pointers[i]} refl refl (refl, refl)")
        if op == "storage":
            return self.open(args[0])
        if op == "begin_block":
            return self.open(None)
        if op == "close":
            return self.close()
        if op == "binding":
            if len(self.body) < 2:
                raise Unsupported("incomplete binding")
            a, b = self.body[-2:]
            del self.body[-2:]
            self.step(f"T.binding {a} {b}")
            return
        i, j = args
        args = f"e {self.state} {i} {j}"
        if op in {"literal", "signed"}:
            kind = "i32" if op == "signed" else "u32"
            name = self.number(str(j), f"C.literal {j} omega")
            self.values[i] = Value(name, j + 1, j, kind=kind)
            self.step(f"T.literal {args} M.{kind} refl refl refl")
        elif op == "save":
            v = self.values[j]
            self.memory[i] = v.loaded()
            self.step(f"T.save {args} {self.pointers[i]} {v.name}.n (C.small {v.name}) "
                      "refl refl (refl, refl)")
        elif op == "fetch":
            v = self.memory[j]
            self.values[i] = v.loaded()
            self.step(f"T.fetch {args} {self.pointers[j]} {v.name}.n (C.small {v.name}) "
                      "refl refl (refl, refl) (A.agree _ _ refl refl refl refl)")
        elif op == "predicate":
            v = self.values[j]
            if v.predicate is None:
                raise Unsupported("expected a comparison before the boolean cast")
            self.values[i] = replace(v, kind="u8", copies=1)
            self.step(f"T.predicate {args} {v.predicate} refl refl")
        elif op == "narrow":
            v = self.values[j]
            if v.cap > 256:
                raise Unsupported(f"cannot prove u8 cast for all words: upper bound is {v.cap - 1}")
            self.values[i] = replace(v.loaded(), kind="u8", copies=1)
            self.step(f"T.narrow {args} {v.name}.n (C.octet {v.name} omega) refl refl")
        else:
            v = self.values[j]
            if v.kind == "u8":
                self.values[i] = replace(v, copies=v.copies + 1)
                term = f"(A.byte {v.name}.n) (M.int M.u8) refl refl"
                proof = f"A.typed_byte e.base {v.name}.n (C.octet {v.name} omega)"
            else:
                self.values[i] = v.loaded()
                term = f"(word {v.name}.n) (M.int M.u32) refl refl"
                proof = f"A.typed_word e.base {v.name}.n (C.small {v.name})"
            self.step(f"T.copy {args} {term} ({proof})")

    def finish(self, local, count, peak):
        v = self.values[local]
        if (self.scopes or self.body or self.root is None or v.kind != "u8" or self.executed >= count
                or next(self.instructions, None) is not None):
            raise Unsupported("expected a straight-line word expression returning one byte")
        # The outer block is part of Main.sound; pass that block's contents.
        trace = self.root
        self.steps.extend([
            f"    P.sound m x {v.name}.n hx (C.octet {v.name} omega) {trace} {local}",
            "      (lower source tt) refl (refl, refl, refl, refl, refl, refl, refl, refl, refl, refl, refl)",
        ])
        returned = (f"Exit.predicate {v.copies} {v.predicate}" if v.predicate else
                    f"Exit.narrow {v.loads} {v.copies} {v.name}.n h")
        self.route.extend([
            f"    let last = R.forward {self.path} {count - self.executed} refl in",
            f"    let h = C.octet {v.name} omega in",
            f"    Exit.returns last {v.name}.n h refl ({returned}) refl",
        ])
        self.answer.append(f"    {v.name}")
        answer, math, source, target = ("\n".join(xs) for xs in
                                        [self.answer, self.math, self.steps, self.route])
        return f"""abbrev pub answer : ℕ → ℕ
answer x =
{answer}

found : is_some (P.lookup (lower source tt)) ≡ true
unfolding parser
found = refl

mod _ (x : ℕ) (hx : x < modulus) where
{math}

  mir : permitted (lower source tt) x (answer x)
  unfolding parser
  mir =
{source}

  rv : (s : Initial) → run (supply s x) image (Exit.cost (answer x) + {count})
      ≡ some (Exit.report {count} {peak} (answer x))
  rv s =
{target}

pub valid : agrees source image binary elf answer {count} {peak}
valid = validate source image binary elf answer {count} {peak}
    emitted segment decoded mir (λ s x h. rv x h s)

pub refinement : (s : Initial) (x : ℕ) → x < modulus
    → (n : ℕ) → Boots elf (supply s x) n → permitted (lower source tt) x n
refinement = refines source image binary elf answer {count} {peak} valid
"""


def derivation(outline, words, count, peak):
    program = Builder(words)
    steps = list(hints(outline))
    if not steps or steps[0][0] != "begin_block" or steps[-1][0] != "finish":
        raise Unsupported("expected a word expression in the main block")
    try:
        for op, args in steps[:-1]:
            if op == "finish":
                raise Unsupported("early returns are unsupported in word proofs")
            program.emit(op, args)
        return program.finish(steps[-1][1][0], count, peak)
    except (KeyError, StopIteration):
        raise Unsupported("cannot construct a straight-line word proof for this MIR") from None
