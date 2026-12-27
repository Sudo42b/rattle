#!/usr/bin/env python3
"""Build and check one freestanding Rattle program for QEMU's RV64 virt board."""

from functools import partial
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from embedded import firmware
from rv64im.symbolic import RV64, RV64Long
from embedded.firmware import Error, MODULE, inputs, numbers

BASE = 0x80000000
MAILBOX = 0x80020000
QEMU = (
    "qemu-system-riscv64", "-machine", "virt",
    "-cpu", "rv64,a=false,zawrs=false,c=false,d=false,f=false,zfa=false",
    "-smp", "1", "-bios", "none",
    "-display", "none", "-serial", "none", "-monitor", "none",
)


def boot_input(value, size=1):
    if value is None:
        return []
    return ["-device", f"loader,addr={MAILBOX:#x},data={value},data-len={size}"]


def emulate(work, expected, value=None, size=1):
    trace = work / "guest-errors.log"
    proc = subprocess.run([
        *QEMU, *boot_input(value, size), "-kernel", work / "firmware.elf", "-d", "guest_errors", "-D", trace,
    ], timeout=10, capture_output=True, text=True)
    errors = trace.read_text() if trace.exists() else "QEMU did not create a guest log"
    if proc.returncode != expected or proc.stderr or errors:
        raise Error(f"QEMU: expected {expected}, got {proc.returncode}\n{proc.stderr}{errors[:500]}")


TARGET = firmware.Target(
    directory=HERE, library="RattleRV64", name="RV64IM",
    machine=243, base=BASE, entry=BASE, flags=0, unit="I", max_code=65536,
    stack=65536, alignment=16, objcopy=lambda: "riscv64-unknown-elf-objcopy",
    emulate=emulate, bits=64, word_walker=RV64, long_walker=RV64Long,
)

antt = partial(firmware.antt, TARGET)
certificate = partial(firmware.certificate, TARGET)
elf64 = partial(firmware.elf64, TARGET)
project = partial(firmware.project, TARGET)


if __name__ == "__main__":
    firmware.main(TARGET, __doc__)
