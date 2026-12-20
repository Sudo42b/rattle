# 2단계: rv64 모델을 AnTT로 옮기고 디코더·인코더 정리 재증명

상태: **계획**. 1단계의 1.5~1.7 결과가 나온 뒤 이 spec을 갱신하고 착수한다.

## 목표

1단계에서 만든 rv64 Lean 모델을 Rattle의 백엔드가 쓸 수 있는 AnTT 모델로 만든다. x86 모델이 갖춘 것 중 백엔드가 실제로 쓰는 부분(명령어 의미, 디코더·인코더 정리)을 rv64에 대해 갖춘다.

## 근거 사실

| 사실 | 근거 |
|---|---|
| x86 모델은 Lean(`lean/`, 기준)과 AnTT(`antt/`) 두 벌로 쓰여 있고, 파일과 이름은 `antt/README.md`가 적은 차이 외에는 같다 | `x86-model/x86/README.md` 3행 |
| 명령어는 트리(`Prog`)를 나타낸다. 노드는 기계의 나머지에 대한 요청이고, 답마다 하위 트리가 하나 있다 | `x86-model/x86/README.md` 5행 |
| AnTT에서는 Lean의 `Prop`이 타입이고 `∃`은 이름 붙은 첫 성분을 가진 `×`이며, 존재 증명은 증인을 만들어야 한다 | `x86-model/x86/antt/README.md` "Logic" |
| 백엔드는 Lean 모델이 AnTT 모델과 같다고 가정한다 (테스트만 함) | `rattle/compiler/backend/refinement/README.md` 21행 |
| 디코더·인코더 관련 정리(`EncodePortablyDecodes`, `PortableEncodingsDecode`, `EncodePortablyComplete` 등)가 Lean과 AnTT 양쪽에서 증명돼 있다 | `x86-model/x86/README.md` 31행, 43~44행 |
| 백엔드가 보는 모델 보조정리 7개 라이브러리: `words`, `arithmetic`, `floats`, `decoding`, `execution`, `instructions`, `process` | `rattle/compiler/backend/refinement/model/README.md` |
| AnTT를 쓰기 전에 `skills/antt/SKILL.md`를 읽어야 한다 | `AGENTS.md` |
| Lean 컴파일 결과를 AnTT로 옮기는 번역기가 있다 (`antt/mathlib/tools/port/`, 실행은 `tools/run.sh`). 대상은 `grh`, `mathlib`, `small`, `base`, `client`, `held`, `library`로 고정돼 있다 | `antt/mathlib/DETAILS.md` 16행, `antt/mathlib/tools/run.sh` 6~24행 |
| 그 번역기의 요구 사항: Lean 4.35.0, Python 3.10+, Cargo 1.82+, AnTT release 빌드 | `antt/mathlib/README.md` 15행 |
| 번역된 정리가 Lean 원본과 같은 뜻이라는 증명은 없다 | `antt/mathlib/DETAILS.md` 71행 |

## 1단계에서 확인된 사실

| 사실 | 근거 |
|---|---|
| sail 출력의 명령어 의미는 `FreeM` free monad이고, 효과는 레지스터·메모리·barrier·TLB 등이다. x86 `Prog`와 같은 계열이지만 레지스터를 요청으로 다룬다 | `logs/step1-interface-map.md` |
| F, D, LR/SC 관련 함수는 executable 판에서 `panic`, 증명용 판에서 `axiom`이다 | `logs/step1-structure.md` |
| 실행이 확인된 범위는 RV64I(`fence_i` 제외) + M + AMO | `logs/step1-run-m.md` |
| lean-sail `v6`는 Lean 4.33.1과 4.35.0에서 빌드되지 않는다 | `logs/step1-lean-version.md` |

## 미확인 항목 처리 현황 (2026-12-20)

