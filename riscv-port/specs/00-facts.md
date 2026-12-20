# 0. 출발점 사실 정리

조사 시점: 2026-12-20. 모든 항목에 근거를 붙였다. 경로는 이 브랜치의 기준 커밋(`3237c14`) 기준이다.

## 0.1 버전과 커밋

| 대상 | 값 | 근거 |
|---|---|---|
| Rattle 기준 커밋 | `3237c1496bb7566637d2bacf51c67d8c984d4e56` (2026-12-17) | `git log -1` |
| sail-riscv 커밋 | `63268e3e764eba0fb5b2ae508a1ef15f25d35b33` (2026-12-18) | https://github.com/riscv/sail-riscv `git rev-parse HEAD` |
| sail-riscv가 요구하는 Sail 버전 | `0.20.3` | sail-riscv `cmake/sail_required_version.txt` |
| 사용한 Sail 바이너리 | `Sail 0.20.3 (sail2 @ 60695b1ea377048f0adc39c62671cd099b2ed9f6)` | `sail --version` 출력. 내려받은 주소: `https://github.com/rems-project/sail/releases/download/0.20.3-binary/sail-Linux-x86_64.tar.gz` (sail-riscv `.github/actions/sail-setup/action.yml` 154행과 같은 형식) |
| x86-model의 Lean 버전 | `leanprover/lean4:v4.33.1` | `x86-model/lean-toolchain` |
| sail-riscv Lean 에뮬레이터의 Lean 버전 | `leanprover/lean4:v4.29.0` | sail-riscv `lean_emulator/lean-toolchain` |

두 Lean 버전이 다르다. 생성된 rv64 코드는 4.29.0에서만 빌드가 확인됐고, 4.33.1·4.35.0(lean-sail `v6`)과 4.34.1(lean-sail `v10`)에서는 실패한다 (`logs/step1-lean-version.md`, `logs/prep-tools.md` A).

## 0.2 Rattle이 x86에 묶여 있다는 근거

| 사실 | 근거 |
|---|---|
| 지원 타깃은 glibc 없는 x86-64 Linux뿐이다 | `README.md` 87행 ("More targets") |
| 커널 개발에는 freestanding 타깃, 하드웨어 모델, 호출 규약을 따르지 않는 어셈블리 스텁이 필요하다 | `README.md` 86행 |
| 최종 정리는 x86-64-v3 프로세서와 Linux 6.18을 가정한다 | `rattle/compiler/backend/refinement/README.md` 23행 |
| O3는 MIR → Mid → Low 두 IR을 거쳐 x86-64로 컴파일한다. x86-64 전용 패스는 `passes/x86/`에 있다 | `rattle/compiler/backend/codegen/optimizing/README.md` |
| quick 생성기는 MIR에서 x86-64로 바로 컴파일한다 | `rattle/compiler/backend/codegen/quick/README.md` 1~3행 |
| baseline 생성기는 MIR을 x86-64로 한 번에 컴파일하고 모든 값을 frame에 둔다. 다른 두 생성기가 거절한 것을 맡는다 | `rattle/compiler/backend/codegen/baseline/README.md` 1~3행 |
| backend가 보는 x86 모델 보조정리(`words`, `arithmetic`, `floats`, `decoding`, `execution`, `instructions`, `process`)는 `refinement/model/`에 있고, `source`가 모델을 `X86`, `X86User`로 불러온다 | `rattle/compiler/backend/refinement/model/README.md` |
| 신뢰되는 것은 `refinement/x86/specs/Subset.antt`뿐이다 | `rattle/compiler/backend/refinement/x86/README.md` |

## 0.3 x86 모델의 ISA 인터페이스 (Lean)

| 사실 | 근거 |
|---|---|
| `abbrev Isa := CpuModel → Regs → EntryPoint → Prog Regs` | `x86-model/x86/lean/X86/Machine/Processor.lean` 26행 |
| `Prog`는 `ret`, `exit`, `ask (q : Req) (k : q.Ans → Prog α)` 세 생성자를 가진다 | `x86-model/x86/lean/X86/Machine/Prog.lean` 44~47행 |
| `Req`에는 `any`, `choice`, `translate`, `translatePhysical`, `fetch`, `load`, `store`, `rmw`, `fence`, `persist`, `changeTlb`, `readApic`, `writeApic`, `platform`, `virt`가 있다 | `x86-model/x86/lean/X86/Machine/Request.lean` 71~92행 |
| 모델의 주장은 테스트된 것이지 증명된 것이 아니다 | `x86-model/x86/docs/CLAIM.md` "Main limits" |

