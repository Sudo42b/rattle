# 2단계 실행 기록: rv64 AnTT 모델 (2026-12-27)

대상: `rattle/rv64-model`. 원본: sail-riscv `92079109706b802ead111cbe0be173f7917d5faa`.

## 정리와 검사

`antt check --no-cache src` (`rattle/rv64-model`에서):

| 항목 | 결과 |
|---|---|
| 모듈 | 13 |
| 선언 | 128개 승인, 거부 0, 구멍 0 |
| `axiom` | 없음 (`grep`) |
| 소요 시간 | 12.25초 |

| 정리 | 내용 |
|---|---|
| `RoundTrip.decode_encode` | `supported i`이면 `decode (encode i) ≡ some i` |
| `RoundTrip.encode_fits` | `supported i`이면 `encode i < 2^32` |
| `Complete.encode_decode` | `w < 2^32`이고 `decode w ≡ some i`이면 `encode i ≡ w`이고 `supported i` |

## Lean 모델 생성

| 항목 | 값 |
|---|---|
| Sail | 0.20.3 |
| Lean | 4.29.0 |
| lean-sail | `v6`: 태그 객체 `9339819b05c539edf6fcf8f05829239759550ecb`, 커밋 `c816ea7ad03cce98d51acee252540fd4215fede8` |
| 생성 | 41분 43초. 1단계 장비에서는 353초였다. 느린 원인은 미확인 |
| `lake build` | 113개 작업 성공, 8분 32초 |

## 비교

`python3 -B compare.py --lean <Lean_RV64D_executable> --seed N`. Lean의 답을 등식으로 바꾸고 AnTT가 `refl`로 검사한다.

| 시드 | 디코딩 워드 | 그중 힌트 | 제외한 부동소수점 워드 | 실행: 정상 종료 | 실행: 메모리 거절 | 거부된 등식 |
|---|---|---|---|---|---|---|
| 1 | 20,698 | 293 | 30 | 1,882 | 33 | 0 |
| 2 | 20,702 | 304 | 26 | 1,879 | 33 | 0 |
| 3 | 20,696 | 314 | 32 | 1,881 | 33 | 0 |
| 4 | 20,695 | 330 | 33 | 1,881 | 33 | 0 |
| 5 | 20,693 | 294 | 35 | 1,883 | 33 | 0 |

범위 안의 명령어는 종류마다 실행 비교에 들어갔다. 시드 1~5에서 가장 적은 것이 8회다.

### 첫 실행에서 어긋난 것

| 어긋난 것 | 원인 | 처리 |
|---|---|---|
| `auipc x0` 270개 | Sail은 landing pad가 켜져 있을 때만 `lpad`로 읽는다 (`zicfilp_insts.sail` 20행, `zicfilp_regs.sail` 38행). 리셋 뒤에는 꺼져 있다. AnTT 모델은 늘 뺀다 | 힌트 워드로 분류해 `decode_fields`와 비교 |
| 매핑되지 않은 주소 33건 | Sail은 메모리 요청을 내기 전에 거절한다. AnTT 모델은 요청한 뒤 거절당한다 | 요청한 주소를 Sail의 `mtval`과 비교 |
| 부동소수점 load/store 30개 | 생성할 때 부동소수점 모듈을 뺐고, Lean이 `Pattern match failure`로 멈춘다 | opcode `0x07`, `0x27`에 한해 제외하고 개수를 출력 |

모델의 정의는 고치지 않았다.

### 비교가 오류를 잡는지

모델 사본을 일부러 고장 낸 뒤 시드 1로 비교했다.

| 고장 | 거부된 등식 |
|---|---|
| `SRAW`의 이동량을 6비트로 | 3 |
| `BGEU`를 `>`로 | 10 |
| `MULHSU`의 둘째 값을 부호 있게 | 3 |
| `JAL` 오프셋의 부호 비트를 20번으로 | 29 |
| 0으로 나눈 몫을 1로 | 51 |
| `LOAD`의 부호 확장을 반대로 | 56 |
| `prefetch` 판별값 3을 2로 | 3 |

## 확인하지 않은 것

- 모델과 Sail의 일치는 시험한 입력에서만 확인했다. 증명이 아니다.
- `zca = false`일 때의 점프 트랩은 비교하지 않았다. 생성한 모델은 Zca가 켜져 있다.
- landing pad가 켜진 상태, Machine 모드가 아닌 상태, 인터럽트가 걸린 상태는 비교하지 않았다. 모델 범위 밖이다.
- `rattle/rv64im/src/Machine.antt`가 이 모델과 일치하는지는 이 단계에서 증명하지 않았다. 3a.6에서 증명했다 (`step3a6-agreement.md`).

## 회귀

| 검사 | 결과 |
|---|---|
| `step3a4_regression.py` | 78/78, 라이브러리 342개 선언, 거부 0 |
| `step3a3_regression.py --tests` | 59/59, rv32im 예제 7개의 ELF 해시 동일 |
