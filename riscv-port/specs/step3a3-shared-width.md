# 3a.3: `rattle/embedded`를 32/64비트 겸용으로 바꾸기

상태: **완료** (2026-12-26, 3a.3.9까지). 결정(2026-12-26, 사용자): rv64용 사본을 두지 않고 `rattle/embedded`를 겸용으로 바꾼다.

## 목표

`rattle/embedded`가 `PointerSize`(`bits32`, `bits64`)를 매개변수로 받는다. `rattle/rv32im`의 결과는 바뀌지 않는다. rv64 백엔드 자체(3a.4)는 여기서 만들지 않는다.

## 근거 사실

| 사실 | 근거 |
|---|---|
| 기계적으로 64비트로 바꾼 사본에서 606개 중 599개가 승인된다. 거부는 `Calc`, `Encoding`, `Storage`, `Index`의 7개다 | `../logs/step3a3-width-probe.md` 1 |
| `PointerSize` 매개변수로 `modulus`, 워드 정수형, `Target`을 정의할 수 있다 | `../logs/step3a3-width-probe.md` 2 |
| `PointerSize`, `word_bytes`, `unsigned_word`, `signed_word`가 이미 있다 | `rattle/logic/semantics/language/src/Target.antt` |
| `Storage`, `Aggregates`, `AggregateCalls`, `Calls`, `Half`, `Index`, `Layout`, `Loop`, `Main`, `Trace`는 이미 `(alignment : ℕ)`를 매개변수로 받는다 | 각 파일의 `mod` 줄 |
| `Word`, `Calc`, `Encoding`, `Invert`, `Byte`는 폭과 관련된 매개변수가 없다 | 각 파일 |
| `Word`를 직접 가져오는 모듈: `embedded`의 `Aggregates`, `Byte`, `Calc`, `Encoding`, `Half`, `Index`, `Invert`, `Main`, `Storage`, `Trace`, `Words`와 `rv32im`의 `Byte`, `Half`, `Invert`, `Machine`, `Word`, `Words` | `grep -l Embedded.Word` |
| `Codegen.frame_size`, `Emitter.slot`, `Addressed.pad`는 4바이트 슬롯을 가정한다 | `Codegen.antt` 19행, `Emitter.antt` 43행, `Addressed.antt` 26, 347, 391행 |

## 결정: 값의 폭과 레지스터의 폭을 따로 받는다

2026-12-26, 사용자. 3a.3.1에서 `u32`와 `usize`를 함께 맡는 줄 34개를 찾았다 (`../logs/step3a3-classification.md`). 폭 하나로 바꾸면 rv64의 `u32` 연산에 쓸 규칙이 남지 않으므로, 두 폭을 구분한다.

| 폭 | 받는 모듈 | rv32 | rv64 |
|---|---|---|---|
| 값의 폭 (정수 타입) | `Word`, `Calc`, `Invert` | `bits32` | `u32`는 `bits32`, `usize`는 `bits64`로 두 번 구체화 |
| 레지스터의 폭 (포인터, 슬롯) | `Layout`, `Storage`와 그 위의 모듈, 코드 생성 | `bits32` | `bits64` |
| 둘 다 | `Encoding`: 값은 값의 폭만큼의 바이트로 나누고, 레지스터 식은 레지스터 폭으로 줄인다 | `bits32`, `bits32` | 값마다 다름, `bits64` |

기각한 방법: 레지스터 폭만 매개변수로 두고 `u32` 규칙을 3a.4에서 따로 만드는 것.

## 설계 제약

