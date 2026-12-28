# 3b 3.1: x86 기준 컴파일러 빌드

날짜: 2026-12-28 ~ 2026-12-29. 결과: **성공**.

## 환경

| 항목 | 값 |
|---|---|
| 소스 | 업스트림 `3237c1496bb7566637d2bacf51c67d8c984d4e56`, 별도 worktree, 수정 없음 |
| 장비 | AMD Ryzen 9 5900X, WSL2에서 24스레드, 메모리 98 GiB |
| rustc | 1.99.0-nightly (d453bdd8f 2026-08-14), target `x86_64-unknown-linux-musl` 추가 |
| gcc | 11.4.0 |
| Bazelisk / Bazel | 1.31.0 / 9.3.1 (`.bazelversion`) |

## 빌드

`JOBS=18 nice -n 10 ./bootstrap.sh`. 종료 코드 0.

| 단계 | 시작 |
|---|---|
| 0 | 12-28 22:14:48 |
| 2 | 12-29 01:09:31 |
| 3 | 12-29 02:11:52 |
| 4 | 12-29 02:26:18 |
| 5 | 12-29 02:29:56 |
| 끝 | 12-29 02:33:01 |

모두 4시간 18분 걸렸다. 마지막 출력은 `Stages 4 and 5 are equal. The compiler is build/rattle, and no theorem covers it.`이다.

`build/rattle`: 111,869,920바이트, sha256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`.

## 예제

업스트림 `rattle/README.md`의 명령을 그대로 썼다.

| 예제 | 증명 | 결과 |
|---|---|---|
| `echo hello \| bazel run //tests/programs/cat` | 함. 라이브러리의 증명 검사를 포함해 266초 | `hello`, 종료 코드 0 |
| `rattle build --unproved`로 만든 `tests/first_programs/bank` | 안 함 | 계좌 두 개와 `total: 150.50` 출력, 종료 코드 0 |

## 실행하지 않은 것

- `bazel test //...` (12코어에서 약 90분)와 `//compiler:proved` (약 45분). 업스트림의 증명이 이 장비에서 통과하는지는 **미확인**이다.
