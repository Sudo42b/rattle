#!/usr/bin/env python3
"""Build and check one freestanding Rattle program for QEMU's RV32 virt board."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
RATTLE = HERE.parent
BASE = 0x80000000
FUEL = 100_000
STEP_LIMIT = "10000000000"
MODULE = Path("src/Lib.antt")
QEMU = (
    "qemu-system-riscv32", "-machine", "virt",
    "-cpu", "rv32,a=false,zawrs=false,c=false,d=false,f=false,zfa=false",
    "-smp", "1", "-bios", "none",
    "-display", "none", "-serial", "none", "-monitor", "none",
)


class Error(Exception):
    pass


def antt_command():
    local = RATTLE.parent / "antt/target/release/antt"
    exe = os.getenv("ANTT") or (str(local) if local.is_file() else shutil.which("antt"))
    if not exe:
        raise Error("build AnTT first: from antt/, cargo build --release --locked -p antt")
    return shutil.which(exe) or str(Path(exe).resolve())


def antt(work, command, *args, cold=False):
    env = os.environ.copy()
    env.setdefault("ANTT_CACHE_DIR", str(RATTLE / "build/rv32im-cache"))
    proc = subprocess.run(
        [antt_command(), command, "--step-limit", STEP_LIMIT,
         *(["--no-cache"] if cold else []), *args],
        cwd=work, capture_output=True, encoding="utf-8", env=env,
    )
    if proc.returncode:
        raise Error(f"AnTT {command} failed:\n{proc.stderr}{proc.stdout}")
    return proc.stdout.strip()


def project(path):
    mounts = {"RattleRV32": HERE, "RattleReference": RATTLE / "reference",
              "std": RATTLE / "antt/lib"}
    return json.dumps({
        "name": "CheckedFirmware",
        "mounts": {name: os.path.relpath(location, path) for name, location in mounts.items()},
        "native-extensions": ["nat", "char", "string"],
    }, indent=2) + "\n"


def numbers(values):
    # Untrusted text is data here, never interpolated as AnTT source.
    if not values:
        return "[]"
    rows = [", ".join(map(str, values[i:i + 12])) for i in range(0, len(values), 12)]
    return "[\n    " + ",\n    ".join(rows) + "\n  ]"


def inputs(source):
    return f"""from RattleReference.Prelude use List, Text, [], ℕ, ◌∷◌

abbrev pub source : Text
source = {numbers(source)}
"""


def candidate(work, source):
    (work / MODULE).write_text(
        "from RattleReference.Prelude use Outcome\n"
        "from RattleRV32.Verify use candidate\n" + inputs(source) +
        "\nabbrev pub reply : Outcome ((ℕ × ℕ × ℕ × List ℕ) × Unit)\n"
        f"reply = candidate source {FUEL}\n", encoding="utf-8",
    )
    reply = antt(work, "nf", "--whole", MODULE, "reply")
    if ".refused " in reply:
        reason = reply.split(".refused ", 1)[1]
        detail = re.fullmatch(r'\((?:\w+\.)*invalid "(.*)"\)', reason)
        raise Error(detail[1] if detail else reason)
    match = re.fullmatch(
        r"(?:\w+\.)*accepted\s+\(\((\d+),\s*(\d+),\s*(\d+),\s*"
        r"((?:\d+\s*∷\s*)+)\[\]\),\s*(?:tt(?:\s*\{0\})?|record\s*\{\})\)",
        reply,
    )
    if not match:
        raise Error(f"unexpected AnTT output: {reply[:120]} ... {reply[-80:]}")
    status, count, peak = map(int, match.groups()[:3])
    words = [int(n) for n in re.findall(r"\d+", match[4])]
    if not 0 < count <= FUEL or peak > 65536 or peak % 16:
        raise Error("invalid execution statistics")
    if status > 255 or len(words) > 16384 or max(words) >= 2**32:
        raise Error("invalid status or instruction image")
    return status, count, peak, words


def certificate(source, words, raw, elf, status, count, peak):
    return (
        "from RattleRV32.Parsing use parser\n"
        "from RattleRV32.Frontend use lower\n"
        "from RattleRV32.Loader use Boots, decode, payload\n"
        "from RattleRV32.Verify use agrees, generated, observed, permitted, refines, validate\n"
        "from RattleRV32.Source use result\n"
        "from RattleRV32.Machine use Initial, run\n"
        "from RattleReference.Prelude use accepted, some\n"
        "from std.Path use refl, ◌≡◌\n" + inputs(source) + f"""
abbrev pub image : List ℕ
image = {numbers(words)}

abbrev pub binary : List ℕ
binary = {numbers(raw)}

abbrev pub elf : List ℕ
elf = {numbers(elf)}

emitted : generated source ≡ accepted (image, tt)
unfolding parser
emitted = refl

ran : observed (lower source tt) ≡ some (result {status}, [])
unfolding parser
ran = refl

segment : payload elf ≡ some binary
segment = refl

decoded : decode binary ≡ some image
decoded = refl

executed : (initial : Initial) → run initial image {count} ≡ some ({status}, {count}, {peak})
executed initial = refl

pub valid : agrees source image binary elf {status} {count} {peak}
valid = validate source image binary elf {status} {count} {peak} emitted ran segment decoded executed

