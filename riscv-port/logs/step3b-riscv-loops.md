# 3b 조각 1b의 반복문: `loop`

날짜: 2026-12-29. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-branches.md`. 이것으로 조각 1b가 끝났다.

## 결과

정리 네 개(`code_implements`, `compile`의 계약, `bytes_implement`, `sail_follows`)가 반복문이 있는 함수까지 넓어졌다. 구멍과 새 공리는 없고, 정리의 전제도 늘지 않았다.

끝나지 않는 반복문도 포함된다. 정리는 MIR이 영원히 돌면 코드도 영원히 돌고, 그 반대도 그렇다고 말한다(`Simulation`의 `BothMoved`).

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | `loop`의 코드와 `back_by` |
| `refinement/lemmas/Places.antt` | 함수 안의 자리 `At`, 반복문 머리 `IsHead` |
| `refinement/lemmas/Runs.antt` | `HasRest`: 코드 조각이 함수 끝에서 얼마나 떨어져 있는지까지 기억한다. `RunsOn`: 명령을 하나 이상 실행한다 |
| `refinement/lemmas/Statements.antt` | `ways_on`: 자리에서 그 뒤의 증명을 만든다. `runs_again`: 머리에서 한 번 더 돈다 |
| `refinement/lemmas/Theorem.antt` | 불변식: 함수의 시작 또는 반복문 머리 |
| `src/ending.rt`, `src/body.rt` | `inside_loop`, `emit_jump_back`, `Statement::Loop` |

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test` | 통과 |
| 실행 비교: 중첩 분기와 반복문이 있는 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치 |
| 비교기 확인: 반복문 코드를 일부러 틀리게 바꾼 6가지 | 모두 실패로 잡힘 |
| 거절 확인: 본문이 1 MiB를 넘는 반복문, 감싸는 블록이 없는 반복문에서 나가기, 라벨 등 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

거절 확인에서 "반복문은 거절한다"는 항목은 이제 틀린 말이라 라벨로 바꾸었다.

무작위 반복문은 0~4번 돈다. 끝나지 않는 함수는 비교할 결과가 없어서 만들지 않는다. 그 경우는 증명으로만 확인했다.

## 한계

1a의 한계와 진입 주소가 4의 배수라는 전제가 그대로 남아 있다. 더해서, 반복문이 깊이 중첩되면 `compile`이 안쪽 코드를 깊이만큼 다시 복사한다.
