#!/usr/bin/env python3
"""Prove functions of a bare-metal library for all arguments.

    functions.py SOURCE.rt NAME... -o DIRECTORY [--also NAME...]

For each NAME, whose parameters are `u32` and whose result is `u32` or `bool`, AnTT checks that the library's code, called
with any arguments, returns what MIR may return, keeps the stack pointer and the saved registers, and takes at most a
given number of instructions. `--also` adds functions to the image without a proof, so that it is the image that the
hardware runs: `library.py SOURCE.rt ALSO... NAME...` writes the same bytes. The stack pointer and the return address are fixed numbers. Functions with loops need a
bound that the proof can see, and none may touch a device.
"""

import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from rv32o import TARGET  # First: it finds the shared driver.
from certificates import FUEL, ROUNDS, Optimized, Terms
from embedded import firmware, symbolic
from embedded.symbolic import WORDS, Split, Unsupported
from library import compile_library

BASE = 0x80000000
MAX_PATHS = 64


class Function(Terms):
    """One path of a function, whose parameters are the inputs 1, 2 and so on."""

    def __init__(self, walk, decisions, functions, guard_locals, addressed, fid, count):
        super().__init__(walk, decisions, functions, guard_locals, addressed)
        self.count = count
        self.values = {i: self.value(f"v{i}", WORDS, loads=1) for i in range(count)}
        self.terms = [(f"O.input {i + 1}", f"mod-eq_of_lt h{i}") for i in range(count)]
        self.answer = [f"    let v{i} = x {i + 1} in" for i in range(count)]
        self.math = [line for i in range(count) for line in (f"  abbrev v{i} : C.Number", f"  v{i} = C.input (x {i + 1}) h{i}", "")]
        cells = ", ".join(f"G.retype callee.base (G.type_at (P.env callee) {i}) {v.as_cell()} refl"
                          for i, v in self.values.items())
        self.steps = ["    let m = P.extract (P.lookup (lower source tt)) found in",
                      f"    let callee = P.extract (P.lookup_id m.app {fid}) refl in",
                      "    let e = P.env callee in",
                      f"    let params : List G.Cell = {f'[ {cells} ]' if cells else '[]'} in",
                      "    let initial = P.frame (D2.values params) E.initial in"]
        self.fid_ = fid

    def certificate(self, name, prove):
        trace, local, v = self.function(self.fid_, "callee")
        if v.kind not in {"u32", "bool", "u8"}:
            raise Unsupported(f"{name} returns a {v.kind}, which no function certificate has")
        self.steps += [
            f"    let out = G.retype callee.base callee.f.result {v.as_cell()} refl in",
            f"    let ran = P.run callee (D2.values params) out.own E.initial (D2.value out) {trace} {local}",
            f"      (D2.invocation {self.fid_} params out) (refl, refl, refl, refl,",
            f"        D2.accepted callee.base params {self.equal_bytes(self.count)}, G.typed callee.base out refl, refl, refl, refl) in",
            f"    E.possible m.app.program (D2.invocation {self.fid_} params out) (D2.value out) {trace}.post.world refl ran refl"]
        closed = self.closed()
        self.walk.closed[tuple(self.decisions)] = closed
        if not prove:
            return closed
        count, last = self.walk.count, f"facts{ROUNDS}"
        bounds = " ".join(f"(h{i} : x {i + 1} < modulus)" for i in range(self.count))
        guards = "".join(f" (h{g} : {g} x ≡ {str(b).lower()})" for g, b in self.decisions)
        proofs = []
        for i, (_, proof) in enumerate(self.terms):
            proofs += [f"  p{i} : (F : N.Facts) → N.Given x F → O.eval x (t{i} F) ≡ v{i}.n",
                       f"  p{i} F given = {proof.replace(' env F given', ' x F given')}", ""]
        said = "tt"
        for _, _, proof in reversed(self.tests):
            said = f"({proof.replace(' env F given', ' x F given')}, {said})"
        given = [f"    let given{i + 1} : N.Given x facts{i + 1} = "
                 f"N.both_given x (tests facts{i}) facts{i} (said facts{i} given{i}) given{i} in" for i in range(ROUNDS)]
        given = ["    let given0 : N.Given x facts0 = tt in", *given]
        result = f"{v.name}.n"
        value = f"bool {v.predicate}" if v.kind == "bool" else f"({v.as_cell()}).v"
        if tuple(self.decisions) in self.walk.impossible:
            proof = f"    absurd (N.impossible x {last} given{ROUNDS} refl)"
        else:
            proof = "\n".join([
                f"    ({value}, {count}, {result}, mir, refl, omega,",
                f"      Fn.returns image agreed x initial supplied {last} given{ROUNDS} {{at}} back {self.count} {count}",
                f"        (reached {last} {count}) (t{v.name[1:]} {last}) {result} refl refl refl (p{v.name[1:]} {last} given{ROUNDS}) refl refl)"])
        return "\n".join([
            closed, "abbrev reached : N.Facts → ℕ → Paths.Place",
            f"reached F n = elim (Paths.follow image F n (Fn.call {{at}} back {self.count})) [ some q ↦ q | none ↦ Paths.entry ]", "",
            f"mod _ (x : O.Inputs) {bounds}{guards} where", *self.math, "", *proofs,
            "  said : (F : N.Facts) → N.Given x F → N.Given x (tests F)", f"  said F given = {said}", "",
            f"  mir : Fn.Allows (lower source tt) {self.fid_} {{args}} {{ty}} ({value})", "  unfolding parser", "  mir =",
            *("  " + line for line in self.steps), "",
            "  pub correct : (initial : Initial) → initial.input ≡ some (x 0) → Claim x initial", "  correct initial supplied =",
            *given, proof, ""])


