# RISC-V assembler

Turns RV64IM instructions into bytes, and says what each does. It is the start of a RISC-V version of the
[baseline generator](../../codegen/baseline), which is [in progress](../../codegen/riscv).

| Module | Content |
|---|---|
| `src/instruction.rt` | the instructions: all of [`rv64-model`](../../../../rv64-model) but FENCE |
| `src/encode.rt` | `encode`, proved to give the model's bytes |
| `specs/Encoding.antt` | `to_model`, from each instruction to the model's |
| `specs/Machine.antt` | `execute`, `destination`, `access_of` and `CanExecute`, on registers and flat memory |
| `specs/Follows.antt` | a hart that answers the model's requests |
| `lemmas/Agrees.antt` | the two theorems below |

- `executes`: the model's `execute` leaves the hart as `Machine` says.
- `steps`: so does a whole `step`, with the fetch and the decoding, if the word at the PC is `word i`.

Both need `CanExecute`, which is that a jump goes to a multiple of four, and that the hart allows the access. `steps` also needs
`IsSupported`: the operands fit their fields, and Sail doesn't read the word as another extension's. They hold with and without the
C extension.

`Machine` takes the results of arithmetic from the model's own functions, so nothing here restates them.

```sh
bazel run //compiler/backend/riscv/assembler:riscv_assembler.dev         # open goals
bazel test //compiler/backend/riscv/assembler:riscv_assembler_test       # the verdict
```

What it leaves out:

- Labels, relocations and calls to symbols, which the x86 assembler has. `backend/object` only knows x86's fields.
- Traps. The model stops at one, and the theorems assume that there is none.
- A real memory. The hart's is flat, and it doesn't say when a misaligned access is allowed.
- Floats, atomics, FENCE and ECALL.
- The model against Sail, which `rv64-model` tests but doesn't prove.
