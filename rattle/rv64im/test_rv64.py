"""Run the real reference frontend, AnTT checker and QEMU, without a C compiler."""

from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest

import rv64
from abi_cases import AbiCases
from embedded.word_cases import EXAMPLES, WordCases


class FirmwareTests(AbiCases, WordCases, unittest.TestCase):
    target = rv64.TARGET

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.source = self.work / "input.rt"
        self.out = self.work / "output"

    def build(self, source, *args, error=None):
        self.source.write_text(source, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, rv64.HERE / "rv64.py", self.source, "-o", self.out, *args],
            text=True, capture_output=True, timeout=120,
        )
        self.assertEqual(result.returncode, 1 if error else 0, result.stdout + result.stderr)
        if error:
            self.assertIn(error, result.stderr)
        return result.stdout

    def check(self, source, expected):
        message = self.build(source, "--expect", str(expected), "--run")
        self.assertIn(f"MIR = model = QEMU = {expected};", message)
        stats = re.search(r"(\d+) bytes of stack, (\d+) instructions", message)
        return tuple(map(int, stats.groups()))

    def test_examples(self):
        for name, expected in [("gcd", 21), ("crc8", 0xF4)]:
            with self.subTest(name=name):
                peak, count = self.check((rv64.HERE / f"examples/{name}.rt").read_text(), expected)
                self.check_raw_boot(expected, peak, count)

    def check_raw_boot(self, expected, peak, count, word=None, size=4):
        # Bypass the ELF loader, one instruction per translation block. QEMU
        # may still retire parking jumps while the finisher shuts it down.
        cmd = [
            *rv64.QEMU, *rv64.boot_input(word, size), "-accel", "tcg,one-insn-per-tb=on",
            "-device", "loader,file=firmware.bin,addr=0x80000000,force-raw=on,cpu-num=0",
            "-d", "cpu,nochain", "-D", "trace.log",
        ]
        proc = subprocess.run(cmd, cwd=self.out, capture_output=True, timeout=3)
        self.assertEqual(proc.returncode, expected, proc.stderr)
        trace = (self.out / "trace.log").read_text()
        pcs = [int(x, 16) for x in re.findall(r"^\s*pc\s+([a-f0-9]+)", trace, re.M)]
        sp = [int(x, 16) for x in re.findall(r"x2/sp\s+([a-f0-9]+)", trace)]
        self.assertEqual(pcs[0], rv64.BASE)
        raw = (self.out / "firmware.bin").read_bytes()
        # Stop at the boot stub's sw t0,0(t1), ignoring any parking jumps.
        stop = raw.index(struct.pack("<I", 0x00532023))
        self.assertEqual(pcs.index(rv64.BASE + stop) + 1, count)
        self.assertEqual(sp[count - 1], 0x80020000)
        self.assertTrue(all(x % 16 == 0 for x in sp[1:count]))
        self.assertEqual(0x80020000 - min(sp[1:count]), peak)

    def test_widths_control_flow_and_abi(self):
        cases = [
            ("fn main() -> u8 { ((!0usize) >> 63) as u8 }", 1),
            ("""fn pick(x: isize) -> u8 { match x { -1 => 1, _ => 0 } }
                fn main() -> u8 { let n: isize = -9223372036854775808; pick(n >> 63) }""", 1),
            ("// ensures in a comment\nfn main() -> u8 { 0 }", 0),
            ("fn main() -> u8 { !0u8 }", 255),
            ("""fn tick() {}
                fn main() -> u8 {
                    tick();
                    let spec = 5i8;
                    if spec == 5 { return 25; }
                    0
                }""", 25),
            ("""fn rem(x: i32, y: i32) -> i32 { x / y + x % y }
                fn main() -> u8 {
                    if rem(-31, 4) == -10 && (-7i16 >> 1) == -4 { 178 } else { 1 }
                }""", 178),
            ("""fn pick(x: i8) -> u8 { match x { -128 => 100, -1 => 43, _ => 2 } }
                fn main() -> u8 { pick(-128) + pick(-1) + pick(4) }""", 145),
            ("""fn f(n: u32) -> u32 { if n < 2 { 1 } else { n * f(n - 1) } }
                fn main() -> u8 { (f(6) % 251) as u8 }""", 218),
            ("""fn sum(a:u8,b:u8,c:u8,d:u8,e:u8,f:u8,g:u8,h:u8) -> u8 { a+b+c+d+e+f+g+h }
                fn main() -> u8 { sum(1,2,3,4,5,6,7,8) }""", 36),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.check(source, expected)

    def test_rejections_do_not_publish(self):
        for expression in [
            "12 / 0", "1u8 << 8", "300u16 as u8", "let x: u8; x",
            "let x = 0xffffffffffffffffusize; (x + 1) as u8", "let x = 0xffffffffu32; (x + 1) as u8",
        ]:
            with self.subTest(expression=expression):
                self.build("fn main() -> u8 { " + expression + " }", error="MIR fault")
                self.assertFalse(self.out.exists())
        for source, error in [
            ("fn main() -> u8 { let x: usize = 0x10000000000000000; (x & 255) as u8 }", "literal doesn't fit"),
            ("fn main() -> u8 { loop {} }", "no MIR run"),
            ("fn main() -> u8 { true + 1u8 }", "mismatched types"),
            ("fn main() -> usize { 0 }", "main isn't a fn"),
            ("fn main() -> u8 { 1u128 as u8 }", "wider than RV64"),
            ("fn main() -> u8 ensures { result ≡ 2 } { 1 }", "postcondition"),
            ("fn main() -> u8 { fn f() -> u8 ensures { result ≡ 2 } { 1 } f() }", "nested"),
            ("#[unknown] fn main() -> u8 { 1 }", "attributes"),
            ("static X: u8 = 1; fn main() -> u8 { X }", "plain functions"),
            ("fn main() -> u8 { unsafe { 1 } }", "unsafe"),
            ("fn main() -> u8 { prove! { impossible }; 1 }", "proofs"),
            ("""fn f(a:u8,b:u8,c:u8,d:u8,e:u8,f:u8,g:u8,h:u8,i:u8) -> u8 { a }
                fn main() -> u8 { f(1,2,3,4,5,6,7,8,9) }""", "eight arguments"),
        ]:
            with self.subTest(source=source):
                self.build(source, error=error)
                self.assertFalse(self.out.exists())

    def test_addressable_values_and_aggregate_calls(self):
        cases = [
            ("fn main() -> u8 { let x = 7u8; let y = &x; *y }", 7),
            ("fn main() -> u8 { let a = [1u8, 2, 3, 4]; a[0] + a[3] }", 5),
            ("fn main() -> u8 { let a = (1u8, 2u16); a.0 + a.1 as u8 }", 3),
            ("""struct Pair { a: u8, b: u32 }
                fn main() -> u8 { let p = Pair { a: 7, b: 42 }; p.a + p.b as u8 }""", 49),
            ("""fn make() -> [u8; 3] { [10, 20, 30] }
                fn sum(a: [u8; 3]) -> u8 { a[0] + a[1] + a[2] }
                fn main() -> u8 { sum(make()) }""", 60),
            ("""fn increment(x: &mut u8) { *x += 1; }
                fn main() -> u8 { let mut a = 9u8; increment(&mut a); a }""", 10),
            ("fn main() -> u8 { let a = [5u16; 3]; (a[0] + a[2]) as u8 }", 10),
            ("""enum E { A, B(u8) }
                fn main() -> u8 { let e = E::B(7); match e { E::A => 0, E::B(x) => x } }""", 7),
            ((rv64.HERE / "examples/array_sum.rt").read_text(), 16),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                peak, count = self.check(source, expected)
                self.check_raw_boot(expected, peak, count)

    def test_invalid_aggregate_memory_does_not_publish(self):
        for body in [
            "let a = [1u8, 2]; a[2]",
            "let a: [u8; 2]; a[0]",
            "let p = { let a = 3u8; &a }; *p",
        ]:
            with self.subTest(body=body):
                self.build("fn main() -> u8 { " + body + " }", error="MIR fault")
                self.assertFalse(self.out.exists())

    def test_closed_source_contracts(self):
        self.check("""#[total] fn main() -> u8
            ensures { result ≡ 7 }
            ensures { (result ≤ 7) × (result ≢ 0) }
            ensures { (result < 8) ⊎ (result ≡ 42) }
            { 7 }""", 7)
        proof = (self.out / "proof/src/Lib.antt").read_text()
        for theorem in ["contract", "satisfies", "execution", "safety", "termination"]:
            self.assertIn(f"pub {theorem} :", proof)
        self.check("fn main() -> u8 ensures { result ≡ 0x07 } { 7 }", 7)
        self.check("fn main() -> u8 ensures { result ≡ 0b111 } { 7 }", 7)
        self.check("fn main() -> u8 ensures { result ≡ 1_0 - 3 } { 7 }", 7)
        self.build("fn main() -> u8 ensures { result ≡ 8 } { 7 }", error="postcondition")

    def test_byte_source_contracts_cover_every_input(self):
        self.build("""#[total] fn main(x: u8) -> u8
            ensures { result ≡ bit_xor x (x / 2) }
            { x ^ (x >> 1) }""", "--input", "0", "--expect", "0", "--run")
        self.build("""fn main(x: u8) -> u8
            requires { x < 100 }
            ensures { result ≡ x }
            { if x < 100 { x } else { 0 } }""", "--input", "200", "--expect", "0", "--run")
        self.build("fn main(x: u8) -> u8 ensures { result ≡ 0 } { x }",
                   "--input", "0", error="postconditions")
        # A precondition is preserved; it never hides an unsafe execution.
        self.build("fn main(x: u8) -> u8 requires { x < 255 } { x + 1 }",
                   "--input", "0", error="input 255: MIR fault")

    def test_byte_aggregates_cover_every_input(self):
        source = """fn main(x: u8) -> u8
            ensures { (x < 8 → result ≡ x + 7) × (8 ≤ x → result ≡ 7) }
            {
                let a = [x, 7];
                if x < 8 { a[0] + a[1] } else { a[1] }
            }"""
        self.build(source, "--input", "7", "--expect", "14", "--run")
        original = (self.out / "firmware.elf").read_bytes()
        self.build(source, "--input", "255", "--expect", "7", "--run", "--verify")
        self.assertEqual(original, (self.out / "firmware.elf").read_bytes())
        self.build("fn main(x: u8) -> u8 { let a = [1u8, 2]; a[x as usize] }",
                   "--input", "0", error="input 2: MIR fault")

    def test_unsupported_contracts_are_rejected(self):
        for source in [
            "fn main() -> u8 ensures { specs.answer result } { 7 }",
            "fn main() -> u8 requires { result ≡ 0 } { 7 }",
            "fn main(result: u8) -> u8 ensures { result ≡ 7 } { result }",
            "fn f() -> u8 ensures { result ≡ 7 } { 7 } fn main() -> u8 { f() }",
            "fn main() -> u8 ensures { true } { 7 }",
            "fn main() -> u8 ensures { result≡7 } { 7 }",
        ]:
            with self.subTest(source=source):
                args = ("--input", "7") if "main(result:" in source else ()
                self.build(source, *args, error="contracts")
                self.assertFalse(self.out.exists())

    def test_only_main_termination_attributes_are_accepted(self):
        for attribute in ["total", "never_panics", "partial"]:
            with self.subTest(attribute=attribute):
                self.check(f"#[{attribute}] fn main() -> u8 {{ 7 }}", 7)
        for attribute in ["total", "never_panics"]:
            with self.subTest(attribute=attribute):
                self.build(f"#[{attribute}] fn helper() -> u8 {{ loop {{}} }} fn main() -> u8 {{ 7 }}",
                           error="attributes are main-only")

    def test_source_bound_contract_and_prefix_certificates(self):
        source = "fn main() -> u8 ensures { result ≡ 7 } { 7 }"
        self.check(source, 7)
        module = self.out / "proof/src/Lib.antt"
        original = module.read_text()
        changed = source.replace("ensures { result ≡ 7 }", "ensures { result ≡ 8 }")
        # Changing only the recorded clause leaves the compiled body and
        # machine result unchanged. Its source-bound postcondition must fail.
        module.write_text(original.replace(rv64.inputs(source.encode()), rv64.inputs(changed.encode())))
        with self.assertRaisesRegex(rv64.Error, "postcondition"):
            rv64.antt(self.out / "proof", "check", rv64.MODULE)
        # An earlier budget success cannot justify a stronger prefix claim.
        altered = re.sub(r"(pub prefix_budget :.*?→ k < )\d+", r"\g<1>1", original, flags=re.S)
        self.assertNotEqual(original, altered)
        module.write_text(altered)
        with self.assertRaisesRegex(rv64.Error, "prefix_budget"):
            rv64.antt(self.out / "proof", "check", rv64.MODULE)

    def test_every_input_uses_the_same_image(self):
        source = (rv64.HERE / "examples/gray.rt").read_text()
        self.build(source, "--input", "128", "--expect", "0xc0", "--run")
        self.build(source, "--input", "0", "--expect", "0", "--run", "--verify")
        # The host writes one byte to RAM. Never patch or rebuild the code.
        original = (self.out / "firmware.elf").read_bytes()
        for i in range(256):
            with self.subTest(i=i):
                rv64.emulate(self.out, i ^ (i >> 1), i)
        self.assertEqual((self.out / "firmware.elf").read_bytes(), original)

        # Corrupt only the last input's report. The generated certificate
        # must not be able to hide it behind the selected input's result.
        proof = self.out / "proof"
        module = proof / rv64.MODULE
        source = module.read_text()
        head, sep, tail = source.rpartition("(128, 56, 176)")
        self.assertTrue(sep)
        module.write_text(head + "(129, 56, 176)" + tail)
        with self.assertRaisesRegex(rv64.Error, "tested"):
            rv64.antt(proof, "check", rv64.MODULE)

    def test_input_faults_are_not_hidden_by_the_selected_byte(self):
        self.build("fn main(x: u8) -> u8 { x + 1 }", "--input", "0", "--expect", "1",
                   error="input 255: MIR fault")
        self.build("fn main(x: u8) -> u8 { if x == 37 { loop {} } x }",
                   "--input", "0", error="input 37: no MIR run")
        self.build("fn main(x: u16) -> u8 { 42 }", "--input", "0",
                   error="expected fn main(input: u8)")
        self.build("fn main() -> u8 { 42 }", "--input", "0", error="expected fn main(input: u8)")
        self.build("fn main(x: u8) -> u8 { x }", error="main isn't a fn")
        self.assertFalse(self.out.exists())

    def test_firmware_budgets_cover_unselected_inputs(self):
        gray = (rv64.HERE / "examples/gray.rt").read_text()
        message = self.build(gray, "--input", "0")
        stack, count = map(int, re.search(r"bounds: (\d+) stack bytes / (\d+) instructions", message).groups())
        self.build(gray, "--input", "0", "--verify", "--max-stack", str(stack), "--max-instructions", str(count))
        self.build(gray, "--input", "0", "--max-stack", str(stack - 1), error=f"stack bound {stack}")
        self.build(gray, "--input", "0", "--max-instructions", str(count - 1), error=f"instruction bound {count}")

    def certify(self, source, expected, samples, size=4):
        """Prove a program for every u32 or u64, then compare samples with a Python function."""
        for i, x in enumerate(samples):
            if i == 0:
                message = self.build(source, f"--input{size * 8}", str(x), "--expect", str(expected(x)), "--run")
                stats = re.search(r"(\d+) bytes of stack, (\d+) instructions", message)
                self.check_raw_boot(expected(x), *map(int, stats.groups()), x, size)
            else:
                rv64.emulate(self.out, expected(x), x, size)

    def test_word_image_and_proof_are_independent_of_the_sample(self):
        source = (EXAMPLES / "high_byte.rt").read_text()
        self.certify(source, lambda x: x >> 24, [0x89abcdef, 0, 0x01000000, 0x7fffffff, 0x80000000, 0xffffffff])
        self.build(source, "--input32", "0xffffff", "--expect", "0", "--run", "--verify", "--no-cache")

    def test_word_examples(self):
        def rgb332(x):
            r, g, b = (x >> 16) & 255, (x >> 8) & 255, x & 255
            return (r // 32) * 32 + (g // 32) * 4 + b // 64

        def crc8(x):
            crc = (x >> 8 ^ x) & 255
            for _ in range(8):
                crc = ((crc << 1) ^ (0x07 if crc & 0x80 else 0)) & 255
            return crc

        edges = [0xffffffff, 0, 1, 255, 256, 0xffff, 0x10000, 0x7fffffff, 0x80000000, 0x89abcdef]
        for name, expected in [
            ("rgb332", rgb332), ("crc8_step", crc8), ("clamp", lambda x: min(x, 255)),
            ("byte_length", lambda x: (x.bit_length() + 7) // 8),
            ("recursive_length", lambda x: (x.bit_length() + 7) // 8),
            ("contrast", lambda x: max(0, min(255, ((x >> 24) - 16) * 255 // 219))),
        ]:
            with self.subTest(name=name):
                self.certify((EXAMPLES / f"{name}.rt").read_text(), expected, edges)

    def test_word_values_above_the_sign_bit(self):
        # A register holds these with their sign copied into the upper half.
        # Every widening, comparison, division and copy has to allow for it.
        edges = [0x89abcdef, 0, 1, 0x7fffffff, 0x80000000, 0x80000001, 0xffffffff]
        for body, expected in [
            ("((x as usize) >> 31) as u8", lambda x: x >> 31),
            ("((!x) >> 24) as u8", lambda x: 255 - (x >> 24)),
            ("(x / 0x80000000) as u8", lambda x: x >> 31),
            ("(x % 0x80000001 > 0x7fffffff) as u8", lambda x: int(x % 0x80000001 > 0x7fffffff)),
            ("((x | 0x80000000) >> 24) as u8", lambda x: x >> 24 | 128),
            ("((x ^ 0x80000000) >> 24) as u8", lambda x: x >> 24 ^ 128),
            ("((x & 0x80000000) >> 24) as u8", lambda x: x >> 24 & 128),
            ("if x >= 0x80000000 { ((x - 0x80000000) >> 24) as u8 } else { 7 }",
             lambda x: x - 2**31 >> 24 if x >> 31 else 7),
        ]:
            with self.subTest(body=body):
                self.certify("fn main(x: u32) -> u8 { " + body + " }", expected, edges)

    def test_word_usize_is_wider_than_the_input(self):
        edges = [0x89abcdef, 0, 1, 255, 0x7fffffff, 0x80000000, 0xffffffff]
        for body, expected in [
            ("(u * 65536 >> 40) as u8", lambda x: x >> 24),
            ("((u << 32) >> 56) as u8", lambda x: x >> 24),
            ("((u << 40) >> 56) as u8", lambda x: x >> 16 & 255),
            ("(u + 0xffffffff >= 0x100000000) as u8", lambda x: int(x > 0)),
            ("((!u) >> 56) as u8", lambda x: 255),
            ("(((u + 4294967296) / 4294967296) % 256) as u8", lambda x: 1),
            ("((0xffffffffffff - u) >> 40) as u8", lambda x: 255),
            ("let v = (u / 2) as u32; (v >> 23) as u8", lambda x: x >> 24),
            ("let p = &u; ((*p * 256) >> 32) as u8", lambda x: x >> 24),
            ("let a = [u * 256, 9]; let b = a; (b[0] >> 32) as u8", lambda x: x >> 24),
        ]:
            with self.subTest(body=body):
                self.certify("fn main(x: u32) -> u8 { let u = x as usize; " + body + " }", expected, edges)
        for body, error in [("(u * u * u >> 63) as u8", "usize times without overflow"),
                            ("(u * 2) as u32 as u8", "cannot prove u32 cast"),
                            ("(u - 1) as u8", "usize subtraction without underflow"),
                            ("(u << (x as usize)) as u8", "shift count in 0..63")]:
            with self.subTest(body=body):
                self.build("fn main(x: u32) -> u8 { let u = x as usize; if x == 0 { 0 } else { " + body + " } }",
                           "--input32", "0", error=error)

    def certify_u64(self, cases):
        edges = [0x89abcdef, 0, 1, 255, 0x7fffffff, 0x80000000, 0xffffffff]
        prelude = """struct Mixed { a: u32, b: u64 }
            fn twice(s: Mixed) -> Mixed { Mixed { a: s.a, b: s.b * 2 } }
            fn scale(n: u64, by: u64) -> u64 { n * by }
            fn main(x: u32) -> u8 { let u = x as u64; """
        for body, expected in cases:
            with self.subTest(body=body):
                self.certify(prelude + body + " }", expected, edges)

    def test_word_u64_arithmetic(self):
        self.certify_u64([
            ("((u + 0xffffffff) >> 32) as u8", lambda x: x + 0xffffffff >> 32),
            ("((0xffffffffffffffff - u) >> 56) as u8", lambda x: 255),
            ("(u * u >> 56) as u8", lambda x: x * x >> 56),
            ("if u == 0 { 0 } else { (0xffffffffffffffff / u >> 32 > 1) as u8 }",
             lambda x: int(x > 0 and (2**64 - 1) // x >> 32 > 1)),
            ("((u << 32 | u) % 0xfffffffffffffff1 % 251) as u8", lambda x: (x << 32 | x) % 0xfffffffffffffff1 % 251),
            ("(((u << 32) & 0xff00000000000000) >> 56) as u8", lambda x: x >> 24),
            ("((!u ^ u) >> 56) as u8", lambda x: 255),
        ])

    def test_word_u64_comparisons_and_casts(self):
        self.certify_u64([
            ("(u << 32 >= 0x8000000000000000) as u8", lambda x: x >> 31),
            ("(u == 0x80000000) as u64 as u8", lambda x: int(x == 2**31)),
            ("if u < 100 { u as u8 } else { 100 }", lambda x: min(x, 100)),
            ("let n = (u * 256) as usize; (n as u64 >> 32) as u8", lambda x: x >> 24),
            ("((u >> 16) as u16 as u64 >> 8) as u8", lambda x: x >> 24),
            ("((u >> 24) as u8 as u64 * 0x100000000 >> 32) as u8", lambda x: x >> 24),
            ("let v = (u / 2) as u32; (v >> 23) as u8", lambda x: x >> 24),
        ])

    def test_word_u64_memory_and_calls(self):
        self.certify_u64([
            ("let mut v = u; let p = &mut v; *p = *p * 256; (v >> 32) as u8", lambda x: x >> 24),
            ("let a = [u * 256, 9]; let b = a; (b[(x & 1) as usize] >> 32) as u8", lambda x: 0 if x & 1 else x >> 24),
            ("let t = twice(Mixed { a: x, b: u * 256 }); (t.b >> 33) as u8", lambda x: x >> 24),
            ("(scale(u, 0x100000000) >> 56) as u8", lambda x: x >> 24),
            ("let mut i = 0u64; let mut t = 0u64; while i < 3 { t = t + u; i = i + 1; } (t >> 32) as u8",
             lambda x: 3 * x >> 32),
        ])

    def test_word_u64_faults_and_changed_certificates(self):
        # Each sample is defined, so only the proof for every input can refuse.
        for x, body, error in [(0, "(u * u * u >> 63) as u8", "u64 or usize times without overflow"),
                            (0, "(u + 0xffffffffffffffff >> 63) as u8", "u64 or usize plus without overflow"),
                            (1, "(u - 1) as u8", "u64 or usize subtraction without underflow"),
                            (1, "(1 / u) as u8", "positive divisor"),
                            (0, "(u * 2) as u32 as u8", "cannot prove u32 cast"),
                            (0, "(u << u) as u8", "shift count in 0..63")]:
            with self.subTest(body=body):
                self.build("fn main(x: u32) -> u8 { let u = x as u64; " + body + " }", "--input32", str(x), error=error)
        # The hints are untrusted. The kernel must refuse another answer, even
        # one that agrees with the program at the sampled input.
        self.build("fn main(x: u32) -> u8 { ((x as u64 + 0xffffffff) >> 32) as u8 }", "--input32", "0", "--expect", "0")
        proof = self.out / "proof"
        module = proof / rv64.MODULE
        original = module.read_text()
        changed = re.sub(r"answer x =.*?\n\n", "answer x = 0\n\n", original, flags=re.S)
        self.assertNotEqual(changed, original)
        module.write_text(changed)
        with self.assertRaisesRegex(rv64.Error, "in `mir`|in `machine`"):
            rv64.antt(proof, "check", rv64.MODULE)

    LONGS = [0x89abcdef01234567, 0, 1, 255, 2**32 - 1, 2**32, 2**63 - 1, 2**63, 2**64 - 1]

    def test_long_input_covers_every_u64(self):
        for body, expected in [
            ("(x >> 56) as u8", lambda x: x >> 56),
            ("((!x) >> 56) as u8", lambda x: 255 - (x >> 56)),
            ("(x / 0x8000000000000000) as u8", lambda x: x >> 63),
            ("(x % 251) as u8", lambda x: x % 251),
            ("((x << 32) >> 56) as u8", lambda x: x >> 24 & 255),
            ("((x >> 32) as u32 >> 24) as u8", lambda x: x >> 56),
            ("(x as usize >> 56) as u8", lambda x: x >> 56),
            ("if x < 100 { x as u8 } else { 100 }", lambda x: min(x, 100)),
            ("if x >= 0x8000000000000000 { ((x - 0x8000000000000000) >> 56) as u8 } else { 7 }",
             lambda x: x - 2**63 >> 56 if x >> 63 else 7),
            ("if x == 0x100000000 { 1 } else { 0 }", lambda x: int(x == 2**32)),
        ]:
            with self.subTest(body=body):
                self.certify("fn main(x: u64) -> u8 { " + body + " }", expected, self.LONGS, 8)

    def test_long_input_in_memory_calls_and_contracts(self):
        for source, expected in [
            ("""fn top(n: &u64) -> u8 { (*n >> 56) as u8 }
                fn main(x: u64) -> u8 { top(&x) }""", lambda x: x >> 56),
            ("""struct Pair { a: u32, b: u64 }
                fn swap(p: Pair) -> Pair { Pair { a: (p.b >> 32) as u32, b: p.a as u64 } }
                fn main(x: u64) -> u8 { let p = swap(Pair { a: (x & 255) as u32, b: x }); (p.a >> 24) as u8 ^ p.b as u8 }""",
             lambda x: x >> 56 ^ x & 255),
            ("""fn main(x: u64) -> u8 { let a = [10u8, 20, 30, 40]; a[(x >> 62) as usize] }""",
             lambda x: 10 * (x >> 62) + 10),
            ("""fn main(x: u64) -> u8 ensures { result ≡ min x 255 } { if x > 255 { 255 } else { x as u8 } }""",
             lambda x: min(x, 255)),
        ]:
            with self.subTest(source=source):
                self.certify(source, expected, self.LONGS, 8)

    def test_long_input_refusals_and_changed_certificates(self):
        for source, flag, error in [
            ("fn main(x: u32) -> u8 { 0 }", "--input64", "expected fn main(input: u64)"),
            ("fn main(x: u64) -> u8 { 0 }", "--input32", "expected fn main(input: u32)"),
            ("fn main(x: u64) -> u8 { (x + 1 >> 63) as u8 }", "--input64", "plus without overflow"),
            ("fn main(x: u64) -> u8 { (x >> 55 & 511) as u8 }", "--input64", "cannot prove u8 cast"),
            ("fn main(x: u64) -> u8 { (x as u32 >> 31) as u8 }", "--input64", "cannot prove u32 cast"),
            ("fn main(x: u64) -> u8 ensures { result ≡ 0 } { (x >> 63) as u8 }", "--input64", "in `contract`"),
        ]:
            with self.subTest(source=source):
                self.build(source, flag, "0", error=error)
        self.build("fn main(x: u64) -> u8 { (x >> 63) as u8 }", "--input64", "0", "--expect", "0")
        module = self.out / "proof" / rv64.MODULE
        original = module.read_text()
        # Zero agrees with the program below 2^63. A proof for fewer inputs
        # than all of them must not pass for one of all.
        for pattern, changed, failed in [
            (r"answer x =.*?\n\n", "answer x = 0\n\n", "in `mir`|in `machine`"),
            (r"v0 = U\.input x hx", "v0 = U.literal 0 omega", "Lib.antt"),
            (r"\(hx : x < registers\)", "(hx : x < modulus)", "Lib.antt"),
        ]:
            with self.subTest(changed=changed):
                text = re.sub(pattern, lambda _: changed, original, flags=re.S)
                self.assertNotEqual(text, original)
                module.write_text(text)
                with self.assertRaisesRegex(rv64.Error, failed):
                    rv64.antt(self.out / "proof", "check", rv64.MODULE)

    def test_word_certificate_checks_each_path_and_bound(self):
        self.build((EXAMPLES / "clamp.rt").read_text(), "--input32", "0", "--expect", "0")
        proof = self.out / "proof"
        module = proof / rv64.MODULE
        original = module.read_text()
        # Zero follows only one arm. A wrong count in the other, or a stack
        # bound just below the real one, must still be rejected.
        reports = re.findall(r"Exit\.report (\d+) (\d+)", original)
        self.assertEqual(len(reports), 2)
        for count, peak in reports:
            module.write_text(original.replace(f"report {count} {peak}", f"report {int(count) + 1} {peak}"))
            with self.assertRaisesRegex(rv64.Error, r"in `Path\d+\.machine`"):
                rv64.antt(proof, "check", rv64.MODULE)
        stack = max(int(peak) for _, peak in reports)
        module.write_text(original.replace(f"stack = {stack}", f"stack = {stack - 1}"))
        with self.assertRaisesRegex(rv64.Error, "in `resources`"):
            rv64.antt(proof, "check", rv64.MODULE)

    def test_machine_guards(self):
        rv64.antt(rv64.HERE, "check", "src/Tests.antt")

    def assemble(self, assembly):
        (self.work / "code.s").write_text("\n".join(assembly) + "\n")
        for cmd in [
            ["as", "-march=rv64im", "-mabi=lp64", "-mno-relax", "code.s", "-o", "code.o"],
            ["ld", "-m", "elf64lriscv", "--no-relax", "-Ttext", "0x80000000",
             "code.o", "-o", "code.elf"],
            ["objcopy", "-O", "binary", "code.elf", "code.bin"],
        ]:
            subprocess.run(["riscv64-unknown-elf-" + cmd[0], *cmd[1:]], cwd=self.work, check=True)
        return (self.work / "code.bin").read_bytes()

    def check_machine(self, body, expected):
        # The independent assembler supplies bytes to both the model and
        # QEMU. Every register and initial stack word remains arbitrary in
        # the kernel proof; the program must explicitly initialize its data.
        assembly = [".text", ".global _start", "_start:", "auipc sp,0x20", "addi sp,sp,-16"]
        assembly += body
        assembly += ["slli t0,a0,16", "li t1,0x3333", "or t0,t0,t1", "addi sp,sp,16",
                     "li t1,0x100000", "sw t0,0(t1)"]
        raw = self.assemble(assembly)
        image = [w for (w,) in struct.iter_unpack("<I", raw)]
        (self.work / "src").mkdir(exist_ok=True)
        (self.work / "antt-project.json").write_text(rv64.project(self.work))
        (self.work / rv64.MODULE).write_text(
            "from RattleRV64.Machine use Initial, run\n"
            "from RattleReference.Prelude use List, [], some, ℕ, ◌∷◌\n"
            "from std.Path use refl, ◌≡◌\n"
            "abbrev image : List ℕ\nimage = " + rv64.numbers(image) +
            f"\npub agrees : (s : Initial) → run s image {len(image)} ≡ some ({expected}, {len(image)}, 16)\n"
            "agrees s = refl\n")
        rv64.antt(self.work, "check", rv64.MODULE)
        self.out.mkdir(exist_ok=True)
        (self.out / "firmware.bin").write_bytes(raw)
        self.check_raw_boot(expected, 16, len(image))

    def test_subword_memory_matches_qemu(self):
        cases = [
            (["li t0,0x11223344", "sw t0,0(sp)", "li t0,0xaa", "sb t0,1(sp)",
              "li t0,0xbbcc", "sh t0,2(sp)", "lw t0,0(sp)", "srli a0,t0,8", "andi a0,a0,255"], 170),
            (["sw zero,0(sp)", "li t0,0x80", "sb t0,0(sp)", "lb t0,0(sp)", "slt a0,t0,zero"], 1),
            (["li t0,0x80", "sb t0,0(sp)", "lbu a0,0(sp)"], 128),
            (["li t0,0x8001", "sh t0,0(sp)", "lh t0,0(sp)", "slt a0,t0,zero"], 1),
            (["li t0,0x8001", "sh t0,0(sp)", "lhu t0,0(sp)", "srli a0,t0,8"], 128),
            (["li t0,0x11223344", "sw t0,0(sp)", "sb zero,1(sp)", "li t0,0x01020304",
              "sw t0,0(sp)", "lbu a0,1(sp)"], 3),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                self.check_machine(body, expected)

    OPERANDS = [0, 1, 2, 7, 31, 33, 63, 0x7fffffff, 0x80000000, 0xffffffff, 0x123456789abcdef0,
                2**63 - 1, 2**63, 2**64 - 2**31, 2**64 - 2, 2**64 - 1]

    def check_operations(self, cases):
        # One image compares every result with Python's own arithmetic. t3
        # collects any difference, on the model and on QEMU alike.
        body = ["li t3,0"]
        for instruction, a, b, expected in cases:
            body += [f"li t0,{a}", f"li t1,{b}", instruction,
                     f"li t1,{expected % 2**64}", "xor t0,t0,t1", "or t3,t3,t0"]
        self.check_machine([*body, "sltiu a0,t3,1"], 1)

    def test_register_operations_match_qemu(self):
        def signed(n, size=64):
            n %= 2**size
            return n - 2**size if n >= 2**(size - 1) else n

        def quotient(a, b):
            return -1 if b == 0 else abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)

        def remainder(a, b):
            return a if b == 0 else a - b * quotient(a, b)

        low = lambda n: n % 2**32
        full = {
            "add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
            "sll": lambda a, b: a << b % 64, "srl": lambda a, b: a >> b % 64,
            "sra": lambda a, b: signed(a) >> b % 64,
            "slt": lambda a, b: signed(a) < signed(b), "sltu": lambda a, b: a < b,
            "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
            "mulh": lambda a, b: signed(a) * signed(b) >> 64, "mulhsu": lambda a, b: signed(a) * b >> 64,
            "mulhu": lambda a, b: a * b >> 64,
            "div": lambda a, b: quotient(signed(a), signed(b)), "divu": quotient,
            "rem": lambda a, b: remainder(signed(a), signed(b)), "remu": remainder,
        }
        word = {
            "addw": lambda a, b: a + b, "subw": lambda a, b: a - b, "mulw": lambda a, b: a * b,
            "sllw": lambda a, b: low(a) << b % 32, "srlw": lambda a, b: low(a) >> b % 32,
            "sraw": lambda a, b: signed(a, 32) >> b % 32,
            "divw": lambda a, b: quotient(signed(a, 32), signed(b, 32)),
            "divuw": lambda a, b: quotient(low(a), low(b)),
            "remw": lambda a, b: remainder(signed(a, 32), signed(b, 32)),
            "remuw": lambda a, b: remainder(low(a), low(b)),
        }
        for name, function in {**full, **word}.items():
            with self.subTest(op=name):
                self.check_operations([
                    (f"{name} t0,t0,t1", a, b, signed(int(function(a, b)), 32) if name in word else int(function(a, b)))
                    for a in self.OPERANDS for b in self.OPERANDS])

    def test_immediate_operations_match_qemu(self):
        def signed(n, size=64):
            n %= 2**size
            return n - 2**size if n >= 2**(size - 1) else n

        cases = []
        for a in self.OPERANDS:
            for n in (0, 1, 31):
                cases += [(f"slliw t0,t0,{n}", a, 0, signed(a << n, 32)),
                          (f"srliw t0,t0,{n}", a, 0, signed(a % 2**32 >> n, 32)),
                          (f"sraiw t0,t0,{n}", a, 0, signed(a, 32) >> n)]
            for n in (0, 1, 32, 63):
                cases += [(f"slli t0,t0,{n}", a, 0, a << n), (f"srli t0,t0,{n}", a, 0, a >> n),
                          (f"srai t0,t0,{n}", a, 0, signed(a) >> n)]
            for n in (-2048, -1, 0, 2047):
                cases += [(f"addi t0,t0,{n}", a, 0, a + n), (f"addiw t0,t0,{n}", a, 0, signed(a + n, 32)),
                          (f"sltiu t0,t0,{n}", a, 0, int(a < n % 2**64)), (f"slti t0,t0,{n}", a, 0, int(signed(a) < n)),
                          (f"xori t0,t0,{n}", a, 0, a ^ n), (f"ori t0,t0,{n}", a, 0, a | n),
                          (f"andi t0,t0,{n}", a, 0, a & n)]
        self.check_operations(cases)
        self.check_operations([("lui t0,0x80000", 0, 0, 2**64 - 2**31), ("lui t0,0x7ffff", 0, 0, 0x7ffff000)])
        # AUIPC and FENCE. The first of these instructions is the third word.
        self.check_machine(["auipc t0,1", "li t1,0x80001008", "xor a0,t0,t1",
                            "sltiu a0,a0,1", "fence rw,rw"], 1)
        self.check_machine(["auipc t0,0x80000", "li t1,0x8", "xor a0,t0,t1", "sltiu a0,a0,1"], 1)

    def test_doubleword_memory_matches_qemu(self):
        def equal(register, value):
            return [f"li t1,{value}", f"xor a0,{register},t1", "sltiu a0,a0,1"]

        cases = [
            ["li t0,0x8877665544332211", "sd t0,0(sp)", "lw t0,4(sp)", *equal("t0", 2**64 - 2**32 + 0x88776655)],
            ["li t0,0x8877665544332211", "sd t0,0(sp)", "lwu t0,4(sp)", *equal("t0", 0x88776655)],
            ["li t0,0x8877665544332211", "sd t0,0(sp)", "lh t0,6(sp)", *equal("t0", 2**64 - 2**16 + 0x8877)],
            ["li t0,0x8877665544332211", "sd t0,8(sp)", "sw zero,12(sp)", "sb zero,8(sp)", "ld t0,8(sp)",
             *equal("t0", 0x44332200)],
            ["li t0,0x8877665544332211", "sw t0,0(sp)", "sw t0,4(sp)", "ld t0,0(sp)", *equal("t0", 0x4433221144332211)],
        ]
        for body in cases:
            with self.subTest(body=body):
                self.check_machine(body, 1)

    def test_a_u32_with_its_top_bit_set(self):
        cases = [
            # A cast must drop the copies of the sign that the register holds.
            ("fn main() -> u8 { let x = 0x89abcdefu32; ((x as u64) >> 28) as u8 }", 8),
            ("fn main() -> u8 { let x = 0x89abcdefu32; ((x as usize) / 0x1000000) as u8 }", 137),
            ("fn main() -> u8 { let x = 0xffffffffu32; if x as i64 == 4294967295 { 1 } else { 0 } }", 1),
            ("fn main() -> u8 { let x = -1i32; if x as i64 == -1 { 1 } else { 0 } }", 1),
            ("fn main() -> u8 { let x = 0xffffffffu64; ((x as u32) >> 24) as u8 }", 255),
            # Keys of a match are numbers.
            ("""fn pick(x: u32) -> u8 { match x { 0xffffffff => 3, 0x80000000 => 5, _ => 0 } }
                fn main() -> u8 { pick(0xffffffff) * 10 + pick(0x80000000) + pick(7) }""", 35),
            ("""fn pick(x: i32) -> u8 { match x { -1 => 3, -2147483648 => 5, _ => 0 } }
                fn main() -> u8 { pick(-1) * 10 + pick(-2147483648) + pick(7) }""", 35),
            ("""fn pick(x: u64) -> u8 { match x { 0xffffffffffffffff => 3, 0xffffffff => 5, _ => 0 } }
                fn main() -> u8 { pick(0xffffffffffffffff) * 10 + pick(0xffffffff) }""", 35),
            ("""fn both(a: u32, b: u32) -> u32 { (a / b) + (a % b) + (a >> 31) }
                fn main() -> u8 {
                    if both(0xfffffffe, 0x80000000) == 0x80000000 && both(0x80000000, 3) == 0x2aaaaaad { 1 } else { 0 }
                }""", 1),
            ("""fn less(a: u32, b: u32) -> bool { a < b }
                fn main() -> u8 { if less(0x7fffffff, 0x80000000) && !less(0xffffffff, 1) { 1 } else { 0 } }""", 1),
            ("fn main() -> u8 { let x = !0x7fffffffu32; if x == 0x80000000 { 1 } else { 0 } }", 1),
            ("fn main() -> u8 { let x = 0x7fffffffu32; let y = x + 1; if y as u64 == 0x80000000 { 1 } else { 0 } }", 1),
            # The same through memory, where a u32 takes four bytes.
            ("""struct Mixed { a: u32, b: u64, c: u32 }
                fn main() -> u8 {
                    let m = Mixed { a: 0xf0000000, b: 0x8000000000000001, c: 0x80000000 };
                    let r = &m;
                    ((r.a as u64 >> 28) + (r.b >> 63) + (r.b & 1) + (r.c as u64 >> 31)) as u8
                }""", 18),
            ("""fn pick(x: &u32) -> u8 { match *x { 0x80000000 => 9, _ => 0 } }
                fn main() -> u8 { let a = [1u32, 0x80000000]; pick(&a[1]) }""", 9),
            ("""fn main() -> u8 { let a = [3u64, 0xffffffffffffffff, 4]; let i = 2usize;
                    ((a[1] >> 60) + a[i] * a[0]) as u8 }""", 27),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.check(source, expected)

    def test_encoding_against_gnu_as(self):
        # Let the GNU linker resolve PC-relative relocations. Exercise carries
        # into LUI, the scattered J immediate, and the frame offset limits.
        asm = [".text", ".global _start", "_start:"]
        expressions = []
        for n in (0, 1, 2047, 2048, 4095, 4096, 0x7FFFFFFF):
            asm.append(f"li a0,{n}")
            expressions.append(f"li 10 {n}")
        # GNU as picks other sequences for wider constants. `Tests.constants`
        # runs ours; here are the instructions that they are made of.
        asm.extend(["lui a0,0xfffff", "addiw a0,a0,-1", "slli a0,a0,63", "srli a0,a0,32", "srai a0,a0,33",
                    "slliw a0,a0,31", "srliw a0,a0,1", "sraiw a0,a0,31", "ld a0,-8(sp)", "lwu a0,4(sp)",
                    "sd a0,2040(sp)", "addw t0,t0,t1", "subw t0,t0,t1", "sllw t0,t0,t1", "srlw t0,t0,t1",
                    "sraw t0,t0,t1", "mulw t0,t0,t1", "divw t0,t0,t1", "divuw t0,t0,t1", "remw t0,t0,t1",
                    "remuw t0,t0,t1"])
        expressions.append("[ lui 10 1048575, addiw 10 10 4095, slli 10 10 63, srli 10 10 32, srai 10 10 33, "
                           "imm 0x1b 1 10 10 31, imm 0x1b 5 10 10 1, imm 0x1b 5 10 10 1055, ld 10 2 4088, lwu 10 2 4, "
                           "sd 10 2 2040, aluw 0 0 5 5 6, aluw 32 0 5 5 6, aluw 0 1 5 5 6, aluw 0 5 5 5 6, "
                           "aluw 32 5 5 5 6, aluw 1 0 5 5 6, aluw 1 4 5 5 6, aluw 1 5 5 5 6, aluw 1 6 5 5 6, "
                           "aluw 1 7 5 5 6 ]")
        for delta in (-65532, -4096, -2048, -4, 4, 2044, 2048, 4096, 65532):
            asm.append(f"jal ra,.{delta:+d}")
            expressions.append(f"[ jal 1 65536 {65536 + delta} ]")
        asm.extend(["addi sp,sp,-2032", "sw a7,2028(sp)", "lw t0,2028(sp)",
                    "bgeu sp,t0,.+8", "remu t0,t0,t1", "jalr zero,0(ra)"])
        expressions.append("[ addi 2 2 2064, sw 17 2 2028, lw 5 2 2028, over 7 2 5, "
                           "alu 1 7 5 5 6, imm 0x67 0 0 1 0 ]")
        asm.extend(["lb t0,-2048(sp)", "lh t0,2046(sp)", "lbu t0,2047(sp)", "lhu t0,0(sp)",
                    "sb t0,-2048(sp)", "sh t0,2046(sp)", "auipc t0,0xfffff", "fence rw,rw",
                    "mulh t0,t0,t1", "mulhsu t0,t0,t1", "mulhu t0,t0,t1"])
        expressions.append("[ lb 5 2 2048, lh 5 2 2046, lbu 5 2 2047, lhu 5 2 0, "
                           "sb 5 2 2048, sh 5 2 2046, auipc 5 1048575, fence 3 3, "
                           "alu 1 1 5 5 6, alu 1 2 5 5 6, alu 1 3 5 5 6 ]")
        words = [w for (w,) in struct.iter_unpack("<I", self.assemble(asm))]
        (self.work / "src").mkdir()
        (self.work / "antt-project.json").write_text(rv64.project(self.work))
        (self.work / rv64.MODULE).write_text(
            "from RattleRV64.Encode use addi, addiw, alu, aluw, auipc, fence, imm, jal, lb, lbu, ld, lh, lhu, li, lui, lw, lwu, over, sb, sd, sh, slli, srai, srli, sw\n"
            "from RattleReference.Prelude use List, [], ℕ, ◌++◌, ◌∷◌\n"
            "from std.Path use refl, ◌≡◌\n\n"
            "abbrev encoded : List ℕ\nencoded = " + " ++ ".join(expressions) +
            "\n\npub matches : encoded ≡ " + rv64.numbers(words) + "\nmatches = refl\n",
            encoding="utf-8",
        )
        rv64.antt(self.work, "check", rv64.MODULE)

    def test_verify_checks_each_artifact_and_the_source(self):
        source = "fn main() -> u8 { 17 }"
        self.check(source, 17)
        self.build(source, "--verify", "--no-cache", "--run")
        self.build(source, "--expect", "9", error="MIR returned 17")
        self.build(source + " // different bytes", "--verify", error="Lib.antt differs")
        for name in ["firmware.bin", "firmware.elf", "proof/src/Lib.antt", "proof/antt-project.json"]:
            with self.subTest(name=name):
                path = self.out / name
                original = path.read_bytes()
                changed = original[:-1] + bytes([original[-1] ^ 1])
                path.write_bytes(changed)
                self.build(source, "--verify", error=f"{name} differs")
                self.assertEqual(path.read_bytes(), changed)
                path.write_bytes(original)

    def test_failed_publication_preserves_existing_image(self):
        self.out.mkdir()
        old = self.out / "firmware.bin"
        old.write_bytes(b"previous build")
        (self.out / "proof").symlink_to(self.work, target_is_directory=True)
        self.build("fn main() -> u8 { 0 }", error="symlink")
        self.assertEqual(old.read_bytes(), b"previous build")
        self.assertFalse((self.work / "antt-project.json").exists())
        self.assertFalse((self.out / "firmware.elf").exists())

    def test_kernel_checks_even_dead_code_and_byte_order(self):
        peak, count = self.check("fn main() -> u8 { 3 }", 3)
        raw = (self.out / "firmware.bin").read_bytes()
        proof = self.out / "proof"

        def reject(words, binary, failed, elf=None):
            cert = rv64.certificate(self.source.read_bytes(), words, binary,
                                    elf or rv64.elf64(binary), 3, count, peak)
            (proof / rv64.MODULE).write_text(cert, encoding="utf-8")
            with self.assertRaisesRegex(rv64.Error, failed):
                rv64.antt(proof, "check", rv64.MODULE)

        image = [x for (x,) in struct.iter_unpack("<I", raw)]
        reject(image, raw[:4][::-1] + raw[4:], "decoded")
        elf = bytearray((self.out / "firmware.elf").read_bytes())
        elf[24] ^= 4  # Change e_entry, preserving the segment bytes.
        reject(image, raw, "segment", elf)
        # The last word is after main's return. Even changing both representations
        # consistently to a NOP must invalidate the proof of code generation.
        reject(image[:-1] + [0x13], raw[:-4] + struct.pack("<I", 0x13), "emitted")
        reject([0] + image[1:], bytes(4) + raw[4:], "executed")


if __name__ == "__main__":
    unittest.main()
