#!/usr/bin/env python3
"""3a.3.7: ELF 파서가 정상 헤더를 받고, 검사하는 헤더 바이트를 하나라도 바꾸면 거부하는지 확인한다.

사용: python3 riscv-port/scripts/step3a3_elf_check.py
두 형식 모두 드라이버가 만든 파일을 쓴다. 헤더의 모든 바이트를 하나씩 바꾸고, 받아들여진 위치가
파서가 일부러 보지 않는 위치와 정확히 같은지 비교한다. readelf와 objcopy의 해석도 함께 확인한다.
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
EMBEDDED = ROOT / "rattle/embedded"
ANTT = ROOT / "antt/target/release/antt"
sys.path.insert(0, str(ROOT / "rattle"))
from embedded import firmware

BASE = 0x80000000
CODE = bytes(range(1, 21))
# 파서가 보지 않는 위치: ident의 7 이후, 섹션 표의 위치와 개수, 프로그램 헤더 뒤의 채움.
IGNORED = {32: {*range(7, 16), *range(32, 36), *range(46, 52), *range(84, 96)},
           64: {*range(7, 16), *range(40, 48), *range(58, 64), *range(120, 128)}}
HEADER = {32: 96, 64: 128}


def check(bits):
    target = SimpleNamespace(machine=243, base=BASE, entry=BASE, flags=0, bits=bits)
    elf = firmware.executable(target, CODE)
    payload = {32: "payload", 64: "payload64"}[bits]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "src").mkdir()
        project = json.loads((EMBEDDED / "antt-project.json").read_text())
        mounts = {k: str((EMBEDDED / v).resolve()) for k, v in project["mounts"].items()}
        project.update(name="ElfCheck", mounts={**mounts, "RattleEmbedded": str(EMBEDDED)})
        (work / "antt-project.json").write_text(json.dumps(project))
        (work / "src/Lib.antt").write_text(f"""from Prim.Native.Nat use ℕ, ◌+◌, ◌%◌
from RattleEmbedded.Elf use {payload}
from RattleLanguage.Options use is_some
from RattleReference.Prelude use List, [], count_from, if◌then◌else◌, map, numbered, take, ◌==◌, ◌∷◌
from std.Bool use Bool, false
from std.Option use some
from std.Path use refl, ◌≡◌

abbrev elf : List ℕ
elf = {firmware.numbers(elf)}

abbrev parse : List ℕ → Bool
parse bytes = is_some ({payload} 243 {BASE} {BASE} 0 bytes)

abbrev altered : ℕ → List ℕ
altered at = map (λ (i, b). if i == at then (b + 1) % 256 else b) (numbered elf)

good : {payload} 243 {BASE} {BASE} 0 elf ≡ some {firmware.numbers(CODE)}
good = refl

short : parse (take {HEADER[bits] + len(CODE) - 1} elf) ≡ false
short = refl

other_machine : is_some ({payload} 40 {BASE} {BASE} 0 elf) ≡ false
other_machine = refl

abbrev pub accepted : List Bool
accepted = map (λ at. parse (altered at)) (count_from 0 {HEADER[bits]})
""")
        env = {**os.environ, "ANTT_CACHE_DIR": f"{tmp}/cache"}
        run = lambda *a: subprocess.run(a, cwd=work, env=env, capture_output=True, text=True)
        checked = run(ANTT, "check", "src")
        if checked.returncode:
            return bits, False, checked.stdout + checked.stderr
        reply = run(ANTT, "nf", "--whole", "src/Lib.antt", "accepted").stdout
        flags = re.findall(r"\b(true|false)\b", reply)
        through = {i for i, flag in enumerate(flags) if flag == "true"}
        (work / "f.elf").write_bytes(elf)
        head = run("riscv64-unknown-elf-readelf", "-hlS", "f.elf")
        copied = run("riscv64-unknown-elf-objcopy", "-O", "binary", "f.elf", "f.bin")
        same = copied.returncode == 0 and (work / "f.bin").read_bytes() == CODE
        good = (len(flags) == HEADER[bits] and through == IGNORED[bits] and same and not head.returncode
                and not head.stderr and f"ELF{bits}" in head.stdout)
        return bits, good, (f"바꾼 헤더 바이트 {len(flags)}개, 거부 {len(flags) - len(through)}개, "
                            f"받아들인 위치 {sorted(through ^ IGNORED[bits]) or '= 파서가 보지 않는 위치'}; "
                            f"readelf {head.returncode} {head.stderr.strip()}, objcopy 추출 {'같음' if same else '다름'}")


with ThreadPoolExecutor() as pool:
    results = list(pool.map(check, (32, 64)))
for bits, good, text in results:
    print(f"[{'ok' if good else 'FAIL'}] ELF{bits}: {text}")
sys.exit(not all(good for _, good, _ in results))