def explore(name, make, prove):
    """Every path of a function, split where MIR compares its inputs."""
    parts, paths = [], 1

    def visit(decisions):
        nonlocal paths
        try:
            leaf = make(decisions).certificate(name, prove)
        except Split as branch:
            paths += 1
            if paths > MAX_PATHS:
                raise Unsupported(f"{name} has more than {MAX_PATHS} symbolic paths") from None
            guard = f"g{len(parts)}"
            parts.append(f"abbrev pub {guard} : O.Inputs → Bool\n{guard} x =\n{branch.args[0]}\n")
            cases = [visit(decisions + [(guard, value)]) for value in (True, False)]
            holds = "".join(f" h{g}" for g, _ in decisions)
            return (f"(Fn.either ({guard} x) (λ h{guard}. {cases[0]}) (λ h{guard}. {cases[1]}))")
        scope = f"Path{len(parts)}"
        parts.append(f"pub mod {scope} where\n" + "\n".join("  " + line if line else "" for line in leaf.splitlines()) + "\n")
        holds = "".join(f" h{g}" for g, _ in decisions)
        return f"{scope}.correct x{{bounds}}{holds} initial supplied"

    return visit([]), parts


def prove(source, names, output, also=()):
    everything = [*also, *names]
    code, symbols = compile_library(source, everything)
    words = [n for (n,) in struct.iter_unpack("<I", code)]
    back = BASE + len(code)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "src").mkdir()
        (work / "antt-project.json").write_text(firmware.project(TARGET, work, True))

        def evaluate(text, name):
            (work / firmware.MODULE).write_text(text)
            return firmware.antt(TARGET, work, "nf", "--whole", firmware.MODULE, name)

        listed = ", ".join(f"text {json.dumps(name)}" for name in names)
        reply = evaluate("from RattleRV32O.Plan use Hint, plan\nfrom RattleRV32O.Verify use lower\n"
                         "from RattleReference.Prelude use Outcome, accepted, refused, find, map, same_text, text\n"
                         "from RattleRV32O.Frontend use App\nfrom std.Option use Option, none, some\n" + firmware.inputs(source) + f"""
abbrev names : List Text
names = [ {listed} ]

abbrev found : Outcome (App × Unit) → List ℕ
found (refused _) = []
found (accepted (app, _)) =
    map (λ name. elim (find (λ (id, _). same_text name (app.name id)) app.code) [ some (id, _) ↦ id | none ↦ 0 ]) names

abbrev pub reply : List ℕ × List Hint
reply = (found (lower source tt), plan (lower source tt))
""", "reply")
        ids, outline = re.fullmatch(r"\(((?:\d+\s*∷\s*)*)\[\],\s*(.*)\)", reply, re.S).groups()
        ids = [int(n) for n in re.findall(r"\d+", ids)]
        _, functions, addressed = symbolic.parse(outline)
        guards = symbolic.guards(functions)
        imports = (symbolic.IMPORTS + Optimized.imports).format(library="RattleRV32O", entry="Verify").replace(
            "from RattleRV32O.Verify use Certified, agrees, generated, lower, refines, split, validate", "from RattleRV32O.Verify use lower")
        imports = imports.replace("from RattleRV32O.Machine use Initial, Report, run, supply", "from RattleRV32O.Machine use Initial")
        shared = f"""abbrev pub image : List ℕ
image = {firmware.numbers(words)}

abbrev pub back : ℕ
back = {back}
"""
        chapters = []
        for name, fid in zip(names, ids):
            count = parameters_of(source.decode(), name)
            at = BASE + symbols[name]

            def maker(walker):
                return lambda decisions: Function(walker(words), decisions, functions, guards, addressed, fid, count)

            first = type("First", (Optimized,), {"closed": {}, "measured": {}})
            explore(name, maker(first), False)
            paths = list(first.closed)
            text = [imports, "from RattleReference.Prelude use List, ℕ, [], ◌∷◌", "use RattleRV32O.Symbolic.Functions as Fn",
                    "from std.Option use Option, some", "", shared]
            for i, decisions in enumerate(paths):
                text += [f"pub mod M{i} where"] + ["  " + line for line in first.closed[decisions].splitlines()] + [""]
            rows = " ∷ ".join(f"cond (N.refuted M{i}.facts{ROUNDS}) (some (0, 0, O.lit 0)) (Paths.measure image "
                              f"M{i}.facts{ROUNDS} 0 back {FUEL} (Fn.call {at} back {count}))" for i in range(len(paths)))
            reply = evaluate("\n".join(text + ["abbrev pub reply : List (Option (ℕ × ℕ × O.Term))", f"reply = {rows} ∷ []", ""]), "reply")
            rows = re.findall(r"none|some\s*\((\d+),\s*(\d+),", reply)
            counts = [tuple(map(int, row)) for row in rows if row[0]]
            if len(counts) != len(paths):
                raise Unsupported(f"the run of {name} on terms does not return on each path")
            measured = dict(zip(paths, counts))
            second = type("Second", (Optimized,), {"closed": {}, "measured": measured,
                                                   "impossible": {path for path, row in measured.items() if row == (0, 0)}})
            tree, parts = explore(name, maker(second), True)
            most = max(row[0] for row in counts)
            args = "[ " + ", ".join(f"word (x {i + 1})" for i in range(count)) + " ]" if count else "[]"
            kind = result_of(source.decode(), name)
            ty = {"u32": "(scalar (M.int M.u32))", "bool": "(scalar M.bool)", "u8": "(scalar (M.int M.u8))"}[kind]
            bounds = "".join(f" h{i}" for i in range(count))
            assume = "".join(f" → x {i + 1} < modulus" for i in range(count))
            fill = lambda line: line.replace("{args}", args).replace("{ty}", ty).replace("{at}", str(at)).replace("{bounds}", bounds)
            chapters += [f"-- `{name}`: at most {most} instructions, with its return.", f"pub mod {name} where"] + [
                "  " + line if line else "" for line in "\n".join([
                    "abbrev pub Claim : O.Inputs → Initial → Type 0",
                    f"Claim x initial = Fn.Correct (lower source tt) image {fid} {at} back {most} {args} {ty} x initial", "",
                    *(fill(part) for part in parts),
                    f"pub theorem_ : (x : O.Inputs) (initial : Initial) → initial.input ≡ some (x 0){assume} → Claim x initial",
                    f"theorem_ x initial supplied{bounds} = {fill(tree)}", ""]).splitlines()]
            print(f"{name}: {count} arguments, {len(paths)} paths, at most {most} instructions")
        places = firmware.numbers([symbols[name] for name in everything])
        listed = ", ".join(f"text {json.dumps(name)}" for name in everything)
        proof = "\n".join([
            imports, "from RattleParsing_ use parser", "from RattleReference.Prelude use Text, List, accepted, text, ◌>>=◌, [], ℕ, ◌∷◌",
            "from RattleRV32O.Codegen use library", "use RattleRV32O.Symbolic.Functions as Fn", "use RattleEmbedded_.Effects as E",
            "from RattleLanguage.Types use scalar", "from std.Option use none, some", "from std.Path use refl, ◌≡◌", "",
            firmware.inputs(source).split("\n", 1)[1], shared,
            f"-- The image is the code of these functions.\nemitted : (lower source >>= library [ {listed} ]) tt ≡ accepted ((image, {places}), tt)",
            "unfolding parser", "emitted = refl", "",
            "found : is_some (P.lookup (lower source tt)) ≡ true", "unfolding parser", "found = refl", "",
            *Optimized.preamble(words), *chapters])
        proof = proof.replace("from RattleParsing_ use parser", "from RattleRV32O.Parsing use parser").replace("RattleEmbedded_.Effects", "RattleRV32O.Effects")
        (work / firmware.MODULE).write_text(proof)
        firmware.antt(TARGET, work, "check", firmware.MODULE)
        (output / "proof/src").mkdir(parents=True, exist_ok=True)
        (output / "proof/antt-project.json").write_text(firmware.project(TARGET, output / "proof", True))
        (output / "proof" / firmware.MODULE).write_text(proof)
    return code, symbols


