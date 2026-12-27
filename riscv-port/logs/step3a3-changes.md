# 3a.3.2 이후의 변경 기록

회귀 확인은 `../scripts/step3a3_regression.py`로 했다. "승인"은 `antt check`가 받아들인 선언 수이고, 거부와 구멍은 모든 단계에서 0이다.

| 단계 | embedded 승인 | rv32im 승인 | ELF 해시 | 테스트 |
|---|---|---|---|---|
| 기준 | 606 | 196 | 7/7 | 59/59 |
| 3a.3.2 | 621 | 201 | 7/7 | 59/59 |
| 3a.3.3 | 632 | 203 | 7/7 | 안 돌림 (spec대로) |
| 3a.3.4 | 644 | 213 | 7/7 | 안 돌림 (spec대로) |
| 3a.3.5 | 653 | 213 | 7/7 | 59/59 |
| 3a.3.6 | 658 | 213 | 7/7 | 안 돌림 (spec대로) |
| 3a.3.7 | 660 | 213 | 7/7 | 안 돌림 (spec대로) |
| 3a.3.8 | 710 | 213 | 7/7 | 59/59 |
| 3a.3.9 | 720 | 213 | 7/7 | 59/59 |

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

## 3a.3.4 `Encoding`, `Packing`, `Half`, `Byte`

- `Encoding`은 레지스터의 폭만 받는다. `Encoded`는 `u32`와 `usize`가 함께 쓴다.
- 바이트 분해(`digits_sum`, `Packed`, `pack`, `copy_pack`, `unpack`, `byte_copy`)는 새 모듈 `Packing (value size)`으로 옮겼다. 4바이트 또는 8바이트로 나눈다.
- `pack`과 `byte_copy`는 값이 값의 폭에 맞는다는 전제 `n < Value.modulus`를 받는다. 레지스터가 값보다 넓으면 이 전제 없이는 거짓이기 때문이다. `rv32im`에서는 두 폭이 같으므로 `Exit.pack`, `Exit.byte_copy`가 `a.fits`를 넘기고, 두 정의의 타입은 이전과 같다. 약해진 정리는 없다.
- (값, 레지스터) = (32, 32), (32, 64), (64, 64)에서 승인된다.

## 3a.3.5 `Storage`와 그 위

- `Storage`, `Aggregates`, `Index`, `Trace`, `Loop`, `Main`, `Calls`, `AggregateCalls`가 `(register : PointerSize) (alignment : ℕ)`를 받는다. `rv32im`은 `bits32 4`로 가져온다.
- `u32` 셀 `wide`는 폭과 상관없이 4바이트다. 새 셀 `usize`와 포인터 셀은 레지스터의 바이트 수를 쓴다. `Kind`에 `usize_slot`을 더했다. rv32 생성기는 아직 이 셀을 쓰지 않는다.
- 새 정리: `cast_usize`(임의의 정수에서 `usize`로), `agree_eight`(8바이트 비교). `cast_wide`의 명제는 그대로다.
- `Index.tags`는 variant 번호를 계속 `M.u32`로 둔다. 앞선 시험에서 `tags`가 거부된 것은 이 값까지 `u64`로 바꿨기 때문이다.
- `Plan`: `u64` 배치에 `scalar_shape 7`을 주고, `u16`에서 `usize`로의 cast를 `size_widen`으로 구분한다. 생성기는 `from_half`와 `size_widen`을 같은 분기에서 처리하므로 rv32 결과는 같다.
- `Main`의 입력은 폭과 상관없이 `u32`다.

## 3a.3.6 `Codegen`, `Emitter`, `Scalar`, `Addressed`

