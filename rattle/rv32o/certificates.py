"""Certificates for every u32, whatever the code looks like.

The MIR half is that of the plain target. For the machine's half, each number of the MIR derivation gets a term, in the
normal form of `Symbolic.Rules`, and `Symbolic.Paths` runs the image on terms. Nothing here is trusted: AnTT checks each
term against its number and the run against the image.
"""

from itertools import repeat
import os
from pathlib import Path
import re

from embedded import symbolic
from embedded.symbolic import Builder, Unsupported, Walk

ROUNDS = 3  # The hypotheses are put in normal form under each other this many times.
FUEL = 20_000
LETTERS = {"bit_and": "mask", "bit_or": "combine", "bit_xor": "toggle"}
OPS = {"mask": "conj", "combine": "disj", "toggle": "xor", "plus": "add", "minus": "sub", "times": "mul",
       "divide": "unsigned_quotient", "remainder": "unsigned_remainder", "left": "shl", "right": "shr"}


def boot_end(words):
    """The index of the boot code's instruction after its call of `main`."""
    return next(i for i, word in enumerate(words) if word & 0xfff == 0xef) + 1


class Terms(Builder):
    def __init__(self, walk, decisions, *rest):
        super().__init__(walk, decisions, *rest)
        self.terms = [("O.input 0", "mod-eq_of_lt hx")]
        self.bits = {}
        self.tests = []
        walk.count, walk.peak = walk.measured.get(tuple(decisions), (0, 0))

    # ---- Terms

    def number(self, expr, proof, calc="C"):
        name = super().number(expr, proof, calc)
        if int(name[1:]) != len(self.terms):
            raise Unsupported("a value without a term")
        self.terms.append(self.term(expr, name))
        return name

    def term(self, expr, name):
        t = lambda v: f"(t{v[1:]} F)"
        p = lambda v: f"(p{v[1:]} F given)"
        both = lambda a, b: f"{{a = {t(a)}}} {{b = {t(b)}}}"
        lemma = lambda rule, a, b, extra="": f"S.{rule} env F given {both(a, b)} {p(a)} {p(b)}{extra}"
        make = lambda op, a, b: f"(N.make F O.{op} {a} {b})"
        if re.fullmatch(r"v\d+", expr):
            return t(expr), p(expr)
        if expr.isdigit():
            return f"O.lit {expr}", "refl"
        if m := re.fullmatch(r"(bit_\w+) (v\d+) (v\d+)", expr):
            rule = LETTERS[m[1]]
            return make(OPS[rule], t(m[2]), t(m[3])), lemma(rule, m[2], m[3])
        if m := re.fullmatch(r"(v\d+) / 2 \^ (v\d+)", expr):
            return make("shr", t(m[1]), t(m[2])), lemma("right", m[1], m[2], f" (omega {m[2]}.below)")
        if m := re.fullmatch(r"(v\d+) \* 2 \^ (v\d+) % (modulus|256|65536)", expr):
            shifted, short = make("shl", t(m[1]), t(m[2])), f"(omega {m[2]}.below)"
            if m[3] == "modulus":
                return shifted, lemma("left", m[1], m[2], f" {short}")
            rule = "left_byte" if m[3] == "256" else "left_half"
            return (make("conj", shifted, f"(O.lit {int(m[3]) - 1})"),
                    f"S.{rule} env F given {both(m[1], m[2])} {short} {p(m[1])} {p(m[2])}")
        if m := re.fullmatch(r"(v\d+) ([-+*/%]) (v\d+)", expr):
            rule = {"+": "plus", "-": "minus", "*": "times", "/": "divide", "%": "remainder"}[m[2]]
            fact = {"+": f"(C.small {name})", "*": f"(C.small {name})", "-": f"(grind_qf {m[3]}.below)"}.get(m[2], "grind_qf")
            return make(OPS[rule], t(m[1]), t(m[3])), lemma(rule, m[1], m[3], f" {fact}")
        if m := re.fullmatch(r"(\d+) - (v\d+)", expr):
            flipped = make("xor", t(m[2]), "(O.lit 4294967295)")
            limit = int(m[1])
            if limit == 2**32 - 1:
                return flipped, f"S.flipped env F given {{a = {t(m[2])}}} {p(m[2])}"
            rule, short = ("flipped_byte", f"(C.octet {m[2]} omega)") if limit == 255 else (
                "flipped_half", f"(Half.small {m[2]} omega)")
            return make("conj", flipped, f"(O.lit {limit})"), f"S.{rule} env F given {{a = {t(m[2])}}} {short} {p(m[2])}"
        if expr.startswith("bit "):
            condition = expr[4:]
            self.bits.setdefault(condition, name)
            if condition in {"true", "false"}:
                return f"O.lit {int(condition == 'true')}", "refl"
            if m := re.fullmatch(r"\(C\.(\w+) (v\d+) (v\d+)\)", condition):
                a, b = t(m[2]), t(m[3])
                one = "(O.lit 1)"
                shape = {"lt": lambda: make("Op.below", a, b), "gt": lambda: make("Op.below", b, a),
                         "ge": lambda: make("xor", make("Op.below", a, b), one),
                         "le": lambda: make("xor", make("Op.below", b, a), one),
                         "eq": lambda: make("Op.below", make("xor", a, b), one),
                         "ne": lambda: make("Op.below", "(O.lit 0)", make("xor", a, b))}[m[1]]
                return shape(), lemma(m[1], m[2], m[3])
            if m := re.fullmatch(r"\(not (.*)\)", condition):
                inner = self.bits.get(m[1])
                if inner:
                    return make("xor", t(inner), "(O.lit 1)"), (
                        f"S.opposite env F given {{a = {t(inner)}}} {re.sub(r'(v[0-9]+)', r'\1.n', m[1])} {p(inner)}")
        raise Unsupported(f"no term for the value {expr}")

    def condition(self, op, a, b):
        before = self.chosen
        result = super().condition(op, a, b)
        if self.chosen > before:
            guard, value = self.decisions[before]
            x, y = (f"(t{v.name[1:]} F)" for v in (a, b))
            shape, turned = {"lt": (f"N.below {x} {y}", False), "gt": (f"N.below {y} {x}", False),
                             "ge": (f"N.below {x} {y}", True), "le": (f"N.below {y} {x}", True),
                             "eq": (f"N.equal {x} {y}", False), "ne": (f"N.equal {x} {y}", True)}[op]
            self.tests.append((shape, str(value != turned).lower(),
                               f"S.given_{op} env F given {{a = {x}}} {{b = {y}}} (p{a.name[1:]} F given) (p{b.name[1:]} F given) "
                               f"{str(value).lower()} h{guard}"))
        return result

    def index(self, local, count):
        n, equation, original = super().index(local, count)
        if original is not None:
            x = f"(t{original.name[1:]} F)"
            self.tests.append((f"N.equal {x} (O.lit {n})", "true",
                               f"S.given_eq env F given {{a = {x}}} {{b = O.lit {n}}} (p{original.name[1:]} F given) refl true "
                               f"(S.equals {equation})"))
        return n, equation, original

    # The machine's half does not follow single instructions.
    def canonical_index(self, value, n, equation, count, pc):
        pass

    def function(self, fid, frame):
        result = super().function(fid, frame)
        if not self.callers:
            self.instructions = iter(())
        return result

    # ---- The certificate of a path

    def closed(self):
        """Terms and hypotheses, which do not depend on the input."""
        lines = []
        for i, (term, _) in enumerate(self.terms):
            lines += [f"abbrev pub t{i} : N.Facts → O.Term", f"t{i} F = {term}", ""]
        tests = "".join(f"({shape}, {value}) ∷ " for shape, value, _ in self.tests)
        lines += ["abbrev pub tests : N.Facts → N.Facts", f"tests F = {tests}[]", "",
                  "abbrev pub facts0 : N.Facts", "facts0 = []", ""]
        for i in range(ROUNDS):
            lines += [f"abbrev pub facts{i + 1} : N.Facts", f"facts{i + 1} = N.◌and◌ (tests facts{i}) facts{i}", ""]
        return "\n".join(lines)

    def finish(self, entry):
        text = super().finish(entry)
        closed = self.closed()
        self.walk.closed[tuple(self.decisions)] = closed
        head, rest = text.split("\n  mir : ", 1)
        mir, rest = rest.split("\n  machine : ", 1)
        statement = rest.split("\n  machine s =\n", 1)[0]
        _, rest = rest.split("\n  pub certified : ", 1)
        answer = re.search(r"\n    (v\d+)\n\nabbrev pub profile", text)[1]
        proofs = ["  abbrev env : O.Inputs", "  env = λ _. x", ""]
        for i, (_, proof) in enumerate(self.terms):
            proofs += [f"  p{i} : (F : N.Facts) → N.Given env F → O.eval env (t{i} F) ≡ v{i}.n", f"  p{i} F given = {proof}", ""]
        said = "tt"
        for _, _, proof in reversed(self.tests):
            said = f"({proof}, {said})"
        proofs += ["  said : (F : N.Facts) → N.Given env F → N.Given env (tests F)", f"  said F given = {said}", ""]
        count, last = self.walk.count, f"facts{ROUNDS}"
        run = [f"      let given{i + 1} : N.Given env facts{i + 1} = "
               f"N.both_given env (tests facts{i}) facts{i} (said facts{i} given{i}) given{i} in" for i in range(ROUNDS)]
        if tuple(self.decisions) in self.walk.impossible:
            run.append(f"      absurd (N.impossible env {last} given{ROUNDS} refl)")
        else:
            run += [
                f"      Paths.returns image agreed env (supply s x) refl {last} given{ROUNDS} {count}",
                f"        (Paths.place image {last} {count}) (t{answer[1:]} {last}) (answer x) refl refl (p{answer[1:]} {last} given{ROUNDS})",
                f"        (C.octet {answer} omega) refl refl"]
        machine = "\n".join([
            "      let given0 : N.Given env facts0 = tt in", *run])
        return (closed + "\n" + head + "\n" + "\n".join(proofs) + "\n  mir : " + mir + "\n  machine : " + statement
                + "\n  machine s =\n" + machine + "\n\n  pub certified : " + rest)


