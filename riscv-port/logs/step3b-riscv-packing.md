# 3b 조각 1c-2 (5): `bit_extract`와 `bit_deposit`

날짜: 2026-12-30. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-reversals.md`. 설계는 `specs/step3-baseline-backend.md`의 "비트 연산의 코드: 마스크 방식".

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 `bit_extract`와 `bit_deposit`까지 넓어졌다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다.

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | 두 코드: `extract`, `deposit` |
| `refinement/lemmas/Ranks.antt` | 수의 증명: 홀짝, 0의 개수의 자리, 한 번의 이동 |
| `refinement/lemmas/Packing.antt` | 코드의 결과가 MIR의 정의와 같다 |
| `refinement/lemmas/Runs.antt` | 문장이 쓰는 레지스터에 `t5`, `t6`, `a1`, `a2`를 더했다 |
| `src/packing.rt` | 생성기 |

증명의 핵심은 비트가 움직이는 동안에도 읽는 자리의 값이 그대로라는 것이다. 비트가 `r`칸 내려가면 아래의 0도 많아야 `r`개 줄고, `r`은 이미 처리한 낮은 자리의 값이라 남은 자리는 바뀌지 않는다(`same_digit`).

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치. 정의되지 않은 동작이라 뺀 함수는 따로 6,238개 |
| 비교기 확인: 코드를 일부러 틀리게 바꾼 9가지, 시드 1~6 | 모두 실패로 잡힘. 6가지는 모든 시드에서, 32칸 이동을 뺀 두 가지는 6개 중 4개, `bit_extract`의 `narrow`를 뺀 것은 6개 중 2개에서 잡힘 |
| 거절 확인: `carryless_mul` 등 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

- 열 번째로 바꾼 것(0을 한 칸 올리는 `slli t3, t3, 1`을 뺌)은 잡히지 않았다. 마스크가 1인 자리에서는 그 자리까지의 0과 그 아래의 0의 개수가 같아서, 빼도 결과가 같은 것으로 본다. 이 등가성은 손으로 따진 것이고 증명하지 않았다. 증명이 모든 자리를 다루기 쉽도록 명령은 남겼다.
- 거절 확인에서 "`bit_deposit`은 거절한다"는 이제 틀린 말이라, "`carryless_mul`은 거절한다"로 바꾸었다.
