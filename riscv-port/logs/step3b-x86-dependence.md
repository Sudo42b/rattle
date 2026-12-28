# 3b 3.2: baseline 생성기의 x86 의존

날짜: 2026-12-28. 대상: `rattle/compiler/backend/codegen/baseline` (테스트 제외, 592개 파일).

## 분류

`python3 riscv-port/scripts/step3_x86_dependence.py`의 출력이다. "직접"은 x86 어셈블러, 레지스터, x86 모델의 이름이 나오는 파일이고, "간접"은 그런 파일을 몇 단계를 거쳐서라도 가져오는 파일이다. 무관한 파일의 목록도 같은 명령이 출력한다.

| 폴더 | 직접 | 간접 | 무관 |
|---|---|---|---|
| src | 54 (17119줄) | 16 (2985줄) | 3 (147줄) |
| specs | 18 (1764줄) | 15 (361줄) | 17 (408줄) |
| proofs | 78 (7706줄) | 31 (1227줄) | 16 (429줄) |
| lemmas | 19 (4526줄) | 5 (944줄) | 2 (49줄) |
| refinement | 246 (81348줄) | 29 (6295줄) | 43 (3033줄) |
| 합계 | 415 (112463줄) | 96 (11812줄) | 81 (4066줄) |

한계: 텍스트의 import만 따라간다. 부모 모듈이 다시 내보낸 이름은 놓칠 수 있으므로 "무관"은 상한이다. `logs/prep-sources.md` D의 409개와 직접 의존 수가 다른 것은 찾는 이름을 넓혔기 때문이다.

## 무엇을 바꿔야 하는가

생성기의 증명은 x86 모델을 직접 쓰지 않는다. 다음 층을 거친다.

| 층 | x86 | 내용 |
|---|---|---|
| 명령 | `x86/assembler/src/instruction.rt` | 생성기가 쓰는 `Instruction` |
| 작은 머신 | `x86/assembler/specs/Machine.antt` | `Core`와 `execute`. 생성기의 증명은 이것만 다룬다 |
| 규약 | `baseline/refinement/specs/Convention.antt` | 레지스터에 역할을 준다 |
| 모델과의 연결 | `x86/assembler/specs/Follows.antt`, `x86/assembler/theory` | 작은 머신이 실제 프로세서를 따른다는 것 |

rv64판은 이 네 층을 새로 만들고, 그 위의 `src`, `specs`, `proofs`, `refinement`를 옮긴다. 직접 의존하는 코드가 11만 줄을 넘으므로 이름만 바꾸는 작업이 아니다. x86과 달라서 설계가 바뀌는 곳은 다음과 같다.

| x86 | rv64 |
|---|---|
| `Core.flags`와 `Condition` | 플래그가 없다. 비교와 분기를 한 명령이 하거나 결과를 레지스터에 둔다 |
| 메모리 피연산자 (`Source.Mem`) | 없다. 먼저 레지스터로 읽는다 |
| 32비트 즉치와 오프셋 | 12비트다. 더 크면 `LUI`와 임시 레지스터가 필요하다 |
| `Adc`, `Sbb` | 없다. 올림을 `SLTU`로 만든다 |
| `Div`가 `rdx:rax`를 나누고 0으로 나누면 트랩 | 64비트끼리 나누고 트랩이 없다 |
| `Call`과 `Ret`이 스택에 복귀 주소를 둠 | `ra`에 둔다. 함수가 저장해야 한다 |
| `Cmov`, `Rorx`, `Popcnt`, `Lzcnt`, `Tzcnt` | RV64IM에 없다. 여러 명령으로 만든다 |

## 2단계 모델에 없는 것

`rattle/rv64-model/src/Syntax.antt`의 `Instruction`과 x86 `Instruction`을 대조했다.

| x86 명령 | 필요한 확장 | 2단계 모델 |
|---|---|---|
| `Locked` (교환, 더하기, 비교 후 교환) | A | 없음 |
| `ToXmm`, `Float`, `MulAdd`, `Ucomis`, 변환 4종 | F, D | 없음 |
| `LoadWide` 등 32바이트 명령 | V. 스칼라 명령으로 대신할 수 있다 | 없음 |
| `Pause` | Zihintpause. 없어도 된다 | 디코드하지 않음 |
| `Syscall` | `ECALL` | 없음 |

`refinement/x86`, `refinement/threads`, `refinement/linux`가 하는 일(페이지, 스레드, 시스템 콜)은 rv64에 대응하는 것이 없다. 계획: `IsCompiled`의 rv64판은 작은 머신 위에서 말하고, 실제 머신까지의 연결은 4단계에서 한다.
