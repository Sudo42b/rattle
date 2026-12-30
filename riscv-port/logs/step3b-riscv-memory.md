# 3b 조각 2b: `deref`를 거친 스칼라의 적재와 저장

날짜: 2026-12-30. 코드: `rattle/compiler/backend/codegen/riscv/`. 앞 조각은 `step3b-riscv-pointers.md`. 설계는 `specs/step3-baseline-backend.md`의 "조각 2의 설계".

## 결과

포인터가 가리키는 스칼라의 `load`와 `store`를 생성하고 증명했다. `bool`, 64비트 이하 정수, 포인터를 명령 하나로 옮긴다. 구멍과 새 공리는 없다. `projection`이 붙은 자리(`further`, 필드, 원소, `unaligned`)는 거절한다.

| 파일 | 내용 |
|---|---|
| `refinement/specs/Code.antt` | `code_load`, `code_store`, 타입의 정렬 `Shapes` |
| `refinement/lemmas/Contents.antt` | 메모리의 바이트와 스칼라 값의 관계 |
| `refinement/lemmas/Accesses.antt` | MIR이 먼저 한 접근이 코드의 접근을 허용한다. 저장은 프레임의 집을 바꾸지 않는다 |
| `refinement/lemmas/Theorem.antt` | MIR이 먼저 움직이는 자리가 반복문 머리, 적재, 저장 세 가지가 되었다 |
| `lemmas/Unread.antt` | 메모리에 접근하지 않는 코드는 정렬과 무관하다 |
| `src/statement.rt`, `src/body.rt` | 생성기 |

앞서 커밋 `a7470d73a`에서 불변식이 MIR 메모리의 변화를 담도록 바꾸었다. 그 커밋은 생성하는 코드를 바꾸지 않았다.

## 정리의 전제

- `bytes_implement`에 전제 `aligns`가 생겼다. 본문에 `load`나 `store`가 있으면 대상의 포인터 정렬이 8이고 정수의 최대 정렬이 8 이상이어야 한다(`AlignsNaturally`). LP64가 그렇다. 정렬이 더 작은 대상에서는 MIR이 허용한 접근이 rv64에서 트랩을 낼 수 있어서 필요하다.
- 메모리에 접근하지 않는 함수의 전제는 전과 같다. 이 함수들에 대한 정리는 약해지지 않았다.
- `code_implements`는 `Plan`의 정렬 정보가 맞다는 전제 `AreSound`를 받는다. x86의 정리에도 같은 이름의 전제가 있다. `bytes_implement`는 위 전제에서 이를 증명한다.
- 처음 설계는 `Layouts`를 쓰는 것이었다. `Layouts`의 계약이 `program.target ≡ x86_64`를 요구해서 바꾸었다.

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과. 보조정리 하나를 일부러 깨면 `riscv_backend_test`가 실패한다 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt`. 함수마다 인자 0~3개가 16바이트 메모리의 정렬된 자리를 가리키고, 서로 겹칠 수 있다. 결과와 호출 뒤의 메모리를 비교한다 | 인터프리터와 모두 일치. 정의되지 않은 동작이라 뺀 함수는 따로 3,938개 |
| 비교기 확인: 코드를 일부러 틀리게 바꾼 11가지(폭, 부호 확장, 주소, 레지스터), 시드 1~6 | 모두 모든 시드에서 잡힘 |
| 거절 확인: 128비트 정수, 부동소수점, `unit`, `further`, `unaligned`, `address_of`, 없는 지역 변수 | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

- 메모리를 가리키는 포인터는 적재와 저장에만 쓴다. 주소가 인터프리터와 QEMU에서 달라, 결과로 내면 비교할 수 없다. 이 경로는 증명으로만 확인했다.
- 비교기는 메모리 앞뒤 16바이트가 그대로인지도 본다.

## 미확인

- 1단계 Lean 에뮬레이터와의 비교.
- 상류 전체 테스트(`bazel test //...`, `//compiler:proved`).
- 구조체의 배치를 rv64에서 어떻게 구할지. 2c에서 정한다.
