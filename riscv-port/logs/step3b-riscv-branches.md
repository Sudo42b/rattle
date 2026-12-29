# 3b 조각 1b의 분기: `cond`, `switch`, `block`, `exit`

날짜: 2026-12-29. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-integers.md`.

## 결과

1a의 정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 분기가 있는 함수까지 넓어졌다. 구멍과 새 공리는 없다.

**전제 하나 추가:** `bytes_implement`는 이제 함수의 진입 주소가 4의 배수라고 가정한다. C 확장이 없으면 4의 배수가 아닌 주소로 가는 점프가 트랩이기 때문이다. 직선 코드에는 점프가 없어서 1a에서는 필요 없었다.

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | 분기의 코드 정의. 뒤에 남은 명령 수로 점프 거리를 정한다 |
| `refinement/lemmas/Jumps.antt` | `jal`과 "`bne` + `jal`"이 하는 일 |
| `refinement/lemmas/Statements.antt` | 문장과 본문의 증명. 본문이 나가는 길 세 가지(끝, `exit`, `return`)마다 이어지는 증명을 받는다 |
| `src/ending.rt`, `src/body.rt` | 코드를 끝에서부터 만드는 생성기 |
| `specs/Puts.antt`, `lemmas/Puts.antt` | 생성기의 계약과, 조각을 잇는 보조정리 |

1a에서는 `return` 뒤의 문장을 버렸다. 이제는 그 코드도 만든다. 정의가 간단해지고, 실행되지 않으므로 동작은 같다. 대신 `return` 뒤에 범위 밖 문장이 있으면 거절한다.

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test` | 통과 |
| 실행 비교: 중첩 분기가 있는 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치 |
| 비교기 확인: 생성기의 분기를 일부러 틀리게 바꾼 9가지 | 모두 실패로 잡힘 |
| 거절 확인: 반복문, 감싸는 블록이 없는 `exit`, 타입보다 큰 key, `bool`의 `switch`, 1 MiB를 넘는 점프 등 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

처음의 무작위 함수는 중첩이 드물어서, 블록을 닫지 않는 오류를 함수 400개로 잡지 못했다. 중첩 확률을 높인 뒤 1,000개로 잡았고, 20,000개 비교는 높인 뒤에 다시 한 것이다.

## 한계

1a의 한계가 그대로 남아 있다. 더해서:

- 반복문(`loop`)은 아직 거절한다.
- 모든 분기에 `jal`이 하나씩 붙는다. 가까운 곳은 분기 하나로 줄일 수 있지만 하지 않았다.
- `switch`는 key를 차례로 비교한다. 점프 표는 만들지 않는다.
