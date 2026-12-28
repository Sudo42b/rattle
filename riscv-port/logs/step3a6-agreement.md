# 3a.6 디코더·스테퍼와 2단계 모델의 일치

날짜: 2026-12-28. 대상: `rattle/rv64im/src/Machine.antt`와 `rattle/rv64-model`.

## 결과

`rattle/rv64im/src/Sail/`에 증명했다. 공리와 구멍은 없다. `Machine.antt`의 동작은 바꾸지 않았다. 정의 23개에 `pub`만 붙였다.

| 정리 | 위치 | 내용 |
|---|---|---|
| `agrees` | `Agreement.antt` | 32비트 워드 하나의 디코드와 실행이 같다. opcode 12종과 그 밖의 opcode 전부 |
| `advance_agrees` | `Whole.antt` | fetch부터 PC 갱신까지 한 단계가 같다. 한쪽이 거부하면 다른 쪽도 거부한다 |
| `word_aligned` | `Whole.antt` | C 확장이 없는 머신(`zca = false`)에서도 같다. 다음 PC가 4의 배수일 때다. `Machine`은 다른 주소에서 fetch하지 않는다 |
| `start_fits`, `advance_fits` | `Fits.antt`, `Kept.antt` | 위 정리의 전제(레지스터와 스택 값이 폭 안에 있음)가 시작 상태에서 성립하고 단계마다 유지된다 |

## 정리에서 뺀 워드

전제 `Shared`에 적혀 있다. `Machine`과 모델이 실제로 다른 곳이다.

| 워드 | `Machine` | 모델 |
|---|---|---|
| `lpad`, `prefetch.*`, `ntl.*`, `pause` | AUIPC, ORI, ADD, FENCE로 실행 | 디코드하지 않음 |
| `fence.tso` | 거부 | 디코드하지 않음 |
| `fm`, `rs1`, `rd`가 0이 아닌 FENCE | 거부 | 실행 |
| mailbox를 읽는 LB, LWU | 거부 | 실행 |

## 고장 넣기

`Machine.antt`의 사본에 고장을 하나씩 넣고 `Whole.antt`를 검사했다. 고치지 않은 사본은 통과했고, 고장 11개는 모두 거부됐다. 사본의 `Machine.antt` 자체는 모두 오류 없이 검사된다.

`SRL` 이동량 5비트, `MULHSU` 부호, `DIVU` 0 나누기, `SRAW` 부호, `JAL` 링크, `JALR` 최하위 비트, 분기 오프셋, `LHU` 부호 확장, `STORE` 오프셋, `FENCE`의 `fm`, mailbox의 `LH`.

## 확인하지 않은 것

- 2단계 모델과 Sail의 일치는 시험으로만 확인했다. 따라서 `Machine`과 Sail 사이에 끊기지 않은 증명은 없다.
- 메모리. Sail은 메모리를 머신에 맡긴다. `Handler.antt`는 모델의 요청에 `Machine`의 함수로 답하므로, 바이트 순서나 저장 뒤 읽기의 정확성은 이 정리에서 나오지 않는다.
- 트랩의 원인. 양쪽 모두 멈춘다는 것만 비교한다.
- 인코더(`Encode.antt`)와 모델의 인코더가 같은지는 증명하지 않았다.

## 회귀

| 검사 | 결과 |
|---|---|
| `antt check --no-cache src` (`rattle/rv64im`) | 43개 모듈, 631개 승인, 거부 0 |
| `antt check --no-cache src` (`rattle/rv64-model`) | 13개 모듈, 128개 승인, 거부 0 |
| rv64 통합 테스트 | 78/78 |
| rv32 통합 테스트 | 59/59 |
| rv32 예제 ELF 해시 | 7개 모두 같음 |

QEMU 8.2.2로 실행했다. 이 장비의 기본 `PATH`에 있는 6.2.0은 `zawrs` 속성을 몰라 시작하지 못한다.
