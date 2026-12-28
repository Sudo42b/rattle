# 3단계: baseline 생성기를 RISC-V로 포팅

상태: **진행 중** (3.1~3.4 완료). 선행 조건인 2단계는 2026-12-27에 끝났다. 브랜치: `rv64-embedded`.

## 목표

MIR을 rv64 기계어로 내리는 baseline 생성기를 만들고, x86 baseline과 같은 형태의 정리(`IsCompiled`)를 rv64 모델 위에서 증명한다.

## 근거 사실

| 사실 | 근거 |
|---|---|
| baseline은 MIR을 x86-64로 한 번에 컴파일하고 모든 값을 frame에 둔다. 제네릭 함수는 복사본 하나가 표를 읽는다. 다른 두 생성기가 거절한 것을 맡고, 모든 수준의 thunk와 static도 쓴다 | `rattle/compiler/backend/codegen/baseline/README.md` |
| `proved_only`일 때 `compile`이 내는 코드는 `IsCompiled`를 만족한다. 언제 거절하는지에 대한 계약은 없다 | 같은 README "What is proved" |
| baseline 폴더 구성: `refinement/`(ABI `specs/Convention`, MIR 각 부분이 받는 코드 `specs/Internal`, 그 코드가 MIR을 refine한다는 증명), `src/`·`specs/`·`proofs/`(생성기와 그 코드를 쓴다는 증명, `specs/Compiled`부터 읽음), `tests/` | 같은 README 표 |
| `baseline/refinement/specs/`의 파일: `Convention`, `Host`, `Instructions`, `Interface`, `Internal`, `Lemmas`, `Lib`, `Linking` (`.antt`) | `ls` 결과 |
| x86 쪽 공용 부분: `rattle/compiler/backend/x86/`의 `assembler`, `encode`, `inst`, `machine`, `support`, `theory` | `ls` 결과 |
| `compiler/backend/x86/theory/performs`가 각 `Inst`를 모델에 묶어 두므로, 백엔드는 숫자 위의 함수인 `exec`만 다룬다 | `rattle/compiler/backend/refinement/x86/README.md` "Big ideas" |
| 백엔드가 쓰는 규칙은 하나다: `refinement/x86/lemmas/Execute.antt` | 같은 README "Reading order" |
| Rattle 코드를 쓰기 전에 `skills/rattle/SKILL.md`, AnTT는 `skills/antt/SKILL.md`를 읽어야 한다 | `AGENTS.md` |
| 컴파일러 빌드에 4~6시간, 32 GiB 메모리가 필요하다 | `rattle/README.md` 31행, 55행 |

## 미확인 항목 처리 현황 (2026-12-20)

| 항목 | 상태 | 결과 | 기록 |
|---|---|---|---|
| baseline 중 x86에 묶인 파일 목록 | 확인됨 (문자열 기준) | 592개 중 409개가 x86 어셈블러·레지스터·모델 이름을 포함. 목록 파일 있음 | `logs/prep-sources.md` D, `logs/prep-baseline-x86-files.txt` |
| `Convention`(ABI)의 x86 의존 | 확인됨 | x86 레지스터(`R8`~`R15`, `Rax` 등, `Xmm0`~`Xmm7`)를 직접 가져오고 `r10`/`r11`/`r14`/`r15`에 역할을 둔다 | `logs/prep-sources.md` E |
| Bazel 타깃 추가 방법 | 확인됨 | `rattle_library` 매크로 (`rattle/bazel/rules.bzl` 450행) | `logs/prep-sources.md` F |
| 32 GiB 이상 빌드 장비 | 확인됨 (2026-12-28) | 현재 장비는 메모리 98 GiB, 24스레드 | `free -g`, `nproc` |
| 간접 의존까지 센 x86 의존 | 확인됨 (2026-12-28, 텍스트의 import 기준) | 592개 중 직접 415, 간접 96, 무관 81 | `logs/step3b-x86-dependence.md` |
| 2단계 모델이 baseline에 충분한지 | 확인됨: **부족하다** | 부동소수점과 원자 연산이 모델에 없음 | `logs/step3b-x86-dependence.md` |

## 하위 작업 (계획)

| ID | 작업 | 완료 조건 |
|---|---|---|
| 3.1 (완료, `logs/step3b-x86-baseline.md`) | 빌드 장비에서 x86 기준 컴파일러를 그대로 빌드 | `rattle/build/rattle` 생성, 예제 하나 실행 |
| 3.2 (완료) | 위 미확인 항목 확인 후 이 spec 갱신 | 파일 목록이 "x86 의존 / 무관"으로 나뉜 표 |
| 3.3 (완료, `logs/step3b-riscv-assembler.md`) | `backend/riscv/`에 `inst`, `encode`, `machine`, `theory/performs`에 해당하는 rv64 버전 작성 (2.4 `Subset` 범위) | 각 `Inst`의 `exec`와 모델의 일치 정리가 `antt check` 통과 |
| 3.4 (완료, `logs/step3b-riscv-convention.md`) | rv64 `Convention` 작성. RISC-V psABI(LP64)를 근거로 삼고, 근거 문서와 절 제목을 파일에 적는다 | 문서 근거가 붙은 ABI 정의 |
| 3.5 | rv64의 라벨과 재배치, 그리고 baseline 생성기의 rv64 판: MIR 각 부분 → rv64 코드 (`Internal`에 해당) | 생성기 빌드 성공 |
| 3.6 | 3.5가 MIR을 refine한다는 증명 (`IsCompiled`의 rv64 판) | `antt check` 통과 |
| 3.7 | 생성 코드를 1단계 Lean 에뮬레이터와 실제 rv64 하드웨어(또는 QEMU)에서 실행해 MIR 인터프리터와 비교 | 테스트 결과 기록 |

## 범위 결정 (2026-12-28)

"범위 밖" 절의 "2.4 `Subset`에 없는 것"을 그대로 적용하면 다음과 같다. 2.4의 부분집합은 RV64IM이다.

- 부동소수점과 원자 연산을 쓰는 MIR은 rv64 생성기가 `Unsupported`로 거절한다. 거절해도 `IsCompiled`의 정리는 약해지지 않는다. 언제 거절하는지에 대한 계약이 원래 없기 때문이다.
- 따라서 3.4의 규약은 LP64D가 아니라 LP64부터 만든다. 부동소수점을 넣으려면 2단계 모델에 F·D를, 원자 연산을 넣으려면 A와 메모리 순서를 먼저 더해야 한다.

## 범위 밖

- quick, O3 생성기
- 벡터, 원자 연산 중 2.4 `Subset`에 없는 것
