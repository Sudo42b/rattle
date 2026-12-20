# 1단계: sail-riscv에서 rv64 Lean 모델 생성

## 목표

sail-riscv의 공식 Sail 모델에서 rv64 Lean 정의를 생성하고, Lean으로 빌드되며, RISC-V ELF를 실행할 수 있음을 확인한다. 그리고 생성된 코드의 구조를 x86 모델의 `Isa`/`Prog`/`Req` 인터페이스(`00-facts.md` 0.3)와 대조한 사실 목록을 만든다.

## 근거 사실

- 요구 Sail 버전, Lean 대상 이름, 모듈 의존 관계: `00-facts.md` 0.1, 0.6
- 모듈 선택만으로 rv64g 전용 모델을 만들 수 없다: `00-facts.md` 0.6

## 입력

| 항목 | 값 |
|---|---|
| sail-riscv | `92079109706b802ead111cbe0be173f7917d5faa` (처음 계획한 HEAD `63268e3e`는 Sail 0.20.3으로 Lean 생성 실패. `logs/step1-generate.md`) |
| Sail | 0.20.3 바이너리 |
| 모듈 목록 | `lean_emulator/README.md`의 목록 그대로 (1.2에서 바꾸지 않는다) |
| CMake 옵션 | `-DDOWNLOAD_CPP_DEPENDENCIES=FALSE -DDOWNLOAD_GMP=FALSE -DENABLE_RISCV_TESTS=FALSE -DPRINT_EFFECTS=true -DENABLE_LEAN_EMULATOR_TESTS=FALSE` |

## 하위 작업

| ID | 작업 | 산출물 | 완료 조건 |
|---|---|---|---|
| 1.1 | Sail 0.20.3, GMP, elan 설치 | `logs/step1-env.md` | `sail --version`이 0.20.3을 출력 |
| 1.2 | `generated_lean_rv64d`, `generated_lean_executable_rv64d` 생성 | `logs/step1-generate.md` | 두 `.lean` 파일이 생성되고 명령 종료 코드 0 |
| 1.3 | 생성된 executable 정의를 Lean v4.29.0으로 빌드 (`lean_emulator`) | `logs/step1-build.md` | `lake build` 종료 코드 0 |
| 1.4 | rv64 테스트 ELF 하나를 Lean 에뮬레이터로 실행 | `logs/step1-run.md` | 실행 결과와 기대 결과(테스트의 pass 판정)가 일치 |
| 1.5 | 생성 코드 구조 조사: 상태 타입, 명령어 실행 함수, 메모리 접근 방식, 효과(monad) 정의 위치 | `logs/step1-structure.md` | 각 항목에 생성 파일의 경로와 행 번호가 붙어 있음 |
| 1.6 | x86 `Isa`/`Prog`/`Req`와 1.5 결과를 항목별로 나란히 적은 대조표 | `logs/step1-interface-map.md` | 대조표의 모든 칸이 "근거 있는 사실" 또는 "미확인 + 확인 방법" |
| 1.7 | Lean 버전 차이(v4.29.0 vs v4.33.1) 확인: 생성 코드를 v4.33.1로 빌드 시도 | `logs/step1-lean-version.md` | 성공/실패와 실패 시 첫 오류 메시지 기록 |

## 범위 밖

- 모델에서 H, V 등 확장을 제거하는 작업. 0.6에 따라 모듈 선택으로는 불가능하며, 설정(config) 수준에서 끄는 방법이 있는지는 1.5 이후 별도 확인한다.
- 생성 코드에 대한 증명. 2단계에서 다룬다.

## 재현

`scripts/step1_generate_lean.sh`

## 결과 (2026-12-20)

| ID | 상태 | 기록 |
|---|---|---|
| 1.1 | 완료 | `logs/step1-env.md` |
| 1.2 | 완료. HEAD는 실패, `92079109`에서 성공 | `logs/step1-generate.md` |
| 1.3 | 완료 | `logs/step1-build.md` |
| 1.4 | 완료. 공식 목록 50개 통과. `M_insts` 추가 시 rv64ui 53/54, rv64um 13/13, rv64ua(LR/SC 제외) 18/18 | `logs/step1-run.md`, `logs/step1-run-m.md` |
| 1.5 | 완료 | `logs/step1-structure.md` |
| 1.6 | 완료. 미확인 2건(AMO 표현, 페이지 워크) 남음 | `logs/step1-interface-map.md` |
| 1.7 | 완료. 4.33.1, 4.35.0 모두 lean-sail `v6`에서 실패 | `logs/step1-lean-version.md` |

### 2단계로 넘기는 사실

1. 실행이 확인된 범위: RV64I(`fence_i` 제외) + M + AMO.
2. F, D, LR/SC는 Lean 출력에 의미가 없다 (executable 판 `panic`, 증명용 판 `axiom`).
3. 디코더·인코더 정리는 없다.
4. Lean 버전 세 가지(4.29.0 / 4.33.1 / 4.35.0)가 맞지 않는다.
5. 증명용 대상 `generated_lean_rv64d`는 아직 생성하지 않았다.
