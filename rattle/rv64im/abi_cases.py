"""The calling convention of the RV64 firmware, compared with GCC's on QEMU."""

import re
import struct
import subprocess

import rv64

LINK = 0x00000080  # rd = ra, in a JAL or JALR.
C_TYPES = {"u8": "unsigned char", "i8": "signed char", "u16": "unsigned short", "i16": "short",
           "u32": "unsigned", "i32": "int", "u64": "unsigned long", "i64": "long",
           "usize": "unsigned long", "isize": "long", "bool": "_Bool"}
EDGES = {"bool": [0, 1], **{f"u{n}": [0, 1, 2**(n - 1), 2**n - 1] for n in (8, 16, 32, 64)},
         **{f"i{n}": [0, -1, -2**(n - 1), 2**(n - 1) - 1] for n in (8, 16, 32, 64)}}
EDGES |= {"usize": EDGES["u64"], "isize": EDGES["i64"]}


def literal(ty, n):
    return ("true" if n else "false") if ty == "bool" else str(n)


def c_literal(ty, n):
    return f"({C_TYPES[ty]}){n % 2**64}ul"


class AbiCases:
    """Each program is proved as usual. Its registers are then read from QEMU
    at every call and return, next to those of the same calls in C."""

    def registers(self, raw, word=None, size=4):
        (self.work / "abi.bin").write_bytes(raw)
        subprocess.run([
            *rv64.QEMU, *rv64.boot_input(word, size), "-accel", "tcg,one-insn-per-tb=on",
            "-device", "loader,file=abi.bin,addr=0x80000000,force-raw=on,cpu-num=0",
            "-d", "cpu,nochain", "-D", "abi.log",
        ], cwd=self.work, capture_output=True, timeout=10)
        states = []
        for text in (self.work / "abi.log").read_text().split(" pc ")[1:]:
            state = {int(i): int(n, 16) for i, n in re.findall(r"\bx(\d+)/\w+\s+([0-9a-f]{16})", text)}
            states.append((int(text.split()[0], 16), state))
        return states

    def calls(self, raw, word=None, size=4):
        """(registers at the entry, registers after the return) of every call, in order."""
        words = [w for (w,) in struct.iter_unpack("<I", raw)]
        states = self.registers(raw, word, size)
        result = []
        for i, (pc, _) in enumerate(states[:-1]):
            inst = words[(pc - rv64.BASE) // 4]
            if inst & 0xfff in (0x6f | LINK, 0x67 | LINK):
                entry = states[i + 1][1]
                self.assertEqual(entry[1], pc + 4)
                after = next(s for at, s in states[i + 1:] if at == pc + 4 and s[2] == entry[2])
                result.append((entry, after))
        return result

    def rattle(self, source, expected, *flags):
        self.build(source, *flags, "--expect", str(expected), "--run")
        return (self.out / "firmware.bin").read_bytes()

    def gcc(self, source):
        (self.work / "abi.c").write_text(
            'asm(".globl _start\\n_start: auipc sp,0x20\\n call first\\n'
            ' li t0,0x5555\\n li t1,0x100000\\n sw t0,0(t1)\\n1: j 1b");\n' + source)
        tool = "riscv64-unknown-elf-"
        subprocess.run([tool + "gcc", "-march=rv64im", "-mabi=lp64", "-mcmodel=medany", "-O1", "-ffreestanding",
                        "-nostdlib", "-fno-toplevel-reorder", "-Wl,-Ttext=0x80000000,--build-id=none",
                        "abi.c", "-o", "abi.elf"], cwd=self.work, check=True)
        subprocess.run([tool + "objcopy", "-O", "binary", "-j", ".text", "abi.elf", "gcc.bin"],
                       cwd=self.work, check=True)
        return (self.work / "gcc.bin").read_bytes()

    def test_abi_scalar_arguments_match_gcc(self):
        # Every type meets every register, and every extreme value.
        types = list(C_TYPES)
        rust, c = [], []
        for k in range(len(types)):
            row = [types[(k + i) % len(types)] for i in range(8)]
            values = [EDGES[ty][k % len(EDGES[ty])] for ty in row]
            rust.append((f"fn f{k}({', '.join(f'a{i}: {ty}' for i, ty in enumerate(row))}) -> u8 {{ {k} }}",
                         f"f{k}({', '.join(map(literal, row, values))});"))
            c.append((f"__attribute__((noipa)) unsigned char f{k}({', '.join(C_TYPES[ty] for ty in row)}) {{ return {k}; }}",
                      f"f{k}({', '.join(map(c_literal, row, values))});"))
        # One caller for each call: the locals of all would not fit one frame.
        ours = self.calls(self.rattle(
            "\n".join(f"{f}\nfn call{k}() -> u8 {{ {call[:-1]} }}" for k, (f, call) in enumerate(rust)) +
            "\nfn main() -> u8 { " + " ".join(f"call{k}();" for k in range(len(rust))) + " 9 }", 9))[2::2]
        theirs = self.calls(self.gcc("\n".join(f for f, _ in c) + "\nvoid first(void) { " + " ".join(s for _, s in c) + " }"))[1:]
        self.assertEqual((len(ours), len(theirs)), (len(types),) * 2)
        for k in range(len(types)):
            with self.subTest(call=c[k][1]):
                (a, after), (b, _) = ours[k], theirs[k]
                self.assertEqual([a[i] for i in range(10, 18)], [b[i] for i in range(10, 18)])
                self.assertEqual(after[10], k)

    def test_abi_scalar_results_match_gcc(self):
        cases = [(ty, n) for ty in C_TYPES for n in EDGES[ty]]
        ours = self.calls(self.rattle(
            "\n".join(f"fn f{k}() -> {ty} {{ {literal(ty, n)} }}" for k, (ty, n) in enumerate(cases)) +
            "\nfn main() -> u8 { " + " ".join(f"let r{k} = f{k}();" for k in range(len(cases))) + " 7 }", 7))
        theirs = self.calls(self.gcc(
            "\n".join(f"__attribute__((noipa)) {C_TYPES[ty]} f{k}(void) {{ return {c_literal(ty, n)}; }}"
                      for k, (ty, n) in enumerate(cases)) +
            "\nvoid first(void) { " + " ".join(f"f{k}();" for k in range(len(cases))) + " }"))
        self.assertEqual((len(ours), len(theirs)), (len(cases) + 1,) * 2)
        for (ty, n), (_, a), (_, b) in zip(cases, ours[1:], theirs[1:]):
            with self.subTest(type=ty, value=n):
                self.assertEqual(a[10], b[10])

    def test_abi_computed_values_are_extended(self):
        # The extension must follow the arithmetic, not only the constants.
        ours = self.calls(self.rattle("""
            fn take(a: u32, b: u32, c: i32, d: u16, e: i16, f: u8, g: i8, h: u64) -> u32 { a ^ b }
            fn main() -> u8 {
                let x = 0x89abcdefu32; let i = 5i32; let s = -3i16; let t = -5i8;
                let half = (x >> 16) as u16;
                let byte = (x >> 24) as u8;
                (take(x, !x, i - 7, !half, s * 9, !byte, t * 3, x as u64) >> 31) as u8 }""", 1))
        x = 0x89abcdef
        entry, after = ours[1]
        self.assertEqual([entry[i] for i in range(10, 18)], [n % 2**64 for n in (
            x - 2**32, x ^ 0xffffffff, -2, 0x89ab ^ 0xffff, -27, 0x89 ^ 0xff, -15, x)])
        self.assertEqual(after[10], 2**64 - 1)

    def test_abi_input_reaches_main_as_an_argument(self):
        for ty, size, values in [("u32", 4, EDGES["u32"]), ("u64", 8, EDGES["u64"])]:
            raw = self.rattle(f"fn main(x: {ty}) -> u8 {{ if x == 1 {{ 200 }} else {{ 3 }} }}", 3,
                              f"--input{size * 8}", "0")
            for n in values:
                with self.subTest(type=ty, value=n):
                    theirs = self.calls(self.gcc(
                        f"__attribute__((noipa)) void take({C_TYPES[ty]} x) {{}}\n"
                        f"void first(void) {{ take({c_literal(ty, n)}); }}"))
                    (entry, after), = self.calls(raw, n, size)
                    self.assertEqual(entry[10], theirs[1][0][10])
                    self.assertEqual(after[10], 200 if n == 1 else 3)

    def test_abi_calls_preserve_the_caller(self):
        raw = self.rattle("""
            fn deep(n: u32, m: u64) -> u64 { if n == 0 { m } else { deep(n - 1, m + 1) + leaf(n) } }
            fn leaf(n: u32) -> u64 { let a = [n, n + 1, n + 2]; let p = &a; (p[0] + p[2]) as u64 }
            fn main() -> u8 { deep(4, 7) as u8 }""", 39)
        calls = self.calls(raw)
        self.assertEqual(len(calls), 1 + 5 + 4)
        for entry, after in calls:
            self.assertEqual(entry[2] % 16, 0)
            for reg in (2, 3, 4, 8, 9, *range(18, 28)):  # sp, gp, tp, s0 to s11
                self.assertEqual(after[reg], entry[reg], reg)
        # QEMU starts the saved registers at zero, so a restored value says
        # little. No instruction names one as its destination.
        written = {w >> 7 & 31 for (w,) in struct.iter_unpack("<I", raw)
                   if w & 127 in (0x03, 0x13, 0x17, 0x1b, 0x33, 0x37, 0x3b, 0x67, 0x6f)}
        self.assertLessEqual(written, {0, 1, 2, 5, 6, 7, *range(10, 18)})

    def test_abi_large_aggregates_match_gcc(self):
        # Above 16 bytes, the convention passes a copy by reference and
        # returns through a pointer that takes the first argument register.
        ours = self.calls(self.rattle("""
            struct Big { a: u64, b: u64, c: u64 }
            fn turn(p: u32, big: Big, q: i8, r: u64, s: u16, t: bool, u: i64) -> Big {
                Big { a: big.b, b: big.c, c: big.a } }
            fn main() -> u8 { let r = turn(0xfffffff0, Big { a: 11, b: 22, c: 33 }, -4, 5, 65535, true, -7);
                (r.a + r.c) as u8 }""", 33))
        theirs = self.calls(self.gcc("""
            struct big { unsigned long a, b, c; };
            __attribute__((noipa)) struct big turn(unsigned p, struct big big, signed char q, unsigned long r,
                unsigned short s, _Bool t, long u) { return (struct big) { big.b, big.c, big.a }; }
            void first(void) { turn(0xfffffff0, (struct big) { 11, 22, 33 }, -4, 5, 65535, 1, -7); }"""))
        a, b = ours[1][0], theirs[1][0]
        for i in range(10, 18):
            if i in (10, 12):  # The result and the aggregate, on either stack.
                for n in (a[i], b[i]):
                    self.assertEqual((n >> 17, n % 8), (0x80000000 >> 17, 0))
            else:
                self.assertEqual(a[i], b[i])
        self.assertNotEqual(a[10], a[12])

    def test_abi_arguments_beyond_the_registers_are_refused(self):
        # The convention puts a ninth argument on the stack. This backend has
        # no such code, so it must refuse the program and not drop the value.
        big = "struct Big { a: u64, b: u64, c: u64 }\n"
        def program(count, result, use, at="0"):
            names = [f"a{i}" for i in range(count)]
            return (big + f"fn f({', '.join(n + ': u64' for n in names)}) -> {result} {{ {use} }}\n"
                    f"fn main() -> u8 {{ let r = f({', '.join(map(str, range(1, count + 1)))}); {at} }}")
        made = "Big { a: a0, b: a6, c: a3 }"
        self.rattle(program(8, "u64", "a7", "r as u8"), 8)
        self.rattle(program(7, "Big", made, "(r.a + r.b * 10) as u8"), 71)
        for source in [program(9, "u64", "a8", "r as u8"), program(9, "u64", "a0", "r as u8"),
                       program(8, "Big", made, "r.a as u8")]:
            with self.subTest(source=source):
                self.build(source, error="at most eight arguments")
