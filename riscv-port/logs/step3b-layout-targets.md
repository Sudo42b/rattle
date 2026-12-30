# 3b 조각 2c 준비: `Layouts`의 계약에서 `x86_64`를 일반화

날짜: 2026-12-30. 코드: `rattle/compiler/backend/abi/layout/`. 배경은 `specs/step3-baseline-backend.md`의 "조각 2의 설계".

## 결과

`Layouts`의 계약 6곳이 요구하던 `program.target ≡ x86_64`를 `LaysOutLikeX86_64 program.target`으로 바꾸었다. 새 전제는 옛 전제보다 약하므로 계약은 강해졌다. 실행되는 코드는 바꾸지 않았다. 구멍과 새 공리는 없다.

타입의 배치는 `Target`의 필드 12개 가운데 네 개만 읽는다. 새 전제는 이 네 값만 묻는다.

| 필드 | 값 |
|---|---|
| `pointer_size` | `bits64` |
| `pointer_align` | 8 |
| `int_max_align` | 16 |
| `endianness` | `little_endian` |

그래서 원자 연산, 시스템 호출, 스레드, 페이지 크기가 `x86_64`와 다른 대상에도 계약이 성립한다. LP64인 rv64가 여기에 든다.

## 방법

- `usable/src/Targets.antt`의 `is_spelled_out`이 "대상은 자기 자신에 위 네 값을 적어 넣은 것과 같다"를 한 번 증명한다. 배치 함수는 그 오른쪽에서 `x86_64`일 때와 같은 값으로 계산된다. 그래서 증명에 나오는 `x86_64`는 대부분 그대로 두었다.
- 옛 전제를 가진 호출부는 `x86_64_lays_out`으로 새 전제를 만든다. 다른 crate에서는 파일 9개가 바뀌었다.
- `Target`의 정의(`logic/semantics`)는 바꾸지 않았다.

## 검사

| 검사 | 결과 |
|---|---|
| `x86_64`와 다른 대상(스레드와 메모리 매핑이 없고 `fetch`가 한 명령)이 새 전제를 만족하는지 임시 파일로 증명 | 통과 |
| `//compiler:proved`와 `usable_test`, `runtime_test` (테스트 361개, 33분) | 모두 통과 |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

`compiler/backend/codegen/common/refinement/tests/lemmas/Witnesses/Inputs.antt`는 테스트 crate의 보조정리다. 넘기던 전제 `refl`을 `x86_64_lays_out refl`로 바꾸었을 뿐, 테스트가 확인하는 내용은 같다.

## 미확인

- `int_max_align`이 16이 아니거나 big endian인 대상. 지금 계약의 밖이다.
- 상류 전체 테스트(`bazel test //...`).