1. **기계 워드와 `u32`를 구분한다.** 지금은 둘이 같아서 `word`, `M.u32`, `4`가 섞여 있다. rv64에서는 다르다. 바꿀 때마다 그 자리가 "레지스터 폭"인지 "`u32` 값"인지 정하고, `u32`인 것은 그대로 둔다. 예: `Index.tags`의 enum 태그는 `u32`다.
2. **`rv32im`의 정리 문장을 약하게 만들지 않는다.** 증명이 안 되면 전제를 더하지 말고 멈추고 기록한다.
3. **거부된 선언을 우회하지 않는다.** 구멍, 공리, `--allow-axioms`를 쓰지 않는다. 테스트를 고치거나 건너뛰지 않는다.

## 하위 작업

순서대로 하고, 하나마다 커밋한다.

| ID | 작업 | 파일 | 완료 조건 | 상태 |
|---|---|---|---|---|
| 3a.3.0 | 작업 장비에서 회귀 기준 재현 | - | 아래 "회귀 확인" 통과 | 완료 (`../logs/step3a3-baseline-repro.md`) |
| 3a.3.1 | 4와 `M.u32`가 나오는 자리를 "기계 워드 / `u32` / 무관"으로 분류한 표 작성 | `../logs/step3a3-classification.md` | `embedded`와 `rv32im`의 모든 해당 줄이 표에 있음 | 완료 |
| 3a.3.2 | `Word`에 값의 폭, `Layout`에 레지스터의 폭 `size : PointerSize` 추가. 가져오는 쪽은 그 모듈의 차례가 올 때까지 `bits32`로 고정 | `Word`, `Layout`, 가져오는 쪽 | 회귀 확인. 두 폭 모두에서 `Word`, `Layout` 승인 | 완료 (`../logs/step3a3-changes.md`) |
| 3a.3.3 | `Calc`: shift 상한 `32`를 값의 폭으로 | `Calc`, `Invert` | 회귀 확인. 두 폭 모두에서 모든 선언 승인 | 완료 (`../logs/step3a3-changes.md`) |
| 3a.3.4 | `Encoding`: 4바이트 분해를 값의 폭만큼으로, `modulus`를 레지스터의 폭으로 | `Encoding`, `Half`, `Byte` | 회귀 확인. (값, 레지스터) = (32, 32), (32, 64), (64, 64)에서 `pack`, `byte_copy` 승인 | 완료 (`../logs/step3a3-changes.md`) |
| 3a.3.5 | `Storage`와 그 위의 모듈: 레지스터의 폭을 받고, `usize` 셀을 `u32` 셀과 분리. 두 폭 사이의 cast 규칙 | `Storage`, `Aggregates`, `Index`, `Trace`, `Calls`, `AggregateCalls`, `Loop`, `Main`, `Plan` | 회귀 확인. `bits64`에서 모두 승인. `u32`와 `usize` 사이의 cast 정리가 `bits64`에서 증명됨 | 완료 (`../logs/step3a3-changes.md`) |
| 3a.3.6 | 코드 생성 쪽 슬롯 크기를 폭으로 | `Codegen`, `Emitter`, `Addressed` | 회귀 확인 | 완료 (`../logs/step3a3-changes.md`) |
| 3a.3.7 | ELF64와 Python 드라이버의 폭 처리 | `Elf`, `firmware.py`, `symbolic.py` | 회귀 확인. ELF64 파서가 정상 헤더를 받고 변조한 헤더를 거부 | 완료 (`../logs/step3a3-changes.md`) |
| 3a.3.8 | `bits32`, `bits64` 둘 다로 라이브러리를 구체화해 검사하는 모듈 추가 | 새 모듈 | `antt check` 종료 코드 0, 거부 0 | 완료 (`../logs/step3a3-changes.md`) |
| 3a.3.9 | 64비트 레지스터의 `u32`를 부호 확장으로 표현 (위 규약) | `Packing`, `Widths` | 회귀 확인. (32, 64)에서 분해와 복사가 부호 확장된 레지스터 값으로 승인되고, (32, 32)와 (64, 64)의 명제는 그대로 | 완료 (`../logs/step3a3-changes.md`) |

## 회귀 확인

