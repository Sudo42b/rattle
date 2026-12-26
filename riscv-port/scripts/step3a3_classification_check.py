#!/usr/bin/env python3
"""logs/step3a3-classification.md의 표가 해당 줄을 빠짐없이, 현재 코드 그대로 담았는지 확인한다.

사용: python3 riscv-port/scripts/step3a3_classification_check.py [기준 커밋]
기준 커밋의 파일을 읽으므로 이후 소스가 바뀌어도 결과가 같다.
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "riscv-port/logs/step3a3-classification.md"
BASE = sys.argv[1] if len(sys.argv) > 1 else "855bd80ea"
# 4와 u32는 spec 3a.3.1의 요구. 나머지 상수는 같은 폭에서 나온 값이라 함께 찾는다.
WANTED = re.compile(r"\bu32\b|\bbits32\b|(?<![0-9A-Za-z_.])(?:4|32|4294967296|2147483648)(?![0-9A-Za-z_])")
FILES = re.compile(r"^rattle/(embedded|rv32im)/(src/.*\.antt|cbuf/.*\.(antt|py)|[a-z0-9]*\.py)$")
TESTS = {"rattle/embedded/word_cases.py", "rattle/rv32im/test_rv32.py"}
KINDS = {"워드", "u32", "겸용", "무관"}


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def lines(path):
    return git("show", f"{BASE}:{path}").splitlines()


wanted = {}
for path in git("ls-tree", "-r", "--name-only", BASE, "rattle/embedded", "rattle/rv32im").splitlines():
    if FILES.match(path) and path not in TESTS:
        for n, text in enumerate(lines(path), 1):
            if WANTED.search(text):
                wanted[path.removeprefix("rattle/"), n] = text.strip()

rows, extra, bad = {}, 0, []
for line in TABLE.read_text().splitlines():
    m = re.match(r"\| `([^`]+)` \| (\d+) \| `` (.*) `` \| (\S+) \|", line)
    if not m:
        continue
    key = (m[1], int(m[2]))
    actual = lines("rattle/" + key[0])[key[1] - 1].strip().replace("|", "\\|")
    if m[3] != actual:
        bad.append(f"코드가 다름: {key}")
    if m[4] not in KINDS:
        bad.append(f"모르는 분류: {key} {m[4]}")
    if key in rows:
        bad.append(f"중복: {key}")
    rows[key] = m[4]
    extra += key not in wanted
bad += [f"표에 없음: {key} {wanted[key]}" for key in sorted(wanted.keys() - rows.keys())]

counts = {k: sum(v == k for v in rows.values()) for k in sorted(KINDS)}
print(f"검색된 줄 {len(wanted)}, 표의 줄 {len(rows)} (검색식 밖의 추가 {extra}), 분류 {counts}")
print("\n".join(bad) if bad else "빠진 줄 없음")
sys.exit(bool(bad))
