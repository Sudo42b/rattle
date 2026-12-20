# 준비: 도구를 실행해 확인한 미확인 항목

날짜: 2026-12-20. 작업 공간: 2코어, 메모리 약 7.8 GiB (`free -m` total 8023).

## A. lean-sail `v10` + Lean 4.34.1로 생성 코드 빌드 (step1-lean-version 3항)

| 항목 | 값 |
|---|---|
| 입력 | `build-m`의 생성 패키지 복사본. `lakefile.toml`의 `rev = "v6"`을 `"v10"`으로, `lean-toolchain`을 `v4.34.1`로 변경 |
| Lean 4.34.1 설치 | `https://github.com/leanprover/lean4/releases/download/v4.34.1/lean-4.34.1-linux.tar.zst` |
| `lake update` | `v10` → 커밋 `e234ce9b95353e0125dcd67794c7f53135039f33` |
| lean-sail 자체 | 빌드 성공 (`Built Sail`) |
| 생성 코드 | **실패.** 101초, 오류 250개 |

파일별 오류 수: `HexBits` 101, `HexBitsSigned` 101, `DecBits` 22, `VmemTypes` 6, `AextTypes` 4, `MextInsts` 4, `CfiTypes` 2, `Classify` 2, `IsaVersion` 2, `Prelude` 2, `TypesExt` 2, `ZaamoInsts` 2.

첫 오류:

```
error: LeanRV64DExecutable/HexBits.lean:235:13: Function expected at
  false
but this term has type
  Bool
```

해당 코드 (`HexBits.lean` 233~236행): `assert false "Pattern match failure at unknown location"`.

**사실:** Sail 0.20.3이 만든 코드는 lean-sail `v10`과 맞지 않는다. `v10`과 맞는 생성 코드를 만드는 Sail 버전은 **미확인**이다 (확인 방법: Sail 소스 저장소에서 lean-sail `v10` 이후의 Lean 백엔드 변경을 찾아 그 버전으로 생성).

## B. AnTT 검사기 빌드 (step2 2.1)

| 시도 | 설정 | 결과 |
|---|---|---|
| 요구 툴체인 설치 | `antt/rust-toolchain.toml`: `nightly-2026-08-15` | 실패. `static.rust-lang.org`가 이 작업 공간의 네트워크 허용 목록에 없음 |
| 1 | 설치된 stable 1.97.0, `-j2`, 저장소의 release 프로필 | 실패, 392초. `antt-elab` 컴파일 중 `rustc`가 SIGKILL (메모리 부족). 이때 Lean 빌드가 함께 돌고 있었음 |
| 2 | 같은 설정, `-j1`, 다른 작업 없음 | 실패, 107초. 같은 위치에서 SIGKILL (메모리 부족) |
| 3 | `-j1`, `CARGO_PROFILE_RELEASE_LTO=off`, `CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16` (**저장소 release 프로필과 다름**), stable 1.97.0 | 성공, 873초. `target/release/antt`, `target/release/antt-core` 생성 |

저장소 release 프로필: `lto = "fat"`, `codegen-units = 1`, `overflow-checks = true` (`antt/Cargo.toml` 134~142행). crates.io 의존성 내려받기는 정상 동작했다.

**사실:** 저장소 설정 그대로의 AnTT release 빌드는 이 작업 공간(약 7.8 GiB)에서 `antt-elab` 단계를 넘지 못한다. 요구 nightly 툴체인도 받을 수 없다.

시도 3의 산출물은 저장소가 지정한 툴체인(nightly)과 프로필(fat LTO, codegen-units 1)로 만든 것이 아니다. `overflow-checks = true`는 바꾸지 않았다. 이 차이가 검사 결과에 영향을 주는지는 **미확인**이다 (확인 방법: 저장소 설정 그대로 빌드한 `antt`로 같은 검사를 반복해 비교. 빌드 장비 필요).

## C. AnTT로 x86 모델 검사 (step2 2.1)

| 항목 | 값 |
|---|---|
| 명령 | `x86-model/x86/antt`에서 `ANTT_HOME=/home/claude/rattle/antt ../../env.sh antt check --no-cache X86` (`x86-model/x86/antt/README.md`가 적은 명령) |
| 사용한 `antt` | 위 B 시도 3의 빌드 |
| 결과 | 종료 코드 0 |
| 출력 마지막 줄 | `1 library checked together: 459 module(s), 9942 declaration(s) admitted, 0 not, in 18.41 s` |
| 시스템 메모리 사용 최대치 | 790 MB (15초 간격 `free -m` 측정) |

캐시를 쓴 첫 실행도 같은 수(459 모듈, 9942 선언, 0 거부)로 23.36초에 끝났다.

**사실:** 이 작업 공간에서 AnTT 검사(2.1)를 실행할 수 있다. x86 AnTT 모델은 선언 9,942개가 모두 받아들여진다.

## D. 증명용 Lean 대상 생성·빌드 (step1 결과 5항)

| 항목 | 값 |
|---|---|
| 대상 | `generated_lean_rv64d` (`build-m`, 모듈 목록에 `M_insts` 포함) |
| 생성 | 종료 코드 0, 146초 |
| 빌드 | `lake update`, `lake build` → `Build completed successfully (113 jobs).` 450초, 오류 0 |
| 규모 | `LeanRV64D/` 아래 132개 파일, 158,066줄 |
| 공리 | `axiom` 선언 75개, 모두 `LeanRV64D/RiscvExtras.lean`에 있음 (sail-riscv `handwritten_support/RiscvExtras.lean`의 75개와 같은 수) |
| 계산 가능성 | 생성 파일들이 `noncomputable section`으로 시작한다 (예: `AddrChecks.lean` 11행, `Arith.lean` 15행, `BaseInsts.lean` 17행) |

**사실:** 증명용 rv64 Lean 모델은 Lean 4.29.0에서 빌드된다. 의미가 비어 있는 부분은 `RiscvExtras.lean`의 공리 75개에 모여 있다.
