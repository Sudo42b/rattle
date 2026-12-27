#!/usr/bin/env python3
"""3a.4의 회귀 확인: rv64im 라이브러리 검사(캐시 없음)와 통합 테스트 전체.

사용: python3 -B riscv-port/scripts/step3a4_regression.py [--jobs N]
qemu-system-riscv64 8.2 이상이 PATH에 있어야 한다. 테스트는 나눠서 동시에 돌리지만 하나도 빼지 않는다.
"""
import argparse, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RV64 = ROOT / "rattle/rv64im"
CHECK = [ROOT / "antt/target/release/antt", "check", "--step-limit", "10000000000"]

parser = argparse.ArgumentParser()
parser.add_argument("--jobs", type=int, default=10)
args = parser.parse_args()


def run(name, command, env=None):
    began = time.time()
    p = subprocess.run(command, cwd=RV64, capture_output=True, text=True, env={**os.environ, **(env or {})})
    return name, p.returncode, p.stdout + p.stderr, time.time() - began


def report(name, code, out, seconds):
    print(f"[{'ok' if code == 0 else 'FAIL'}] {name}: {seconds:.0f}s", flush=True)
    if code:
        print(out[-4000:])
    return code == 0


listing = "import unittest,test_rv64 as t; print(*unittest.TestLoader().getTestCaseNames(t.FirmwareTests))"
names = subprocess.run([sys.executable, "-B", "-c", listing], cwd=RV64, check=True,
                       capture_output=True, text=True).stdout.split()
with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(args.jobs) as pool:
    cold = pool.submit(run, "check", [*CHECK, "--no-cache", "src"])
    # 라이브러리만 검사한 캐시를 테스트마다 복사한다. 한 테스트의 결과가 다른 테스트에 섞이지 않는다.
    good = report(*run("warm", [*CHECK, "src"], {"ANTT_CACHE_DIR": f"{tmp}/library"}))

    def test(name):
        shutil.copytree(f"{tmp}/library", f"{tmp}/{name}")
        _, code, out, seconds = run(name, [sys.executable, "-B", "-m", "unittest", f"test_rv64.FirmwareTests.{name}"],
                                    {"ANTT_CACHE_DIR": f"{tmp}/{name}"})
        shutil.rmtree(f"{tmp}/{name}")
        return name, code or int("Ran 1 test" not in out or "skipped" in out), out, seconds

    passed = sum([report(*r) for r in pool.map(test, names)])
    result = cold.result()
    good &= report(*result)
    print(result[2].strip().splitlines()[-1])
print(f"tests: {passed}/{len(names)}")
sys.exit(not (good and passed == len(names)))
