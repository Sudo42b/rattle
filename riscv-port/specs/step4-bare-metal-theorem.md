# 4단계: Linux 대신 bare-metal 머신 기준으로 최종 정리 재정의

상태: **계획**. 3단계가 끝나야 착수할 수 있다.

## 목표

x86 판의 최종 정리 `IsCompiledFrom`은 "x86-64와 Linux 모델 위의 프로세스"에 대한 것이다. 이를 "rv64 hart 하나가 M-mode에서 Linux 없이 실행하는 펌웨어"에 대한 정리로 바꾼다. 대상 하드웨어는 GTX NPU의 PE Core(rv64g)다.

## 근거 사실

| 사실 | 근거 |
|---|---|
| `IsCompiledFrom`은 검증된 빌드의 실행 파일에 대해 각 백엔드가 증명하는 정리이며, 계약을 x86-64와 Linux 모델 위의 프로세스까지 전달한다 | `rattle/compiler/backend/refinement/README.md` 1~3행 |
| 정리 내용: 실행 파일의 모든 fair run은 MIR의 fair run에 대응한다(프로세스가 kill되지 않는 한). 각 스레드는 같은 시스템 콜을 같은 순서로 하고, 두 run은 같은 방식으로 끝난다 | 같은 README "The theorem" |
| 정리의 문장은 신뢰 기반에 속한다. 관련 파일: `behavior/src/Behavior.antt`, `linux/specs/Executable.antt`(`IsCompiledFrom`), `linux/specs/Claim.antt`, `codegen/specs/Program.antt` | 같은 README "Reading order" |
| `refinement/linux` 53,534줄, `refinement/threads` 43,479줄, `x86-model/x86-user` 48,932줄 | `00-facts.md` 0.4 |
| 커널 개발에는 freestanding 타깃, 하드웨어 모델, 호출 규약을 따르지 않는 어셈블리 스텁이 필요하다 | `README.md` 86행 |
| x86 모델의 `Defined`는 port나 MSR 접근이 장치를 움직이지 않는 `closed` 기계를 위한 것이다 | `x86-model/x86/docs/THEOREMS.md` "Statements about runs" |
| 대상 PE Core는 RISC-V rv64g다 | 사용자 진술 |

## 미확인 항목 처리 현황 (2026-12-20)

| 항목 | 상태 | 결과 / 필요한 것 | 기록 |
|---|---|---|---|
| `Behavior`의 관찰 동작이 시스템 콜에 묶인 범위 | 확인됨 | 관찰 동작 = 시스템 콜 요청·응답 순서 + OS 자원 장부. `Event`, `SystemRequest`는 MIR 의미론(`logic/semantics/denotation/src/Platform.antt`)에 있다 | `logs/prep-sources.md` G |
| PE Core 특권 모드·CSR 목록 | **사용자 자료 필요** | 비공개 저장소(ISS, 펌웨어) 열람 허가 또는 문서 제공 | — |
| PE Core 메모리 맵·펌웨어 진입점 | **사용자 자료 필요** | 위와 같음 | — |
| 인터럽트·예외 경로 | **사용자 자료 필요** | 위와 같음 | — |
| 커스텀 명령어 유무와 인코딩 | **사용자 자료 필요** | 위와 같음 | — |
| Open Rattle의 freestanding 타깃 계획 | **미확인** | 열람 실패 | `logs/prep-sources.md` H |

PE Core 자료는 회사 비공개 정보일 수 있다. 이 fork(`Sudo42b/rattle`)는 공개 저장소이므로, 그 내용은 이 브랜치에 올리지 않고 비공개 위치에 둔다. 이 spec에는 "확인됨" 여부와 비공개 기록의 위치만 적는다.

## 하위 작업 (계획)

| ID | 작업 | 완료 조건 |
|---|---|---|
| 4.1 | 위 미확인 항목 확인 후 이 spec 갱신 | 각 항목이 사실로 바뀜 |
| 4.2 | bare-metal 관찰 동작 정의: 시스템 콜 대신 무엇을 관찰할지(MMIO 쓰기 순서 등)를 4.1의 사실로 정한다 | `Behavior`의 rv64 bare-metal 판 초안 |
| 4.3 | 머신 모델: rv64 hart 1개 + 4.1의 메모리 맵. 장치는 `closed`로 둔다 | AnTT 정의가 `antt check` 통과 |
| 4.4 | 시작 코드(스택 설정, `.bss` 초기화)를 `asm fn`으로 작성하고 그 계약을 적는다 | 계약과 증명이 `antt check` 통과 |
| 4.5 | `IsCompiledFrom`의 bare-metal 판 진술과 증명 | `antt check` 통과 |
| 4.6 | 예제 펌웨어 하나를 실제 PE Core(또는 FPGA)에서 실행 | 실행 결과 기록 |

## 범위 밖

- 여러 hart, 동시성, RVWMO
- 4.1에서 확인되지 않은 커스텀 명령어