- `Ops`에 `register : PointerSize`를 더했다. 슬롯 하나는 레지스터 하나이고, `Scalar`의 `bytes`와 `whole`이 크기와 읽는 타입을 정한다.
- 함께 바뀐 한도: 슬롯 채움, 값의 정렬, enum 태그 크기, switch 키, 값 하나를 저장하는 폭. `bits32`에서는 모두 이전과 같은 수다.
- 오류 문구 하나가 바뀌었다: "value requires alignment greater than four"가 "... greater than one word"로. 이 문구를 확인하는 테스트는 없다.
- 프레임과 오프셋의 한도(2041, 2048)는 명령의 즉시값에서 온 것이라 그대로 뒀다.

## 3a.3.7 `Elf`, `firmware.py`, `symbolic.py`

- `Elf.payload64`와 `firmware.elf64`를 더했다. `Target.bits`가 형식을 고르고 기본값은 32다. ELF32 쪽은 그대로다.
- 확인: `../scripts/step3a3_elf_check.py`. 정상 파일은 두 형식 모두 받는다. 헤더 바이트를 하나씩 바꾸면 ELF32는 96개 중 65개, ELF64는 128개 중 97개를 거부한다. 나머지는 두 형식 모두 파서가 보지 않는 위치(ident 7 이후, 섹션 표의 위치와 개수, 채움)다. 잘린 파일과 다른 machine도 거부한다. readelf와 objcopy도 같은 내용으로 읽는다.
- `symbolic.py`: 산술 범위와 shift 상한은 값의 종류로, 포인터의 크기와 비교는 `Walk.register`로 정한다.
- 64비트 `usize` 지역 변수는 명시적으로 거부한다. 그 증명 문장은 검사할 백엔드가 없어 만들지 않았다.
- `WORDS` 측정: `../scripts/step3a3_words_measure.py 300 3`. 생성기의 `calculate`가 고른 규칙으로 연산 2100개를 검사했다. 2^32는 1.32초(1.25~1.34), 235 MiB. 2^64는 1.34초(1.33~1.36), 256 MiB.

## 3a.3.8 `Widths`

- 폭을 받는 라이브러리 모듈을 `bits32`와 `bits64`로 구체화하고, 백엔드가 기대는 사실을 정리로 적었다: shift 상한, NOT, 바이트 분해, 셀과 포인터의 크기, `u32`와 `usize` 사이의 cast, 2^32 이상의 포인터, 스택 슬롯의 위치.
- 캐시 없이 `antt check`: 종료 코드 0, 710개 승인, 거부 0, 구멍 0.
- 검사가 틀린 값을 거르는지 확인: 네 정리(`u32_shift`, `u32_copy`, `u32_size`, `slot64`)의 수를 틀리게 바꾼 사본에서 네 개 모두 `TypeMismatch`로 거부됐다.
- `Words`, `Main`, `Trace`의 남은 `bits32`는 프로그램 입력과 `u32` 값의 폭이라 레지스터와 상관없다.
- 코드 생성은 슬롯 접근만 확인했다. 함수 전체를 64비트로 생성하는 것은 RV64 백엔드가 있어야 하므로 **미확인**이다 (3a.4).

## 3a.3.9 호출 규약

- 결정 (2026-12-26, 사용자): RISC-V 표준 호출 규약. 64비트 레지스터의 `u32`는 32비트에서 부호 확장한다.
- `Encoded m`은 레지스터의 값이 `m`이라는 뜻이고 그대로다. 값 `n`의 레지스터 식은 `Encoded (held n)`이다. `held`는 (값, 레지스터) = (32, 64)에서만 부호 확장이고, 다른 폭에서는 `n`으로 계산된다. 그래서 `rv32im`의 명제는 그대로다.
- 새 정리: `held_fits`, `held_low`(하위 비트가 원래 값), `held_small`(2^31 미만이면 원래 값과 같음). `u8`과 `u16`은 `held_small`에 해당하므로 `Byte`, `Half`는 바꾸지 않았다.
- `pack`은 부호 확장된 값에서 4바이트를 꺼내고, `unpack`은 읽은 4바이트를 부호 확장한다. RV64의 `LW`가 이 식을 내는 것은 3a.4.2에서 증명했다 (`rattle/rv64im/src/Tests.antt`의 `word_is_held`).