즉 x86 모델에서 명령어 의미는 메모리·TLB·APIC 같은 외부 동작을 `Req`로 묻는 프로그램이다. sail-riscv의 Lean 출력이 같은 형태인지는 **미확인**이다 (1단계 1.5에서 확인).

## 0.4 규모 (줄 수, 테스트 포함 대략치)

`find ... -name '*.antt' -o -name '*.rt' | xargs cat | wc -l`로 잰 값이다.

| 경로 | 줄 수 |
|---|---|
| `x86-model/x86` (Lean 639개 파일 / AnTT 633개 파일, x86-model 전체) | Lean 97,676 / AnTT 147,033 |
| `x86-model/x86-user` | 48,932 |
| `rattle/compiler/backend/refinement` | 약 15만 (linux 53,534, threads 43,479, model 18,473, x86 9,654) |
| `rattle/compiler/backend/codegen/baseline` | 136,891 |
| `rattle/compiler/backend/codegen/quick` | 399,222 |
| `rattle/compiler/backend/codegen/optimizing` | 918,224 |
| sail-riscv `model/` (Sail 186개 파일) | 39,334 |

## 0.5 빌드 환경 요구

| 사실 | 근거 |
|---|---|
| 컴파일러를 소스에서 빌드하는 데 4~6시간, rustup, 32 GiB 메모리가 필요하다 | `rattle/README.md` 31행, 55행 |
| 이 작업 공간(클라우드)은 CPU 2코어, 메모리 7 GiB다 | `nproc`, `free -g` 출력 |

따라서 Rattle 컴파일러 빌드가 필요한 3단계 이후는 이 작업 공간에서 수행할 수 없다. 32 GiB 이상 메모리를 가진 x86-64 Linux 장비가 필요하다.

## 0.6 sail-riscv 관련 사실

| 사실 | 근거 |
|---|---|
| Sail 모델은 확장별 모듈로 나뉘어 있다 (`I`, `A`, `M`, `FD`, `C`, `V`, `H`, `Zicsr` 등) | sail-riscv `model/riscv.sail_project` |
| (HEAD `63268e3e` 기준) `postlude` 모듈은 `FD_instructions`, `H_insts`, `Zicfiss_insts`, `Zicbom_insts`, `Zaamo`, `Zalrsc` 등을 `requires`로 요구한다 | `model/riscv.sail_project` 621행 |
| 따라서 모듈 선택만으로 H, Zicfiss 등을 빼고 rv64g만 담은 모델을 만들 수는 없다 | 위 621행의 `requires` 목록 |
| Lean 출력 대상은 `generated_lean_<arch>`와 `generated_lean_executable_<arch>`다 | `model/CMakeLists.txt` 493~494행 (HEAD `63268e3e`) |
| Lean 에뮬레이터 README가 쓰는 모듈 목록: `H;Zca;Zicbom_insts;Zicboz;Zicsr_insts;Zicfiss_regs;Zimop;Zaamo;Zicntr;Zkr;Sscofpmf;Zihpm;Ssqosid;postlude` | `lean_emulator/README.md` |

## 0.7 Open Rattle (커뮤니티 fork)

| 사실 | 근거 |
|---|---|
| `anthropics/rattle`의 독립 팬 fork이고 Anthropic과 무관하다고 밝힌다. 저장소는 `github.com/openrattles/rattle` | https://openrattles.com/ (2026-12-19 조회) |
| ARM64: AnTT 검사기 동작, 컴파일러·코드 생성·기계어까지의 증명은 개발 중 (이슈 #1) | 같은 페이지 |
| RISC-V: 모든 항목이 로드맵 단계 (이슈 #14) | 같은 페이지 |
| x86-64 Linux는 증명이 기계어까지 닿는 수준을 "A3"로 표기한다 | 같은 페이지. A1~A3의 정의는 `ROADMAP.md`에 있다고 하나 **미확인** |

**조회 실패 기록.** 2026-12-20에 `github.com/openrattles/rattle/issues/1`, `/issues/14`, `/blob/main/ROADMAP.md`, `openrattles.com/llms.txt`를 읽으려 했으나 읽지 못했다 (조회 서비스의 요청 한도 또는 클라이언트 오류, 이 작업 공간의 네트워크 허용 목록에 `openrattles.com` 없음). 이 세션에는 같은 이름의 저장소 두 개를 동시에 붙일 수 없어 clone도 하지 못했다. Open Rattle의 ARM64 포팅 방식(어떤 ISA 모델을 썼는지, 어떤 생성기부터 옮겼는지)은 **미확인**이다. 같은 날 이슈 #1을 두 번 더 조회했으나 조회 서비스 요청 한도로 실패했다. 다른 공개 ARM64 포팅의 상태는 `logs/prep-sources.md` H에 적었다.
