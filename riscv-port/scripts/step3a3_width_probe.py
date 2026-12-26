#!/usr/bin/env python3
"""rattle/embedded 사본을 기계적으로 64비트로 바꿔 어떤 선언이 거부되는지 센다.

rattle/embedded는 바꾸지 않는다. 사본은 rattle/build/width-probe에 만든다.
사용: python3 riscv-port/scripts/step3a3_width_probe.py [antt 경로]
"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "rattle/embedded"
COPY = ROOT / "rattle/build/width-probe"
antt = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "antt/target/release/antt")

EVERY = [("4294967296", "18446744073709551616"), ("M.u32", "M.u64")]
ONLY = {
    "Layout.antt": [("bits32", "bits64"), ("pointer_align = 4", "pointer_align = 8"),
                    ("(2, alignment", "(3, alignment"), ("max_atomic_size = 4", "max_atomic_size = 8")],
    "Storage.antt": [("target.endianness 4", "target.endianness 8"), ("free_stack p 4", "free_stack p 8")],
    "Aggregates.antt": [("target.endianness 4", "target.endianness 8")],
}

shutil.rmtree(COPY, ignore_errors=True)
shutil.copytree(SOURCE / "src", COPY / "src")
project = json.loads((SOURCE / "antt-project.json").read_text())
project["mounts"] = {k: os.path.relpath(SOURCE / v, COPY) for k, v in project["mounts"].items()}
(COPY / "antt-project.json").write_text(json.dumps(project, indent=2))
for path in (COPY / "src").glob("*.antt"):
    text = path.read_text()
    for old, new in EVERY + ONLY.get(path.name, []):
        text = text.replace(old, new)
    path.write_text(text)

run = subprocess.run([antt, "check", "--no-cache", "-j", "1", "--memory-limit", "3GiB",
                      "--step-limit", "10000000000", "src"], cwd=COPY, capture_output=True, text=True)
out = run.stdout + run.stderr
for line in out.splitlines():
    if re.search(r": (TypeMismatch|RewriteNoOccurrence|TacticRefused|DependsOnUnadmitted): ", line) \
            or "library checked together" in line:
        print(line[:200])
print("exit", run.returncode)
