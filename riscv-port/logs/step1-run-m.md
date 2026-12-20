# 1.4 후속: `M` 확장을 넣은 모델

## 변경

모듈 목록 앞에 `M_insts`를 추가했다. 나머지 입력은 `step1-run.md`와 같다.

```
M_insts;H;Zca;Zicbom_insts;Zicboz;Zicsr_insts;Zicfiss_regs;Zimop;Zaamo;Zicntr;Zkr;Sscofpmf;Zihpm;Ssqosid;postlude
```

| 단계 | 결과 |
|---|---|
| 생성 (`generated_lean_executable_rv64d`, 빌드 폴더 `build-m`) | 종료 코드 0, 353초 |
| 모델 패키지 `lake build` | `Build completed successfully (113 jobs).` |
| 에뮬레이터 빌드 | `Build completed successfully (292 jobs).` (모델 포함 합계 694초) |

## 실행 결과

테스트 바이너리 폴더의 `rv64ui-p-*`, `rv64um-p-*`, `rv64ua-p-*` 전부를 돌렸다. `rv64ua-p-lrsc`는 `step1-run.md`에서 제한 시간을 넘긴 것이 확인돼 이번에는 뺐다. 테스트마다 제한 시간 120초.

| 묶음 | 실행 | 통과 | 실패 |
|---|---|---|---|
| `rv64ui-p-*` | 54 | 53 | `rv64ui-p-fence_i` (`FAILURE: 668`) |
| `rv64um-p-*` | 13 | 13 | 없음 |
| `rv64ua-p-*` (`lrsc` 제외) | 18 | 18 | 없음 |

원자료: `step1-run-m-raw.txt`

## 사실로 확인된 것

1. `M_insts`를 넣으면 `rv64um` 13개가 모두 통과한다.
2. AMO 명령어(`rv64ua`에서 `lrsc` 제외 18개)는 통과한다.
3. 이 모델로 실행이 확인된 범위는 RV64I(`fence_i` 제외) + M + AMO다. LR/SC, F, D는 실행되지 않는다 (`step1-run.md`).
4. `rv64ui-p-fence_i`는 공식 목록에서도 빠져 있다 (`test/lean_emulator_test_files.cmake`의 주석).
