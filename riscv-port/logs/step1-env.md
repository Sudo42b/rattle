# 1.1 환경 설치 기록

날짜: 2026-12-20. 작업 공간: x86_64 Linux, 2코어, 메모리 7 GiB.

| 도구 | 설치 방법 | 확인 출력 |
|---|---|---|
| Sail 0.20.3 | `https://github.com/rems-project/sail/releases/download/0.20.3-binary/sail-Linux-x86_64.tar.gz` | `Sail 0.20.3 (sail2 @ 60695b1ea377048f0adc39c62671cd099b2ed9f6)` |
| GMP | `apt-get install libgmp-dev` | 설치 성공 |
| elan | `https://github.com/leanprover/elan/releases/latest/download/elan-x86_64-unknown-linux-gnu.tar.gz` | `~/.elan/bin`에 설치 |
| Lean 4.29.0 | `https://github.com/leanprover/lean4/releases/download/v4.29.0/lean-4.29.0-linux.tar.zst`를 풀고 `elan toolchain link leanprover/lean4:v4.29.0` | `Lean (version 4.29.0, x86_64-unknown-linux-gnu, commit 98dc76e3c0a9b856c9b98726b713fb04fab16740, Release)` |

## 실패한 시도

| 시도 | 결과 |
|---|---|
| Sail 0.20.3을 `0.20.3-linux-binary/sail.tar.gz`, `0.20.3/sail.tar.gz` 주소로 내려받기 | 404. 0.19.1까지는 `<ver>-linux-binary/sail.tar.gz` 형식이었다. 0.20.x는 `<ver>-binary/sail-Linux-<arch>.tar.gz` 형식이다 (sail-riscv `.github/actions/sail-setup/action.yml` 154행) |
| Sail 0.19.1로 sail-riscv HEAD 구성 | `model/CMakeLists.txt` 41행의 `execute_process`가 종료 코드 2로 실패. sail-riscv HEAD는 0.20.3을 요구한다 |
| `elan toolchain install leanprover/lean4:v4.29.0` | `release.lean-lang.org`가 이 작업 공간의 네트워크 허용 목록에 없어 실패. GitHub 릴리스로 대신 설치 |
| sail-riscv HEAD를 `-DDOWNLOAD_CPP_DEPENDENCIES` 기본값(ON)으로 구성 | softfloat를 `github.com/.../archive/...tar.gz`에서 받다가 403. Lean 대상에는 C++ 의존성이 필요 없으므로 `OFF`로 둔다 (`lean_emulator/README.md`도 `FALSE`로 둔다) |
