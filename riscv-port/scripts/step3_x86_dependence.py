#!/usr/bin/env python3
"""Classify the baseline generator's files by their dependence on x86.

direct   the file names the x86 assembler, a register or the model of x86
indirect it imports, over any number of steps, a file that is direct
free     neither

Imports are read from the text, so a name that comes in by a glob or by a
parent module's re-export can be missed. `free` is then an upper bound.
"""
import collections
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2] / "rattle/compiler/backend/codegen/baseline"
PARTS = ("src", "specs", "proofs", "lemmas", "refinement")
CRATES = {"x64_backend": ROOT, "x64_refinement": ROOT / "refinement"}
DIRECT = re.compile(
    r"\bassembler\b|\bX86(User)?\b"
    r"|\b(R(1[0-5]|[89])|[RE](ax|bx|cx|dx|si|di|bp|sp)|r(1[0-5]|ax|bx|cx|dx|si|di|bp|sp)|[Xx]mm\d+)\b"
    r"|specs\.Instructions\b"
)


def files():
    for part in PARTS:
        for suffix in ("*.rt", "*.antt"):
            yield from sorted((ROOT / part).rglob(suffix))


def longest(base, names, suffix, known):
    for n in range(len(names), 0, -1):
        path = base.joinpath(*names[:n]).with_suffix(suffix)
        if path in known:
            return path
    return None


def imports(path, text, known):
    for crate, rest in re.findall(r"\bRattle\.(x64_\w+)((?:\.[\w-]+)+)", text):
        if crate in CRATES:
            hit = longest(CRATES[crate], rest.strip(".").split("."), ".antt", known)
            if hit:
                yield hit
    if path.suffix == ".rt":
        source = (CRATES["x64_refinement"] if ROOT / "refinement" in path.parents else ROOT) / "src"
        for rest in re.findall(r"\bcrate((?:::\w+)+)", text):
            hit = longest(source, rest.strip(":").split("::"), ".rt", known)
            if hit:
                yield hit


def main():
    known = set(files())
    text = {p: re.sub(r"(?m)^\s*(--|//).*$", "", p.read_text()) for p in known}
    direct = {p for p in known if DIRECT.search(text[p])}
    users = collections.defaultdict(set)
    for p in known:
        for q in imports(p, text[p], known):
            users[q].add(p)
    reached, queue = set(direct), list(direct)
    while queue:
        for p in users[queue.pop()] - reached:
            reached.add(p)
            queue.append(p)

    rows = collections.defaultdict(lambda: collections.Counter())
    for p in known:
        kind = "direct" if p in direct else "indirect" if p in reached else "free"
        part = p.relative_to(ROOT).parts[0]
        rows[part][kind] += 1
        rows[part][kind + " lines"] += p.read_text().count("\n")
    print("| folder | direct | indirect | free |\n|---|---|---|---|")
    total = collections.Counter()
    for part in PARTS:
        total += rows[part]
    for part, row in [*((p, rows[p]) for p in PARTS), ("total", total)]:
        print(f"| {part} | " + " | ".join(f"{row[k]} ({row[k + ' lines']} lines)" for k in ("direct", "indirect", "free")) + " |")
    print()
    for p in sorted(known - reached):
        print(f"free {p.relative_to(ROOT)}")


main()
