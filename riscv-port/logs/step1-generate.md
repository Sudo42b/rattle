# 1.2 Lean 정의 생성 기록

## 시도 1: sail-riscv HEAD + Sail 0.20.3 바이너리 → 실패

- sail-riscv: `63268e3e764eba0fb5b2ae508a1ef15f25d35b33` (2026-12-18)
- 대상: `generated_lean_rv64d`, `generated_lean_executable_rv64d`
- 모듈: `lean_emulator/README.md` 목록
- 결과: 두 대상 모두 `FAILED`. 같은 오류로 Sail 타입 검사에서 멈춤.

```
Type error:
extensions/Sdtrig/sdtrig_regs.sail:32.40-62:
32 |register written_trigger_index : option((trigger_index, tdata)) = None()
   |                                        ^--------------------^
   | Unsupported register type (range(0, (8 - 1)), tdata)
```

### 관련 사실

| 사실 | 근거 |
|---|---|
| 모듈 목록에 `Sdtrig`가 없어도, `I_insts`가 `Sdtrig`를 `requires`로 요구하므로 들어간다 | `model/riscv.sail_project` 99~100행 (`I_insts { requires exceptions, sys, I_types, Zicfilp_regs, Sdtrig`) |
| `Sdtrig`는 2026-10-06 커밋 `8a76e8c6` ("Add a partial implementation of Sdtrig. (#1588)")에서 들어왔다 | `git log -L32,32:model/extensions/Sdtrig/sdtrig_regs.sail` |
| sail-riscv CI는 Lean 대상을 Sail 바이너리가 아니라 `sail-version: "latest"`(소스 빌드)로 빌드한다 | `.github/workflows/compile-lean.yml`의 두 job (`build`, `lean-emulator`) |
| sail-riscv가 Sail 0.20.3을 요구하기 시작한 커밋은 `7dfc61f1` (2026-09-25) | `git log -- cmake/sail_required_version.txt` |

즉 HEAD의 Lean 출력은 Sail 0.20.3 릴리스로는 만들 수 없다. CI처럼 Sail을 소스에서 빌드하거나, `Sdtrig` 이전 커밋을 쓴다.

## 시도 2: `Sdtrig` 직전 커밋 + Sail 0.20.3 바이너리

- sail-riscv: `92079109706b802ead111cbe0be173f7917d5faa` (2026-10-06, "Lean: update list of non-beq types (#2000)") = `8a76e8c6^`
- 이 커밋의 `cmake/sail_required_version.txt`: `0.20.3`
- 이 커밋은 C++ 의존성을 `DOWNLOAD_CPP_DEPENDENCIES`가 아니라 개별 옵션으로 받는다. `-DDOWNLOAD_JSONCONS=OFF -DDOWNLOAD_CLI11=OFF -DDOWNLOAD_ASIO=OFF`로 구성 성공 (`dependencies/*/CMakeLists.txt`)
- 결과: `generated_lean_executable_rv64d` 성공 (종료 코드 0). 130개 `.lean` 파일, 156,233줄, 16 MB.
- 이 시도에서는 executable 대상만 만들었다. 증명용 대상(`generated_lean_rv64d`)은 아직 만들지 않았다 (2단계 착수 전에 생성).
