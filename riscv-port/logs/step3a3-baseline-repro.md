# 3a.3.0 회귀 기준 재현

날짜: 2026-12-26. 대상: `855bd80ea` (소스 변경 없음). 장비: x86_64 Linux (WSL2), 24코어, 메모리 98 GiB.

## 도구

| 도구 | 버전 / 설정 |
|---|---|
| AnTT | `cargo build --release --locked -j 14 -p antt`. 저장소가 지정한 `nightly-2026-08-15`와 release 프로필(fat LTO, codegen-units 1) 그대로. 14분 50초 |
| QEMU | 8.2.2. `qemu-8.2.2.tar.xz`를 `download.qemu.org`에서 받아 `riscv32-softmmu`만 빌드. GPG 서명은 공개 키가 없어 확인하지 못함 |
| GNU binutils (riscv64-unknown-elf) | `as` 2.46, `ld`와 `objcopy` 2.44 |

배포판의 QEMU 6.2.0은 쓸 수 없다. `rv32.py`의 `zawrs` 옵션과 테스트의 `one-insn-per-tb` 옵션을 거부한다.

## 결과

명령: `python3 -B riscv-port/scripts/step3a3_regression.py --tests --jobs 5`. 종료 코드 0, 전체 5분 51초.

| 검사 | 결과 |
|---|---|
| `antt check --no-cache --step-limit 10000000000 src` | 종료 코드 0. 26개 모듈, 선언 196개 승인, 0개 거부 |
| 예제 7개 (`--no-cache --run`) | 모두 종료 코드 0. MIR = model = QEMU. 크기, 스택, 명령어 수가 기준과 같음 |
| `sha256sum -c step3a-rv32-elf.sha256` | 7개 모두 OK. binutils 버전이 달라도 해시가 같으므로 새 기준을 만들지 않음 |
| 통합 테스트 | 59개 모두 통과. 건너뛴 테스트 없음 |

테스트는 스크립트가 하나씩 별도 프로세스와 캐시로 나눠 5개씩 동시에 실행했다.

## 기준 로그의 미확인 항목

| 항목 | 결과 |
|---|---|
| 저장소 지정 툴체인·프로필로 빌드한 AnTT의 검사 결과가 다른지 | 위 검사에서는 차이 없음 |
| 메모리가 큰 장비에서 `test_word_kernel_rejects_a_different_answer_agreeing_at_zero`가 기본 설정으로 통과하는지 | 통과 (71초) |

`cbuf/demo.py`는 3a.3의 회귀 확인에 없어서 실행하지 않았다.
