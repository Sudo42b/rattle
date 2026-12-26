#!/usr/bin/env python3
"""3a.3의 회귀 확인: 라이브러리 검사, 예제 7개의 ELF 해시, 통합 테스트 59개.

사용: python3 riscv-port/scripts/step3a3_regression.py [--tests] [--jobs N]
QEMU 8.2 이상이 PATH에 있어야 한다. 테스트는 나눠서 동시에 돌리지만 하나도 빼지 않는다.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RV32 = ROOT / "rattle/rv32im"
ANTT = ROOT / "antt/target/release/antt"
BUILD = ROOT / "rattle/build/rv32im"
SUMS = ROOT / "riscv-port/logs/step3a-rv32-elf.sha256"
TESTS = 59
WORD = ["--input32", "0x89abcdef"]
EXAMPLES = {
    "gcd": ["--expect", "21"], "array_sum": ["--expect", "16"],
    "word_array_sum": [*WORD, "--expect", "137"], "packet_bytes": [*WORD, "--expect", "211"],
    "tagged_byte": [*WORD, "--expect", "137"], "halfword_packet": [*WORD, "--expect", "187"],
    "indexed_bytes": [*WORD, "--expect", "137"],
}


def run(name, command, cwd=RV32, env=None):
    began = time.time()
    p = subprocess.run(command, cwd=cwd, capture_output=True, text=True, env={**os.environ, **(env or {})})
    return name, p.returncode, p.stdout + p.stderr, time.time() - began


def show(result, pattern):
    name, code, out, seconds = result
    found = [line for line in out.splitlines() if re.search(pattern, line)]
    print(f"[{'ok' if code == 0 else 'FAIL'}] {name}: exit {code}, {seconds:.0f}s", *found, sep="\n    ", flush=True)
    if code:
        print(out[-6000:])
    return code == 0


parser = argparse.ArgumentParser()
parser.add_argument("--tests", action="store_true")
parser.add_argument("--jobs", type=int, default=10)
args = parser.parse_args()
good = show(run("check", [ANTT, "check", "--no-cache", "--step-limit",
                          "10000000000", "src"]), "checked together")

for name in EXAMPLES:  # 앞선 빌드의 파일이 해시 검사를 통과하지 못하게 한다.
    (BUILD / name / "firmware.elf").unlink(missing_ok=True)
with ThreadPoolExecutor(args.jobs) as pool:
    builds = [pool.submit(run, name, [sys.executable, "-B", "rv32.py", f"examples/{name}.rt", "-o", BUILD / name,
                                      *flags, "--no-cache", "--run"]) for name, flags in EXAMPLES.items()]
    good &= all([show(b.result(), "MIR = model") for b in builds])
good &= show(run("sha256", ["sha256sum", "-c", SUMS], BUILD), "firmware.elf")

if args.tests:
    listing = "import unittest,test_rv32 as t; print(*unittest.TestLoader().getTestCaseNames(t.FirmwareTests))"
    names = subprocess.run([sys.executable, "-B", "-c", listing], cwd=RV32, check=True,
                           capture_output=True, text=True).stdout.split()
    if len(names) != TESTS:
        good = False
        print(f"[FAIL] 테스트가 {len(names)}개다. 기준은 {TESTS}개")
    passed = 0
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(args.jobs) as pool:
        # 라이브러리만 검사한 캐시를 테스트마다 복사한다. 한 테스트의 결과가 다른 테스트에 섞이지 않는다.
        good &= show(run("warm", [ANTT, "check", "--step-limit", "10000000000", "src"],
                         env={"ANTT_CACHE_DIR": f"{tmp}/library"}), "checked together")

        def test(n):
            shutil.copytree(f"{tmp}/library", f"{tmp}/{n}")
            r = run(n, [sys.executable, "-B", "-m", "unittest", f"test_rv32.FirmwareTests.{n}"],
                    env={"ANTT_CACHE_DIR": f"{tmp}/{n}"})
            shutil.rmtree(f"{tmp}/{n}")
            return r

        runs = [pool.submit(test, n) for n in names]
        for r in (f.result() for f in runs):
            ok = r[1] == 0 and "Ran 1 test" in r[2] and "skipped" not in r[2]
            passed += ok
            if not ok or r[3] > 60:
                show(r if ok else (r[0], r[1] or 1, *r[2:]), "^(OK|FAILED|Ran)")
    print(f"[{'ok' if passed == len(names) else 'FAIL'}] tests: {passed}/{len(names)}")
    good &= passed == len(names)
sys.exit(not good)
