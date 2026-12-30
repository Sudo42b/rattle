# 3b 조각 1c-2 (4): 바이트·비트 뒤집기

날짜: 2026-12-30. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-counts.md`. 설계는 `specs/step3-baseline-backend.md`의 "비트 연산의 코드: 마스크 방식".

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 `swap_bytes`와 `reverse_bits`까지 넓어졌다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다.

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | 두 코드: `swap_bytes_of_word`, `reverse_word`, 타입의 몫을 내리는 `take_top` |
| `refinement/lemmas/Reversing.antt` | 코드의 결과가 비트로 정의된 뒤집기와 같다 |
| `src/reversing.rt` | 생성기 |

증명은 자리마다 "이 비트는 어디에서 왔는가"를 따진다. 한 번의 맞바꾸기는 일반 보조정리로 증명하고, 여러 번 겹친 결과는 64자리를 모두 계산해 확인한다.

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치. 정의되지 않은 동작이라 뺀 함수는 따로 6,990개 |
| 비교기 확인: 코드를 일부러 틀리게 바꾼 8가지, 시드 1~6 | 모든 시드에서 실패로 잡힘 |
| 거절 확인: `bit_deposit`, 정수의 `is_nan` 등 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

거절 확인에서 "`reverse_bits`는 거절한다"는 이제 틀린 말이라, "정수의 `is_nan`은 거절한다"로 바꾸었다.
