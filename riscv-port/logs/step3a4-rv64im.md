# 3a.4 변경 기록과 결과

날짜: 2026-12-27. 장비와 AnTT, binutils는 `step3a3-baseline-repro.md`와 같다. `qemu-system-riscv64` 8.2.2는 같은 소스에서 `riscv64-softmmu`로 빌드했다.

## 결과

| 검사 | 명령 | 결과 |
|---|---|---|
| rv32 회귀 | `step3a3_regression.py --tests --jobs 10` | ELF 해시 7/7, 테스트 59/59, `rv32im` 213개 승인, 거부 0 |
| `embedded` | `antt check src` (캐시 사용) | 720개 승인, 거부 0 |
| `rv64im` | `step3a4_regression.py` (라이브러리는 `--no-cache`) | 3a.4.3: 175개 승인, 거부 0. 테스트 24/24. 3a.4.4: 325개 승인, 거부 0. 테스트 60/60 |
| `gcd` (3a.5) | `rv64.py examples/gcd.rt --expect 21 --no-cache --run` | 628바이트, 스택 512바이트, 303개 명령, MIR = model = QEMU = 21 |

`gcd`의 ELF SHA-256: `2c667c0f4d6cd72e28c9015a658fd67a10292950200db03bb2b0c7bffabb774c`

## 3a.4.1 `Ops.number`

- 부호 확장된 `u32`를 0 확장된 수로 바꾼다. cast의 입력과 switch의 대상에 쓴다. rv32에서는 `done`이라 이미지가 그대로다.
- 필요한지 확인: rv64의 `number`를 `done`으로 바꾼 사본에서 `test_a_u32_with_its_top_bit_set`의 프로그램 4개가 "target result differs from the MIR return value"로 거부됐다.

## 3a.4.2 머신과 인코더

- 모델과 QEMU 비교: 레지스터 연산 28개(64비트 18개, `*W` 10개)를 피연산자 16×16쌍으로, 즉시값 연산은 경계값으로, 메모리는 `LD`, `SD`, `LWU`와 섞인 폭으로 비교했다. 기대값은 Python으로 따로 계산했다.
- 인코딩은 GNU `as`와 비교했다. 2^31 이상의 상수는 GNU `as`가 다른 명령열을 고르므로, `li`는 모델에서 실행해 값을 확인한다 (`Tests.constants`).
- `LW`의 결과가 `Packing.held`와 같다는 것을 모든 `n < 2^32`에 대해 증명했다 (`Tests.word_is_held`). `step3a3-shared-width.md` 3a.3.9의 미확인 항목이다.
- 보드는 명령마다 유효한 `sp`를 요구한다. 여러 명령으로 `sp`를 만들면 거부되므로 부트 코드는 `AUIPC` 하나를 쓴다. 정책은 바꾸지 않았다.
- finisher는 4바이트 저장만 받는다. `SD`는 거부한다.

## 3a.4.3 코드 생성과 드라이버

- 32비트 이하의 `+ - * / % << >>`는 `*W` 명령을 쓴다. 비교는 부호 확장이 `u32`의 순서를 보존하므로 하나로 처리한다.
- `test_rv64.py`는 `test_rv32.py`에서 `u32` 입력 테스트를 뺀 것에 RV64용 테스트를 더한 것이다. 빠진 테스트는 3a.4.4에서 넣었다.

## 3a.4.4 `u32` 입력 전체에 대한 증명

- `rv32im/examples`의 `--input32` 예제 13개가 rv64에서 증명됐고, 고른 입력에서 MIR = model = QEMU였다. 테스트는 `embedded/word_cases.py`의 공용 테스트에 RV64용 테스트 5개를 더했다.
- RV64용 테스트는 2^31 이상의 값(부호가 상위 32비트에 복사된 값)과 2^32를 넘는 `usize` 값을 다룬다. 기대값은 Python으로 따로 계산했다.
- rv32 회귀: 이전 생성기와 새 생성기에 테스트에서 기록한 입력 114개를 넣어 비교했다. 증명 90개와 거부 메시지 24개가 문자까지 같다. ELF 해시 7/7, 테스트 59/59.

신뢰하는 모델 `Machine.antt`에서 식의 모양을 두 곳 바꿨다. 뜻은 같다.

- `sext`: 분기 대신 치우침(bias)을 더하고 빼는 식이다. 인자가 한 번만 나와서 증명의 식이 커지지 않는다. 폭 1~64에서 `n < 2^폭`인 모든 `n`에 대해 이전 정의와 같다는 것을 증명했다 (`Tests.stays`, `Tests.moves`).
- `LBU`: `rv32im`처럼 바이트를 바로 읽는다. 이전에는 `바이트 + 256 * 0`으로 계산했다.
- 두 변경 뒤에 QEMU와의 명령별 비교를 다시 통과했다.
