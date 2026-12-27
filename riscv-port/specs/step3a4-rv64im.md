# 3a.4: `rattle/rv64im` 백엔드

상태: **완료** (3a.4.1~3a.4.6). 상위 spec: [step3a-rv64-embedded.md](step3a-rv64-embedded.md).

## 목표

`rattle/embedded`를 64비트 레지스터로 구체화한 백엔드 `rattle/rv64im`을 만든다. `rattle/rv32im`의 결과는 바뀌지 않는다.

## 근거 사실

| 사실 | 근거 |
|---|---|
| 64비트 레지스터의 `u32`는 부호 확장이다 | `step3a3-shared-width.md` 3a.3.9 |
| 공유 코드 생성은 cast에서 원래 타입의 값을 읽고 결과 타입으로만 정리한다. 그래서 부호 확장된 `u32`를 `u64`로 바꾸면 상위 32비트가 남는다 | `embedded/src/Scalar.antt`의 `compute`, `Addressed.antt`의 `compute` |
| switch 키는 0 확장된 상수로 비교한다. 그래서 2^31 이상인 `u32` 키는 부호 확장된 값과 다르다 | `embedded/src/Codegen.antt`와 `Addressed.antt`의 `arms` |
| `LUI`의 결과는 RV64에서 부호 확장된다. 스택 주소 `0x80010000`은 두 명령 `LUI`, `ADDI`로 만들 수 없다 | RISC-V ISA, RV64I. 3a.4.2에서 QEMU와 비교 |

## 하위 작업

| ID | 작업 | 완료 조건 | 상태 |
|---|---|---|---|
| 3a.4.1 | `Ops.number` 추가: 레지스터의 `u32`를 0 확장된 수로 바꾼다. cast와 switch가 쓴다. rv32에서는 명령을 내지 않는다 | `step3a3` 회귀 확인 (해시 7개, 테스트 59개) | 완료 (`../logs/step3a4-rv64im.md`) |
| 3a.4.2 | `Encode`, `Assembler`, `Machine` | GNU `as`와 인코딩 일치. 명령별로 모델과 QEMU `virt`의 결과 일치 | 완료 (`../logs/step3a4-rv64im.md`) |
| 3a.4.3 | `Scalar`, `Emitter`, `Codegen`, ELF64, 드라이버. 입력이 없거나 `u8`인 프로그램 | `antt check` 거부 0. 통합 테스트 통과 | 완료 (`../logs/step3a4-rv64im.md`) |
| 3a.4.4 | `u32` 입력 전체에 대한 증명 (`Word`, `Block`, `Route`, `Exit`, `Byte`, `Half`, `Invert`, `Index`, `symbolic.py`) | `--input32` 예제가 증명됨 | 완료 (`../logs/step3a4-rv64im.md`) |
| 3a.4.5 | `--input32` 증명의 `u64` 산술 | `u64` 프로그램이 모든 `u32` 입력에 대해 증명되고 QEMU와 일치. rv32 회귀 확인 | 완료 (`../logs/step3a4-rv64im.md`) |
| 3a.4.6 | `u64` 입력 (`--input64`) | `u64` 입력 프로그램이 모든 입력에 대해 증명되고 QEMU와 일치. rv32 회귀 확인 | 완료 (`../logs/step3a4-rv64im.md`) |

## 3a.4.4에서 바꾼 것

`embedded/symbolic.py`와 증명 모듈은 레지스터가 `u32`를 그 수 그대로 담는다고 보고 `Encoded n`을 썼다. rv64에서는 `u32`만 `Encoded (held n)`을 쓰고 나머지 타입은 `Encoded n`을 쓴다.

- `Held`: `held`가 순서, 같음, 비트 연산을 보존한다는 정리.
- `Word`, `Block`, `Operation`, `Route`: 레지스터 표현을 매개변수로 받아 `u32`(`*W` 명령)와 `usize`(64비트 명령)에 한 번씩 적용한다.
- `Exit`, `Byte`, `Half`, `Invert`: 좁히기, NOT, 메모리 왕복의 입력이 `held n`이다.
- `Usize`: `usize` 값의 64비트 범위 증명서와 `u32` 증명서 사이의 변환.
- `embedded/symbolic.py`: 레지스터 표현을 `Value`의 메서드로 모았다. `rv64im/symbolic.py`는 그 메서드만 바꾼다. rv32에서 생성되는 증명은 바뀌지 않는다.

## 3a.4.5 `u64` 산술

- `--input32` 증명이 명시적인 `u64`의 산술, 비교, NOT, cast, 메모리를 다룬다. MIR은 rv64에서 `usize`를 `u64`로 바꾸므로 두 타입은 같은 64비트 범위 증명서와 같은 명령 정리(`Word.Full`)를 쓴다.
- 바꾼 것은 `Plan.antt`가 `u64`에도 힌트를 내는 것뿐이다. 힌트는 신뢰하지 않는다. MIR과 명령에 대한 증명은 AnTT가 검사한다. 새 정리와 신뢰하는 모델의 변경은 없다.
- rv32는 코드 생성에서 `u64`를 거부한다 (`integer wider than RV32`). 이 차이는 의도한 것이다.
- `main`의 입력은 이 작업에서 `u32`까지다. `u64` 입력은 3a.4.6에서 다룬다.

## 3a.4.6 `u64` 입력

- `--input64`: `fn main(x: u64) -> u8`을 2^64개 입력 전체에 대해 증명한다.
- `Entry.long_input`을 더했다. `Words`는 입력의 폭을 매개변수로 받는다. 각 백엔드의 `Words`는 `u32`, rv64의 `Longs`는 `u64`에 적용한 것이다.
- `Main.sound`의 증명을 인자의 타입에 대해 일반화하고(`entry_sound`), `sound`와 `sound_long`을 거기서 얻는다. `sound`의 명제는 그대로다.
- 부트 코드는 입력을 `LD`로 읽는다. 신뢰하는 모델 `Machine.antt`는 `mailbox`에서 `LD`도 받는다. 이전에는 `LBU`와 `LW`만 받았다. 읽는 값은 입력의 하위 64비트다.
- rv32에는 `--input64`가 없다. rv32의 코드 생성은 `long_input`을 거부한다.

## 남은 한계

- `u32`와 `usize`(또는 `u64`) 사이의 cast는 새 범위 증명서를 만든다. 그 뒤 한쪽에 대한 분기 조건은 다른 쪽에 전달되지 않는다.

구멍, 공리, `--allow-axioms`는 쓰지 않는다. 기존 정리와 테스트를 약하게 바꾸지 않는다.
