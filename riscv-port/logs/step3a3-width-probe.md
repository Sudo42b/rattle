# 3a.3 폭 의존 측정

날짜: 2026-12-26. 대상: `49c6f3943`의 `rattle/embedded`. AnTT는 `step3a-rv32-baseline.md`와 같은 빌드.

## 1. `rattle/embedded` 사본의 기계적 64비트 치환

명령: `python3 riscv-port/scripts/step3a3_width_probe.py`. 치환 규칙은 스크립트에 있다. 원본은 바꾸지 않는다.

| 대상 | 승인 | 거부 |
|---|---:|---:|
| 원본 (32비트) | 606 | 0 |
| 64비트 치환 사본 | 599 | 7 |

| 거부된 선언 | 위치 (원본 기준) | 확인된 원인 |
|---|---|---|
| `shr`, `shl` | `Calc.antt` 76, 85, 118, 125행 | shift 상한이 `32`로 고정 |
| `pack`, `byte_copy` | `Encoding.antt` 43, 86행 | 4바이트로만 분해. `omega`의 반례가 `n = 4294967296` |
| `read_word` | `Storage.antt` 61행 | 읽는 바이트 수가 4와 8로 어긋남 |
| `wide` | `Storage.antt` 109행 | `read_word`에 의존해 검사되지 않음 |
| `tags` | `Index.antt` 108행 | enum 태그는 `M.u32`여야 하는데 치환이 `M.u64`로 바꿈. 치환 규칙의 잘못 |

한계: 사본은 `M.u32`를 모두 `M.u64`로 바꿨으므로, 64비트 레지스터에서 `u32` 값을 다루는 경우는 측정하지 않았다. Python 생성기(`firmware.py`, `symbolic.py`)와 `rattle/rv32im`도 측정 대상이 아니다.

## 2. 폭 매개변수

`PointerSize`를 매개변수로 받는 작은 모듈을 따로 검사했다. 선언 14개 모두 승인.

| 확인한 것 | 결과 |
|---|---|
| `mod Param (size : PointerSize) where`에서 `modulus`, 워드 정수형을 `elim size [ bits32 ↦ … \| bits64 ↦ … ]`로 정의 | 승인 |
| `fits_word`를 두 폭에 대해 절 두 개로 증명 (`grind_qf`) | 승인 |
| `Target`을 `size`와 `alignment` 매개변수로 정의. `pointer_align = 2 ^ log_bytes`, `are_powers = (log_bytes, alignment, refl, refl)` | 승인 |

`fits_word`는 `size`에 대한 절로 나눴다. 폭이 정해지지 않은 채로 `grind_qf`, `omega`가 통과하는지는 **미확인**이다.

## 스크립트 출력

```
src/Storage.antt:61:38: TypeMismatch: in `read_word`: expected type `Agree 8 loaded (number_bytes target.endianness 8 (to_bits M.u64 (pos x)) no_provenance)`
src/Storage.antt:109:12: DependsOnUnadmitted: 1 declaration that depends on `read_word`, which was rejected, was not checked: wide
src/Calc.antt:85:15: RewriteNoOccurrence: in `shr`: `rw`: no occurrence of the path's left endpoint in the goal. Write the family yourself and transport, `subst (λ x. …) (sym e) t`. The search is in w
src/Calc.antt:125:19: RewriteNoOccurrence: in `shl`: `rw`: no occurrence of the path's left endpoint in the goal. Write the family yourself and transport, `subst (λ x. …) (sym e) t`. The search is in 
src/Encoding.antt:43:20: TacticRefused: in `pack`: `omega`: the goal does not follow from what it read. All of that holds, and the goal fails, at `n` = 4294967296, `n / 256 ^ 0` = 4294967296, `n / 256
src/Encoding.antt:86:26: TacticRefused: in `byte_copy`: `omega`: the goal does not follow from what it read. All of that holds, and the goal fails, at `n` = 4294967296, `n / 256 ^ 0` = 4294967296, `n 
src/Index.antt:108:39: TypeMismatch: in `tags`: computed as far as they go, the two types differ only where one has `M.u32` (expected) and the other has `M.u64` (found)
antt-project.json: 1 library checked together: 42 module(s), 4 with errors, 599 declaration(s) admitted, 7 not, in 14.66 s
exit 1
```
