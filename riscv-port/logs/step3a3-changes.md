# 3a.3.2 이후의 변경 기록

회귀 확인은 `../scripts/step3a3_regression.py`로 했다. "승인"은 `antt check`가 받아들인 선언 수이고, 거부와 구멍은 모든 단계에서 0이다.

| 단계 | embedded 승인 | rv32im 승인 | ELF 해시 | 테스트 |
|---|---|---|---|---|
| 기준 | 606 | 196 | 7/7 | 59/59 |
| 3a.3.2 | 621 | 201 | 7/7 | 59/59 |
| 3a.3.3 | 632 | 203 | 7/7 | 안 돌림 (spec대로) |

## 3a.3.2 `Word`, `Layout`

- `Word`는 정수 타입의 폭 `size`를 받는다. `modulus`와 새 정의 `integer`(`u32` 또는 `u64`)를 `size`로 고르고, `fits_word`는 폭마다 한 절씩 증명한다.
- `Layout`은 레지스터의 폭 `size`를 받는다. `pointer_align`과 `max_atomic_size`는 `2 ^ log_bytes`이고, `log_bytes`는 2 또는 3이다. `bits32`에서는 이전과 같은 값이다.
- 아직 차례가 오지 않은 모듈과 `rv32im`은 `bits32`로 가져온다.
- 승인 수 증가: `from … use`로 모듈을 인자와 함께 가져오면 그 줄도 선언으로 센다. 새로 쓴 선언은 `integer`, `log_bytes`와 `fits_word`의 보조 정의다. 나머지 증가분이 모두 이 이유인지는 **미확인**이다.
- 회귀 스크립트의 테스트는 라이브러리만 검사한 캐시를 테스트마다 복사해서 쓴다. 테스트 수와 내용은 그대로다.

## 3a.3.3 `Calc`, `Invert`

- 두 모듈이 값의 폭을 받는다. `shr`, `shl`의 전제 `b.n < 32`는 `b.n < width integer`가 됐다. `bits32`에서는 같은 명제다.
- 폭이 정해지지 않으면 계산되지 않는 사실은 `Word`에 보조정리로 뒀다: `same_integer`, `power`, `half_below`, `to_word`, `of_word`, `from_word`. 정리의 전제는 늘지 않았다.
- 외부 모듈에서 확인: `u32`(`bits32`)는 shift 상한 32, `usize`(`bits64`)는 64로 승인된다.
