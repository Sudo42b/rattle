# riscv-port

Rattle의 검증 파이프라인을 RISC-V(rv64)로 옮기기 위한 작업 공간입니다. 이 디렉터리는 `anthropics/rattle` 커밋 `3237c1496bb7566637d2bacf51c67d8c984d4e56`(2026-12-17)을 fork한 `Sudo42b/rattle`의 `riscv-port` 브랜치에서 시작했고, 3a단계는 `rv64-embedded` 브랜치에서 진행합니다. 외부 출처는 [ORIGIN.md](ORIGIN.md)에 있습니다.

## 작업 규칙

1. **단계마다 spec 파일을 먼저 쓴다.** 각 단계는 `specs/stepN-*.md`에 하위 작업, 입력, 산출물, 완료 조건을 적은 뒤에 수행한다.
2. **사실만 적는다.** spec과 로그의 모든 주장에는 근거를 단다. 근거는 다음 중 하나다.
   - 저장소 안의 파일 경로 (커밋 고정)
   - 실행한 명령과 그 출력 (`logs/`에 보관)
   - URL과 조회 시각
3. **모르는 것은 "미확인"으로 적는다.** 추정으로 빈칸을 채우지 않는다. 미확인 항목에는 확인 방법을 함께 적는다.
4. **계획과 사실을 구분한다.** spec의 "하위 작업"과 "완료 조건"은 계획이다. "근거 사실" 절에만 확인된 사실을 적는다.

## 단계

| 단계 | spec | 내용 | 상태 |
|---|---|---|---|
| 0 | [specs/00-facts.md](specs/00-facts.md) | 출발점 사실 정리 (버전, 구조, 외부 참고) | 작성됨 |
| 1 | [specs/step1-sail-rv64-lean.md](specs/step1-sail-rv64-lean.md) | sail-riscv에서 rv64 Lean 모델 생성 | 완료 (2026-12-20) |
| 2 | [specs/step2-antt-model.md](specs/step2-antt-model.md) | 그 모델을 AnTT로 옮기고 디코더·인코더 정리 재증명 | 완료 (2026-12-27) |
| 3a | [specs/step3a-rv64-embedded.md](specs/step3a-rv64-embedded.md) | 참조 프런트엔드 기반 rv64 bare-metal 경로 (이미지별 검사) | 진행 중 |
| 3b | [specs/step3-baseline-backend.md](specs/step3-baseline-backend.md) | baseline 생성기를 RISC-V로 포팅 | 계획 |
| 4 | [specs/step4-bare-metal-theorem.md](specs/step4-bare-metal-theorem.md) | Linux 대신 bare-metal 머신 기준으로 최종 정리 재정의 | 계획 |

## 착수 전 확인 현황 (2026-12-20)

| 구분 | 내용 | 기록 |
|---|---|---|
| 소스를 읽어 확인 | AMO 표현, 페이지 워크, 번역기 구조, baseline의 x86 의존, ABI, Bazel, 관찰 동작 정의 | `logs/prep-sources.md` |
| 도구를 실행해 확인 | lean-sail `v10`, AnTT 빌드, x86 AnTT 검사, 증명용 Lean 대상 | `logs/prep-tools.md` |
| 남은 미확인 | Open Rattle 이슈·로드맵 (열람 실패), 번역기의 실제 적용 가능성 (Lean 버전 선행) | 각 spec의 "처리 현황" |
| 사용자 확인 필요 | 32 GiB 이상 빌드 장비, PE Core 자료(특권 모드, CSR, 메모리 맵, 인터럽트, 커스텀 명령어) | `specs/step3-*`, `specs/step4-*` |

## 디렉터리

| 경로 | 내용 |
|---|---|
| `specs/` | 단계별 spec |
| `scripts/` | 단계를 재현하는 스크립트 |
| `logs/` | 실행 기록과 결과 (명령, 버전, 출력 요약) |
