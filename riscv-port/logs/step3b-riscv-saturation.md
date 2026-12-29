# 3b 조각 1c-2 (1): 포화 연산과 포화 변환

날짜: 2026-12-30. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-operators.md`. 설계는 `specs/step3-baseline-backend.md`의 "포화 연산의 코드".

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 아래까지 넓어졌다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다.

- 포화 덧셈, 뺄셈, 곱셈, 나눗셈, 나머지, `abs`
- 정수에서 정수로 가는 포화 변환 (`saturating_cast`)

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | 두 단어 결과(`add_exactly` 등)와 `clamp`의 코드 |
| `refinement/lemmas/Saturation.antt` | 두 단어가 정확한 결과를 나타낸다는 수의 성질 |
| `refinement/lemmas/Saturated.antt` | 명령열을 실행하면 `t0`에 포화된 값의 단어가 남는다 |
| `refinement/lemmas/Operators.antt`, `Kinds.antt`, `Bodies.antt` | 연산과 식의 코드가 MIR과 같다 |
| `src/saturation.rt`, `src/statement.rt` | 생성기 |

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치 |
| 비교기 확인: `saturation.rt`를 일부러 틀리게 바꾼 10가지, 시드 1~6 | 모두 실패로 잡힘 |
| 거절 확인: 포화 시프트, `bool`로 가거나 `bool`에서 오는 포화 변환, 회전, 비트 세기, 128비트로 변환 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

비교기 확인에서 여덟 가지는 여섯 시드 모두에서 잡혔다. 덧셈의 올림을 부호 있는 비교로 바꾼 것은 5개, 나눗셈의 부호를 피연산자만으로 정한 것은 2개 시드에서 잡혔다.

거절 확인에서 "포화 덧셈은 거절한다"는 이제 틀린 말이라, "포화 시프트는 거절한다"로 바꾸었다. 시프트의 포화 모드는 지금도 코드가 없다.

`bool`에서 정수로 가는 포화 변환은 MIR과 인터프리터 모두 뜻을 주지 않는다. 처음에는 생성기가 이것을 받아들였고, 뜻이 없는 입력이라서 증명도 내용 없이 통과했다. 실행 비교에 넣고서야 드러나서, 생성기가 거절하도록 고쳤다.

정의되지 않은 동작이 있는 실행은 비교할 결과가 없어서 뺀다. 20,000개를 만드는 동안 7,849개를 뺐다.

## 한계

1a의 한계와 진입 주소가 4의 배수라는 전제가 그대로 남아 있다. 8~32비트 타입은 한 단어로도 정확한 결과가 나오므로 코드가 더 짧아질 수 있는데, 지금은 64비트와 같은 코드를 쓴다.
