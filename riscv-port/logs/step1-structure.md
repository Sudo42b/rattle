# 1.5 생성 코드 구조 조사

대상: sail-riscv `92079109706b802ead111cbe0be173f7917d5faa`에서 Sail 0.20.3으로 만든 `build/model/Lean_RV64D_executable/`.
경로 앞의 `G/`는 `Lean_RV64D_executable/LeanRV64DExecutable/`, `S/`는 lean-sail 패키지(`.lake/packages/Sail/Sail/`)다.

## 패키지

| 항목 | 값 | 근거 |
|---|---|---|
| 생성 모듈 수 | 130개 `.lean` 파일, 156,233줄, 16 MB | `ls`, `wc -l`, `du -sh` |
| Lean 버전 | `leanprover/lean4:v4.29.0` | 생성된 `lean-toolchain` |
| 의존 패키지 | `Sail`, `git = "https://github.com/rems-project/lean-sail"`, `rev = "v6"` | 생성된 `lakefile.toml` |
| `v6` 태그 객체 (커밋은 `c816ea7ad03cce98d51acee252540fd4215fede8`) | `9339819b05c539edf6fcf8f05829239759550ecb` | `lake update` 출력 |
| 빌드 옵션 | `moreLeanArgs = ["--tstack=400000"]`, `moreLeancArgs = ["-fbracket-depth=500"]` | 생성된 `lakefile.toml` |

## 효과(monad)

| 항목 | 내용 | 근거 |
|---|---|---|
| 명령어 monad | `abbrev SailM := PreSailM exception` | `G/Defs.lean` 1910행 |
| `PreSailM` | `FreeM ((Except (Sail.Error userError) InstructionEffect) ⊕ FinChoice)` | `S/ArchSem.lean` 198~199행 |
| `FreeM` | 생성자 `pure (a : α)`, `impure (call : Eff) (cont : Effect.ret call → FreeM Eff α)` | `S/ArchSem.lean` 131~134행 |
| `InstructionEffect` | `regRead`, `regWrite`, `memRead`, `memWrite`, `memWriteAnnounce`, `barrier`, `cacheOp`, `tlbOp`, `clockCycle`, `getCycleCount`, `translationStart`, `translationEnd`, `archException`, `returnException`, `printMessage` | `S/ArchSem.lean` 157~172행 |
| 비결정 선택 | `FinChoice := Nat`, 답의 타입은 `Fin n`. `choose_fin` | `S/ArchSem.lean` 117~118행, 246행 |
| 레지스터 접근 | `readReg`, `writeReg`는 효과(`regRead`, `regWrite`)다 | `S/ArchSem.lean` 282~290행 |
| 메모리 접근 | `sail_mem_read`, `sail_mem_write` | `S/ArchSem.lean` 308행, 326행 |
| 아키텍처 인스턴스 | `Arch` 인스턴스에서 `register := Register`, `register_type := RegisterType`, `barrier := barrier_kind`, `tlbi`, `cache_op`, `exn` 등은 `Unit` | `G/Defs.lean` 1883~1907행 |
| 레지스터 타입 | `inductive Register` (1393행), `abbrev RegisterType : Register → Type` (1604행). 1393~1604행 사이에 `  | `로 시작하는 줄 207개 | `G/Defs.lean`, `awk` 집계 |

## 실행 경로

| 함수 | 위치 |
|---|---|
| `fetch : Unit → SailM FetchResult` | `G/Fetch.lean` 232행 |
| `ext_decode : BitVec 32 → SailM instruction` | `G/DecodeExt.lean` 203행 |
| `ext_decode_compressed : BitVec 16 → SailM instruction` | `G/DecodeExt.lean` 200행 |
| `encdec_backwards : BitVec 32 → SailM instruction` (디코드 방향) | `G/InstsEnd.lean` 235행 |
| `encdec_forwards : instruction → SailM (BitVec 32)` (인코드 방향) | `G/PlatformConfig.lean` 3693행 |
| `execute : instruction → SailM ExecutionResult` | `G/InstsEnd.lean` 28344행 |
| `try_step`, `loop` | `G/Step.lean` 453행, 533행 |
| `mem_read` | `G/Mem.lean` 492행 |
| `read_ram`, `write_ram` (내부에서 `sail_mem_read` 호출) | `G/PhysMemInterface.lean` 327행, 288행, 345행 |
| 에뮬레이터 초기 상태 `SequentialState` | sail-riscv `lean_emulator/LeanRiscv.lean` 296행 |

## 구현되지 않은 부분 (중요)

손으로 쓴 지원 파일이 일부 함수를 비워 둔다.

| 사실 | 근거 |
|---|---|
| executable 판에서 72개 함수가 `panic "TODO: ..."`다. 부동소수점 연산 전부(`riscv_f16/f32/f64` 사칙연산, FMA, sqrt, 변환, 비교, 반올림)와 `load_reservation`, `match_reservation`(LR/SC 예약), `plat_term_write`, `plat_term_read`, `get_16_random_bits`가 포함된다 | sail-riscv `handwritten_support/RiscvExtrasExecutable.lean` 31~112행 (`92079109`과 HEAD `63268e3e` 모두 72개) |
| 증명용 판에서는 같은 함수들이 `axiom`이다 (예: `load_reservation` 35행, `riscv_f64Add` 54행) | `handwritten_support/RiscvExtras.lean` |
| 증명용 판은 `encdec_forwards`, `encdec_backwards` 등 인코딩 함수를 `noncomputable`로 생성한다 | `model/CMakeLists.txt`의 `lean_sail_default` (`--lean-noncomputable-function encdec_forwards` 등) |

따라서 이 Lean 모델로는 F·D 확장의 연산 결과와 LR/SC를 실행할 수 없고, 증명에서는 이들이 내용 없는 공리다. x86 모델에는 부동소수점 연산이 있고, Rattle 백엔드는 이를 `RattleIeee`와 연결한다 (`rattle/compiler/backend/refinement/model/README.md`의 `floats` 항목).