pub refinement : (initial : Initial) (n : ℕ) → Boots elf initial n → permitted (lower source tt) n
refinement = refines source image binary elf {status} {count} {peak} valid
"""
    )


def elf32(code):
    """Single RX load segment at reset; no interpreter, relocation, or runtime."""
    ident = b"\x7fELF\x01\x01\x01" + bytes(9)
    names = b"\0.text\0.shstrtab\0"
    offset = 96  # ELF32 header, one program header, padding to 16 bytes
    strings = offset + len(code)
    sections = (strings + len(names) + 3) & ~3
    header = struct.pack("<16sHH5I6H", ident, 2, 243, 1, BASE, 52, sections, 0,
                         52, 32, 1, 40, 3, 2)
    load = struct.pack("<8I", 1, offset, BASE, BASE, len(code), len(code), 5, 16)
    text = struct.pack("<10I", 1, 1, 6, BASE, offset, len(code), 0, 0, 4, 0)
    shstrtab = struct.pack("<10I", 7, 3, 0, 0, strings, len(names), 0, 0, 1, 0)
    payload = (header + load).ljust(offset, b"\0") + code + names
    return payload.ljust(sections, b"\0") + bytes(40) + text + shstrtab


def emulate(work, expected):
    trace = work / "guest-errors.log"
    proc = subprocess.run([
        *QEMU, "-kernel", work / "firmware.elf", "-d", "guest_errors", "-D", trace,
    ], timeout=10, capture_output=True, text=True)
    errors = trace.read_text() if trace.exists() else "QEMU did not create a guest log"
    if proc.returncode != expected or proc.stderr or errors:
        raise Error(f"QEMU: expected {expected}, got {proc.returncode}\n{proc.stderr}{errors[:500]}")


def publish(output, files, source):
    # Stage all data on the destination filesystem before replacing any file.
    # A full disk or a conflicting path must not truncate an earlier build.
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rv32im-", dir=output) as tmp:
        staged = Path(tmp)
        for name, contents in files.items():
            dest = output / name
            if dest.resolve() == source.resolve():
                raise Error(f"output would overwrite input: {dest}")
            if dest.parent.resolve() != dest.parent or dest.is_symlink():
                raise Error(f"refusing to publish through a symlink: {dest}")
            if dest.exists() and not dest.is_file():
                raise Error(f"expected a regular file: {dest}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            (staged / name).parent.mkdir(parents=True, exist_ok=True)
            (staged / name).write_bytes(contents)
        for name in files:
            (staged / name).replace(output / name)


def execute(args):
    source = args.source.read_bytes()
    output = args.output.resolve()
    with tempfile.TemporaryDirectory(prefix="rv32im-") as tmp:
        work = Path(tmp)
        (work / "src").mkdir()
        (work / "antt-project.json").write_text(project(work), encoding="utf-8")
        status, count, peak, words = candidate(work, source)
        if args.expect is not None and status != args.expect:
            raise Error(f"expected main to return {args.expect}, MIR returned {status}")
        raw = struct.pack(f"<{len(words)}I", *words)
        elf = elf32(raw)
        proof = certificate(source, words, raw, elf, status, count, peak)
        (work / MODULE).write_text(proof, encoding="utf-8")
        antt(work, "check", MODULE, cold=args.no_cache)
        (work / "firmware.elf").write_bytes(elf)
        subprocess.run([
            "riscv64-unknown-elf-objcopy", "-O", "binary", work / "firmware.elf", work / "extracted.bin",
        ], check=True)
        if (work / "extracted.bin").read_bytes() != raw:
            raise Error("ELF .text differs from the validated image")
        files = {
            "firmware.bin": raw, "firmware.elf": elf,
            "proof/antt-project.json": project(output / "proof").encode(),
            "proof/src/Lib.antt": proof.encode(),
        }
        if args.verify:
            for name, contents in files.items():
                if (output / name).read_bytes() != contents:
                    raise Error(f"{name} differs from the checked build")
        if args.run:
            emulate(work, status)
        if not args.verify:
            publish(output, files, args.source)
        print(f"{args.source}: RV32IM, {len(raw)} bytes, {peak} bytes of stack, "
              f"{count} instructions, MIR = model"
              f"{' = QEMU' if args.run else ''} = {status}; checked {output}")


def expected_status(value):
    n = int(value, 0)
    if not 0 <= n <= 255:
        raise argparse.ArgumentTypeError("expected a u8 in 0..255")
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="single .rt file with fn main() -> u8")
    parser.add_argument("-o", "--output", type=Path, required=True, help="artifact directory")
    parser.add_argument("--expect", type=expected_status, metavar="U8",
                        help="required return value of main (decimal or 0x-prefixed)")
    parser.add_argument("--run", action="store_true", help="also execute the ELF in QEMU")
    parser.add_argument("--verify", action="store_true", help="compare with existing files instead of writing")
    parser.add_argument("--no-cache", action="store_true", help="check the proof and all imports afresh")
    try:
        execute(parser.parse_args())
    except (Error, OSError, subprocess.SubprocessError) as problem:
        parser.exit(1, f"error: {problem}\n")


if __name__ == "__main__":
    main()
