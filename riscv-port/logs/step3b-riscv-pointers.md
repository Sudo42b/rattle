# 3b 조각 2a: 포인터 값

날짜: 2026-12-30. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-carryless.md`. 설계는 `specs/step3-baseline-backend.md`의 "조각 2의 설계".

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 `raw_pointer`와 `non_null`인 지역 변수, 인자, 결과, 상수까지 넓어졌다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다. 포인터를 거친 메모리 접근은 2b부터다.

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | `Scalar`의 갈래 `a_pointer`. 연산과 변환은 `Never` |
| `refinement/lemmas/Values.antt` | 값의 술어 `IsA`가 포인터의 출처에 대한 조건 `Public`을 받는다 |
| `refinement/lemmas/Encodings.antt` | 포인터의 바이트와 레지스터의 값, 인자로 받은 포인터는 공개되어 있다 |
| 나머지 `refinement/lemmas/` | `Public`을 전달한다 |
| `src/statement.rt`, `src/body.rt` | 생성기 |

## 증명이 잡은 결함

포인터에서 정수로 가는 `cast`를 생성기가 `bool`의 변환처럼 받아들였다. 명세는 이 코드를 `Never`로 둔다. `statement-convert-returns`가 증명되지 않아 드러났고, 생성기가 거절하도록 고쳤다.

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt`. 지역 변수의 약 5분의 1이 포인터 | 인터프리터와 모두 일치. 정의되지 않은 동작이라 뺀 함수는 따로 5,167개 |
| 비교기 확인: 코드를 일부러 틀리게 바꾼 4가지, 시드 1~6 | 모두 모든 시드에서 잡힘. 상수를 자른 2가지는 실행 결과가 달라서, 거절할 것을 받아들인 2가지는 거절 확인에서 잡힘 |
| 거절 확인: 포인터의 비교, NOT, 정수와의 변환, `switch` | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

- 거절 확인에서 "`non_null` 지역 변수는 거절한다"는 이제 틀린 말이라, "받아들인다"로 바꾸었다.
- MIR에는 `non_null` 상수가 없다(`constant_value`가 `none`). 인터프리터의 시작 함수에도 `non_null` 인자를 줄 수 없다. 그래서 비교기는 `f`를 감싸는 함수를 만들고, 그 함수가 메모리를 거쳐 `raw_pointer`를 `non_null`로 바꾸어 넘긴다.
- 첫 실행 비교의 "모두 일치"는 앞 조각의 결과 파일을 읽은 것이라 버렸다. 그때 비교기는 시작하자마자 `InvalidConstant`로 끝나고 있었다. 위의 수는 결과 폴더를 비우고 다시 잰 것이다.
- 비교기의 포인터는 아무 블록도 가리키지 않는 주소다. 실제 블록을 가리키는 포인터는 2b에서 확인한다.
