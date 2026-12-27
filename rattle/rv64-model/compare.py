#!/usr/bin/env python3
"""Compare the AnTT model with the Lean code that Sail generates.

    compare.py --lean PACKAGE [--seed N] [--jobs N]

PACKAGE is the built `Lean_RV64D_executable` of `riscv-port/scripts/step1_generate_lean.sh`, with `lake` on
PATH. Lean runs every case of `cases.py` first. What it answers becomes the right-hand side of equations that
AnTT then proves by computation, so AnTT itself judges the comparison.
"""
import argparse, collections, json, os, random, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cases

HERE = Path(__file__).resolve().parent
ANTT = Path(os.environ.get("ANTT", HERE.parents[1] / "antt/target/release/antt"))

HEAD = """from Prim.Native.Nat use ℕ
from SailRV64.Decode use decode, decode_fields
from SailRV64.Encode use split
from SailRV64.Execute use step
from SailRV64.Program use PROGRAM
from SailRV64.Run use Result, State, done, run, stopped
from SailRV64.Syntax use SYNTAX
use SailRV64.Unfold
from std.Bool use false, true
from std.List use List, [], map, ◌∷◌
from std.Option use Option, none, some
from std.Path use refl, ◌≡◌

data End : Type 0 where
  retired trapped other : End
  refused : ℕ → End

-- Sail reads PC and nextPC at more places than the instruction itself does, and
-- fetches in halves. The rest of the trace has to agree, event by event.
abbrev shown : List Effect → List Effect
shown [] = []
shown (read_pc ∷ rest) = shown rest
shown (read_next_pc ∷ rest) = shown rest
shown (fetch _ ∷ rest) = shown rest
shown (q ∷ rest) = q ∷ shown rest

-- Sail finds that an address isn't mapped before it asks memory for it, and leaves the address in `mtval`.
abbrev halted : List Effect → End × List Effect
halted (read_memory a _ ∷ rest) = (refused a, shown rest)
halted (write_memory a _ _ ∷ rest) = (refused a, shown rest)
halted trace = (trapped, shown trace)

abbrev summary : Result Unit → End × List Effect
summary (done _ s) = (retired, shown s.trace)
summary (stopped fault s) = halted s.trace
summary (stopped _ s) = (other, shown s.trace)

turn : (pc next : ℕ) (regs memory : List (ℕ × ℕ)) → End × List Effect
turn pc next regs memory =
    summary
      (run (step true)
        (record { pc = pc; next_pc = next; regs = regs; memory = memory; trace = [] }))

"""


def names(module):
    """The constructors and types of a module, since `*` reaches only below the importing file."""
    found = []
    for block in re.split(r"\n(?=pub data)", (HERE / f"src/{module}.antt").read_text())[1:]:
        lines = re.sub(r"--.*", "", block).split("\n")
        found.append(lines[0].split()[2])
        for line in lines[1:]:
            if line[:2] == "  " and line[2:3].isalpha() and ":" in line:
                found += line.split(":")[0].split()
            elif line.strip():
                break
    return ", ".join(dict.fromkeys(found))


