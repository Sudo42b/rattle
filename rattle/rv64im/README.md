# Freestanding Rattle on RV64IM

This experimental path compiles a single Rattle file to a little-endian
RV64IM image for one hart on QEMU's `virt` board. It is the 64-bit
counterpart of [`rv32im`](../rv32im/README.md) and shares its front end,
lowering, driver and theorems through [`embedded`](../embedded).

```sh
cd rattle/rv64im
python3 rv64.py examples/gcd.rt -o ../build/rv64im/gcd --expect 21 --run
python3 rv64.py examples/crc8.rt -o ../build/rv64im/crc8 --expect 0xf4 --run
python3 rv64.py examples/array_sum.rt -o ../build/rv64im/array_sum --expect 16 --run
python3 rv64.py examples/gray.rt -o ../build/rv64im/gray --input 0x80 --expect 0xc0 --run
python3 rv64.py ../rv32im/examples/high_byte.rt -o ../build/rv64im/high_byte --input32 0x89abcdef --expect 137 --run
python3 rv64.py examples/high_long.rt -o ../build/rv64im/high_long --input64 0x89abcdef01234567 --expect 137 --run
python3 -B -m unittest -v test_rv64
```

The tools are those of `rv32im`, with `qemu-system-riscv64`. The
calling convention tests also use `riscv64-unknown-elf-gcc`. The tests were run on QEMU 8.2.2.

## Scope

- `main` takes no input, one `u8` with all 256 inputs certified, one `u32` with
  all 2^32 inputs certified (`--input32`, as in `rv32im`), or one `u64` with all
  2^64 inputs certified (`--input64`). The word
  proofs cover the programs that they cover there.
- In a word proof, `u64` and `usize` arithmetic share 64-bit range certificates,
  checked by AnTT against the 64-bit instructions. `rv32im` refuses `u64`.
  A cast between `u32` and either of them starts a new certificate from the bound of
  the old one. Later branch facts about one of the two do not reach the other.
- Integers have up to 64 bits, and `usize` has 64.
- The decoder, stepper and board model in [`Machine.antt`](src/Machine.antt)
  are written by hand, as in `rv32im`. The tests compare them with GNU `as`
  and QEMU, and [`Sail`](src/Sail.antt) proves that the decoder and the stepper
  agree with [`../rv64-model`](../rv64-model), which follows the Sail model.

## Agreement with the Sail model

`advance_agrees` in [`Whole.antt`](src/Sail/Whole.antt): from a state whose registers and
stack fit their widths, one `advance` of `Machine` equals one `step` of the model, fetch
and PC included, and one refuses where the other does. `start_fits` and `advance_fits` give
that condition for every state reached from the start. `word_aligned` carries a step over to
a machine without the C extension, such as the one the tests run, if it leads to a
multiple of four. `Machine` fetches from no other address.

The theorem leaves out two kinds of words, listed in its hypothesis `Shared`:

- Those that Sail reads as `lpad`, `prefetch.*`, `ntl.*`, `fence.tso` or `pause`. `Machine`
  runs all but `fence.tso` as the plain AUIPC, ORI, ADD or FENCE.
- Those that the model runs and `Machine` refuses: a FENCE with a nonzero `fm`, `rs1` or
  `rd`, and an LB or LWU of the mailbox.

It says nothing about:

- Memory. Sail leaves it to the machine, so [`Handler.antt`](src/Sail/Handler.antt)
  answers the model's requests with `Machine`'s own registers, stack, mailbox and finisher.
- Traps. Both sides stop, and the cause is not compared.
- The model against Sail itself, which `../rv64-model` tests but does not prove.

## Registers and stack

- As the RISC-V calling convention says, a register holds a `u32`
  sign-extended from 32 bits. `Ops.number` clears those copies of the sign
  before the value becomes a wider integer or a `match` key.
- Calls follow the standard convention for LP64. Arguments take `a0` to `a7`
  and then doublewords on the stack. An aggregate of up to 16 bytes travels as
  its words, which may be split between `a7` and the stack, and returns in `a0`
  and `a1`. A larger one is passed by reference, and returned through a pointer
  in `a0` that takes the place of an argument. The tests compare all of this
  with the code of GCC for the same signatures.
- A by-reference argument is the address of the caller's own local, not of a
  copy. The generated functions never write through it, but the convention
  would let foreign code do so.
- The receiver stores such words byte by byte. [`Crossing.antt`](src/Crossing.antt)
  proves that these are the bytes the sender had in memory.
- A local takes one doubleword of the frame. The stack accepts `LD` and `SD`
  at multiples of eight, and narrower accesses at their own alignment.
- The boot code sets `sp` with one `AUIPC`. The board wants a valid `sp` after
  every instruction, and `LUI` would sign-extend `0x80020000`.
