#!/usr/bin/env python3
"""Build random programs with optimized code. The driver compares MIR, the decoder's model and QEMU.

    fuzz.py [--count N] [--seed S] [--jobs J] [--records]

A program that MIR refuses, as for an overflow, counts as skipped. Any other failure is kept in the folder that it prints.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TYPES = {"u8": (0, 255), "u16": (0, 65535), "u32": (0, 2**32 - 1),
         "i8": (-128, 127), "i16": (-32768, 32767), "i32": (-2**31, 2**31 - 1)}
SMALL = ["u8", "u16", "i8", "i16"]


class Program:
    """`records` also has structs, tuples, arrays and enums, by value and through references."""

    def __init__(self, seed, records=False):
        self.rng = random.Random(seed)
        self.records = records
        self.functions = []
        self.fresh = 0

    def constant(self, ty):
        low, high = TYPES[ty]
        n = self.rng.choice([low, high, 0, 1, 7, high // 2, high // 2 + 1, self.rng.randint(low, high)])
        return f"({n})" if n < 0 else str(n)

    def atom(self, ty, env):
        own = [x for x, t in env if t == ty]
        if own and self.rng.random() < .8:
            return self.rng.choice(own)
        return f"{self.constant(ty)}{ty}" if TYPES[ty][0] == 0 else f"({self.constant(ty)} as {ty})"

    def expression(self, ty, env, depth):
        r, e = self.rng, lambda t: self.expression(t, env, depth - 1)
        if depth == 0 or r.random() < .15:
            return self.atom(ty, env)
        unsigned, bits = TYPES[ty][0] == 0, int(ty[1:])
        half = 2 ** (bits - 2)
        kind = r.randrange(11)
        if kind < 3:
            return f"({e(ty)} {'&|^'[kind]} {e(ty)})"
        if kind == 3:
            return f"({e(ty)} >> {r.randrange(bits)})"
        if kind == 4:
            return f"({e(ty)} << {r.randrange(bits)})"
        if kind == 5:  # Too small to overflow.
            return f"(({e(ty)} & {half - 1}) {r.choice('+-') if not unsigned else '+'} ({e(ty)} & {half - 1}))"
        if kind == 6:
            top = 2 ** (bits // 2 - 1) - 1
            return f"(({e(ty)} & {top}) * ({e(ty)} & {top}))"
        if kind == 7:
            return f"(({e(ty)} & {half - 1}) {r.choice('/%')} (({e(ty)} & {half - 1}) | 1))"
        if kind == 8:
            return f"(if {self.condition(env, depth - 1)} {{ {e(ty)} }} else {{ {e(ty)} }})"
        if kind == 9:
            other = r.choice(list(TYPES))
            top = min(TYPES[ty][1], TYPES[other][1])
            return f"(({e(other)} & {top}) as {ty})"
        return f"(!{e(ty)})"

    def condition(self, env, depth):
        if self.rng.random() < .2:
            return f"({self.condition(env, depth)} {self.rng.choice(['&&', '||'])} {self.condition(env, depth)})"
        ty = self.rng.choice(list(TYPES))
        test = self.rng.choice(["<", "<=", ">", ">=", "==", "!="])
        return f"({self.expression(ty, env, max(depth, 0))} {test} {self.expression(ty, env, max(depth, 0))})"

    def name(self):
        self.fresh += 1
        return f"v{self.fresh}"

    def body(self, env, depth, loops):
        r, lines, env = self.rng, [], list(env)
        for _ in range(r.randint(1, 4)):
            kind = r.randrange(7)
            mutable = [v for v in env if v[0].startswith("v")]
            if kind < 2 or not mutable:
                ty, x = r.choice(list(TYPES)), self.name()
                lines.append(f"let mut {x}: {ty} = {self.expression(ty, env, 2)};")
                env.append((x, ty))
            elif kind == 2 or depth == 0:
                x, ty = r.choice(mutable)
                lines.append(f"{x} = {self.expression(ty, env, 3)};")
            elif kind == 3:
                lines.append(f"if {self.condition(env, 1)} {{ {self.body(env, depth - 1, loops)} }}"
                             + (f" else {{ {self.body(env, depth - 1, loops)} }}" if r.random() < .6 else ""))
            elif kind == 4 and loops:
                i = f"i{self.name()}"
                stop = f"if {self.condition(env, 1)} {{ break; }} " if r.random() < .4 else ""
                lines.append(f"let mut {i} = 0u32; while {i} < {r.randint(1, 4)} {{ {i} = {i} + 1; {stop}"
                             f"{self.body(env + [(i, 'u32')], depth - 1, loops - 1)} }}")
            elif kind == 5:
                x, ty = r.choice(mutable)
                low, high = TYPES[ty]
                keys = sorted({low, high, 0, r.randint(low, high)})[:r.randint(1, 4)]
                arms = " ".join(f"{k} => {{ {self.body(env, 0, 0)} }}" for k in keys)
                lines.append(f"match {x} {{ {arms} _ => {{ {self.body(env, 0, 0)} }} }}")
            elif self.functions:
                x, ty = r.choice(mutable)
                calls = [f for f in self.functions if f[2] == ty]
                if calls:
                    f, parameters, _ = r.choice(calls)
                    lines.append(f"{x} = {f}({', '.join(self.expression(t, env, 1) for t in parameters)});")
        return " ".join(lines)

    def record_functions(self, k):
        """Types with random fields, and functions that build, change and read them."""
        r = self.rng
        a, b, c, d = (r.choice(list(TYPES)) for _ in range(4))
        e = r.choice(["u8", "u16", "u32", "i8", "i16"])
        n = r.choice([2, 4, 8])
        value = lambda t, env: self.expression(t, env, 2)
        env = [("p", a), ("q", b), ("x", e)]
        items = ", ".join(value(e, env) for _ in range(n))
        text = f"""struct S{k} {{ a: {a}, items: [{e}; {n}], b: {b}, pair: ({c}, {d}) }}
