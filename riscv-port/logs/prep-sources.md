# 준비: 소스를 읽어 확인한 미확인 항목

날짜: 2026-12-20. `G/`는 sail-riscv `92079109`의 `build-m/model/Lean_RV64D_executable/LeanRV64DExecutable/`(M 포함 모델)이다.

## A. AMO가 sail 효과로 어떻게 표현되는가 (step1-interface-map, step2)

**확인됨.** 원자 연산 전용 효과는 없다. `execute_AMO`가 세 번의 메모리 호출로 처리한다.

| 순서 | 호출 | 위치 |
|---|---|---|
| 접근 종류 지정 | `let access := (Atomic (op, aq, rl, Data, Data))` | `G/InstsEnd.lean` 29304행 (`execute_AMO`는 29301행) |
| 1 | `mem_write_ea` (쓰기 예고) | 29331행 |
| 2 | `mem_read` (이전 값 읽기) | 29338행 |
| 3 | 결과 계산 (`AMOADD`, `AMOXOR`, `AMOAND`, `AMOOR`, min/max 등) | 29342~29365행 부근 |
| 4 | `mem_write_value` (새 값 쓰기) | 29385행 |

원자성은 효과의 구조가 아니라 `access` 값(`Atomic ...`)으로만 표시된다. x86 모델은 `rmw (who : RmwKind) (loc : Loc) (f : loc.Value → loc.Value)` 요청 하나로 표현한다 (`x86-model/x86/lean/X86/Machine/Request.lean` 84행).

## B. 페이지 테이블 워크가 `memRead`로 이루어지는가 (step1-interface-map, step2)

**확인됨.** 워크는 Sail 코드 안에서 일반 메모리 접근으로 한다.

| 함수 | 정의 | 위치 |
|---|---|---|
| `read_pte` | `mem_read (Load PageTableEntry) PBMT_PMA Supervisor paddr pte_size false false false` | `G/Vmem.lean` 222~223행 |
| `write_pte` | `mem_write_value paddr pte_size pte Supervisor (Store PageTableEntry) PBMT_PMA false false false` | `G/Vmem.lean` 218~219행 |

x86 모델은 `translate`, `translatePhysical` 요청으로 주소 변환을 기계의 나머지에 맡긴다 (`Request.lean` 76~78행).

## C. AnTT 번역기를 sail 생성 패키지에 쓸 수 있는가 (step2)

**부분 확인.** 메커니즘은 있으나 Lean 버전 때문에 지금은 쓸 수 없다.

| 사실 | 근거 |
|---|---|
| 번역기가 두 개다: `tools/translate/`(컴파일된 Lean 4를 작은 자체 base 위의 AnTT 항으로 번역, "its core, Mathlib, and what is built on them"), `tools/port/`(라이브러리를 쓴 번역기, `client`·`held` 대상용) | `antt/mathlib/DETAILS.md` 표 |
| `translate`는 컴파일된 Lean 선언의 dump를 읽고 Lean 모듈마다 AnTT 모듈 하나를 쓴다. 번역기는 신뢰되지 않는다 (잘못되면 AnTT가 거부) | `antt/mathlib/tools/translate/README.md` 1~4행 |
| `run.sh`는 빌드된 Lean 프로젝트(`.lake` 있음)를 CHECKOUT으로 받고, PATH의 `lean`으로 dump 도구를 컴파일한다 | `antt/mathlib/tools/run.sh` 30행, 39~49행 |
| dump 도구는 `-i <모듈>`(import), `-r <이름>`(뿌리 선언), `-m <모듈>` 옵션을 받는다 (`grh` 대상은 `-i Mathlib -i Final -r ...`) | `run.sh` 63~68행 |
| 대상 목록은 고정이다: `grh`, `mathlib`, `small`, `base`, `client`, `held`, `library` | `run.sh` 21~24행 |
| 요구 Lean 버전: 4.35.0 | `antt/mathlib/README.md` 15행 |
| sail 모델(lean-sail `v6`)은 Lean 4.35.0에서 빌드되지 않는다 | `logs/step1-lean-version.md` |

결론: dump 옵션으로 sail 모델 모듈을 지정하는 것은 도구 구조상 가능해 보이나, **실제로 번역이 되는지는 미확인**이다. 선행 조건은 sail 모델을 Lean 4.35.0으로 빌드하는 것이다.

## D. baseline 중 x86에 묶인 파일 (step3)

**확인됨 (문자열 기준).**

| 사실 | 근거 |
|---|---|
| baseline 생성기는 Bazel `rattle_library` 하나(`x64_backend`)이고, 증명 라이브러리는 `x64_refinement`다. 둘 다 `//compiler/backend/x86/assembler`에 의존한다 | `codegen/baseline/BUILD.bazel` 8~30행, `codegen/baseline/refinement/BUILD.bazel` 8~20행 |
| `//compiler/backend/x86/assembler`의 의존 목록에는 x86 모델이 없다 (`object`, `base`, `goal_lemmas`, `limits`, `std`) | `compiler/backend/x86/assembler/BUILD.bazel` |
| baseline의 `src`, `specs`, `proofs`, `refinement`, `lemmas` 아래 `.antt`/`.rt` 592개 중 409개가 `Rattle.assembler`, `x64_refinement.specs.Instructions`, `X86`, `X86User`, `Rax`, `rax` 중 하나를 포함한다 | `grep -E` 집계. 목록: `prep-baseline-x86-files.txt`(409), `prep-baseline-other-files.txt`(183) |
| 폴더별: `src` 50/73, `specs` 19/50, `proofs` 78/125, `refinement` 243/318, `lemmas` 19/26 | 같은 집계 |

