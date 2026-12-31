# 3b 조각 2c의 2단계 (2/3): `terms`가 있는 함수

날짜: 2026-12-31. 코드: `rattle/compiler/backend/codegen/riscv/`. 배경과 결정은 `specs/step3-baseline-backend.md`의 "조각 2의 설계".

## 결과

제네릭 매개변수가 없고 `generics.terms`만 있는 함수를 생성기가 받는다. 구조체 타입은 `Ty::Term`으로만 함수에 들어오므로, 다음 단계(`construct`, `extract`, 복사)에 필요한 준비다. 지역 변수, 인자, 결과는 아직 스칼라뿐이다. 구멍과 새 공리는 없다.

거절하는 것:

- 제네릭 매개변수가 있는 함수
- `terms`가 있는데 `Layouts::terms_have_values`가 false인 함수
- 타입이 `Ty::Term`인 지역 변수, 인자, 결과 (그 term이 스칼라를 가리켜도)

## 방법

- `compile`은 `&Layouts`를 하나 더 받는다. 코드가 배치에서 쓰는 것은 `terms_have_values` 하나이고, 명세에서는 `Plan.terms_have_values`다.
- `terms`가 있는 함수의 첫머리에서 MIR은 한 걸음이 아니라 두 걸음을 간다(`reserve for_frame`, `reserve for_tables`). 코드는 둘 다 따라가지 않는다. 매개변수가 없으면 타입을 컴파일할 때 모두 알기 때문에 표를 만들 필요가 없다.
- MIR의 타입 환경은 이제 빈 목록이 아니라 `instantiate`가 주는 값이다(`own_environment`, `lemmas/Trees.antt`). `terms`가 없으면 전처럼 빈 목록이다.
- `bytes_implement`의 새 전제 `is_for`는 `builds_tables f ≡ true`일 때만 요구된다. `terms`가 없는 함수의 전제는 늘지 않았다.

## 검사

| 검사 | 결과 |
|---|---|
| `riscv_backend_test`, `riscv_refinement_test`, `riscv_assembler_test` | 통과 |
| 무작위 함수 20,000개(시드 1~20)의 생성 결과를 이전 생성기의 것과 비교 | 바이트까지 같음 |
| 같은 함수를 QEMU에서 실행해 MIR 인터프리터와 비교 | 시드마다 1000번 호출, 실패 0 |
| 거절 테스트 | 값이 없는 term, 타입이 `Ty::Term`인 지역 변수(스칼라, 구조체, 배열), 매개변수 1개를 모두 거절 |
| 기존 rv32·rv64 테스트 137개, rv32 ELF 해시 7개 | 모두 통과, 해시 같음 |

무작위 함수는 넷 중 하나에 `terms`를 붙였다(`u32`, `Pair<u32>`, `[Pair<u32>; 3]`). 나머지 넷 중 셋은 `terms`가 없다. 이전 생성기의 결과에는 `terms`가 없었으므로, 바이트가 같다는 것은 두 가지를 뜻한다. `terms`가 없는 함수의 코드가 그대로이고, `terms`를 붙여도 코드가 변하지 않는다.

## 미확인

- 너무 깊거나 커서 배치가 없는 타입의 거절. 지금은 `Ty::Term`인 지역 변수를 모두 거절하므로 배치를 묻는 코드가 없다. 3/3에서 그 코드와 함께 테스트한다.
- 상류 전체 테스트(`bazel test //...`).
