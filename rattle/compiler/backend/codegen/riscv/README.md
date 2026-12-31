# RISC-V baseline generator

Compiles MIR to RV64IM code, one function at a time, for the calling convention LP64. It is a RISC-V version of the
[x86 baseline](../baseline), and so far it takes few functions. No compiler step uses it yet.

| Path | Content |
|---|---|
| `refinement/specs/Convention.antt` | the calling convention |
| `refinement/specs/Code.antt` | `code_of`, the instructions for each function |
| `refinement/specs/Processor.antt` | `Follows`, what is assumed of a chip |
| `refinement/lemmas/Places.antt` | where code is in its function, and what holds where MIR goes first: at the head of a loop, a load or a store |
| `refinement/lemmas/Contents.antt` | that a scalar's bytes in memory are those of its word |
| `refinement/lemmas/Fields.antt`, `Structs.antt` | that a struct's bytes in its home are made of its fields' |
| `refinement/lemmas/Copies.antt` | that a struct's copy moves its bytes |
| `refinement/lemmas/Arguments.antt`, `Parameters.antt` | that the arguments are where the convention has them, and that the code puts them in their homes |
| `refinement/lemmas/Nans.antt`, `Reveals.antt` | that whichever bits a struct's NaNs have, its bytes are one encoding of its value, and that they are as public as it |
| `refinement/lemmas/Returns.antt` | that a result is in the registers where the convention has it |
| `refinement/lemmas/Theorem.antt` | that code does what its MIR does |
| `refinement/lemmas/Sail.antt` | a chip made of the [model after Sail](../../../../rv64-model), which meets `Follows` |
| `src/`, `proofs/` | the generator, and that it writes that code |
| `lemmas/Correct.antt` | both together: `bytes_implement` |
| `tests/fuzz/` | random functions, against the interpreter |

`bytes_implement` says that the bytes from `compile`, wherever an image has them as the function's entry, implement the function on
any chip that meets `Follows`. The target needs 64-bit pointers and little-endian memory. The entry has to be a multiple of 4, since
a jump to any other address traps without compressed instructions. If the body loads or stores, the target also has to align scalars as
LP64 does (`AlignsNaturally`), since `compile` relies on that and a misaligned access may trap.

Each instruction has four bytes, so the code is a function of the MIR here, where x86 has a relation. Where `code_of` is `none`,
`compile` gives `None`.

A jump goes forward, or back over the body of a loop. `compile` makes a body's code from its end, so it knows each distance when it
writes the jump, and there are no labels to fill in. A loop's body is made apart, before the jump back that ends it. A branch passes the
jump after it, which reaches 1 MiB.

```sh
bazel run //compiler/backend/codegen/riscv:riscv_backend.dev                          # open goals
bazel test //compiler/backend/codegen/riscv:riscv_backend_test                        # the verdicts
bazel test //compiler/backend/codegen/riscv/refinement:riscv_refinement_test
bazel build //compiler/backend/codegen/riscv/tests/fuzz:riscv_fuzz
compiler/backend/codegen/riscv/tests/fuzz/compare.sh bazel-bin/compiler/backend/codegen/riscv/tests/fuzz/riscv_fuzz 1 8
```

What it takes: functions with no generic parameters, up to 8 parameters and a frame of less than 2 KiB. Their parameters
are `bool`s, pointers, integers of up to 64 bits, or structs of more than 16 bytes. Results may be structs of up to 16 bytes instead,
and other locals structs of any size that fits. The body has assignments, stores, `cond`, `switch`, `block`, `loop`, `exit`, `return` and `unreachable`. A value is one of:

- an operand, or a load. These are all that a pointer can be so far
- `+`, `-`, `*`, `/`, `%` or `abs` of integers, strict, wrapping or saturating, `<<` or `>>`, strict or wrapping, and rotations
- `&`, `|`, `^`, NAND, NOT or a comparison, of integers or `bool`s, and `min`, `max`, `three_way` or a negation of integers
- a count of the ones, the leading zeros or the trailing zeros of an integer, and its bytes or bits in reverse order
- `bit_extract`, `bit_deposit` and `carryless_mul` of integers
- a struct made of scalars and other structs, one field of a struct in a local, or a whole struct from another local
- a cast from an integer or a `bool` to an integer, strict or truncating, and a saturating cast from an integer to an integer

A load or store goes through a pointer to a scalar of such a type, with no projections.

A struct is a type with one variant and no tag. Its type is a term in the function's generics, and its `Layouts` gives the size and
the offsets. `compile` refuses a function with a term that has no value, and one with a local whose type is any other term: one that
stands for a scalar or an array, an enum with several variants or a tag, or a type that is too deep or too large for a layout. For a
function with terms, `bytes_implement` also asks that the `Layouts` is for the program (`IsFor`).

A scalar field is moved in one instruction. A struct is copied in steps as wide as its alignment, of at most eight bytes, since a
misaligned access may trap.

The caller passes a struct of more than 16 bytes by its address, and the function first copies it to its home. It is the only code that
reads memory outside the frame without a load in MIR. A smaller struct has its bytes in registers in a direct call and its address in
one through a descriptor, so it would need a second entry.

What is left out:

- Everything else: arithmetic with two results, other places in memory, structs of up to 16 bytes
  as arguments, results of more than 16 bytes, calls, 128-bit integers, floats and atomics.
- A jump past more than 262,142 instructions, and a loop with more code than that. `compile` refuses both.
- A proof that `compile` ends, as on x86.
- A `Target` for RISC-V. The specs of functions still name x86-64's in places.
- A contract on what `compile` refuses. The comparison tests some refusals.
