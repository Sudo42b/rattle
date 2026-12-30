# 3b 조각 1c-2 (3): 비트 세기

날짜: 2026-12-30. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-rotations.md`. 설계는 `specs/step3-baseline-backend.md`의 "비트 연산의 코드: 마스크 방식".

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 `count_ones`, `leading_zeros`, `trailing_zeros`까지 넓어졌다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다.

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | 세 코드: `add_ones`, `count_leading`, `count_trailing` |
| `refinement/lemmas/Counting.antt` | 코드의 결과가 MIR의 개수와 같다 |
| `src/counting.rt` | 생성기 |

증명의 핵심은 한 단계가 자릿수의 합을 바꾸지 않는다는 보조정리(`keeps_sum`) 하나다. 밑이 `b`인 자릿수를 둘씩 더하면 밑이 `b * b`인 자릿수가 되고 합은 그대로다. 같은 보조정리를 여섯 번 쓴다.

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치. 정의되지 않은 동작이라 뺀 함수는 따로 6,956개 |
| 비교기 확인: 코드를 일부러 틀리게 바꾼 9가지, 시드 1~6 | 8가지는 모든 시드에서, `smear(32)`를 뺀 것은 시드 6개 중 5개에서 실패로 잡힘 |
| 거절 확인: `bit_deposit`, `reverse_bits` 등 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

거절 확인에서 "`leading_zeros`는 거절한다"는 이제 틀린 말이라, "`reverse_bits`는 거절한다"로 바꾸었다.
