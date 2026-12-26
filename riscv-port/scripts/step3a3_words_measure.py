#!/usr/bin/env python3
"""3a.3.7: 값의 범위가 2^32일 때와 2^64일 때 산술 증명의 검사 시간과 메모리를 비교한다.

사용: python3 riscv-port/scripts/step3a3_words_measure.py [연산 묶음 수, 기본 300] [반복, 기본 5]
생성기의 `calculate`가 고른 규칙과 인자를 그대로 써서 AnTT 파일을 만든다. 라이브러리는 미리 검사해
캐시에 두고, 새로 만든 파일만 매번 다시 검사한다. 폭마다 차례로 돌려 서로 방해하지 않게 한다.
"""
import json, os, re, statistics, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EMBEDDED = ROOT / "rattle/embedded"
ANTT = ROOT / "antt/target/release/antt"
sys.path.insert(0, str(ROOT / "rattle"))
from embedded.symbolic import USIZES, WORDS, Value, calculate

GROUPS = int(sys.argv[1]) if len(sys.argv) > 1 else 300
REPEAT = int(sys.argv[2]) if len(sys.argv) > 2 else 5


def source(bits):
    kind, words = {32: ("u32", WORDS), 64: ("usize", USIZES)}[bits]
    lines, names = [], []

    def number(name, term):
        lines.extend(["", f"  abbrev {name} : C.Number", f"  {name} = {term}"])

    def literal(n):
        name = f"k{len(names)}"
        names.append(name)
        number(name, f"C.literal {n} omega")
        return Value(name, n + 1, n, minimum=n, kind=kind)

    def apply(op, a, b):
        cap, extra, _ = calculate(op, a, b, set())
        name = f"r{len(names)}"
        names.append(name)
        lines.extend(["", f"  abbrev c{name} : C.Calculation {a.name} {b.name}",
                      f"  c{name} = C.{op} {a.name} {b.name}{extra}"])
        number(name, f"c{name}.value")
        return Value(name, cap, kind=kind)

    x = Value("x0", words, kind=kind)
    for i in range(GROUPS):
        half = apply("shr", x, literal(bits // 2))
        masked = apply("mask", x, literal(words // 2 - 1 - i))
        apply("plus", half, masked)
        apply("times", half, literal(3 + i % 200))
        apply("shl", x, literal(1 + i % (bits - 1)))
        apply("toggle", half, masked)
        apply("remainder", x, literal(7 + i))
    return f"""from Prim.Native.Nat use ℕ, ◌<◌
from RattleLanguage.Target use bits{bits}
use RattleEmbedded.Calc bits{bits} as C
from RattleEmbedded.Word bits{bits} use modulus

mod _ (x : ℕ) (hx : x < modulus) where
  abbrev x0 : C.Number
  x0 = C.input x hx
""" + "\n".join(lines) + "\n"


with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / "src").mkdir()
    project = json.loads((EMBEDDED / "antt-project.json").read_text())
    mounts = {k: str((EMBEDDED / v).resolve()) for k, v in project["mounts"].items()}
    project.update(name="WordsMeasure", mounts={**mounts, "RattleEmbedded": str(EMBEDDED)})
    (work / "antt-project.json").write_text(json.dumps(project))
    env = {**os.environ, "ANTT_CACHE_DIR": f"{tmp}/cache"}
    for bits in (32, 64):
        text = source(bits)
        seconds, memory = [], []
        for turn in range(REPEAT + 1):  # 첫 번째는 라이브러리 캐시를 채우므로 버린다.
            (work / "src/Lib.antt").write_text(f"-- {bits} {turn}\n" + text)
            p = subprocess.run(["/usr/bin/time", "-f", "TIME %e %M", ANTT, "check", "--step-limit", "10000000000",
                                "src"], cwd=work, env=env, capture_output=True, text=True)
            out = p.stdout + p.stderr
            if p.returncode:
                sys.exit(f"[FAIL] {bits}비트\n{out[-3000:]}")
            took, used = re.search(r"TIME ([\d.]+) (\d+)", out).groups()
            if turn:
                seconds.append(float(took))
                memory.append(int(used) / 1024)
        count = re.search(r"(\d+) declaration\(s\) admitted, 0 not", out)[1]
        print(f"2^{bits}: 연산 {GROUPS * 7}개, 선언 {count}개 승인, 시간 중앙값 {statistics.median(seconds):.2f}초 "
              f"({min(seconds):.2f}~{max(seconds):.2f}), 최대 메모리 중앙값 {statistics.median(memory):.0f} MiB")
