# 1.3 Lean 빌드 기록

## 모델 패키지

- 위치: sail-riscv `92079109` 의 `build/model/Lean_RV64D_executable/`
- 명령: `lake update` 다음 `lake build`
- Lean: 4.29.0
- 결과: `Build completed successfully (111 jobs).` 종료 코드 0, 503초 (2코어)
- 경고 예: `LeanRV64DExecutable/Vmem.lean:611:0: unused termination_by, function is not recursive`

## Lean 에뮬레이터

- 명령: `cmake --build build --target build_lean_emulator` (`lean_emulator/CMakeLists.txt` 28행)
- 의존 패키지: `ELFSage` (`https://github.com/GaloisInc/ELFSage.git`, `rev = "7e68e68e836025df741de04a5bb83439fe88d956"`), 모델 패키지(경로) (`lean_emulator/lakefile.toml.in`)
- 결과: `Build completed successfully (288 jobs).` 종료 코드 0, 202초
- 산출물: `lean_emulator/.lake/build/bin/lean_riscv_emulator`
