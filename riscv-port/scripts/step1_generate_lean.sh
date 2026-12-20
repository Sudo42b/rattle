#!/usr/bin/env bash
# 1단계: sail-riscv에서 rv64 Lean 정의를 생성하고 Lean 에뮬레이터를 빌드한다.
# 근거: riscv-port/specs/step1-sail-rv64-lean.md
#
# 사용법: step1_generate_lean.sh WORK_DIR
#   WORK_DIR 아래에 sail, sail-riscv를 내려받는다.
# 필요: git, curl, cmake(3.20+), ninja, pkg-config, libgmp-dev, elan
set -euo pipefail

WORK=${1:?usage: $0 WORK_DIR}
SAIL_VERSION=0.20.3
# HEAD(63268e3e)는 Sail 0.20.3 바이너리로 Lean 생성 실패 (logs/step1-generate.md 시도 1).
# Sdtrig 도입(8a76e8c6) 직전 커밋을 쓴다.
SAIL_RISCV_COMMIT=92079109706b802ead111cbe0be173f7917d5faa
# lean_emulator/README.md 의 모듈 목록 그대로
# M 확장까지 넣으려면 앞에 M_insts; 를 붙인다 (logs/step1-run-m.md)
MODULES="H;Zca;Zicbom_insts;Zicboz;Zicsr_insts;Zicfiss_regs;Zimop;Zaamo;Zicntr;Zkr;Sscofpmf;Zihpm;Ssqosid;postlude"

mkdir -p "$WORK"
cd "$WORK"

# 1.1 Sail 바이너리 (sail-riscv .github/actions/sail-setup/action.yml 의 주소 형식)
if [ ! -x sail/bin/sail ]; then
  mkdir -p sail
  curl -fsSL "https://github.com/rems-project/sail/releases/download/${SAIL_VERSION}-binary/sail-Linux-$(uname -m).tar.gz" \
    | tar xz -C sail --strip-components=1
fi
export PATH="$WORK/sail/bin:$PATH"
sail --version

# sail-riscv 고정 커밋
if [ ! -d sail-riscv ]; then
  git clone https://github.com/riscv/sail-riscv.git
fi
git -C sail-riscv checkout --quiet "$SAIL_RISCV_COMMIT"

# 1.2 Lean 정의 생성
cd sail-riscv
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DSAIL_MODULES="$MODULES" -DPRINT_EFFECTS=true \
  -DENABLE_LEAN_EMULATOR_TESTS=FALSE -DDOWNLOAD_GMP=FALSE -DENABLE_RISCV_TESTS=FALSE \
  -DDOWNLOAD_JSONCONS=OFF -DDOWNLOAD_CLI11=OFF -DDOWNLOAD_ASIO=OFF
cmake --build build --target generated_lean_executable_rv64d

# 1.3 모델 패키지 빌드
(cd build/model/Lean_RV64D_executable && lake update && lake build)

# 1.3 Lean 에뮬레이터 빌드 (lean_emulator/README.md 의 CMake 경로)
cmake --build build --target build_lean_emulator