def signature(source, name):
    match = re.search(rf"\bfn\s+{name}\s*\(([^)]*)\)\s*(?:->\s*(\w+))?", source)
    if not match:
        raise firmware.Error(f"no function named {name}")
    return match


def parameters_of(source, name):
    parameters = [p for p in signature(source, name)[1].split(",") if p.strip()]
    if any(p.split(":")[1].strip() != "u32" for p in parameters):
        raise firmware.Error(f"{name} has a parameter that is not a u32")
    return len(parameters)


def result_of(source, name):
    result = signature(source, name)[2]
    if result not in {"u32", "bool", "u8"}:
        raise firmware.Error(f"{name} returns neither a u32 nor a bool")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("names", nargs="+")
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--also", nargs="+", default=[], metavar="NAME", help="functions of the image without a proof")
    args = parser.parse_args()
    try:
        code, symbols = prove(args.source.read_bytes(), args.names, args.output, args.also)
        (args.output / "code.bin").write_bytes(code)
        (args.output / "symbols.json").write_text(json.dumps(symbols, indent=2) + "\n")
    except (Unsupported, firmware.Error, OSError, subprocess.SubprocessError) as problem:
        parser.exit(1, f"error: {problem}\n")
    print(f"checked {args.output / 'proof'}")


if __name__ == "__main__":
    main()
