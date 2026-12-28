# 3a단계: 참조 프런트엔드 기반 rv64 bare-metal 경로

상태: **완료** (2026-12-28). 브랜치: `rv64-embedded`.

## 목표

자체 컴파일러를 빌드하지 않고, 작은 Rattle 프로그램을 rv64 bare-metal 이미지로 만들어 **이미지마다** AnTT로 검사하고 QEMU `virt`에서 실행한다. 출발점은 `apullin/rattle`의 `rv32` 브랜치다 (출처: `../ORIGIN.md`).

## 기존 3단계(3b)와의 관계

`step3-baseline-backend.md`를 **3b**로 부른다. 3a는 3b를 대체하지 않는다.

| | 3a (이 문서) | 3b (`step3-baseline-backend.md`) |
|---|---|---|
| 프런트엔드 | 참조 프런트엔드 (`rattle/reference`) | 자체 컴파일러 |
| 보장 | 받아들인 이미지마다 검사 | 생성기 전체에 대한 `IsCompiled` |
| 자체 컴파일러 빌드 | 필요 없음 (`rattle/rv32im/README.md` "Building the self-hosted compiler is unnecessary") | 필요 (32 GiB, `00-facts.md` 0.5) |

3a가 끝나도 일반 컴파일러 정리가 생기지 않는다 (`rattle/rv32im/PARITY.md` "MIR connection" 행).

## 근거 사실

행 번호는 `apullin/rattle` 커밋 `5128fb22ad481580bb0fca2a0b0e7d57f088f0f4` 기준이다.

| 사실 | 근거 |
|---|---|
| 기준 커밋이 `3237c149`로 같다. 그 위에 23개 커밋, 추가 110개·수정 9개 파일이다 | `git merge-base`, `git rev-list --count`, `git diff-tree --name-status` |
| `riscv-port`(`68c9a1c2`)와 병합할 때 텍스트 충돌이 없다 | `git merge-tree --write-tree` |
| 수정된 업스트림 파일 중 7개가 `rattle/reference/src`다. 고정된 `x86_64` 대신 `Items`의 `target`을 쓰게 바꾼다. 기본값은 `x86_64`다 | `Names/Items.antt`, `Program/Linking.antt`의 `no_crates_for` |
| `antt/`는 바꾸지 않는다 | `git diff --stat 3237c149 5128fb22 -- antt` 출력 없음 |
| 계약 파서, 참조 lowering, MIR 정의, 디코더, 보드 모델, 드라이버는 신뢰 기반이다 | `rattle/rv32im/PARITY.md` |
| 머신 모델은 손으로 쓴 디코더·스테퍼다 | `rattle/rv32im/src/Machine.antt` 1행 |

### 32비트에 묶인 곳

| 위치 | 내용 |
|---|---|
| `embedded/src/Word.antt` 12행 | `modulus = 4294967296` |
| `embedded/src/Layout.antt` | `pointer_size = bits32`, `pointer_align = 4`, `max_atomic_size = 4` |
| `embedded/src/Storage.antt` 37, 57~62, 212행 등 | 워드 = `M.u32`, 4바이트 저장 |
| `embedded/src/Plan.antt` 31, 125, 145행 등 | 기호 증명이 다루는 워드 타입이 `M.u32` |
| `embedded/src/Elf.antt` | ELF32 헤더 |
| `rv32im/src/Machine.antt` 25, 34, 55, 84~87행 | 부호 비트 `2147483648`, shift 양 `% 32` |
| `rv32im/src/Machine.antt` 134, 141~171, 192행 | 스택을 4바이트 단위로 저장 |
| `rv32im/src/Scalar.antt` 30, 40, 47~51행 | 정수 최대 32비트 |
| `rv32im/rv32.py` | `qemu-system-riscv32`, `-cpu rv32,...`, `elf32` |

문자열 검색으로 찾은 목록이며, 빠진 곳이 없다는 뜻은 아니다.

## 미확인 항목

| 항목 | 확인 방법 |
|---|---|
| `rattle/embedded`를 폭에 대해 매개변수화할 수 있는지 | **겸용으로 결정.** 근거와 남은 항목은 `step3a3-shared-width.md` |
| `grind_qf`, `omega`를 쓰는 증명이 `2^64`에서도 통과하는지 | 부분 확인. 치환 사본에서 606개 중 599개 승인 (`logs/step3a3-width-probe.md`) |
| 이 모델과 Sail rv64 모델의 일치 | 2단계 모델과는 증명함 (`logs/step3a6-agreement.md`). 2단계 모델과 Sail은 시험으로만 비교함 |
| `Machine`의 메모리(바이트 순서, 저장 뒤 읽기)가 맞는지 | 증명 없음. QEMU와 비교한 테스트만 있음. Sail은 메모리를 머신에 맡기므로 3a.6의 범위가 아님 |
| PE Core의 메모리 맵·특권 모드 | 4단계의 사용자 자료 필요. QEMU `virt` 결과는 PE Core에 대한 근거가 아니다 |

## 하위 작업

| ID | 작업 | 완료 조건 | 상태 |
|---|---|---|---|
| 3a.1 | 이 spec과 `ORIGIN.md` 작성 | 병합 전에 커밋됨 | 완료 |
| 3a.2 | `apullin/rv32`를 이력 유지한 채 병합하고 기존 RV32 동작 확인 | 병합 커밋의 부모에 `5128fb22`가 있음. 라이브러리 검사, 통합 테스트, 예제 결과가 `logs/step3a-rv32-baseline.md`에 있음 | 완료 (`logs/step3a-rv32-baseline.md`) |
| 3a.3 | `rattle/embedded`를 32/64비트 겸용으로 변경 (2026-12-26 결정) | [step3a3-shared-width.md](step3a3-shared-width.md)의 하위 작업 완료 | 완료 (`logs/step3a3-changes.md`) |
| 3a.4 | `rattle/rv64im`: 디코더·스테퍼(`*W`, `LD`/`SD`/`LWU`, 6비트 shift 포함), 인코더, LP64 레이아웃, ELF64. 호출 규약은 RISC-V psABI를 따른다 (`u32`는 레지스터에서 부호 확장, 2026-12-26 결정) | `antt check` 통과. `rattle/rv32im` 결과가 3a.2와 같음. 하위 작업은 [step3a4-rv64im.md](step3a4-rv64im.md) | 완료 (`logs/step3a4-rv64im.md`) |
| 3a.5 | `gcd` 하나를 rv64 이미지로 만들어 증명하고 QEMU `virt`에서 실행 | 증명 통과, 종료 상태 21 | 완료 (`logs/step3a4-rv64im.md`) |
| 3a.6 | 디코더·스테퍼가 2단계 모델과 일치함을 증명 | `antt check` 통과 | 완료 (`logs/step3a6-agreement.md`) |
| 3a.7 | ABI 테스트 작성. `SmitVadodariya/rattle`의 9번째 인자 스택 전달 사례를 참고하되 코드는 복사하지 않음 | 테스트가 통합 테스트에 포함됨 | 완료 (`logs/step3a7-abi.md`) |
| 3a.8 | RV64 호출을 psABI에 맞춤: 16바이트 이하 구조체는 레지스터로, 8개를 넘는 인자는 스택으로 | GCC와 레지스터·스택 비교, 증명 통과, rv32 ELF 해시 불변 | 완료 (`logs/step3a8-standard-abi.md`) |

## 범위 밖

- Linux LP64D, 부동소수점, 원자 연산, 여러 hart
- `rattle/rv32im`의 동작 변경