class Optimized(Walk):
    """No walk along the code: the number of steps on each path comes from a run on terms."""
    builder = Terms
    measured = {}
    closed = {}
    impossible = frozenset()  # The paths that no input takes.
    imports = """use {library}.Symbolic.Bridge as S
use {library}.Symbolic.Paths as Paths
use {library}.Symbolic.Rules as N
use {library}.Symbolic.States as States
use {library}.Symbolic.Terms as O
from native.Nat use mod-eq_of_lt
"""

    def follow(self):
        return repeat((0, 0))

    def index_load(self, count, pc):
        return 0, 0

    def binary(self, op, count, pc):
        return "0", "refl", 0

    def comparison(self, op, test, count, pc):
        return "[]", "refl", 0

    @staticmethod
    def budget(count, peak, zero, answer):
        if zero:
            return count + 6, "(omega, omega)"
        return count + 8, f"(B.path instructions stack {count} {peak} ({answer} x) omega omega)"

    @classmethod
    def preamble(cls, words):
        proofs = "(λ s. refl, " * len(words) + "tt" + ")" * len(words)
        return [f"agreed : States.Agrees image\nagreed = {proofs}\n"]

    @classmethod
    def prepared(cls, outline, words, library, evaluate):
        first = type("First", (cls,), {"closed": {}, "measured": {}})
        symbolic.derivation(outline, words, library, first)
        paths = list(first.closed)
        text = [cls.imports.format(library=library), "from Prim.Native.Nat use ◌^◌, ◌+◌", "from RattleReference.Prelude use List, ℕ, [], ◌∷◌, true, false",
                "from std.Bool use cond", "from std.Option use Option, some", "", "abbrev pub image : List ℕ", f"image = [ {', '.join(map(str, words))} ]", ""]
        for i, decisions in enumerate(paths):
            text += [f"pub mod M{i} where"] + ["  " + line for line in first.closed[decisions].splitlines()] + [""]
        stop = 0x80000000 + 4 * boot_end(words)
        rows = " ∷ ".join(f"cond (N.refuted M{i}.facts{ROUNDS}) (some (0, 0, O.lit 0)) "
                          f"(Paths.measure image M{i}.facts{ROUNDS} 3 {stop} {FUEL} Paths.entry)" for i in range(len(paths)))
        text += ["abbrev pub reply : List (Option (ℕ × ℕ × O.Term))", f"reply = {rows} ∷ []", ""]
        if os.getenv("RV32O_TERMS"):
            Path(os.environ["RV32O_TERMS"]).write_text("\n".join(text))
        reply = evaluate("\n".join(text), "reply")
        found = re.findall(r"none|some\s*\((\d+),\s*(\d+),", reply)
        counts = [tuple(map(int, row)) for row in found if row[0]]
        if len(counts) != len(paths):
            raise Unsupported("the machine's run on terms does not reach the end of `main` on each path")
        measured = dict(zip(paths, counts))
        return type("Second", (cls,), {"closed": {}, "measured": measured,
                                       "impossible": {path for path, row in measured.items() if row == (0, 0)}})