def chunk(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def listed(xs):
    return "[ " + ", ".join(xs) + " ]" if xs else "[]"


# `Decode.elsewhere`, except FENCE.TSO. In this Lean code landing pads are off after reset, and the extensions
# of the others are absent. So Sail gives the plain instruction here, where `decode` gives none.
HINT = re.compile(r"UTYPE \d+ 0 AUIPC|ITYPE \d+ \d+ 0 ORI|RTYPE [2-5] 0 0 ADD|FENCE 0 1 0 0 0")


def is_hint(answer):
    return bool(HINT.fullmatch(answer)) and (answer[0] != "I" or int(answer.split()[1]) % 32 in (0, 1, 3))


def decode_equation(k, rows):
    """`plain` is the decoder before it drops the words of other instructions."""
    words, answers = zip(*rows)
    result = lambda a: "none" if a == "-" else f"some ({a})"
    text = (f"decode{k} : map decode {listed(map(str, words))}\n    ≡ "
            f"{listed(['none' if is_hint(a) else result(a) for a in answers])}\n"
            f"unfolding SailRV64.Unfold.computes\ndecode{k} = refl\n\n")
    if hints := [(w, a) for w, a in rows if is_hint(a)]:
        text += (f"plain{k} : map (λ w. decode_fields (split w)) {listed([str(w) for w, _ in hints])}\n    ≡ "
                 f"{listed([result(a) for _, a in hints])}\nplain{k} = refl\n\n")
    return text


def execute_equation(k, case, answer):
    pc, w, address, double, regs = case
    memory = [(pc + i, w >> 8 * i & 255) for i in range(4)] + [(address + i, double >> 8 * i & 255) for i in range(8)]
    if address >> 28 == 4:
        memory = memory[:4]
    pair = lambda ps: listed([f"({a}, {b})" for a, b in ps])
    end, *events = answer.split(";")
    end = f"({end})" if " " in end else end
    right = f"({end}, {listed(events[::-1])})"
    return (f"turn{k} : turn {pc} 0 {pair(enumerate(regs, 1))} {pair(memory)} ≡ {right}\n"
            f"unfolding SailRV64.Unfold.computes turn\nturn{k} = refl\n\n")


def lean(package, lines, jobs):
    """Run the Lean driver on the lines, in several processes."""
    size = -(-len(lines) // jobs)

    def part(some):
        p = subprocess.run(["lake", "env", "lean", "--run", str(HERE / "Compare.lean")], cwd=package,
                           input="\n".join(some) + "\n", capture_output=True, text=True)
        out = p.stdout.splitlines()
        if p.returncode or len(out) != len(some):
            sys.exit(f"Lean failed: {len(out)} answers to {len(some)} cases\n{p.stdout[-500:]}{p.stderr[-2000:]}")
        return out
    with ThreadPoolExecutor(jobs) as pool:
        return [x for xs in pool.map(part, chunk(lines, size)) for x in xs]


def antt(modules, jobs):
    """Check the equations. Returns the rejected names and the number admitted."""
    head = HEAD.replace("PROGRAM", names("Program")).replace("SYNTAX", names("Syntax"))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "src").mkdir()
        lib = HERE.parents[1] / "antt/lib"
        project = {"name": "Comparison", "native-extensions": ["nat"],
                   "mounts": {"SailRV64": str(HERE), "std": str(lib), "native": str(lib / "native")}}
        (root / "antt-project.json").write_text(json.dumps(project))
        (root / "src/Lib.antt").write_text("".join(f"pub mod Part{i}\n" for i in range(len(modules))))
        for i, equations in enumerate(modules):
            (root / f"src/Part{i}.antt").write_text(head + "".join(equations))
        p = subprocess.run([ANTT, "check", "--step-limit", "10000000000", "src"], cwd=root, capture_output=True, text=True)
        out = p.stdout + p.stderr
        rejected = sorted(set(re.findall(r"in `((?:decode|plain|turn)\d+)`", out)))
        return rejected, p.returncode, out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lean", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    words, states = list(cases.decoding(rng)), list(cases.executing(rng))
    lines = [f"D {w}" for w in words] + [f"D {s[1]}" for s in states]
    lines += [" ".join(map(str, ["X", pc, w, address, double, *regs])) for pc, w, address, double, regs in states]
    random.Random(0).shuffle(order := list(range(len(lines))))  # so that every process gets the same mix
    began = time.time()
    answers = [None] * len(lines)
    for i, a in zip(order, lean(args.lean, [lines[i] for i in order], args.jobs)):
        answers[i] = a
    print(f"Lean: {len(lines)} answers in {time.time() - began:.0f} s", flush=True)

    decoded, kinds, turns = answers[:len(words)], answers[len(words):-len(states)], answers[-len(states):]
    states, turns = zip(*((s, t) for s, k, t in zip(states, kinds, turns) if not is_hint(k)))
    # This Lean code has no floating point, and asking it whether half precision is on fails.
    float_words = {w for w, a in zip(words, decoded) if a.startswith("failed") and w & 0x7F in (0x07, 0x27)}
    print("left out, floating-point loads and stores that Lean fails on:", len(float_words))
    words, decoded = zip(*((w, a) for w, a in zip(words, decoded) if w not in float_words))
    count = collections.Counter(a.split()[0] for a in decoded)
    print("decoded:", dict(count.most_common()))
    print("hints:", sum(map(is_hint, decoded)))
    failed = [(c, a) for c, a in zip([*words, *states], [*decoded, *turns]) if a.startswith("failed") or "?" in a]
    if failed:
        sys.exit(f"Lean failed on {len(failed)} cases, first {failed[0]}")
    name = lambda k: " ".join(re.findall(r"[A-Za-z]\w*", k))
    print("executed:", dict(sorted(collections.Counter(name(k) for k in kinds if not is_hint(k)).items())))
    print("ends:", dict(collections.Counter(a.split(";")[0].split()[0] for a in turns)))
    pieces = chunk(list(zip(words, decoded)), 200)
    equations = [decode_equation(k, rows) for k, rows in enumerate(pieces)]
    equations += [execute_equation(k, s, a) for k, (s, a) in enumerate(zip(states, turns))]
    began = time.time()
    rejected, code, out = antt([equations[i::16] for i in range(16)], args.jobs)
    print(f"AnTT: {len(equations)} equations in {time.time() - began:.0f} s, exit {code}, rejected {len(rejected)}")
    for name in rejected[:20]:
        k = int(re.sub(r"\D", "", name))
        print(name, f"{states[k][1]:#010x} Sail: {turns[k]}" if name[0] == "t" else "")
    if code and not rejected:
        print(out[-3000:])
    print(out.strip().splitlines()[-1])
    sys.exit(bool(code))


if __name__ == "__main__":
    main()
