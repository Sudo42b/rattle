# SailRV64

An AnTT model of the RV64IM instructions that `../rv64im` emits, after the official
[Sail model](https://github.com/riscv/sail-riscv) at `92079109706b802ead111cbe0be173f7917d5faa`. Constructor names,
argument order and the clauses of `encdec` and `execute` are Sail's. It is written by hand and compared with the Lean code
that Sail generates; there is no proof that the two agree. Sail's BSD licence is in
[LICENCE-sail-riscv](LICENCE-sail-riscv).

| Module | Sail source | Content |
|---|---|---|
| `Bits` | `prelude/`, `core/arithmetic.sail` | bit vectors as numbers, signed readings as integers |
| `Syntax` | `I/base_types.sail`, `I/base_insts.sail`, `M/` | `Instruction` |
| `Encode`, `Decode` | `mapping encdec` | word ↔ instruction |
| `Program` | `SailM` | requests to registers, memory and barriers |
| `Execute` | `function execute`, `postlude/step.sail` | the instructions, and `step` |
| `Run`, `Unfold` | | an interpreter over lists, and the definitions that `refl` needs open |
| `Subset` | | `supported`: operands that fit, and no word that Sail reads as something else |

## Theorems

- `RoundTrip.decode_encode`: `supported i ≡ true → decode (encode i) ≡ some i`
- `RoundTrip.encode_fits`: `supported i ≡ true → encode i < 2^32`
- `Complete.encode_decode`: if `w < 2^32` and `decode w ≡ some i`, then `encode i ≡ w` and `supported i ≡ true`

No axioms or holes.

## What the model leaves to the machine

- **Memory.** `fetch`, `vmem_read` and `vmem_write` are one request each. Translation, PMP, PMA and the treatment of
  misaligned addresses are behind it. The machine answers with a value or a trap.
- **Traps.** The model stops at one. It doesn't describe `mcause`, `mtvec` and so on.
- **Mode.** Machine mode with no interrupt pending. `Zicfilp` landing pads are off, so JALR does not touch `ELP`, and FIOM is
  zero, so FENCE uses its sets as they are.
- **Counters** such as `minstret`.
- `zca` says whether the C extension is present. Without it a jump to `4n + 2` traps. Compressed instructions are not decoded.

`decode` returns `none` for the words of `lpad`, `prefetch.*`, `ntl.*`, `fence.tso` and `pause`. They share their encodings with
AUIPC, ORI, ADD and FENCE, and where the extension is on, Sail tries them first.

## Checking

```
antt check --no-cache src
python3 -B compare.py --lean PACKAGE
```

`PACKAGE` is the built `Lean_RV64D_executable` from `riscv-port/scripts/step1_generate_lean.sh`, and `lake` has to be on `PATH`.
`compare.py` runs the words and states of `cases.py` in Lean, turns each answer into an equation, and has AnTT check it. For
execution it compares how the turn ended and every register, memory and barrier request, in order. It takes five seconds or so.
What it doesn't compare as is:

- Reads of `PC` and `nextPC` and the fetch are left out, since Sail does them in more steps.
- Sail refuses an unmapped address before it asks memory for it. There the address in `mtval` has to be the one the model asks for.
- The Lean code has no `prefetch.*`, `ntl.*` and `pause`, and landing pads are off after reset, so it reads those words as plain
  instructions. They are compared with `decode_fields`, which is `decode` before it drops them.
- It has no floating point either, and fails on some of those loads and stores. These words are left out and counted.

`zca` is on throughout, so the trap of a jump to `4n + 2` without the C extension is not compared.
