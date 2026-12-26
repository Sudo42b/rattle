# 3a.3.1 폭 의존 줄의 분류

날짜: 2026-12-26. 대상: `855bd80ea`의 `rattle/embedded`와 `rattle/rv32im`. 행 번호도 이 커밋 기준이다.

## 분류 기준

| 분류 | 뜻 | rv64에서 |
|---|---|---|
| 워드 | 레지스터, 슬롯, 포인터, `usize`의 폭 | 바뀜 |
| u32 | MIR `u32` 타입의 값이나 크기 | 그대로 |
| 겸용 | 지금 한 줄이 위 둘을 모두 맡음 | 둘로 나눠야 함 |
| 무관 | 명령어 길이, funct3/funct7, 정렬 인자, 힌트 번호 등 | 그대로 |

`겸용`은 spec의 세 분류에 없던 것이다. 한쪽으로 정하면 다른 쪽이 틀리는 줄이 있어서 추가했다.

| 범위 | 워드 | u32 | 겸용 | 무관 | 합계 |
|---|---:|---:|---:|---:|---:|
| `embedded` | 42 | 39 | 34 | 8 | 123 |
| `rv32im` | 42 | 11 | 0 | 86 | 139 |

`rv32im`의 `워드` 줄은 `bits32` 전용 코드다. 3a.3에서 바꿀 대상이라는 뜻이 아니다.

## 찾은 방법과 범위

- 검색식과 대조: `python3 riscv-port/scripts/step3a3_classification_check.py`. `4`, `u32`에 더해 `32`, `4294967296`, `2147483648`, `bits32`를 찾는다.
- 검색식에 걸리지 않지만 폭을 전제하는 줄(33개)은 코드를 읽어 더했다. 예: `digits_sum`의 네 자리, `Layout`의 `(2, alignment, …)`. 이 부분은 빠진 줄이 없다고 보장하지 못한다.
- 표에 넣지 않은 것: 테스트(`test_rv32.py`, `word_cases.py`)와 `.rt` 예제. rv32 프로그램 원문과 기대값이고 3a.3에서 고치지 않는다. `.4`처럼 튜플 성분을 고르는 4도 뺐다.

## 분류하면서 확인한 사실

| # | 사실 | 근거 |
|---|---|---|
| 1 | MIR의 shift 상한은 레지스터가 아니라 정수 타입의 폭이다 | `rattle/logic/semantics/language/src/Operators.antt` 66행 |
| 2 | `u32` 연산과 `usize` 연산이 같은 `Calc` 규칙을 쓴다 | `embedded/src/Plan.antt` 145, 147행 |
| 3 | 증명 생성기의 kind `u32`는 `usize`도 나타낸다. `size_widen`의 결과도 kind가 `u32`다 | `embedded/symbolic.py` 91, 1141~1146행 |
| 4 | `usize`의 MIR 값은 `unsigned_word target`이다. rv64에서는 `M.u64`다 | `rattle/logic/semantics/denotation/src/Context.antt` 54, 57행, `rattle/logic/semantics/language/src/Target.antt`의 `unsigned_word` |
| 5 | `Scalar.read`, `Addressed.read`는 타입과 무관하게 슬롯 전체를 `M.int M.u32`로 읽는다. 이때의 `u32`는 값의 타입이 아니라 슬롯 폭이다 | `embedded/src/Scalar.antt` 12행, `Addressed.antt` 106, 347행 |
| 6 | `Addressed.layout`은 정렬이 4를 넘는 타입을 거부한다 | `embedded/src/Addressed.antt` 54행 |

## 3a.3.2~3a.3.5에 미치는 영향

추론(아직 rv64에서 검사하지 않음): 사실 1~4에 따라, spec의 "하나의 `size`로 바꾼다"는 방식만으로는 rv64의 `u32` 연산을 증명할 수 없다. `Word.word`와 `Calc`를 `bits64`로 구체화하면 `usize` 연산은 되지만 `u32` 연산(shift 상한 32, 결과 범위 2^32)의 규칙이 없어진다. rv32에서는 둘이 같아 드러나지 않는다.

가능한 방법은 두 가지였다. 2026-12-26에 사용자가 A로 정했다 (`../specs/step3a3-shared-width.md`).

| 방법 | 내용 | 확인된 점 | 미확인 |
|---|---|---|---|
| A. 정수 타입의 폭을 매개변수로 | `Word`, `Calc`, `Invert`가 레지스터 폭이 아니라 값의 폭을 받는다. rv64는 `bits32`(u32)와 `bits64`(usize)로 두 번 구체화한다 | `PointerSize`로 `modulus`와 정수형을 정의하는 모듈은 승인된다 (`step3a3-width-probe.md` 2) | 두 구체화를 한 증명 안에서 잇는 cast 규칙 |
| B. 레지스터 폭만 매개변수로 | spec 원안. `usize`만 다루고 `u32` 규칙은 3a.4에서 따로 만든다 | 치환 사본에서 606개 중 599개 승인 (`step3a3-width-probe.md` 1) | 따로 만들 규칙의 양 |

## `embedded`

