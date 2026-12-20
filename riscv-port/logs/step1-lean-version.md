# 1.7 Lean 버전 확인

## 시도

`build-m`에서 만든 모델 패키지(`Lean_RV64D_executable`)를 복사하고, `lean-toolchain`만 바꿔 `lake build`를 실행했다. lean-sail 의존성은 생성된 `lakefile.toml`대로 `v6`이다.

| Lean | 결과 | 첫 오류 |
|---|---|---|
| 4.29.0 (생성 기본값) | 성공 | 없음 (`step1-build.md`, `step1-run-m.md`) |
| 4.33.1 (x86-model 버전, `Lake version 5.0.0-src+819816b`) | 실패, 8초 | `Sail/ArchSemSequential.lean:87:21: failed to synthesize instance of type class Decidable (0 < choice)` |
| 4.35.0 (`antt/mathlib` 번역기 요구 버전) | 실패 | 같은 위치, 같은 오류 |

실패 위치는 생성 코드가 아니라 lean-sail 패키지(`v6`)의 `ArchSemSequential.lean` 87행이다.

```
| .inr choice => if h : (0 : Nat) < choice then pure (⟨0, h⟩ : Fin choice) else throw .Unreachable)
```

## lean-sail 태그별 Lean 버전

`git show <tag>:lean-toolchain` 결과 (`https://github.com/rems-project/lean-sail`):

| 태그 | 커밋 | 날짜 | Lean |
|---|---|---|---|
| v6 | `c816ea7a` | 2026-09-18 | 4.29.0 |
| v7 | `01bb54c7` | 2026-10-09 | 4.29.0 |
| v8 | `1e5b216b` | 2026-10-27 | 4.29.0 |
| v9 | `aa167111` | 2026-11-06 | 4.29.0 |
| v10 | `e4745c82` | 2026-11-09 | 4.34.1 |

## 사실로 확인된 것

1. 이 모델은 lean-sail `v6`와 함께 Lean 4.29.0에서만 빌드가 확인됐다.
2. 4.33.1, 4.35.0에서는 lean-sail `v6` 자체가 빌드되지 않는다.
3. 4.29.0이 아닌 Lean을 쓰는 lean-sail 태그는 `v10`(4.34.1) 하나다. `v10`과 이 생성 코드가 맞는지, 4.33.1이나 4.35.0에서 빌드되는지는 **미확인**이다 (확인 방법: Lean 4.34.1 설치 후 `rev = "v10"`으로 바꿔 빌드).

## 2단계에 주는 영향

x86-model(4.33.1), AnTT 번역기(4.35.0), sail rv64 모델(4.29.0)의 Lean 버전이 모두 다르다. 같은 Lean 프로젝트에 넣거나 번역기에 넣으려면 먼저 버전을 맞춰야 한다.
