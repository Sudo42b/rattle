# 3b 조각 1c-1: 정수 연산과 변환

날짜: 2026-12-29. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-loops.md`. 설계는 `specs/step3-baseline-backend.md`의 "정수 연산의 코드".

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 아래 연산까지 넓어졌다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다.

- 나눗셈, 나머지, 왼쪽·오른쪽 시프트 (`strict`, `wrapping`)
- `min`, `max`, NAND, `three_way`
- 부호 바꾸기, NOT, `abs` (`strict`, `wrapping`)
- `bool`의 비교와 비트 연산
- 정수와 `bool`에서 정수로 가는 변환 (`cast`, `truncating_cast`)

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | 연산과 변환의 코드: `operate_on`, `operate_alone`, `convert` |
| `refinement/lemmas/Straight.antt` | `runs_straight`: 산술 명령열을 한 번에 실행한다 |
| `refinement/lemmas/Division.antt`, `Shifts.antt` | 단어의 나눗셈과 시프트가 수의 나눗셈과 시프트와 같다 |
| `refinement/lemmas/Results.antt` | 연산마다 `t0`에 남는 단어 |
| `refinement/lemmas/Kinds.antt` | 결과의 타입이 단어에 들어간다 |
| `refinement/lemmas/Operators.antt`, `Bodies.antt` | 연산과 식의 코드가 MIR과 같다 |
| `src/statement.rt` | 생성기 |

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과. 증명 하나를 일부러 틀리게 바꾸면 실패한다 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치 |
| 비교기 확인: 새 연산의 코드를 일부러 틀리게 바꾼 12가지 | 모두 실패로 잡힘 |
| 거절 확인: 포화 덧셈, 회전, 비트 세기, 128비트로 변환, `bool`로 변환 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

비교기 확인에서 `i64`의 오른쪽 시프트를 논리 시프트로 바꾼 것은 시드 1, 2에서 잡히지 않았고, 시드 3~42에서는 40개 중 37개에서 잡혔다. 나머지 11가지는 시드 1, 2에서 잡혔다.

거절 확인에서 "나눗셈은 거절한다"와 "NOT은 거절한다"는 이제 틀린 말이라, 위의 거절 항목으로 바꾸었다.

정의되지 않은 동작(넘침, 0으로 나누기, 범위 밖 시프트, 값이 안 맞는 변환)이 있는 실행은 비교할 결과가 없어서 뺀다. 20,000개를 만드는 동안 7,947개를 뺐다.

## 한계

1a의 한계와 진입 주소가 4의 배수라는 전제가 그대로 남아 있다. 비트 연산과 비교 결과는 이미 넓혀져 있어서 일부 `narrow`는 필요 없는데, 지금은 그대로 둔다.
