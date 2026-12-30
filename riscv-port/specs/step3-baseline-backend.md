# 3단계: baseline 생성기를 RISC-V로 포팅

상태: **진행 중** (3.1~3.4와 조각 1a, 1b, 1c-1, 1c-2의 포화 연산, 회전, 비트 세기, 바이트·비트 뒤집기 완료, 다음은 1c-2의 `bit_deposit`·`bit_extract`). 선행 조건인 2단계는 2026-12-27에 끝났다. 브랜치: `rv64-embedded`.

## 목표

MIR을 rv64 기계어로 내리는 baseline 생성기를 만들고, x86 baseline과 같은 형태의 정리(`IsCompiled`)를 rv64 모델 위에서 증명한다.

## 근거 사실

| 사실 | 근거 |
|---|---|
| baseline은 MIR을 x86-64로 한 번에 컴파일하고 모든 값을 frame에 둔다. 제네릭 함수는 복사본 하나가 표를 읽는다. 다른 두 생성기가 거절한 것을 맡고, 모든 수준의 thunk와 static도 쓴다 | `rattle/compiler/backend/codegen/baseline/README.md` |
| `proved_only`일 때 `compile`이 내는 코드는 `IsCompiled`를 만족한다. 언제 거절하는지에 대한 계약은 없다 | 같은 README "What is proved" |
| baseline 폴더 구성: `refinement/`(ABI `specs/Convention`, MIR 각 부분이 받는 코드 `specs/Internal`, 그 코드가 MIR을 refine한다는 증명), `src/`·`specs/`·`proofs/`(생성기와 그 코드를 쓴다는 증명, `specs/Compiled`부터 읽음), `tests/` | 같은 README 표 |
| `baseline/refinement/specs/`의 파일: `Convention`, `Host`, `Instructions`, `Interface`, `Internal`, `Lemmas`, `Lib`, `Linking` (`.antt`) | `ls` 결과 |
| x86 쪽 공용 부분: `rattle/compiler/backend/x86/`의 `assembler`, `encode`, `inst`, `machine`, `support`, `theory` | `ls` 결과 |
| `compiler/backend/x86/theory/performs`가 각 `Inst`를 모델에 묶어 두므로, 백엔드는 숫자 위의 함수인 `exec`만 다룬다 | `rattle/compiler/backend/refinement/x86/README.md` "Big ideas" |
| 백엔드가 쓰는 규칙은 하나다: `refinement/x86/lemmas/Execute.antt` | 같은 README "Reading order" |
| Rattle 코드를 쓰기 전에 `skills/rattle/SKILL.md`, AnTT는 `skills/antt/SKILL.md`를 읽어야 한다 | `AGENTS.md` |
| 컴파일러 빌드에 4~6시간, 32 GiB 메모리가 필요하다 | `rattle/README.md` 31행, 55행 |

## 미확인 항목 처리 현황 (2026-12-20)

| 항목 | 상태 | 결과 | 기록 |
|---|---|---|---|
| baseline 중 x86에 묶인 파일 목록 | 확인됨 (문자열 기준) | 592개 중 409개가 x86 어셈블러·레지스터·모델 이름을 포함. 목록 파일 있음 | `logs/prep-sources.md` D, `logs/prep-baseline-x86-files.txt` |
| `Convention`(ABI)의 x86 의존 | 확인됨 | x86 레지스터(`R8`~`R15`, `Rax` 등, `Xmm0`~`Xmm7`)를 직접 가져오고 `r10`/`r11`/`r14`/`r15`에 역할을 둔다 | `logs/prep-sources.md` E |
| Bazel 타깃 추가 방법 | 확인됨 | `rattle_library` 매크로 (`rattle/bazel/rules.bzl` 450행) | `logs/prep-sources.md` F |
| 32 GiB 이상 빌드 장비 | 확인됨 (2026-12-28) | 현재 장비는 메모리 98 GiB, 24스레드 | `free -g`, `nproc` |
| 간접 의존까지 센 x86 의존 | 확인됨 (2026-12-28, 텍스트의 import 기준) | 592개 중 직접 415, 간접 96, 무관 81 | `logs/step3b-x86-dependence.md` |
| 2단계 모델이 baseline에 충분한지 | 확인됨: **부족하다** | 부동소수점과 원자 연산이 모델에 없음 | `logs/step3b-x86-dependence.md` |

## 하위 작업 (계획)