아래 1~3을 한 번에 실행: `python3 -B riscv-port/scripts/step3a3_regression.py --tests`

`rattle/rv32im`에서 실행한다. 기준값은 `../logs/step3a-rv32-baseline.md`에 있다.

1. `antt check --no-cache --step-limit 10000000000 src`: 종료 코드 0, 거부 0
2. 예제 7개를 `--no-cache --run`으로 다시 만들고, `rattle/build/rv32im`에서 `sha256sum -c ../../../riscv-port/logs/step3a-rv32-elf.sha256`: 모두 OK (**이미지가 비트 단위로 같음**)
3. `python3 -B -m unittest -v test_rv32`: 59개 통과. 메모리 8 GiB에서는 한 테스트에 `-j 1 --memory-limit 3GiB`가 필요했다 (기준 로그 참고)

하위 작업마다 1, 2를 하고, 3은 3a.3.2, 3a.3.5, 3a.3.8 뒤에 한다. 선언 수(606, 196)는 바뀔 수 있다. 바뀌면 이유를 로그에 적는다.

binutils 버전이 다르면 ELF 해시가 다를 수 있다. 3a.3.0에서 해시가 다르면 원인을 확인하고, 그 장비의 변경 전 해시를 새 기준으로 기록한다.

## 미확인 항목

| 항목 | 확인 방법 |
|---|---|
| 폭이 정해지지 않은 채로 `omega`, `grind_qf`가 통과하는지 | 해결 (3a.3.3). `modulus`를 모르는 수로 두고 선형인 목표는 통과한다. `modulus`의 크기나 `integer`의 계산이 필요하면 막히므로, 폭마다 절을 나눠 증명한 `Word`의 보조정리를 쓴다 |
| rv64 레지스터에서 `u32`를 어떻게 확장해 두는지 | **결정** (2026-12-26, 사용자): RISC-V 표준 호출 규약을 따른다. RISC-V ELF psABI v1.0 (2022-11-08), `riscv-cc.adoc`, "Procedure Calling Convention" 아래 "Integer Calling Convention": XLEN보다 좁은 정수는 타입의 부호에 따라 32비트까지 넓힌 뒤 XLEN까지 부호 확장한다. 그래서 `u32`는 부호 확장, `u8`과 `u16`은 0 확장과 같다. 3a.3.9에서 `Packing.held`로 반영 |
| rv64에서 8바이트 enum 태그를 받아야 하는지 | 해결 (3a.3.6). 받아야 한다. 태그가 포인터의 빈 값(niche)에 들어가면 태그 범위가 그 niche의 바이트 전체이고 (`Layout/Rules.antt`의 `with_tag_in_niche`), 포인터의 niche는 `word_bytes`만큼이다 (`Layout/Scalars.antt`의 `pointer_layout`). 코드 생성은 레지스터 크기까지 받는다 |
| 폭이 다른 두 구체화(`bits32`, `bits64`)를 한 증명에서 잇는 cast 규칙 | 해결 (3a.3.5). `usize`로는 `Aggregates.cast_usize`, `u32`로는 `cast_wide`. 레지스터 식 `Encoded`는 두 폭이 함께 쓴다 |
| `symbolic.py`의 `WORDS = 2**32`를 바꿀 때 증명 시간과 메모리 | 산술 규칙만 측정 (3a.3.7): 연산 2100개에서 1.32초, 235 MiB가 1.34초, 256 MiB가 됐다. 8바이트 메모리와 64비트 명령까지 포함한 전체 인증서는 RV64 백엔드가 있어야 잰다 (**미확인**, 3a.4) |
| `usize`가 64비트일 때 생성기가 쓸 증명 문장(`Calc bits64`, `Storage.usize`, 두 폭 사이의 cast) | 지금은 `symbolic.py`의 `shape_of`가 그런 지역 변수를 거부한다. 검사할 RV64 백엔드가 생기는 3a.4에서 만든다 (**미확인**) |
