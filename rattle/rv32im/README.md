# Freestanding Rattle on RV32IM

This experimental path compiles a single Rattle file to a little-endian
RV32IM image for one hart on QEMU's `virt` board. It uses the
[reference front end](../reference/README.md), Rattle's MIR semantics and
AnTT. The self-hosted `rattle` compiler still targets x86-64 Linux.

## Build and run

Use Python 3, the repository's AnTT, GNU RISC-V bare-metal binutils
(`riscv64-unknown-elf-objcopy`), and QEMU with `qemu-system-riscv32`.
On Debian/Ubuntu the latter two packages are `binutils-riscv64-unknown-elf`
and `qemu-system-misc`. The examples and single-step tests were exercised on
QEMU 8.2.2. From the repository root:

```sh
(cd antt && cargo build --release --locked -p antt)
cd rattle/rv32im
python3 rv32.py examples/gcd.rt -o ../build/rv32im/gcd --expect 21 --run
python3 rv32.py examples/crc8.rt -o ../build/rv32im/crc8 --expect 0xf4 --run
python3 rv32.py examples/gray.rt -o ../build/rv32im/gray --input 0x80 --expect 0xc0 --run
```

The driver finds `antt/target/release/antt` or `antt` on PATH. Set `ANTT`
to override it. Building the self-hosted compiler is unnecessary.

| Example | Result | Image | Peak stack | RV32 instructions |
| --- | ---: | ---: | ---: | ---: |
| [Euclid: gcd(1071, 462)](examples/gcd.rt) | 21 | 572 B | 272 B | 281 |
| [CRC-8/SMBUS of `123456789`](examples/crc8.rt) | 244 (0xf4) | 1,360 B | 528 B | 2,520 |
| [Gray code, byte input](examples/gray.rt) | `x ^ (x >> 1)` | 228 B | 96 B | 48 or 50 |

Counts start at the image's first instruction and include the exit store.
They exclude the reset ROM and the parking loop. These are instruction
counts for these exact programs, not cycle counts.

Each output directory has `firmware.bin`, a flat image; `firmware.elf`,
an ELF32 executable with one RX segment; and `proof/`, an AnTT project
with the original source bytes, words, raw bytes, ELF file bytes and checked claims.
`--expect` requires a particular return value. `--run` also boots the ELF in
QEMU and compares its exit status before writing the files. The driver
returns zero on agreement, even for a nonzero guest result.

## Supplying a byte at boot

With `--input`, the entry point is `fn main(input: u8) -> u8`. The boot
loader places a byte at `0x80020000`, just above the stack. The stub reads
it with `lbu` into a0. The image and its proof are identical for every
choice of input. Try a different value on the existing image:

```sh
python3 rv32.py examples/gray.rt -o ../build/rv32im/gray --verify --input 0xff --expect 0x80 --run
```

The selected input affects only the displayed report, `--expect` and the
QEMU run. A fault or a timeout for **any** of the 256 inputs rejects the
build. The [input proof](src/Inputs.antt) checks all 256 reports in AnTT,
then uses `of_all_below` to prove the claim for an arbitrary byte. The proof
contains the table of results; the firmware computes its answer directly.

## Check an existing image

From this directory:

```sh
python3 rv32.py examples/gcd.rt -o ../build/rv32im/gcd --verify --no-cache --expect 21 --run
../../antt/target/release/antt check --no-cache --step-limit 10000000000 ../build/rv32im/gcd/proof/src/Lib.antt
python3 -B -m unittest -v test_rv32
```

`--verify` reconstructs the artifacts, checks the certificate and compares
all four files without overwriting them. `--no-cache` checks the proof and
its imports from source. The direct AnTT command checks the embedded data
alone; use `--verify` to bind that data to files on disk. Project paths
are relative to the output directory. Regenerate after moving it.

The tests compare boundary encodings with GNU `as` and `ld`, boot the flat
binaries directly and compare stack and instruction counts against QEMU
traces. They cover signed and unsigned arithmetic, recursion, pattern matching,
calls, invalid or altered builds, and [bad reset code](src/Tests.antt).
They run the same Gray-code ELF in QEMU for all 256 bytes.

## What is proved

[Verify.antt](src/Verify.antt) defines the claim. The initial `antt nf`
evaluation proposes a result and image. A separate `antt check` checks
the generated theorem `valid`:

1. Running the reference front end and [code generator](src/Codegen.antt)
   on the recorded source produces exactly these words, including unreachable
   instructions. The [loader model](src/Loader.antt) checks the ELF32 entry
   point and load segment, extracts exactly the recorded binary and decodes
   its little-endian bytes to exactly those words.
2. The [source witness](src/Source.antt) uses Rattle's
   [proof-producing runner](../logic/semantics/machine/tests/src/Run.antt)
   and its `by_running` theorem. The linked MIR program
   [may return](../logic/semantics/machine/src/Machine.antt) that `u8`
   with an empty external event trace.
3. An [independent instruction decoder](src/Machine.antt) executes those
   words from the entry PC. Only x0 is fixed to zero. For **every initial
   value of the other registers and stack words**, including unspecified
   contents, the program reaches the finisher with the same result,
   instruction count and peak stack use.
   An invalid instruction, undefined read, out-of-bounds access, misaligned
   stack, failed restoration of sp or exhausted budget cannot count as success.

[Execution.antt](src/Execution.antt) proves that success yields a finite
sequence of architectural steps and that its result is unique. The generated
`refinement` theorem therefore quantifies over **every terminating execution
of this ELF in that model**, without a fuel bound in its premise.

This validates each image for its entire input domain. It establishes a
permitted MIR execution, not freedom from faults on every MIR execution,
proof of source contracts, or a general compiler theorem. The statement
relies on the reference lowering, Rattle's semantics, AnTT (including its
native extensions and any enabled cache), and the accuracy of this RV32
subset and board model. The driver checks the ELF payload with GNU objcopy;
the actual QEMU loader, emulator and physical hardware are outside the proof.

## Target and limits

- One file of plain functions with a zero-argument or byte-input entry
  point returning `u8`, direct calls with up
  to eight arguments, recursion, conditionals, loops and integer matches.
  Values are `()`, `bool`, 8/16/32-bit signed or unsigned integers,
  and 32-bit `isize`/`usize`. Strict overflow, invalid shifts, division
  by zero and out-of-range casts fault if executed.
- No streaming I/O, standard library, allocator, user pointers, arrays,
  structs, enums, statics, generics, floating point, atomics, threads,
  interrupts or peripheral APIs. The reference does not check borrowing,
  moves or mutability. The driver rejects contracts, attributes and unsafe
  blocks; see [the reference's limitations](../reference/README.md#what-it-doesnt-check).
- The upstream witness searches up to 100 iterations per loop and 2,000
  MIR machine steps. The RV32 checker allows 100,000 instructions. AnTT
  can also reach resource limits before these bounds.
- The [boot stub](src/Codegen.antt) enters at `0x80000000`. Code occupies
  at most 64 KiB. The downward-growing stack occupies
  `[0x80010000, 0x80020000)`. Frames are 16-byte aligned and smaller
  than 2,048 bytes; the prologue checks the lower bound before any store.
  Arguments use a0–a7 and results a0. This is an internal scalar calling
  convention, with no external linker or OS.
- The stub writes `0x5555` for success, or `(status << 16) | 0x3333`
  for a nonzero result, to the QEMU virt test finisher at `0x100000`.
  It then parks. A physical board would need its own memory map, reset
  path, output mechanism and corresponding model. Cortex-M needs a
  separate Thumb backend.