| ID | 작업 | 완료 조건 |
|---|---|---|
| 3.1 (완료, `logs/step3b-x86-baseline.md`) | 빌드 장비에서 x86 기준 컴파일러를 그대로 빌드 | `rattle/build/rattle` 생성, 예제 하나 실행 |
| 3.2 (완료) | 위 미확인 항목 확인 후 이 spec 갱신 | 파일 목록이 "x86 의존 / 무관"으로 나뉜 표 |
| 3.3 (완료, `logs/step3b-riscv-assembler.md`) | `backend/riscv/`에 `inst`, `encode`, `machine`, `theory/performs`에 해당하는 rv64 버전 작성 (2.4 `Subset` 범위) | 각 `Inst`의 `exec`와 모델의 일치 정리가 `antt check` 통과 |
| 3.4 (완료, `logs/step3b-riscv-convention.md`) | rv64 `Convention` 작성. RISC-V psABI(LP64)를 근거로 삼고, 근거 문서와 절 제목을 파일에 적는다 | 문서 근거가 붙은 ABI 정의 |
| 3.5 | baseline 생성기의 rv64 판: MIR 각 부분 → rv64 코드 (`Internal`에 해당). 아래 조각 순서로 | 조각마다 생성기 빌드 성공 |
| 3.6 | 3.5가 MIR을 refine한다는 증명 (`IsCompiled`의 rv64 판) | 조각마다 `antt check` 통과 |
| 3.7 | 생성 코드를 1단계 Lean 에뮬레이터와 실제 rv64 하드웨어(또는 QEMU)에서 실행해 MIR 인터프리터와 비교 | 조각마다 테스트 결과 기록 |

### 3.5~3.7의 조각 순서 (2026-12-29 사용자 결정)

한 조각마다 생성, 증명, 실행 비교를 끝까지 마친 뒤 다음 조각으로 간다. 조각 밖의 MIR은 생성기가 거절한다.

| 조각 | 범위 |
|---|---|
| 1 | 제네릭이 없는 정수 함수. 1a(완료, `logs/step3b-riscv-integers.md`)는 대입과 `return`만 있는 직선 코드, 1b는 분기(완료, `logs/step3b-riscv-branches.md`)와 반복(완료, `logs/step3b-riscv-loops.md`), 1c는 나머지 정수 연산과 변환. 1c-1(완료, `logs/step3b-riscv-operators.md`)은 나눗셈, 시프트, `min`·`max`, NAND, `three_way`, 단항 연산, `bool` 연산, 변환이고, 1c-2는 포화 연산과 변환(완료, `logs/step3b-riscv-saturation.md`), 회전(완료, `logs/step3b-riscv-rotations.md`), 비트 세기(완료, `logs/step3b-riscv-counts.md`), 바이트·비트 뒤집기(완료, `logs/step3b-riscv-reversals.md`), `bit_deposit`·`bit_extract`, `carryless_mul` |
| 2 | 구조체와 포인터 접근 |
| 3 이후 | 호출(라벨과 재배치 포함), 제네릭 표 등. 순서는 미정 |

- 조각 1에서도 `Scalar`의 부동소수점 갈래(`a_float`)와 `Plan`의 제네릭 표 필드(`instantiates`, `needs`, `is_plain`, `nest`)는 x86의 `Internal/Frame.antt`와 같은 모양으로 둔다. 그 코드는 `Never`로 거절한다.
- 구조체와 포인터를 바로 다음에 두는 이유: 설계가 바뀔 가능성이 크다. x86의 `CopyFrom`은 `widest`로 접근 폭을 고르는데, `widest`는 남은 바이트 수만 보고 정렬을 보지 않는다 (`Internal/Codegen.antt`). rv64의 `Allows`(`riscv/refinement/specs/Processor.antt`)는 정렬된 접근만 허용한다. 그래서 복사 폭을 타입의 정렬에도 맞춰야 한다. 정렬을 컴파일할 때 모르는 경우를 어떻게 할지는 미확인.

### 코드의 정의 방식

x86은 코드를 관계(`Fragment`)로 정의한다. rv64의 baseline 명령은 모두 4바이트라서, 코드를 "`Plan` → 명령 목록"이라는 함수(`code_of`)로 정의한다. 생성기에 대한 정리는 "출력한 바이트가 그 목록의 인코딩과 같다"이다. `Never`는 목록이 없다는 뜻(`none`)이고, x86의 `Never`(어떤 코드도 만족하지 않는 조각)와 같은 역할이다.

### 분기의 코드 (2026-12-29)