한계: 문자열 검색이다. 나머지 183개가 x86과 무관하다는 뜻은 아니다 (간접 의존은 세지 않음).

## E. `Convention`(ABI)의 x86 의존 (step3)

**확인됨.**

| 사실 | 근거 |
|---|---|
| 파일 길이 292줄 | `wc -l` |
| x86 레지스터를 직접 가져온다: `R10`~`R15`, `R8`, `R9`, `Rax`, `Rbp`, `Rbx`, `Rcx`, `Rdi`, `Rdx`, `Rsi`, `Rsp`, `Xmm0`~`Xmm7` | `codegen/baseline/refinement/specs/Convention.antt` 17~19행 |
| 주석: `r10`은 제네릭 인자 표, `r11`은 주소로 돌려주는 결과의 자리, `r14`는 thread local까지의 거리, `r15`는 스택 한계 | 같은 파일 10~11행 |
| 부동소수점 인자 레지스터 목록 `Xmm0`~`Xmm7` | 같은 파일 158행 |

즉 ABI는 x86 레지스터 이름으로 직접 쓰여 있다. rv64판은 새로 써야 한다.

## F. Bazel에 타깃을 추가하는 방법 (step3)

**확인됨.** 라이브러리는 `rattle_library` 매크로로 정의한다 (`rattle/bazel/rules.bzl` 450행, 인자 `name`, `deps`, `cc_deps`, `rust_deps`, `uses_core`, `test_deps`, `unproved_tests`, 그 밖은 `**kwargs`). baseline과 assembler의 `BUILD.bazel`이 실제 사용 예다. 새 rv64 라이브러리는 같은 매크로로 새 `BUILD.bazel`을 두는 방식이 된다. 실제로 빌드되는지는 빌드 장비에서 확인한다.

## G. 관찰 가능한 동작(`Behavior`)이 시스템 콜에 묶인 범위 (step4)

**확인됨.**

| 사실 | 근거 |
|---|---|
| `Behavior = (time : ℕ) → Snapshot`. `Snapshot`은 `status`, `trace : List Event`("the requests and replies of its system calls"), `ledger`(OS에 요청한 자원과 거절 횟수) | `compiler/backend/refinement/behavior/src/Behavior.antt` |
| `Event`는 언어 의미론에 정의돼 있다: `requested`, `replied`, `map_refused`, `spawn_refused` | `rattle/logic/semantics/denotation/src/Platform.antt` 31~35행 |
| `SystemRequest`는 `name : String`, `arguments : List ℕ`, `sent : List (List ℕ)`인 레코드다 | 같은 파일 19~22행 |
| `Behavior.antt`는 `RattleLinuxInputs.Inputs`를 가져온다 | `Behavior.antt` import 줄 |

즉 관찰 동작은 "시스템 콜 요청·응답의 순서"로 정의되고, 이 정의는 MIR 의미론(`Platform.antt`) 쪽에 있다. `SystemRequest` 레코드 자체에는 Linux 고유 항목이 없지만, bare-metal에서 무엇을 `SystemRequest`로 볼지(예: MMIO)는 4단계에서 정해야 한다.

## H. Open Rattle과 다른 ARM64 포팅

**Open Rattle 이슈 #1, #14, `ROADMAP.md`: 여전히 미확인.** 2026-12-20에 `github.com/openrattles/rattle/issues/1`을 두 번 더 조회했으나 조회 서비스 요청 한도로 실패했다. clone은 이 세션 구조상 불가하다 (`00-facts.md` 0.7).

웹 검색(2026-12-20)으로 확인한 다른 ARM64 포팅의 상태 (각 저장소 README 요약):

| 저장소 | 상태 |
|---|---|
| `punnerud/rattle` (arm64 macOS) | 컴파일러가 Apple Silicon에서 자기 자신을 빌드. arm64 백엔드는 형식 검증되지 않음 (마일스톤 M7) |
| `ari92p/rattle-arm64` | 업스트림 참조 프런트엔드의 MIR을 ARM64 어셈블리로 내림. 지원 범위는 u8을 돌려주는 `main` 등 일부. Linux 정확성 증명은 ARM64 출력을 다루지 않음 |
| `bruce3401/rattle-arm64` | MIR을 ARM64 어셈블리와 Mach-O로 내리는 실험 |
| `openrattles/rattle` | GitHub 토픽에 `riscv`, `aarch64` 포함 |

즉 확인된 범위에서, 검증을 유지한 채 x86 외 ISA로 옮긴 공개 사례는 찾지 못했다.
