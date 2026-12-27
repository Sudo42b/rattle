# 3a.4: `rattle/rv64im` 백엔드

상태: **진행 중** (3a.4.3까지 완료, 다음은 3a.4.4). 상위 spec: [step3a-rv64-embedded.md](step3a-rv64-embedded.md).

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
| 3a.4.4 | `u32` 입력 전체에 대한 증명 (`Word`, `Block`, `Route`, `Exit`, `Byte`, `Half`, `Invert`, `Index`, `symbolic.py`) | `--input32` 예제가 증명됨 | 계획 |

## 3a.4.4에서 바꿀 것

`embedded/symbolic.py`와 증명 모듈은 레지스터가 `u32`를 그 수 그대로 담는다고 보고 `Encoded n`을 쓴다. rv64에서는 `Encoded (held n)`이어야 한다.

- `rv32im/src/Word.antt`의 `correct`: 피연산자와 결과가 `held`인 `*W` 명령에 대해 다시 증명한다.
- 비교: `held`가 순서와 같음을 보존한다는 정리가 필요하다.
- `Exit`, `Byte`, `Half`, `Invert`: 좁히기와 NOT의 입력이 `held n`이 된다.
- `symbolic.py`: 레지스터 식, `usize` 지역 변수, cast에서 나오는 `number`의 두 명령.

구멍, 공리, `--allow-axioms`는 쓰지 않는다. 기존 정리와 테스트를 약하게 바꾸지 않는다.
