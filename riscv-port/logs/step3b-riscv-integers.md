# 3b 조각 1a: 정수 직선 코드

날짜: 2026-12-29. 코드: `rattle/compiler/backend/codegen/riscv/`. 읽는 순서는 그 폴더의 `README.md`에 있다.

## 결과

MIR 함수를 rv64 기계어로 내리는 `compile`을 만들고, 그 바이트가 MIR대로 동작함을 증명했다. 구멍과 새 공리는 없다.

| 정리 | 내용 | 위치 |
|---|---|---|
| `code_implements` | `code_of`의 명령 목록은 MIR 함수를 구현한다 | `refinement/lemmas/Theorem.antt` |
| `compile`의 계약 | 결과가 `Some bytes`면 `bytes`는 그 목록의 인코딩이다 | `src/function.rt`, `proofs/` |
| `bytes_implement` | 둘을 이은 것. 이미지의 진입점에 그 바이트가 있으면 함수를 구현한다 | `lemmas/Correct.antt` |
| `sail_follows` | Sail 모델로 만든 칩은 위 정리의 전제 `Follows`를 만족한다 | `refinement/lemmas/Sail.antt` |

`Follows`는 정렬된 접근만 허용하므로, 생성한 코드의 메모리 접근이 모두 정렬되어 있다는 것도 증명에 들어 있다.

## 받는 범위

- 제네릭이 없는 함수, 인자 8개까지, 지역 변수(인자 포함) 253개까지, 타입은 `bool`과 64비트까지의 정수
- 본문은 대입, `return`, `unreachable`. 값은 피연산자, `+ - * & | ^`(정수), 정수 비교
- 나머지는 `None`으로 거절한다

## 검사

| 검사 | 결과 |
|---|---|
| `bazel test` `riscv_backend_test`, `riscv_refinement_test` | 통과 |
| 실행 비교: 무작위 함수 20,000개 (시드 1~20, 각 1,000개), QEMU 8.2.2 `virt` | 인터프리터와 모두 일치. 보존 레지스터와 스택도 유지 |
| 비교기 확인: 코드나 기대값을 일부러 바꾼 7가지 | 모두 실패로 잡힘 |
| 거절 확인: 범위 밖 함수 11가지 (인자 9개, 지역 변수 254개, `f64`, `u128`, 포인터, 나눗셈, 단항 연산, 제네릭 등) | 모두 `None` |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

정의되지 않은 동작(strict 연산의 넘침)이 있는 무작위 함수는 비교에서 뺐다. 기대값이 없기 때문이다.

실행 비교의 어셈블리와 호출 코드는 GCC 15.2.0으로 만든다. 1단계 Lean 에뮬레이터로는 비교하지 않았다.

## 한계

- 정리의 전제: 포인터 64비트, little-endian. rv64용 `Target` 정의가 아직 없고, 함수 명세 틀은 곳곳에서 `x86_64`를 직접 쓴다.
- `compile`이 끝난다는 것은 증명하지 않았다 (`#![total(derives)]`). x86 생성기도 같다.
- 거절하는 조건에 대한 계약은 없다. x86도 같다.
- 컴파일러의 어떤 단계도 아직 이 생성기를 쓰지 않는다.