enum E{k} {{ None, One({a}), Two({b}, {e}), Whole(S{k}) }}
fn make{k}(p: {a}, q: {b}, x: {e}) -> S{k} {{
    S{k} {{ a: {value(a, env)}, items: [{items}], b: {value(b, env)}, pair: ({value(c, env)}, {value(d, env)}) }}
}}
fn change{k}(s: &mut S{k}, i: usize, x: {e}) {{
    s.items[i & {n - 1}] = x; s.items[{r.randrange(n)}] = {value(e, [("x", e)])};
    s.b = {value(b, [("x", e)])}; let y = s.pair.0; s.pair = (y, {value(d, [("y", c)])});
}}
fn choose{k}(p: {a}, q: {b}, x: {e}) -> E{k} {{
    if {self.condition(env, 1)} {{ E{k}::One(p) }} else {{ if {self.condition(env, 1)} {{ E{k}::Two(q, x) }}
    else {{ if {self.condition(env, 1)} {{ E{k}::None }} else {{ E{k}::Whole(make{k}(p, q, x)) }} }} }}
}}
fn read{k}(v: E{k}, i: usize) -> {e} {{
    match v {{ E{k}::None => {self.constant(e)}, E{k}::One(p) => {value(e, [("p", a)])},
        E{k}::Two(q, x) => {value(e, [("q", b), ("x", e)])}, E{k}::Whole(s) => s.items[i & {n - 1}] }}
}}
fn sum{k}(items: &[{e}; {n}]) -> u32 {{
    let mut h = 5u32; let mut i = 0usize;
    while i < {n} {{ h = ((h & 65535) * 31) ^ ((items[i] & {min(TYPES[e][1], 65535)}) as u32); i = i + 1; }} h
}}
fn use{k}(p: {a}, q: {b}, x: {e}) -> u32 {{
    let mut s = make{k}(p, q, x); change{k}(&mut s, {r.randrange(9)}, x);
    let mut h = sum{k}(&s.items); let t = s; let v = read{k}(choose{k}(p, q, x), {r.randrange(9)});
    h = ((h & 65535) * 31) ^ ((v & {min(TYPES[e][1], 65535)}) as u32);
    ((h & 65535) * 31) ^ ((t.pair.1 & {min(TYPES[d][1], 65535)}) as u32)
}}"""
        call = f"use{k}({self.atom(a, [])}, {self.atom(b, [])}, {self.atom(e, [])})"
        return text, f"h = ((h & 65535) * 31) ^ ({call} & 65535);"

    def source(self):
        r, text = self.rng, []
        if self.records:
            parts = [self.record_functions(k) for k in range(2)]
            calls = " ".join(call for _, call in parts)
            return "\n".join([*(text for text, _ in parts), f"fn main() -> u8 {{ let mut h = 17u32; {calls} "
                              "((h ^ (h >> 8)) & 255) as u8 }"]) + "\n"
        for i in range(r.randint(1, 3)):
            parameters = [r.choice(list(TYPES)) for _ in range(r.choice([0, 1, 2, 3, 3, 5, 8]))]
            result = r.choice(list(TYPES))
            env = [(f"p{j}", t) for j, t in enumerate(parameters)]
            x = self.name()
            env.append((x, result))
            head = f"let mut {x}: {result} = {self.expression(result, env[:-1], 1)};"
            body = self.body(env, 2, 1)
            signature = ", ".join(f"p{j}: {t}" for j, t in enumerate(parameters))
            text.append(f"fn f{i}({signature}) -> {result} {{ {head} {body} {x} }}")
            self.functions.append((f"f{i}", parameters, result))
        lines = ["let mut h = 17u32;"]
        for f, parameters, result in self.functions:
            arguments = ", ".join(self.atom(t, []) for t in parameters)
            top = min(TYPES[result][1], 0x7fffffff)
            lines.append(f"h = ((h & 65535) * 31) ^ (({f}({arguments}) & {top}) as u32);")
        text.append(f"fn main() -> u8 {{ {' '.join(lines)} ((h ^ (h >> 8) ^ (h >> 16)) & 255) as u8 }}")
        return "\n".join(text) + "\n"


def run(seed, folder, records):
    file = folder / f"{seed}.rt"
    file.write_text(Program(seed, records).source())
    done = subprocess.run([sys.executable, "-B", HERE / "rv32o.py", file, "-o", folder / str(seed), "--run"],
                          capture_output=True, text=True)
    if done.returncode == 0:
        file.unlink()
        return seed, "passed", done.stdout.strip()
    message = done.stderr.strip()
    # These are what MIR, or the reference front end, says of the source, before any code is compared.
    refused = "MIR" in message and "differs" not in message or "witness" in message
    return seed, "skipped" if refused else "FAILED", message[:300]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--records", action="store_true", help="programs with structs, arrays, enums and references")
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="rv32o-fuzz-"))
    totals = {"passed": 0, "skipped": 0, "FAILED": 0}
    with ThreadPoolExecutor(args.jobs) as pool:
        for seed, verdict, message in pool.map(lambda s: run(s, folder, args.records), range(args.seed, args.seed + args.count)):
            totals[verdict] += 1
            if verdict != "passed":
                print(seed, verdict, message, flush=True)
    print(", ".join(f"{n} {name}" for name, n in totals.items()), "in", folder)
    sys.exit(bool(totals["FAILED"]))


if __name__ == "__main__":
    main()