- 분기의 점프는 앞으로만 간다. 각 부분의 코드는 "함수에서 그 뒤에 남은 명령 수"(`below`)와 "감싸는 블록마다 그 끝에 남은 명령 수"(`targets`)의 함수다. 그래서 라벨도, 나중에 채우는 재배치도 없다.
- 생성기는 본문을 끝에서부터 만든다. 점프를 쓸 때 거리를 이미 안다.
- 조건 분기는 4 KiB까지만 닿는다. 그래서 모든 분기는 바로 뒤의 `jal` 하나를 건너뛰는 모양이고, `jal`은 1 MiB까지 닿는다. 더 먼 점프는 거절한다.
- C 확장이 없으므로 4의 배수가 아닌 주소로 점프하면 트랩이다. 그래서 `bytes_implement`에 전제가 하나 늘었다: 함수의 진입 주소는 4의 배수다. 함수를 배치하는 단계(링크)가 이 전제를 지켜야 한다.

### 반복문의 코드와 증명 (2026-12-29)

- 반복문은 본문 뒤에 처음으로 돌아가는 `jal` 하나를 둔다. 본문이 끝나거나 `exit 0`이면 그 `jal`로 간다. 뒤로 가는 점프는 이것뿐이다.
- 생성기는 반복문의 본문을 따로 만든 뒤 `jal`을 붙인다. 본문 길이를 그때 안다. 중첩된 반복문은 깊이만큼 다시 복사된다.
- 정리의 불변식은 "함수의 시작" 또는 "반복문 머리"다. 머리는 `jal`의 자리로 정한다. 그래서 머리에서 다음 머리까지 MIR과 코드가 각각 한 걸음 이상 움직인다.
- 머리에서 그 뒤의 코드가 옳다는 증명을 불변식에 담으면 정의가 자기 자신을 포함한다. 그래서 불변식에는 함수 안의 자리(`At`, `refinement/lemmas/Places.antt`)만 자료로 담고, 증명은 그 자리에서 다시 만든다.

### 정수 연산의 코드 (2026-12-29)

vault 조회: 이 저장소에서 볼 수 있는 기록 없음.

- 지역 변수의 단어는 규약대로 넓혀져 있다. `u32`도 부호 확장이라서, 단어를 그대로 읽으면 `u32`의 값이 아니다. 비교는 순서가 보존되므로 단어로 해도 된다. 나눗셈, 나머지, 오른쪽 시프트는 값이 필요하므로 `u32`에는 하위 32비트만 보는 `divuw`, `remuw`, `srlw`를 쓴다.
- `u32`를 `u64`나 `i64`로 바꿀 때는 먼저 상위 32비트를 지운다(`slli`, `srli`). 다른 변환은 대상 타입으로 다시 넓히기만 하면 된다.
- 시프트 양의 타입은 왼쪽 피연산자와 다를 수 있다. 폭이 모두 2의 거듭제곱이라서 하위 비트만 남기면(`andi`) 나머지와 같다. 강제(`strict`) 시프트에서 범위를 넘는 양은 MIR에서 정의되지 않으므로 코드는 두 모드가 같다.
- `min`과 `max`는 분기 없이 비교 결과를 마스크로 만들어 고른다. 그래서 연산자의 코드는 모두 직선 산술 명령이고, 증명은 명령열 전체를 한 번에 실행하는 보조정리(`runs_straight`) 하나를 함께 쓴다. 임시 레지스터 `t2`가 하나 늘었다.
- `bool`의 단어는 `u8`의 0, 1과 같다. NAND와 NOT만 따로 만들고, 나머지는 `u8`의 코드를 쓴다.
- `bool`로 바꾸는 변환은 MIR에 뜻이 없으므로 거절한다.

### 포화 연산의 코드 (2026-12-30)

vault 조회 (2026-12-30): 첫 검색은 도구 오류로 실패했고, 두 번째 검색에서 이 주제의 기록은 없었다.

- 정확한 결과를 두 단어(`t2`가 상위, `t0`이 하위)로 만든 뒤, 타입의 범위로 자르는 코드(`clamp`) 하나를 모든 연산과 변환이 함께 쓴다. 타입마다 넘침을 따로 찾는 코드는 더 짧을 수 있지만, 연산과 타입의 조합마다 증명이 따로 필요해서 쓰지 않았다.
- `u32`의 단어는 부호 확장이라서 먼저 상위 32비트를 지워 실제 수로 만든다.
- `clamp`는 결과가 있는 쪽의 끝값을 `t1`에 만들고, 범위를 벗어났는지를 `t2`에 만든 뒤 `min`·`max`와 같은 마스크로 고른다. 분기가 없으므로 증명은 1c-1의 `runs_straight`를 그대로 쓴다.
- 부호 있는 나눗셈은 `-2^63 / -1`의 단어가 음수로 보이므로, 피연산자의 부호가 다를 때만 몫을 음수로 읽는다.
- 포화 나머지는 `strict`와 코드가 같다.
- `bool`에서 오는 포화 변환은 MIR에 뜻이 없으므로 거절한다.
- 임시 레지스터 `t3`, `t4`가 늘었다. 지역 변수는 스택에 있어서 충돌하지 않는다.

