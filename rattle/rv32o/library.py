#!/usr/bin/env python3
"""Compile functions for bare RV32I hardware: no boot code, no multiplier, no operating system.

    library.py SOURCE.rt NAME... -o DIRECTORY

Writes `code.bin`, position-independent words, and `symbols.json`, the offset of each NAME. Functions follow the usual
register convention. A source may define `load32`, `store32`, `read_csr`, `write_csr` and `fence`: a call of one is a
single instruction here, and its body is only what MIR runs in its place. No theorem covers a library. Prove its
functions with `functions.py`, and run it on a simulator before any hardware.
"""

import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from rv32o import TARGET
from embedded import firmware


def compile_library(source, names):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "src").mkdir()
        (work / "antt-project.json").write_text(firmware.project(TARGET, work))
        wanted = " ∷ ".join(f"text {json.dumps(name)}" for name in names)
        (work / firmware.MODULE).write_text(
            "from RattleReference.Prelude use Outcome, text, ◌>>=◌\nfrom RattleRV32O.Verify use lower\n"
            "from RattleRV32O.Codegen use library\n" + firmware.inputs(source)
            + "\nabbrev pub reply : Outcome ((List ℕ × List ℕ) × Unit)\n"
            f"reply = (lower source >>= library ({wanted} ∷ [])) tt\n")
        reply = firmware.antt(TARGET, work, "nf", "--whole", firmware.MODULE, "reply")
    firmware.check_failure(reply)
    lists = re.findall(r"((?:\d+\s*∷\s*)+)\[\]", reply)
    words, places = ([int(n) for n in re.findall(r"\d+", part)] for part in lists)
    return struct.pack(f"<{len(words)}I", *words), dict(zip(names, places))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("names", nargs="+")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        code, symbols = compile_library(args.source.read_bytes(), args.names)
    except (firmware.Error, OSError, subprocess.SubprocessError) as problem:
        parser.exit(1, f"error: {problem}\n")
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "code.bin").write_bytes(code)
    (args.output / "symbols.json").write_text(json.dumps(symbols, indent=2) + "\n")
    print(f"{args.source}: {len(code)} bytes, " + ", ".join(f"{name} at {at:#x}" for name, at in symbols.items()))


if __name__ == "__main__":
    main()
