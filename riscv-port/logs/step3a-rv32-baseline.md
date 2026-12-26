# 3a.2 RV32 기준 동작 확인

날짜: 2026-12-26. 대상: `rv64-embedded`의 병합 커밋 `5d877227c` (부모: `a9e4e2b03`, `5128fb22a`). 작업 공간: x86_64 Linux, 2코어, 메모리 8,023 MiB.

## 도구

| 도구 | 버전 / 설정 |
|---|---|
| AnTT | 이 저장소의 `antt/`. `cargo +stable build --release --locked -j1 -p antt`, `CARGO_PROFILE_RELEASE_LTO=off`, `CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16`. 16분 52초 |
| Rust | 1.100.1 stable. 저장소가 지정한 `nightly-2026-08-15`는 `static.rust-lang.org`가 네트워크 허용 목록에 없어 설치 실패 |
| QEMU | 8.2.2 |
| GNU binutils (riscv64-unknown-elf) | 2.42 |

AnTT는 저장소가 지정한 툴체인·프로필로 빌드한 것이 아니다. 이 차이가 검사 결과에 영향을 주는지는 **미확인**이다.

## 결과

`.github/workflows/rv32im.yml`의 검사와 예제에 `gcd`를 더해 실행했다.

| 검사 | 결과 | 시간 |
|---|---|---|
| `antt check --no-cache --step-limit 10000000000 src` | 종료 코드 0. `RattleRV32` 26개 모듈, 선언 196개 승인, 0개 거부 | 7초 |
| `python3 -B cbuf/demo.py --no-cache` | 종료 코드 0. `correct` 0/9,796, `early` 260/9,796 stale read | 190초 |
| `python3 -B -m unittest -v test_rv32` | **59개 중 58개 통과, 1개 실패** (아래 참고) | 858초 |
| `gcd`에 틀린 기대값 22 | 종료 코드 1, 산출물 없음 (`expected main to return 22, MIR returned 21`) | - |

예제 (`--no-cache --run`, 모두 종료 코드 0, MIR = model = QEMU):

| 예제 | 결과 | 이미지 | 스택 | 명령어 |
|---|---:|---:|---:|---:|
| gcd | 21 | 572 B | 272 B | 281 |
| array_sum | 16 | 2,036 B | 480 B | 873 |
| word_array_sum | 137 | 1,492 B | 352 B | 609 |
| packet_bytes | 211 | 2,448 B | 448 B | 595 |
| tagged_byte | 137 | 1,580 B | 256 B | 333 |
| halfword_packet | 187 | 2,140 B | 464 B | 517 |
| indexed_bytes | 137 | 1,804 B | 448 B | 439 |

이미지 크기, 스택, 명령어 수는 `rattle/rv32im/README.md`의 표와 같다.

## 실패한 테스트

`test_word_kernel_rejects_a_different_answer_agreeing_at_zero`: 정리의 답을 `0`으로 바꾼 인증서를 AnTT가 거부하는지 보는 테스트다.

| 실행 | 설정 | 결과 |
|---|---|---|
| 전체 테스트 중 | 기본값 | 실패. `out of room: ... over its limit of 5529 MiB`. AnTT 출력: "This is no verdict on any text" |
| 단독 | 기본값 | 실패. 같은 메모리 한도 |
| 단독 | `-j 1 --process-memory 7100MiB` | 실패. 커널이 메모리 부족으로 프로세스를 종료 |
| 단독 | `-j 1 --memory-limit 3GiB` | **통과**, 27초 |

마지막 설정으로 바꾼 인증서를 직접 검사하면 종료 코드 1(거부)이고, `mir`과 `machine`에서 `TypeMismatch`가 난다. 종료 코드 3(판정 불가)이 아니다. 테스트 코드는 고치지 않았고, 환경 변수 `ANTT`로 다음 래퍼를 지정했다.

```sh
#!/bin/sh
c=$1; shift
[ "$c" = check ] && exec antt/target/release/antt check -j 1 --memory-limit 3GiB "$@"
exec antt/target/release/antt "$c" "$@"
```

(실제 실행 때는 `antt`의 절대 경로를 썼다.)

메모리가 더 큰 장비에서 기본 설정으로 통과하는지는 **미확인**이다.
