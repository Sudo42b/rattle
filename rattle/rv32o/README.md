# Optimized code for RV32IM, and for bare RV32I hardware

`rv32o.py` builds the programs of [`rv32im`](../rv32im) with better code. The front end, the decoder, the board and the
checks are the same ones. Only the code generator differs, and nothing trusts it: AnTT compares each image with the
program's MIR, for one run, for every byte or for every `u32`.

```sh
python3 rv32o.py ../rv32im/examples/gcd.rt -o ../build/rv32o/gcd --expect 21 --run
python3 rv32o.py ../rv32im/examples/packet_bytes.rt -o ../build/rv32o/packet --input32 0x89abcdef --expect 0xd3 --run
python3 -m unittest test_rv32o                    # its own tests, and every test of `rv32im` with this generator
python3 fuzz.py --count 30 --seed 1000 --records  # random programs: MIR = model = QEMU
```

| Most instructions for any input, with the boot code | plain | optimized |
|---|---:|---:|
| `gcd` | 281 | 34 |
| `crc8` | 2,520 | 183 |
| `crc8_step`, every `u32` | 919 | 92 |
| `contrast`, every `u32` | 186 | 31 |
| `packet_bytes`, every `u32` | 595 | 61 |
| `word_array_sum`, every `u32` | 609 | 81 |

These are instruction counts, not cycles.

## The code generator

| Module | What it does |
|---|---|
| `Flat` | Makes a function a list of register instructions. A scalar in memory becomes a variable if its address goes nowhere, and an array, struct, tuple or enum is a slot of the frame |
| `Passes` | Removes copies, constants, needless extensions, stores that nothing reads, dead code and jumps, and tests a loop at its end |
| `Registers` | Gives each variable a register. Those that live across a call get a callee-saved one |
| `Emit` | Machine code, with the calling convention of `rv32im` |
| `Codegen` | Picks this generator or the plain one for each function, and makes libraries |

A function that needs more registers than there are goes to the plain generator, since nothing is spilled. Functions of
both kinds can call each other. `rv32o.plain_functions` tells which ones those are.

## Proofs for every input

The proofs of `rv32im` step through the plain generator's code. These do not depend on the code's shape.

| Module | What it has |
|---|---|
| `Symbolic.Terms` | Terms over the inputs, and the number that each stands for |
| `Symbolic.Rules` | Normal forms, ranges and conditions under hypotheses, each with its proof |
| `Symbolic.States` | One instruction on a state that holds terms. `sound` says that the decoder does the same to their numbers |
| `Symbolic.Paths` | Whole runs up to the board's exit |
| `Symbolic.Bridge` | The numbers of a MIR derivation as terms |
| `Symbolic.Functions` | What a called function does, with the registers that it has to keep |

`certificates.py` writes a certificate for a program. The MIR half comes from [the shared generator](../embedded/symbolic.py),
and the machine's half is a computation that AnTT repeats. A new optimization may need a new rule in `Rules` before a
program that uses it has a certificate. Without one the build fails, and never passes wrongly.

## Bare hardware

```sh
python3 library.py SOURCE.rt NAME... -o DIRECTORY                 # position-independent RV32I words, without a multiplier
python3 functions.py SOURCE.rt NAME... -o DIRECTORY [--also NAME...]  # with a theorem for each NAME
```

A source may define `load32`, `store32`, `read_csr`, `write_csr` and `fence`. In a library a call of one is a single
instruction, in the order of the source. `core::wrapping_add` and `core::wrapping_sub` are there for addresses.

`functions.py` proves, for all arguments, that the code returns what MIR may return, within a number of instructions, and
that it keeps the stack pointer and the saved registers.

## Limits

- **No theorem covers a device.** The bodies of `load32` and the others are only what MIR runs in their place, so a
  function that uses one has no proof. Neither has the order of accesses.
- Function proofs take `u32` arguments, and `u32`, `u8` or `bool` results. The return address and the stack pointer are fixed
  numbers in them.
- A library's frames are not checked against the end of the stack.
- A cast and strict arithmetic get no truncation, since a value that is out of range already faults in MIR. So the code
  says nothing of a program whose MIR faults, as with the plain generator.
- Signed values have no proof for every `u32`, as in `rv32im`.
- The boot code sets the callee-saved registers that a function saves, since the decoder has no value for a register that
  was never written.
