# 1.4 Lean 에뮬레이터 실행 기록

## 테스트 바이너리

- 출처: `https://github.com/riscv-software-src/sail-riscv-tests/releases/download/2026-08-20/riscv-tests.tar.gz`
- 버전 근거: sail-riscv `92079109` 의 `test/sail_riscv_tests_version.txt` = `2026-08-20`
- 공식 Lean 테스트 목록: `test/lean_emulator_test_files.cmake`. `rv64ui-p-*` 50개만 있고, `rv64ui-p-fence_i`는 주석으로 "does not work at the moment"라고 빠져 있다.

## 판정 방법

에뮬레이터가 마지막 줄에 `SUCCESS`를 출력하고 종료 코드 0이면 통과. 실패하면 `FAILURE: <n>`을 출력한다. 테스트마다 제한 시간 300초.

## 결과 (모듈 목록 = `lean_emulator/README.md` 목록)

| 묶음 | 결과 | 출력 |
|---|---|---|
| 공식 목록 `rv64ui-p-*` 50개 | 50개 통과 | `SUCCESS` |
| `rv64ua-p-amoadd_d` (목록 밖) | 통과 | `SUCCESS` |
| `rv64ui-p-fence_i` | 실패 (종료 코드 156) | `FAILURE: 668` |
| `rv64um-p-mul`, `rv64um-p-div` | 실패 (156, 157) | `FAILURE: 668`, `FAILURE: 669` |
| `rv64ua-p-lrsc` | 300초 제한 시간 초과 | 시작 직후 `TODO: match_reservation` panic 메시지 |
| `rv64uf-p-fadd`, `rv64ud-p-fadd` | 실패 (종료 코드 2) | `TODO: riscv_f32Add` panic 메시지 후 `FAILURE: 2` |

원자료: `step1-run-raw.txt`

## 사실로 확인된 것

1. 공식 목록 50개는 모두 통과한다. 완료 조건(테스트 pass 판정 일치)을 만족한다.
2. `M` 확장은 이 모듈 목록에 없다. 목록(`H;Zca;Zicbom_insts;Zicboz;Zicsr_insts;Zicfiss_regs;Zimop;Zaamo;Zicntr;Zkr;Sscofpmf;Zihpm;Ssqosid;postlude`)에 `M_insts`가 없고, `postlude`의 `requires`에도 없다 (`92079109` 기준 `model/riscv.sail_project` 589행). `rv64um` 실패와 일치한다.
3. LR/SC와 F·D는 `logs/step1-structure.md`의 "구현되지 않은 부분"과 같은 함수에서 멈춘다 (`match_reservation`, `riscv_f32Add`).
4. 성공한 실행에서도 `TODO: cancel_reservation` 메시지가 나온다 (`rv64ui-p-add`, `rv64um-p-mul` 출력 첫 줄). panic 후 실행이 계속된다.

## 후속 실험

- `M_insts`를 모듈 목록 앞에 추가해 다시 생성·빌드·실행한다 (`step1-run-m.md`).