| 항목 | 상태 | 결과 | 기록 |
|---|---|---|---|
| AMO가 sail 효과로 어떻게 표현되는가 | 확인됨 | 전용 효과 없음. `mem_write_ea` → `mem_read` → `mem_write_value` 세 호출, 원자성은 `access = Atomic ...` 값으로만 표시 | `logs/prep-sources.md` A |
| 페이지 테이블 워크가 `memRead`로 이루어지는가 | 확인됨 | 그렇다. `read_pte`가 `mem_read (Load PageTableEntry) ...` | `logs/prep-sources.md` B |
| lean-sail `v10` + Lean 4.34.1로 빌드되는가 | 확인됨 | 실패. lean-sail은 빌드되나 생성 코드에서 오류 250개 | `logs/prep-tools.md` A |
| Lean 4.33.1 / 4.35.0 | 확인됨 | 둘 다 lean-sail `v6`에서 실패 | `logs/step1-lean-version.md` |
| AnTT 번역기를 sail 패키지에 쓸 수 있는가 | 부분 확인 | dump 도구에 모듈·뿌리 지정 옵션이 있으나 Lean 4.35.0 빌드가 선행 조건이고, 지금은 그 조건을 만족하지 못함. 실제 번역 가능 여부는 미확인 | `logs/prep-sources.md` C |
| AnTT 검사기를 이 작업 공간에서 빌드·실행할 수 있는가 | 확인됨 (조건부) | 저장소 설정 그대로는 메모리 부족. LTO를 끈 stable 빌드로 성공, x86 모델 검사 통과(459 모듈, 9,942 선언, 0 거부, 18초) | `logs/prep-tools.md` B, C |
| 증명용 Lean 대상이 빌드되는가 | 확인됨 | 성공. 공리 75개(`RiscvExtras.lean`) | `logs/prep-tools.md` D |
| Open Rattle의 ARM64 ISA 모델 작성 방식 | **미확인** | 이슈·로드맵 열람 실패. 공개된 다른 ARM64 포팅들은 백엔드를 검증하지 않았다고 밝힘 | `logs/prep-sources.md` H |

### 이 결과로 바뀐 판단 근거

- 2.3의 선택지 (a) 번역기 경로는 Lean 버전 문제(4.29.0 ↔ 4.35.0)를 먼저 풀어야 한다. 그 방법(새 Sail로 재생성, 또는 lean-sail `v6`를 4.35.0에 맞게 수정)은 아직 정하지 않았다.
- 2.4 `Subset`의 출발점은 1단계에서 실행이 확인된 RV64I(`fence_i` 제외) + M + AMO다. F, D, LR/SC는 sail 출력에 의미가 없다.
- 2.5는 레지스터를 값으로 다루는 x86 `Isa` 형태와, 요청으로 다루는 sail 형태 중 하나를 골라야 한다 (`logs/step1-interface-map.md`).

## 하위 작업 (계획)

| ID | 작업 | 완료 조건 |
|---|---|---|
| 2.1 | AnTT 검사기 빌드, `x86-model/x86/antt`에 `antt check X86` 실행해 기준 동작 확인 | 종료 코드 0, 선언 수 기록 |
| 2.2 | 위 미확인 항목 5개를 확인하고 이 spec 갱신 | 각 항목이 사실 또는 "불가 + 근거"로 바뀜 |
| 2.3 | 옮기는 방법 결정: (a) `tools/port` 번역, (b) 손으로 작성, (c) Sail에 AnTT 출력 추가 중 2.2의 사실로 가능한 것 선택 | 선택 근거가 2.2 결과에 연결돼 있음 |
| 2.4 | rv64 범위 고정: 백엔드가 낼 명령어 집합(`Subset`에 해당)을 정한다. x86의 `refinement/x86/specs/Subset.antt`를 형식 참고 | `Subset` 초안과, 포함한 확장마다 sail 모듈 이름 |
| 2.5 | AnTT rv64 모델: 상태, 명령어 의미, 요청 인터페이스 | `antt check` 통과 |
| 2.6 | 디코더·인코더 정리: 인코딩한 바이트를 디코딩하면 원래 명령어가 된다 (2.4 범위 안에서) | 정리가 증명되고 `antt check` 통과 |
| 2.7 | Lean 모델과 AnTT 모델의 일치 테스트 (x86과 같은 수준: 테스트) | 테스트 방법과 결과 기록 |

## 범위 밖

- 메모리 순서(RVWMO). 1 hart만 다룬다.
- 페이징, 가상화(H), 벡터(V).
