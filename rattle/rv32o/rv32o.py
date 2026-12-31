#!/usr/bin/env python3
"""Build and check one freestanding Rattle program for RV32IM, with optimized code."""

from dataclasses import replace
from pathlib import Path
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rv32im"))
import rv32
from certificates import Optimized
from embedded import firmware

TARGET = replace(rv32.TARGET, directory=HERE, library="RattleRV32O", name="RV32IM, optimized",
                 word_walker=Optimized)


def plain_functions(source):
    """The names of the functions in a closed program that the plain generator compiles."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "src").mkdir()
        (work / "antt-project.json").write_text(firmware.project(TARGET, work))
        (work / firmware.MODULE).write_text(
            "from RattleReference.Prelude use Outcome, ◌>>=◌\n"
            "from RattleRV32O.Verify use lower\nfrom RattleRV32O.Codegen use plain\n" + firmware.inputs(source.encode())
            + "\nabbrev pub names : Outcome (List Text × Unit)\nnames = (lower source >>= plain) tt\n")
        reply = firmware.antt(TARGET, work, "nf", "--whole", firmware.MODULE, "names")
    if "accepted" not in reply:
        raise firmware.Error(reply[:200])
    names = re.findall(r"((?:\d+\s*∷\s*)+)\[\]", reply)
    return [bytes(map(int, re.findall(r"\d+", name))).decode() for name in names]


if __name__ == "__main__":
    firmware.main(TARGET, __doc__)
