# 3b 조각 1c-2 (2): 회전

날짜: 2026-12-30. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-saturation.md`. 설계는 `specs/step3-baseline-backend.md`의 "회전의 코드".

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 `rotate_left`와 `rotate_right`까지 넓어졌다. 회전량의 타입은 왼쪽 피연산자와 달라도 된다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다.

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | 회전의 코드: `rotate` |
| `refinement/lemmas/Rotations.antt` | 두 시프트의 합이 비트로 정의된 회전과 같다 |
| `src/bits.rt` | 생성기 |

비트로 정의된 회전을 시프트로 바꾸는 보조정리 네 개는 `quick/rules/lemmas/Rotations.antt`의 것과 같다. 그 crate는 이 백엔드의 의존성이 아니라서 옮겨 적었다.

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치 |
| 비교기 확인: 회전의 코드를 일부러 틀리게 바꾼 7가지, 시드 1~6 | 모든 시드에서 실패로 잡힘 |
| 거절 확인: `bit_deposit`, 비트 세기 등 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

거절 확인에서 "회전은 거절한다"는 이제 틀린 말이라, "`bit_deposit`은 거절한다"로 바꾸었다.