### 회전의 코드 (2026-12-30)

- RV64IM에는 회전 명령이 없다. 타입의 비트만 남긴 수를 오른쪽으로 `r`, 왼쪽으로 `w - r`만큼 옮겨 더한다(`w`는 타입의 폭, `r`은 `w`로 나눈 나머지).
- `r`이 0이고 `w`가 64이면 왼쪽으로 64만큼 옮겨야 하는데 `sll`은 하위 6비트만 본다. 그래서 1만큼 먼저 옮기고 `w - 1 - r`만큼 더 옮긴다. 명령이 하나 늘지만 증명에서 경우를 나눌 필요가 없다.
- 왼쪽 회전은 양의 부호를 바꾼 오른쪽 회전이다. MIR의 정의와 같은 모양이다.

### 비트 연산의 코드: 마스크 방식 (2026-12-30)

RV64IM에는 비트를 세거나 뒤집는 명령이 없다(Zbb, Zbc가 없다). 세 방식 가운데 C를 골랐다(사용자 결정).

| 방식 | 내용 | 판단 |
|---|---|---|
| A | 비트마다 도는 반복 | 기각 |
| B | 비트마다 펼친 직선 코드 | 기각 |
| C | 마스크로 여러 비트를 한꺼번에 처리 | 채택. 1c-2에 남은 비트 연산 모두에 쓴다 |

비트 세기의 코드:

- `count_ones`: 타입의 비트만 남기고, 이웃한 자릿수를 둘씩 더한다. 자릿수의 폭은 1, 2, 4, 8, 16, 32비트 순서다. 여섯 단계 뒤에 남는 수가 개수다.
- `leading_zeros`: 가장 높은 1 아래를 모두 1로 채운 뒤 세고, 타입의 폭에서 뺀다.
- `trailing_zeros`: `(x - 1) & !x`는 가장 낮은 1 아래의 자리만 1이다. 이것을 타입의 폭만큼 남기고 센다. `x`가 0이면 모든 자리가 1이라 폭이 나온다.
- 마스크는 가장 짧은 되풀이 단위에서 시작해 두 배씩 늘려 만든다. 64비트 상수를 그대로 만들면 11개가 드는데, 이 방법은 2~7개다.
- 길이는 `count_ones` 58개, `trailing_zeros` 61개, `leading_zeros` 72개다(피연산자를 읽고 결과를 쓰는 명령은 빼고).
- 결과는 64 이하라 어느 타입에도 맞는다. 그래서 좁히는 코드가 없다.

뒤집기의 코드:

- 이웃한 자릿수를 둘씩 맞바꾼다: `((x & M) << s) | ((x >> s) & M)`. 마스크 `M`은 비트 세기의 것과 같다.
- `swap_bytes`는 `s`가 8, 16, 32인 세 단계, `reverse_bits`는 1, 2, 4까지 더한 여섯 단계다. 언제나 64비트 전체를 뒤집는다.
- 좁은 타입의 비트는 뒤집은 뒤 워드의 맨 위에 있다. `64 - w`만큼 내리고 타입에 맞게 좁힌다.
- 길이는 `swap_bytes` 27~29개, `reverse_bits` 63~65개다.

## 범위 결정 (2026-12-28)

"범위 밖" 절의 "2.4 `Subset`에 없는 것"을 그대로 적용하면 다음과 같다. 2.4의 부분집합은 RV64IM이다.

- 부동소수점과 원자 연산을 쓰는 MIR은 rv64 생성기가 `Unsupported`로 거절한다. 거절해도 `IsCompiled`의 정리는 약해지지 않는다. 언제 거절하는지에 대한 계약이 원래 없기 때문이다.
- 따라서 3.4의 규약은 LP64D가 아니라 LP64부터 만든다. 부동소수점을 넣으려면 2단계 모델에 F·D를, 원자 연산을 넣으려면 A와 메모리 순서를 먼저 더해야 한다.

## 범위 밖

- quick, O3 생성기
- 벡터, 원자 연산 중 2.4 `Subset`에 없는 것