| 파일 | 행 | 코드 | 분류 | 근거 |
|---|---:|---|---|---|
| `embedded/firmware.py` | 331 | `` 52, 32, 1, 40, 3, 2) `` | 워드 | ELF32 헤더 크기들 |
| `embedded/firmware.py` | 333 | `` text = struct.pack("<10I", 1, 1, 6, target.base, offset, len(code), 0, 0, 4, 0) `` | 무관 | `.text`의 정렬. 명령어 길이 |
| `embedded/firmware.py` | 403 | `` target.emulate(work, status, args.input32 if word_input else args.input, 4 if word_input else 1) `` | u32 | `u32` 입력을 메모리에 넣는 크기 |
| `embedded/firmware.py` | 408 | `` mode = f"all 2^32 inputs certified, input {args.input32:#010x}, " `` | u32 | `u32` 입력의 범위와 설명 |
| `embedded/firmware.py` | 432 | `` if not 0 <= n < 2**32: `` | u32 | `u32` 입력의 범위와 설명 |
| `embedded/firmware.py` | 433 | `` raise argparse.ArgumentTypeError("expected a u32 in 0..4294967295") `` | u32 | `u32` 입력의 범위와 설명 |
| `embedded/firmware.py` | 447 | `` help="prove a word program for every u32; select this word to run") `` | u32 | `u32` 입력의 범위와 설명 |
| `embedded/src/Addressed.antt` | 26 | `` pad n = (n + 3) / 4 * 4 `` | 워드 | 슬롯 크기로 올림 |
| `embedded/src/Addressed.antt` | 54 | `` require (it.align < 5) "value requires alignment greater than four" `` | 워드 | 정렬 상한. rv64의 포인터 정렬 8을 거부함 |
| `embedded/src/Addressed.antt` | 64 | `` pure (if is_scalar k then 4 else pad it.size) `` | 워드 | 스칼라 하나의 슬롯 크기 |
| `embedded/src/Addressed.antt` | 106 | `` ops.load rd ops.sp (← offset i) (M.int M.u32) `` | 워드 | 슬롯 전체를 레지스터로 읽음. `u32` 값의 load가 아님 |
| `embedded/src/Addressed.antt` | 119 | `` ops.store 4 ops.t0 ops.sp (← offset i) `` | 워드 | 레지스터 전체를 슬롯에 저장 |
| `embedded/src/Addressed.antt` | 164 | `` ops.store 4 ops.t0 ops.sp (← offset dest) `` | 워드 | 레지스터 전체를 슬롯에 저장 |
| `embedded/src/Addressed.antt` | 174 | `` require (it.size == 1 \|\| it.size == 2 \|\| it.size == 4) "unsupported store width" `` | u32 | MIR 스칼라의 실제 크기. rv64에서는 4를 그대로 두고 8을 더해야 함 |
| `embedded/src/Addressed.antt` | 206 | `` require (shape.tag.size < 5) "enum tag exceeds one word" `` | u32 | enum 태그 크기 상한. `Index.tag_action`이 태그 번호를 `u32`로 냄. rv64에서 8바이트 태그를 받을지는 미확인 |
| `embedded/src/Addressed.antt` | 275 | `` require (shape.tag.size < 5) "enum tag exceeds one word" `` | u32 | enum 태그 크기 상한. `Index.tag_action`이 태그 번호를 `u32`로 냄. rv64에서 8바이트 태그를 받을지는 미확인 |
| `embedded/src/Addressed.antt` | 303 | `` if hidden then done else ops.store 4 ops.a0 ops.sp (← offset dest) `` | 워드 | 레지스터 전체를 슬롯에 저장 |
| `embedded/src/Addressed.antt` | 307 | `` ops.store 4 ops.t0 ops.sp (← offset i) `` | 워드 | 레지스터 전체를 슬롯에 저장 |
| `embedded/src/Addressed.antt` | 347 | `` else do ops.load ops.t2 ops.sp 4 (M.int M.u32); store_value ops.t2 0 own value `` | 워드 | 숨은 결과 포인터를 슬롯에서 읽음. 오프셋 4도 슬롯 하나 |
| `embedded/src/Addressed.antt` | 369 | `` require (key < 4294967296) "switch key exceeds one word" `` | 워드 | 키가 레지스터 하나에 들어가는지 검사 |
| `embedded/src/Addressed.antt` | 382 | `` (slots, end) ← offsets ctx 8 types `` | 워드 | 첫 슬롯 위치 = 반환 주소 슬롯 + 숨은 포인터 슬롯 |
| `embedded/src/Addressed.antt` | 391 | `` for_each (count_from 1 (size / 4 - 1)) λ i. ops.clear (i * 4) `` | 워드 | 프레임을 슬롯 단위로 0으로 채움 (4가 두 번) |
| `embedded/src/Addressed.antt` | 392 | `` if hidden then ops.store 4 ops.a0 ops.sp 4 else done `` | 워드 | 숨은 결과 포인터 저장. 크기와 오프셋 모두 슬롯 |
| `embedded/src/Addressed.antt` | 397 | `` if is_scalar own then ops.store 4 r ops.sp offset `` | 워드 | 레지스터 전체를 슬롯에 저장 |
| `embedded/src/Aggregates.antt` | 76 | `` abbrev pub raw_pointer : (p : Pointer) → p.address Prim.Native.Nat.< 4294967296 → Cell `` | 워드 | 주소의 범위 |
| `embedded/src/Aggregates.antt` | 82 | `` data_bytes = number_bytes target.endianness 4 p.address p.provenance; `` | 워드 | 포인터의 바이트 수 |
| `embedded/src/Aggregates.antt` | 83 | `` encodes = rw ((leb-eq-true_iff 0 p.address).1 omega, (ltb-eq-true_iff p.address 4294967296).1 small) refl; `` | 워드 | 주소의 범위 |
| `embedded/src/Aggregates.antt` | 84 | `` every_encoding = λ _. rw ((leb-eq-true_iff 0 p.address).1 omega, (ltb-eq-true_iff p.address 4294967296).1 small) refl; `` | 워드 | 주소의 범위 |
| `embedded/src/Aggregates.antt` | 220 | `` pub cast_wide : (from : M.IntTy) (n : ℕ) → n Prim.Native.Nat.< 4294967296 `` | 겸용 | `widen`(결과 `u32`)과 `size_widen`(결과 `usize`)이 같은 정리를 씀 (`symbolic.py` 1141~1146행) |
| `embedded/src/Aggregates.antt` | 221 | `` → cast_value (M.int M.u32) (int from (pos n)) ≡ some (RattleEmbedded.Word.word n) `` | 겸용 | `widen`(결과 `u32`)과 `size_widen`(결과 `usize`)이 같은 정리를 씀 (`symbolic.py` 1141~1146행) |
| `embedded/src/Calc.antt` | 76 | `` (limit : ℕ) → b.n < 32 → a.cap ≤ limit * 2 ^ b.n → limit ≤ modulus → Calculation a b `` | 겸용 | shift 상한은 레지스터가 아니라 정수 타입의 폭 (`Operators.antt` 66행). `u32`와 `usize` 연산이 모두 이 계산을 씀 (`Plan.antt` 145, 147행) |
| `embedded/src/Calc.antt` | 85 | `` correct = rw ((ltb-eq-true_iff b.n 32).1 count) refl; `` | 겸용 | shift 상한은 레지스터가 아니라 정수 타입의 폭 (`Operators.antt` 66행). `u32`와 `usize` 연산이 모두 이 계산을 씀 (`Plan.antt` 145, 147행) |
| `embedded/src/Calc.antt` | 118 | `` abbrev pub shl : b.n < 32 → Calculation a b `` | 겸용 | shift 상한은 레지스터가 아니라 정수 타입의 폭 (`Operators.antt` 66행). `u32`와 `usize` 연산이 모두 이 계산을 씀 (`Plan.antt` 145, 147행) |
| `embedded/src/Calc.antt` | 125 | `` correct = rw ((ltb-eq-true_iff b.n 32).1 count, fits_word n h) refl; `` | 겸용 | shift 상한은 레지스터가 아니라 정수 타입의 폭 (`Operators.antt` 66행). `u32`와 `usize` 연산이 모두 이 계산을 씀 (`Plan.antt` 145, 147행) |
| `embedded/src/Codegen.antt` | 19 | `` frame_size types = ops.frame (4 + 4 * length types) `` | 워드 | 반환 주소 슬롯과 지역 변수 슬롯 |
| `embedded/src/Codegen.antt` | 97 | `` require (key < 4294967296) "switch key exceeds one word" `` | 워드 | 키가 레지스터 하나에 들어가는지 검사 |
| `embedded/src/Contracts.antt` | 125 | `` space c = eqb c 32 \|\| (leb 9 c && leb c 13) `` | 무관 | 공백 문자 코드 |
| `embedded/src/Contracts.antt` | 179 | `` (cond (spells "%" token) (some (4, 70, 71)) `` | 무관 | `%` 연산자 번호 |
| `embedded/src/Elf.antt` | 17 | `` field i = word (byte i) (byte (i + 1)) (byte (i + 2)) (byte (i + 3)) `` | u32 | ELF의 4바이트 필드. ELF64에서는 주소·크기 필드만 8바이트 |
| `embedded/src/Elf.antt` | 27 | `` && same_text (take 7 elf) [ 0x7f, 69, 76, 70, 1, 1, 1 ] `` | 워드 | 다섯째 바이트가 `EI_CLASS` (1 = ELF32) |
| `embedded/src/Elf.antt` | 35 | `` && half 42 == 32 `` | 워드 | `e_phentsize`. ELF32는 32, ELF64는 56 |
| `embedded/src/Emitter.antt` | 43 | `` slot x = 4 + 4 * x `` | 워드 | 슬롯 위치 |
| `embedded/src/Encoding.antt` | 1 | `` -- Exact expressions for 32-bit loads and little-endian scalar and `` | 겸용 | 주석 |
| `embedded/src/Encoding.antt` | 31 | `` digits_sum bytes = bytes 0 + 256 * (bytes 1 + 256 * (bytes 2 + 256 * (bytes 3 + 256 * 0))) `` | 겸용 | 4바이트 분해. `u32` 필드에는 4, rv64의 `usize`·포인터 필드에는 8이 필요 |
| `embedded/src/Encoding.antt` | 85 | `` bits = digit 0 + 256 * (digit 1 + 256 * (digit 2 + 256 * (digit 3 + 256 * 0))); `` | 겸용 | 4바이트 분해. `u32` 필드에는 4, rv64의 `usize`·포인터 필드에는 8이 필요 |
| `embedded/src/Frontend.antt` | 151 | `` check_entry word_input record { parameters = [ M.int M.u32 ]; result = M.int M.u8; .. } = pure tt `` | u32 | 진입 함수의 매개변수 타입 |
| `embedded/src/Frontend.antt` | 153 | `` check_entry _ _ = invalid "expected fn main(input: u32) -> u8" `` | u32 | 진입 함수의 매개변수 타입 |
| `embedded/src/Index.antt` | 49 | `` → locals j ≡ some (word a) `` | 워드 | 배열 인덱스. `as_usize`가 `unsigned_word target`을 요구 (`Context.antt` 57행) |
| `embedded/src/Index.antt` | 102 | `` λ bytes. bind (read_variant shape target bytes) λ variant. some (int M.u32 (pos variant)) `` | u32 | enum 태그 번호의 MIR 타입 |
| `embedded/src/Layout.antt` | 4 | `` from RattleLanguage.Target use Target, bits32, little_endian `` | 워드 | 포인터 크기와 정렬, 원자 연산의 최대 크기 |
| `embedded/src/Layout.antt` | 11 | `` pointer_size = bits32; `` | 워드 | 포인터 크기와 정렬, 원자 연산의 최대 크기 |
| `embedded/src/Layout.antt` | 12 | `` pointer_align = 4; `` | 워드 | 포인터 크기와 정렬, 원자 연산의 최대 크기 |
| `embedded/src/Layout.antt` | 14 | `` are_powers = (2, alignment, refl, refl); `` | 워드 | 포인터 크기와 정렬, 원자 연산의 최대 크기 |
| `embedded/src/Layout.antt` | 16 | `` max_atomic_size = 4; `` | 워드 | 포인터 크기와 정렬, 원자 연산의 최대 크기 |
| `embedded/src/Main.antt` | 67 | `` start x = frame [ word x ] initial `` | u32 | 진입 입력값 |
| `embedded/src/Main.antt` | 123 | `` × (enter m.app.program (invoke m.app x) ≡ entered m [ word x ] (scalar (M.int M.u8))) `` | u32 | 진입 입력값 |
| `embedded/src/Main.antt` | 125 | `` × (resume m [ word x ] (scalar (M.int M.u8)) (context m.base) `` | u32 | 진입 입력값 |
| `embedded/src/Main.antt` | 126 | `` ≡ (pure tt >>= λ _. run_function (context m.base) m.f [ word x ])) `` | u32 | 진입 입력값 |
| `embedded/src/Main.antt` | 127 | `` × (m.f.parameters ≡ [ M.int M.u32 ]) `` | u32 | 진입 함수의 매개변수 타입 |
| `embedded/src/Plan.antt` | 31 | `` plain_type (M.int M.u32) = true `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 39 | `` scalar_code (M.int M.u32) = scalar_shape 0 `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 43 | `` scalar_code M.non_null = scalar_shape 4 `` | 무관 | `Hint`의 종류 번호 |
| `embedded/src/Plan.antt` | 125 | `` value i (M.operand (M.constant (M.int M.u32) n)) = literal i n `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 130 | `` value i (M.address_of (M.deref (M.copy j) (M.int M.u32))) = address i j 0 `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 134 | `` value i (M.address_of (M.deref (M.copy j) M.non_null)) = address i j 4 `` | 무관 | `Hint`의 종류 번호 |
| `embedded/src/Plan.antt` | 135 | `` value i (M.cast (M.int M.u8) (M.int M.u32) (M.copy j)) = widen i j `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 136 | `` value i (M.cast (M.int M.u32) (M.int M.u8) (M.copy j)) = narrow i j `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 139 | `` value i (M.cast (M.int M.u16) (M.int M.u32) (M.copy j)) = from_half i j `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 142 | `` value i (M.cast M.bool (M.int M.u32) (M.copy j)) = widen i j `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 145 | `` value i (M.binary op (M.int M.u32) (M.copy j) (M.copy k)) = operation op i j k `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Plan.antt` | 149 | `` value i (M.cast M.usize (M.int M.u32) (M.copy j)) = size_widen i j `` | u32 | `usize`와 `u32` 사이의 cast에서 `u32` 쪽. rv64에서는 폭이 바뀌는 cast가 됨 |
| `embedded/src/Plan.antt` | 150 | `` value i (M.cast (M.int M.u32) M.usize (M.copy j)) = size_widen i j `` | u32 | `usize`와 `u32` 사이의 cast에서 `u32` 쪽. rv64에서는 폭이 바뀌는 cast가 됨 |
| `embedded/src/Plan.antt` | 191 | `` statement ctx (M.with_storage i (M.int M.u32) inner) = storage i ∷ (body ctx inner ++ [ close ]) `` | u32 | MIR `u32` 타입의 판별 |
| `embedded/src/Scalar.antt` | 12 | `` read rd (M.copy x) = ops.load rd ops.sp (slot x) (M.int M.u32) `` | 워드 | 슬롯 전체를 읽음. `u32` 값의 load가 아님 |
| `embedded/src/Scalar.antt` | 25 | `` write rd x = ops.store 4 rd ops.sp (slot x) `` | 워드 | 레지스터 전체를 슬롯에 저장 |
| `embedded/src/Source.antt` | 24 | `` arguments word_input n = [ int M.u32 (pos n) ] `` | u32 | 진입 입력값 |
| `embedded/src/Storage.antt` | 37 | `` bytes x = number_bytes target.endianness 4 (to_bits M.u32 (pos x)) no_provenance `` | 겸용 | `u32` 셀이지만 `usize` 값도 `A.wide`로 만든 뒤 `G.retype`함 (`symbolic.py` 91, 883행) |
| `embedded/src/Storage.antt` | 47 | `` pub agree : (a b : Bytes) → a 0 ≡ b 0 → a 1 ≡ b 1 → a 2 ≡ b 2 → a 3 ≡ b 3 → Agree 4 a b `` | 겸용 | 4바이트 일치. `u32`와 포인터가 함께 씀 (`symbolic.py` 1137~1138행) |
| `embedded/src/Storage.antt` | 56 | `` → (loaded : Bytes) → Agree 4 loaded (bytes x) `` | 겸용 | `u32` 셀이지만 `usize` 값도 `A.wide`로 만든 뒤 `G.retype`함 (`symbolic.py` 91, 883행) |
| `embedded/src/Storage.antt` | 57 | `` → (int_layout target M.u32).decode loaded ≡ some (word x) `` | 겸용 | `u32` 셀이지만 `usize` 값도 `A.wide`로 만든 뒤 `G.retype`함 (`symbolic.py` 91, 883행) |
| `embedded/src/Storage.antt` | 60 | `` (read_written_number target.endianness 4 (to_bits M.u32 (pos x)) no_provenance loaded `` | 겸용 | `u32` 셀이지만 `usize` 값도 `A.wide`로 만든 뒤 `G.retype`함 (`symbolic.py` 91, 883행) |
| `embedded/src/Storage.antt` | 61 | `` (to_bits-lt M.u32 (pos x)) same, `` | 겸용 | `u32` 셀이지만 `usize` 값도 `A.wide`로 만든 뒤 `G.retype`함 (`symbolic.py` 91, 883행) |
| `embedded/src/Storage.antt` | 62 | `` from_bits-to_bits M.u32 (pos x) (fits_word x h)) `` | 겸용 | `u32` 셀이지만 `usize` 값도 `A.wide`로 만든 뒤 `G.retype`함 (`symbolic.py` 91, 883행) |
| `embedded/src/Storage.antt` | 69 | `` pub typed_word : (x : ℕ) → x < modulus → has_type (context base) (word x) (M.int M.u32) ≡ true `` | 겸용 | `u32` 셀이지만 `usize` 값도 `A.wide`로 만든 뒤 `G.retype`함 (`symbolic.py` 91, 883행) |
| `embedded/src/Storage.antt` | 81 | `` ty u32_slot = M.int M.u32 `` | u32 | `u32_slot`의 정의와 크기. `usize_slot`은 없음 |
| `embedded/src/Storage.antt` | 88 | `` layout u32_slot = int_layout target M.u32 `` | u32 | `u32_slot`의 정의와 크기. `usize_slot`은 없음 |
| `embedded/src/Storage.antt` | 166 | `` data_bytes = number_bytes target.endianness 4 p.address p.provenance; `` | 워드 | 포인터의 바이트 수 |
| `embedded/src/Storage.antt` | 171 | `` rw (read_written_number target.endianness 4 p.address p.provenance loaded small same, `` | 워드 | 포인터의 바이트 수 |
| `embedded/src/Storage.antt` | 172 | `` read_written_provenance target.endianness 4 p.address p.provenance loaded omega same, `` | 워드 | 포인터의 바이트 수 |
| `embedded/src/Storage.antt` | 212 | `` free w p u32_slot (awake, ok) = effect (plain (free_stack p 4)) tt tt awake ok ready `` | u32 | `u32_slot`의 정의와 크기. `usize_slot`은 없음 |
| `embedded/src/Storage.antt` | 216 | `` free w p pointer_slot (awake, ok) = effect (plain (free_stack p 4)) tt tt awake ok ready `` | 워드 | 포인터의 바이트 수 |
| `embedded/src/Trace.antt` | 232 | `` → get_elem? e.types i ≡ some (M.int M.u32) `` | u32 | `u8`에서 `u32`로 |
| `embedded/src/Trace.antt` | 236 | `` assign i (M.cast (M.int M.u8) (M.int M.u32) (M.copy j)) (word n) s.world (M.int M.u32) refl `` | u32 | `u8`에서 `u32`로 |
| `embedded/src/Trace.antt` | 254 | `` assign i (M.cast (M.int M.u32) (M.int M.u8) (M.copy j)) (A.byte n) s.world (M.int M.u8) refl `` | u32 | `u32`에서 `u8`로 |
| `embedded/src/Word.antt` | 1 | `` -- The MIR values and validity judgement shared by 32-bit backends. `` | 겸용 | 주석 |
| `embedded/src/Word.antt` | 12 | `` modulus = 4294967296 `` | 겸용 | 레지스터 범위(`Encoding`, `rv32im/Machine`)와 `u32` 값 범위(`fits_word`)를 겸함 |
| `embedded/src/Word.antt` | 15 | `` word a = int M.u32 (pos a) `` | 겸용 | `u32` 값과 `usize` 값을 겸함 |
| `embedded/src/Word.antt` | 23 | `` pub fits_word : (x : ℕ) → x < modulus → fits M.u32 (pos x) ≡ true `` | 겸용 | `u32` 값과 `usize` 값을 겸함 |
| `embedded/symbolic.py` | 40 | `` WORDS = 2**32 `` | 겸용 | `u32` 값의 상한과 포인터 값의 상한을 겸함 |
| `embedded/symbolic.py` | 41 | `` MAX_PATHS = 32 `` | 무관 | 탐색 한도 |
| `embedded/symbolic.py` | 44 | `` MAX_CALLS = 32 `` | 무관 | 탐색 한도 |
| `embedded/symbolic.py` | 61 | `` "extracting": 4, `` | 무관 | 인자 개수 |
| `embedded/symbolic.py` | 77 | `` kind: str = "u32" `` | 겸용 | kind `u32`가 `usize`도 나타냄 |
| `embedded/symbolic.py` | 91 | `` if self.kind == "u32": `` | 겸용 | kind `u32`가 `usize`도 나타냄 |
| `embedded/symbolic.py` | 195 | `` if b.cap > 32: `` | 겸용 | shift 상한. 타입의 폭 |
| `embedded/symbolic.py` | 202 | `` return WORDS, f" {count}", f"{x} * 2 ^ {y} % modulus" `` | 겸용 | shift 결과의 상한 |
| `embedded/symbolic.py` | 222 | `` raise Unsupported(f"cannot establish u32 {op} without overflow") `` | 겸용 | 오류 문구. `usize`에도 쓰임 |
| `embedded/symbolic.py` | 279 | `` kinds = (("u32", 4, 4), ("u8", 1, 1), ("bool", 1, 1), ("unit", 0, 1), `` | u32 | `u32`의 크기와 정렬 |
| `embedded/symbolic.py` | 280 | `` ("pointer", 4, 4), ("pointer", 4, 4), ("u16", 2, 2)) `` | 워드 | 포인터의 크기와 정렬 |
| `embedded/symbolic.py` | 391 | `` self.values = {0: Value("v0", WORDS, loads=1)} `` | u32 | 진입 입력값의 상한 |
| `embedded/symbolic.py` | 582 | `` if value.kind != "u32" or value.cap > count: `` | 겸용 | 인덱스는 `usize`지만 kind는 `u32` |
| `embedded/symbolic.py` | 757 | `` value = Value(p, WORDS, kind="pointer", pointer=p, address=self.location(p), `` | 워드 | 포인터 값의 상한 |
| `embedded/symbolic.py` | 895 | `` # R.apply produces the 32-bit shift. The immediately following `` | 워드 | 주석. 레지스터 shift |
| `embedded/symbolic.py` | 941 | `` constant = fn[op](a.constant, b.constant) % WORDS `` | 겸용 | 연산 결과의 상한 |
| `embedded/symbolic.py` | 1064 | `` limit = 256 if byte else 65536 if v.kind == "u16" else WORDS `` | 겸용 | 연산 결과의 상한 |
| `embedded/symbolic.py` | 1097 | `` self.values[i] = Value(p, WORDS, kind="pointer", pointer=p) `` | 워드 | 포인터 값의 상한 |
| `embedded/symbolic.py` | 1120 | `` kind = {"literal": "u32", "signed": "i32", "octet": "u8", "halfword": "u16"}[op] `` | u32 | `u32` 상수 |
| `embedded/symbolic.py` | 1137 | `` agree = {"u32": "(A.agree _ _ refl refl refl refl)", "unit": "(A.agree_empty _ _)", `` | 겸용 | `A.agree`의 `refl` 네 개가 4바이트 |
| `embedded/symbolic.py` | 1138 | `` "pointer": "(A.agree _ _ refl refl refl refl)"} `` | 워드 | `A.agree`의 `refl` 네 개가 4바이트 |
| `embedded/symbolic.py` | 1143 | `` value = replace(v.loaded(), kind="u32") `` | 겸용 | `widen`과 `size_widen`을 함께 처리 |
| `embedded/symbolic.py` | 1146 | `` return self.cast(i, j, value, "(M.int M.u32)", proof, source) `` | 겸용 | `widen`과 `size_widen`을 함께 처리 |
| `embedded/symbolic.py` | 1149 | `` if v.kind not in {"u8", "u16", "u32", "bool"}: `` | 겸용 | kind `u32`가 `usize`도 나타냄 |
| `embedded/symbolic.py` | 1174 | `` v = Value(p, WORDS, kind="pointer", pointer=p) `` | 워드 | 포인터 값의 상한 |

## `rv32im`

| 파일 | 행 | 코드 | 분류 | 근거 |
|---|---:|---|---|---|
| `rv32im/cbuf/demo.py` | 41 | `` rows = match[4].split(" ∷ ") `` | 무관 | 정규식 묶음 번호 |
| `rv32im/cbuf/proofs/Correct.antt` | 48 | `` push0 : (n : ℕ) → n < 4 → Checked true 0 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 52 | `` push1 : (n : ℕ) → n < 4 → Checked true 1 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 56 | `` push2 : (n : ℕ) → n < 4 → Checked true 2 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 60 | `` push3 : (n : ℕ) → n < 4 → Checked true 3 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 64 | `` pop0 : (n : ℕ) → n < 4 → Checked false 0 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 68 | `` pop1 : (n : ℕ) → n < 4 → Checked false 1 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 72 | `` pop2 : (n : ℕ) → n < 4 → Checked false 2 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 76 | `` pop3 : (n : ℕ) → n < 4 → Checked false 3 n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 80 | `` checked : (pushing : Bool) (t n : ℕ) → t < 4 → n < 4 → Checked pushing t n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 107 | `` exact : (first : Bool) (n : ℕ) → n < 4 → Exact first n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 121 | `` → t < 4 → n < 4 → Bytes d → x < 256 → `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 158 | `` → t < 4 → n < 4 → Bytes d → x < 256 → `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Correct.antt` | 172 | `` pub schedules : 4 * (count 0 + count 1 + count 2 + count 3) ≡ 9796 `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Early.antt` | 22 | `` let after = suc t % 4 in `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Early.antt` | 33 | `` raw : (t : ℕ) → t < 4 → Raw t `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Early.antt` | 37 | `` pub stale : (t : ℕ) → t < 4 → Bytes d → x < 256 → `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Harness.antt` | 54 | `` let stack = write (write s.stack ((offset + 4) / 4) head) ((offset + 8) / 4) tail in `` | 워드 | `head`, `tail`(`usize`)의 위치와 스택 셀 |
| `rv32im/cbuf/proofs/Harness.antt` | 63 | `` (register s 10, load_word s (offset + 4), load_word s (offset + 8), `` | 워드 | `head`, `tail`(`usize`)의 위치와 스택 셀 |
| `rv32im/cbuf/proofs/Interleave.antt` | 83 | `` warm initial = cycles 4 (checked (entry "create") 0 base (start initial)) `` | 무관 | 실행 단계 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 17 | `` pub four : (P : ℕ → Type 0) → P 0 → P 1 → P 2 → P 3 → (i : ℕ) → i < 4 → P i `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 38 | `` head t n = (t + n) % 4 `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 59 | `` pop = cond (eqb n 0) (keep 0) (snap 1 h (suc t % 4) d front); `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 84 | `` raw : (t n : ℕ) → t < 4 → n < 4 → Raw t n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 93 | `` pub correct : (t n : ℕ) → t < 4 → n < 4 `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 94 | `` → ((i : ℕ) → i < 4 → d i < 256) → x < 256 `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 139 | `` read d t (suc n) = d t ∷ read d (suc t % 4) n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 149 | `` (ring q.slots (suc q.tail % 4) (q.count - 1)) `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 184 | `` ordered : (t n : ℕ) → t < 4 → n < 4 → agrees t n `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 193 | `` Bytes d = (i : ℕ) → i < 4 → d i < 256 `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/proofs/Queue.antt` | 196 | `` Valid q = (q.tail < 4) × (q.count < 4) × Bytes q.slots `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 66 | `` regs[1], regs[2], regs[10], regs[11], regs[32] = RETURN, top, QUEUE, arg, pc `` | 무관 | GDB 레지스터 번호 32 = PC |
| `rv32im/cbuf/single_step.py` | 83 | `` if (regs[32], regs[2]) != (RETURN, top): `` | 무관 | GDB 레지스터 번호 32 = PC |
| `rv32im/cbuf/single_step.py` | 84 | `` raise Error(f"wrong return PC or stack: {regs[32]:#x}, {regs[2]:#x}") `` | 무관 | GDB 레지스터 번호 32 = PC |
| `rv32im/cbuf/single_step.py` | 97 | `` for _ in range(4): `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 122 | `` finished = paused[32] == RETURN `` | 무관 | GDB 레지스터 번호 32 = PC |
| `rv32im/cbuf/single_step.py` | 126 | `` yield cut, paused[32], state[4], state[0], (*results, *final) `` | 무관 | GDB 레지스터 번호 32 = PC |
| `rv32im/cbuf/single_step.py` | 137 | `` head = (tail + size) % 4 `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 143 | `` return (int(pushed), int(popped), *cells, (head + pushed) % 4, `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 144 | `` (tail + popped) % 4, cells[tail] if popped else 99) `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 152 | `` g.put(f"Z0,{RETURN:x},4") `` | 무관 | 중단점 종류 |
| `rv32im/cbuf/single_step.py` | 153 | `` for tail in range(4): `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 154 | `` for size in range(4): `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 156 | `` slots = (0xa5,) * 4 if demo else (0xa5, 0, 255, 0x42) `` | 무관 | 큐의 칸 수 |
| `rv32im/cbuf/single_step.py` | 157 | `` initial = MEM.pack(*slots, (tail + size) % 4, tail, 99) `` | 무관 | 큐의 칸 수 |
| `rv32im/src/Assembler.antt` | 42 | `` put part = modify λ state. record state { pc = state.pc + 4; parts = part ∷ state.parts } `` | 무관 | 명령어 길이 |
| `rv32im/src/Assembler.antt` | 59 | `` resolve _ (word n) = do require (n < 4294967296) "RV32 instruction exceeds one word"; pure n `` | 무관 | 명령어 한 개의 폭. rv64에서도 32비트 |
| `rv32im/src/Block.antt` | 73 | `` -- The code emitted for any supported u32 operation, at any valid location. `` | u32 | 주석 |
| `rv32im/src/Codegen.antt` | 14 | `` parameters byte_input = do words (li t0 mailbox); emit (imm 0x03 4 a0 t0 0)  -- lbu a0, 0(t0) `` | 무관 | funct3 (LBU) |
| `rv32im/src/Emitter.antt` | 18 | `` load_scalar rd base offset M.bool = emit (imm 0x03 4 rd base offset) `` | 무관 | funct3 (LBU) |
| `rv32im/src/Emitter.antt` | 19 | `` load_scalar rd base offset (M.int M.u8) = emit (imm 0x03 4 rd base offset) `` | 무관 | funct3 (LBU) |
| `rv32im/src/Emitter.antt` | 23 | `` load_scalar rd base offset (M.int M.u32) = emit (lw rd base offset) `` | u32 | MIR `u32`의 LW. 지금은 `Scalar.read`의 슬롯 읽기도 이 줄을 탐 |
| `rv32im/src/Emitter.antt` | 25 | `` load_scalar rd base offset M.raw_pointer = emit (lw rd base offset) `` | 워드 | 포인터와 반환 주소의 LW/SW |
| `rv32im/src/Emitter.antt` | 26 | `` load_scalar rd base offset M.non_null = emit (lw rd base offset) `` | 워드 | 포인터와 반환 주소의 LW/SW |
| `rv32im/src/Emitter.antt` | 36 | `` emit (sw 1 sp 0) `` | 워드 | 포인터와 반환 주소의 LW/SW |
| `rv32im/src/Emitter.antt` | 40 | `` emit (lw 1 sp 0) `` | 워드 | 포인터와 반환 주소의 LW/SW |
| `rv32im/src/Emitter.antt` | 68 | `` negate = emit (alu 32 0 t0 0 t0); `` | 무관 | funct7 (SUB) |
| `rv32im/src/Emitter.antt` | 69 | `` invert = emit (imm 0x13 4 t0 t0 4095); `` | 무관 | funct3 (XORI) |
| `rv32im/src/Emitter.antt` | 77 | `` emit (store (if size == 1 then 0 else if size == 2 then 1 else 2) src base off); `` | 워드 | 크기 1, 2가 아니면 SW. rv64에서는 SW와 SD를 구분해야 함 |
| `rv32im/src/Encode.antt` | 22 | `` offset / 32 * 2 ^ 25 + src * 2 ^ 20 + base * 2 ^ 15 + g * 4096 + reg (offset % 32) + 0x23 `` | 무관 | S형 즉시값 분할 |
| `rv32im/src/Encode.antt` | 46 | `` lbu = load 4 `` | 무관 | funct3 (LBU) |
| `rv32im/src/Half.antt` | 4 | `` pub from RattleEmbedded.Half 4 use `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Index.antt` | 2 | `` pub from RattleEmbedded.Index 4 use field, item, loads, parent, place_of, place_type, points, read_index, tags `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Invert.antt` | 15 | `` same = rw (a.same, bit_xor-two-pow-sub-one 32 n, bit_not_of_lt 32 n a.fits) (mod-eq_of_lt omega); `` | 워드 | 레지스터 비트 수. NOT은 XORI -1 |
| `rv32im/src/Lib.antt` | 19 | `` pub use RattleEmbedded.Storage 4 as Storage `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Lib.antt` | 20 | `` pub use RattleEmbedded.Aggregates 4 as Aggregates `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Lib.antt` | 21 | `` pub use RattleEmbedded.Trace 4 as Trace `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Lib.antt` | 22 | `` pub use RattleEmbedded.Loop 4 as Loop `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Lib.antt` | 23 | `` pub use RattleEmbedded.Main 4 as Main `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Lib.antt` | 24 | `` pub use RattleEmbedded.Calls 4 as Calls `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Lib.antt` | 25 | `` pub use RattleEmbedded.AggregateCalls 4 as AggregateCalls `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Machine.antt` | 25 | `` negative n = leb 2147483648 n `` | 워드 | 레지스터의 부호 비트 |
| `rv32im/src/Machine.antt` | 34 | `` signed_lt a b = ltb (bit_xor a 2147483648) (bit_xor b 2147483648) `` | 워드 | 레지스터의 부호 비트 |
| `rv32im/src/Machine.antt` | 49 | `` arshift a k = sext (32 - k) (a / 2 ^ k) `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Machine.antt` | 55 | `` let k = b % 32 in `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Machine.antt` | 61 | `` else if eqb g 4 then some (bit_xor a b) `` | 무관 | funct3 |
| `rv32im/src/Machine.antt` | 65 | `` else if eqb f 32 `` | 무관 | funct7 |
| `rv32im/src/Machine.antt` | 76 | `` else if eqb g 4 then some (signed_div a b) `` | 무관 | funct3 |
| `rv32im/src/Machine.antt` | 84 | `` if eqb g 1 then only_if (eqb f 0) (reduce (a * 2 ^ (n % 32))) `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Machine.antt` | 86 | `` then if eqb f 0 then some (a / 2 ^ (n % 32)) `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Machine.antt` | 87 | `` else if eqb f 32 then some (arshift a (n % 32)) `` | 워드 | `n % 32`는 레지스터 비트 수. 같은 줄의 `eqb f 32`는 funct7로 무관 |
| `rv32im/src/Machine.antt` | 95 | `` else if eqb g 4 then some (signed_lt a b) `` | 무관 | funct3 |
| `rv32im/src/Machine.antt` | 134 | `` stack_word s a = stack_access s a 4 4 `` | 워드 | 스택 셀의 접근 크기와 정렬 |
| `rv32im/src/Machine.antt` | 141 | `` byte_at s offset = elim (at s.stack (offset / 4)) [ `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 142 | `` \| n ∷ _ ↦ some (digit n (offset % 4)) `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 145 | `` \| [] ↦ map (λ n. digit (reduce n) (offset % 4)) (s.initial.memory (offset / 4)) `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 159 | `` \|\| not (eqb (native.List.length (at s.partial (offset + 1))) 0) `` | 워드 | 4바이트 셀의 나머지 바이트 |
| `rv32im/src/Machine.antt` | 160 | `` \|\| not (eqb (native.List.length (at s.partial (offset + 2))) 0) `` | 워드 | 4바이트 셀의 나머지 바이트 |
| `rv32im/src/Machine.antt` | 161 | `` \|\| not (eqb (native.List.length (at s.partial (offset + 3))) 0) `` | 워드 | 4바이트 셀의 나머지 바이트 |
| `rv32im/src/Machine.antt` | 164 | `` load_word s offset = elim (at s.stack (offset / 4)) [ `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 166 | `` \| [] ↦ cond (has_partial s offset) (read_bytes s offset 4) `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 167 | `` (map reduce (s.initial.memory (offset / 4))) `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 171 | `` preserve_word s offset = elim (at s.stack (offset / 4)) [ `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 174 | `` let first = offset / 4 * 4 in `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 175 | `` write (write (write (write s.partial first (digit n 0)) `` | 워드 | 4바이트 셀의 나머지 바이트 |
| `rv32im/src/Machine.antt` | 176 | `` (first + 1) (digit n 1)) (first + 2) (digit n 2)) (first + 3) (digit n 3) `` | 워드 | 4바이트 셀의 나머지 바이트 |
| `rv32im/src/Machine.antt` | 181 | `` stack = change (λ _. []) s.stack (offset / 4); `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 192 | `` then some (next (record state { stack = write state.stack ((addr - stack_low) / 4) value })) `` | 워드 | 스택을 4바이트 셀로 저장 |
| `rv32im/src/Machine.antt` | 210 | `` let after = pc + 4 in `` | 무관 | 명령어 길이 |
| `rv32im/src/Machine.antt` | 227 | `` else if eqb opcode 0x03 && eqb g 4 `` | 무관 | funct3 |
| `rv32im/src/Machine.antt` | 250 | `` let addr = reduce ((← a) + sext 12 (f * 32 + rd)) `` | 무관 | 즉시값 조립 |
| `rv32im/src/Machine.antt` | 254 | `` let addr = reduce ((← a) + sext 12 (f * 32 + rd)) `` | 무관 | 즉시값 조립 |
| `rv32im/src/Machine.antt` | 263 | `` let offset = field w 31 1 * 4096 + field w 7 1 * 2048 + field w 25 6 * 32 + field w 8 4 * 2 `` | 무관 | 즉시값 조립 |
| `rv32im/src/Machine.antt` | 280 | `` w ← get_elem? image ((pc - base) / 4) `` | 무관 | 명령어 길이와 정렬 |
| `rv32im/src/Machine.antt` | 281 | `` only_if (leb base pc && ltb pc stack_low && eqb (pc % 4) 0 && ltb w modulus) w `` | 무관 | 명령어 길이와 정렬 |
| `rv32im/src/Scalar.antt` | 2 | `` -- 32 bits are sign- or zero-extended, including across calls. t0/t1 are `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Scalar.antt` | 25 | `` scalar (M.int ty) = require (width ty < 33) "integer wider than RV32" `` | 워드 | 레지스터보다 넓은 정수를 거부 |
| `rv32im/src/Scalar.antt` | 30 | `` scalar _ = invalid "expected a scalar: (), bool or an integer up to 32 bits" `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Scalar.antt` | 40 | `` bits _ = 32 `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Scalar.antt` | 47 | `` if n == 32 then done `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Scalar.antt` | 50 | `` emit (imm 0x13 1 rd rd (32 - n)) `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Scalar.antt` | 51 | `` emit (imm 0x13 5 rd rd ((if signed ty then 1024 else 0) + (32 - n))) `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Scalar.antt` | 57 | `` invert = emit (imm 0x13 4 t0 t0 1) `` | 무관 | funct3 (XORI) |
| `rv32im/src/Scalar.antt` | 67 | `` compare M.eq _ = op 0 4 >> emit (imm 0x13 3 t0 t0 1) `` | 무관 | funct3 |
| `rv32im/src/Scalar.antt` | 68 | `` compare M.ne _ = op 0 4 >> emit (alu 0 3 t0 0 t0) `` | 무관 | funct3 |
| `rv32im/src/Scalar.antt` | 73 | `` arithmetic (M.sub M.strict) _ = op 32 0 `` | 무관 | funct7 |
| `rv32im/src/Scalar.antt` | 75 | `` arithmetic (M.div M.strict) ty = op 1 (if signed ty then 4 else 5) `` | 무관 | funct3 |
| `rv32im/src/Scalar.antt` | 78 | `` arithmetic (M.shr M.strict) ty = op (if signed ty then 32 else 0) 5 `` | 무관 | funct7 |
| `rv32im/src/Scalar.antt` | 81 | `` arithmetic M.bit_xor _ = op 0 4 `` | 무관 | funct3 |
| `rv32im/src/Target.antt` | 14 | `` rv32im = Layout.target 4 `` | 무관 | `alignment` 인자. 최대 정수 정렬 2^4 |
| `rv32im/src/Tests.antt` | 43 | `` pub too_short : run unknown (reset ++ pass) 4 ≡ none `` | 무관 | 실행 단계 수 |
| `rv32im/src/Word.antt` | 25 | `` bits (int M.u32 n) = some (to_bits M.u32 n) `` | u32 | MIR `u32` 연산의 값 |
| `rv32im/src/Word.antt` | 30 | `` code op = elim (assemble (arithmetic op (M.int M.u32)) tt) [ `` | u32 | MIR `u32` 연산의 값 |
| `rv32im/src/Word.antt` | 36 | `` inc pc = (pc + 4) % modulus `` | 무관 | 명령어 길이 |
| `rv32im/src/Word.antt` | 49 | `` after s words n = record s { pc = (s.pc + 4 * length words) % modulus; regs = write s.regs t0 n } `` | 무관 | 명령어 길이 |
| `rv32im/src/Word.antt` | 54 | `` exact_bits : (x : ℤ) (v : Value) → exact M.u32 x ≡ some v → bits v ≡ some (to_bits M.u32 x) `` | u32 | MIR `u32` 연산의 값 |
| `rv32im/src/Word.antt` | 68 | `` → (b < 32) × (v ≡ int M.u32 (from_bits M.u32 ((a * 2 ^ b) % modulus))) `` | u32 | `u32`의 shift 상한과 값 |
| `rv32im/src/Word.antt` | 71 | `` shr_ok : (a b : ℕ) (v : Value) → Valid (M.shr M.strict) a b v → (b < 32) × (v ≡ word (a / 2 ^ b)) `` | u32 | `u32`의 shift 상한과 값 |
| `rv32im/src/Word.antt` | 82 | `` inc_twice : (pc : ℕ) → ((pc + 4) % modulus + 4) % modulus ≡ (pc + 8) % modulus `` | 무관 | 명령어 길이 |
| `rv32im/src/Word.antt` | 116 | `` (ap some (to_bits-from_bits M.u32 _ small)), `` | u32 | MIR `u32` 연산의 값 |
| `rv32im/src/Word.antt` | 119 | `` let small : bit_or a b < modulus = bit_or-lt-two-pow 32 a b ha hb in `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Word.antt` | 122 | `` (ap some (to_bits-from_bits M.u32 _ small)), `` | u32 | MIR `u32` 연산의 값 |
| `rv32im/src/Word.antt` | 125 | `` let small : bit_xor a b < modulus = bit_xor-lt-two-pow 32 a b ha hb in `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Word.antt` | 128 | `` (ap some (to_bits-from_bits M.u32 _ small)), `` | u32 | MIR `u32` 연산의 값 |
| `rv32im/src/Word.antt` | 140 | `` ((a * 2 ^ b) % modulus, rw shifted (ap some (to_bits-from_bits M.u32 _ (mod-lt _ omega))), `` | u32 | MIR `u32` 연산의 값 |
| `rv32im/src/Word.antt` | 166 | `` mod-eq_of_lt (bit_xor-lt-two-pow 32 a b ha hb), zero_test a b, mask_bit, inc_twice s.pc) `` | 워드 | 레지스터 비트 수 |
| `rv32im/src/Word.antt` | 171 | `` mod-eq_of_lt (bit_xor-lt-two-pow 32 a b ha hb), nonzero_test a b, mask_bit, `` | 워드 | 레지스터 비트 수 |
| `rv32im/symbolic.py` | 11 | `` while pc != 4:  # Back at the boot stub after main's return. `` | 무관 | 명령어 길이 |
| `rv32im/symbolic.py` | 24 | `` advance = offset // 4 `` | 무관 | 명령어 길이 |
