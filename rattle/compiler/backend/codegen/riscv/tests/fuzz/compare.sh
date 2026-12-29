#!/bin/bash

# compare.sh FUZZER FIRST LAST [COUNT]: compares COUNT random functions for each seed with the
# interpreter, on QEMU. It writes to a new folder under $TMPDIR.
#
# It needs `riscv64-unknown-elf-gcc` and `qemu-system-riscv64`.

set -u
fuzzer=$(realpath "$1")
here=$(dirname "$(realpath "$0")")
count=${4:-500}
work=$(mktemp -d)
failures=0

for seed in $(seq "$2" "$3"); do
  at=$work/$seed
  if "$fuzzer" "$seed" "$count" > "$at.s" &&
    riscv64-unknown-elf-gcc -O1 -march=rv64im_zicsr -mabi=lp64 -mcmodel=medany -ffreestanding \
      -nostdlib -static -Wl,--section-start=.start=0x80000000 -Wl,-Ttext=0x80001000 \
      -Wl,--no-warn-rwx-segments -Wl,--no-relax "$here/check.c" "$at.s" -o "$at.elf" &&
    timeout 60 qemu-system-riscv64 -machine virt -m 256M -smp 1 -bios none -nographic \
      -monitor none -serial stdio -kernel "$at.elf" < /dev/null; then
    rm "$at".*
    continue
  fi
  echo "seed $seed failed: see $at.s"
  failures=$((failures + 1))
done

[ "$failures" = 0 ] && rmdir "$work"
