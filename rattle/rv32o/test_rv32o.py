"""Optimized code against MIR, the decoder's model and QEMU. The driver makes each comparison."""

from pathlib import Path
import importlib.util
import re
import struct
import subprocess
import sys
import tempfile
import unittest

from fuzz import Program
from rv32o import TARGET, plain_functions
from embedded import firmware
from embedded.symbolic import Unsupported
from functions import prove
from library import compile_library

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parent / "rv32im/examples"


def plain_suite():
    spec = importlib.util.spec_from_file_location("plain_suite", HERE.parent / "rv32im/test_rv32.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.FirmwareTests


class SameSuite(plain_suite()):
    """Every test of the plain target, with the optimizing one."""
    target = TARGET
    driver = HERE / "rv32o.py"
    gray = (15, 0)
    recursive = (73, 96, 27, 32)
    dangling = "run on terms does not reach the end"
    first_index = r"(N\.equal \(t\d+ F\) \(O\.lit )0"

    def compare_costs(self, measured, stated):
        # The numbers in some tests are those of the plain target.
        for own, plain in zip(measured, stated):
            self.assertLessEqual(own, plain)


LIBRARY = """fn load32(address: u32) -> u32 { address }
fn store32(address: u32, value: u32) {}
fn read_csr(number: u32) -> u32 { number }
fn write_csr(number: u32, value: u32) {}
fn fence() {}
fn within(x: u32, low: u32, high: u32) -> bool { x >= low && x < high }
fn largest(a: u32, b: u32, c: u32) -> u32 {
    let mut most = a;
    if b > most { most = b; }
    if c > most { most = c; }
    most
}
fn copy(from: u32, to: u32, count: u32) {
    let mut i = 0u32;
    while i < count {
        store32(core::wrapping_add(to, i * 4), load32(core::wrapping_add(from, i * 4)));
        i = i + 1;
    }
}
fn start(entry: u32) -> u32 {
    while read_csr(0xcc0) & 1 != 0 {}
    write_csr(0x7c0, 1);
    copy(entry, 0x40000010, 8);
    store32(0x40000000, 1);
    fence();
    load32(entry) / 16
}
fn main() -> u8 { 0 }
"""


class LibraryTests(unittest.TestCase):
    """Code for bare hardware."""

    def test_device_accesses_stay(self):
        code, symbols = compile_library(LIBRARY.encode(), ["start"])
        words = [n for (n,) in struct.iter_unpack("<I", code)]
        self.assertEqual(symbols, {"start": 0})
        self.assertIn(0xcc0027f3 & ~0xf80, [w & ~0xf80 for w in words])  # csrr rd, 0xcc0
        self.assertIn(0x0ff0000f, words)
        self.assertTrue(any(w & 0xfff0707f == 0x7c001073 for w in words))  # csrw 0x7c0, rs
        self.assertFalse(any(w & 0xfe00007f == 0x02000033 for w in words), "a multiplier's instruction")

    def test_no_multiplier(self):
        source = b"fn f(a: u32, b: u32) -> u32 { a * b } fn main() -> u8 { 0 }"
        with self.assertRaisesRegex(firmware.Error, "a function without optimized code"):
            compile_library(source, ["f"])

    def test_functions_are_right_for_all_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            prove(LIBRARY.encode(), ["within", "largest"], out, also=["start"])
            module = out / "proof" / firmware.MODULE
            text = module.read_text()
            self.assertIn("pub mod largest where", text)
            # Any other instruction in the image has to break the proof, also in a function without one.
            first = re.search(r"image = \[\n    (\d+)", text)
            module.write_text(text.replace(first[0], first[0][:-len(first[1])] + str(int(first[1]) ^ 1 << 20), 1))
            with self.assertRaisesRegex(firmware.Error, "emitted"):
                firmware.antt(TARGET, out / "proof", "check", firmware.MODULE)

    def test_a_comparison_as_a_value_has_a_proof(self):
        # With a caller that tests it, MIR has a path for each value. The code has none: it is `(a xor b) < 1`.
        source = b"""fn is(a: u32) -> bool { (a >> 8) & 65535 == 0x1001 }
fn user(a: u32) -> u32 { if is(a) { 1 } else { 2 } }
fn main() -> u8 { 0 }
"""
        with tempfile.TemporaryDirectory() as tmp:
            prove(source, ["is"], Path(tmp))

    def test_a_device_has_no_proof(self):
        source = LIBRARY.replace("fn main", "fn peek(a: u32) -> u32 { load32(a) }\nfn main")
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises((Unsupported, firmware.Error)):
            prove(source.encode(), ["peek"], Path(tmp))


class OptimizedTests(unittest.TestCase):
    def build(self, source, *args, error=None):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "input.rt"
            file.write_text(source)
            done = subprocess.run([sys.executable, "-B", HERE / "rv32o.py", file, "-o", Path(tmp) / "out", "--run", *args],
                                  capture_output=True, text=True)
        self.assertEqual(done.returncode, 1 if error else 0, done.stdout + done.stderr)
        if error:
            self.assertIn(error, done.stderr)
            return None
        size, stack, count = re.search(r"(\d+) bytes, (\d+) bytes of stack, (\d+) instructions", done.stdout).groups()
        return int(size), int(stack), int(count)

    def test_examples_stay_small(self):
        for name, result, most in [("gcd", 21, 34), ("crc8", 0xF4, 183)]:
            with self.subTest(name=name):
                self.assertLessEqual(self.build((EXAMPLES / f"{name}.rt").read_text(), "--expect", str(result))[2], most)

    def test_every_byte(self):
        _, stack, count = self.build((EXAMPLES / "gray.rt").read_text(), "--input", "0x80", "--expect", "0xc0")
        self.assertEqual((stack, count), (0, 15))

    def test_wrong_answer_is_refused(self):
        self.build((EXAMPLES / "gcd.rt").read_text(), "--expect", "22", error="MIR returned 21")

    def test_arguments_change_places(self):
        self.build("""fn pick(a: u32, b: u32, c: u32) -> u32 { a * 100 + b * 10 + c }
            fn turn(a: u32, b: u32, c: u32) -> u32 { pick(b, c, a) }
            fn swap(a: u32, b: u32, c: u32) -> u32 { pick(b, a, c) }
            fn main() -> u8 { (turn(1, 2, 0) - swap(3, 1, 2) + 5) as u8 }""", "--expect", "74")

    def test_values_live_across_calls(self):
        self.build("""fn next(x: u32) -> u32 { x + 1 }
            fn sum(n: u32) -> u32 {
                let mut i = 0u32; let mut total = 0u32;
                while i < n { total = total + next(i) * i; i = next(i); }
                total
            }
            fn main() -> u8 { sum(6) as u8 }""", "--expect", "70")

    def test_narrow_signed_values(self):
        self.build("""fn shift(x: i8, n: u32) -> i8 { x << n }
            fn below(x: i8, y: i8) -> bool { x < y }
            fn main() -> u8 {
                let a = shift(65i8, 1);
                if below(a, 0i8) && !below(1i8, a) { match a { -126 => 9, _ => 1 } } else { 2 }
            }""", "--expect", "9")

    def test_a_loop_that_nothing_reaches(self):
        self.build("""fn f(p: u32) -> u32 {
                let mut v = 127u32;
                if (0u32 >> 5) < (2147483648u32 << 26) {
                    let mut i = 0u32;
                    while i < 2 { i = i + 1; v = (p & 7) / ((p & 3) | 1); }
                } else { v = v >> 5; }
                v
            }
            fn main() -> u8 { f(9) as u8 }""", "--expect", "3")

    def test_calls_between_both_generators(self):
        self.build("""fn total(xs: &[u32; 3]) -> u32 { xs[0] + scale(xs[1]) + xs[2] }
            fn scale(x: u32) -> u32 { x * 3 }
            fn main() -> u8 { let xs = [1u32, 2, 4]; let k = scale(5); (total(&xs) + k) as u8 }""", "--expect", "26")

    def test_random_programs(self):
        for seed in range(100, 106):
            with self.subTest(seed=seed):
                self.build(Program(seed).source())

    def test_words(self):
        for name, sample, result, most in [
                ("high_byte", "0x89abcdef", 0x89, 14), ("rgb332", "0x00ffaa7f", 0xf5, 21), ("contrast", "0x80000000", 130, 31),
                ("crc8_step", "0x0031", 0x97, 92), ("word_array_sum", "0x89abcdef", 0x89, 81),
                ("packet_bytes", "0x89abcdef", 0xd3, 61), ("tagged_byte", "0x89abcdef", 0x89, 61)]:
            with self.subTest(name=name):
                source = (EXAMPLES / f"{name}.rt").read_text()
                self.assertLessEqual(self.build(source, "--input32", sample, "--expect", str(result))[2], most)

    def test_random_records(self):
        for seed in (0, 2, 4, 50, 51):
            with self.subTest(seed=seed):
                self.build(Program(seed, records=True).source())

    def test_nothing_falls_back(self):
        for seed in range(6):
            for records in (False, True):
                with self.subTest(seed=seed, records=records):
                    self.assertEqual(plain_functions(Program(seed, records).source()), [])


if __name__ == "__main__":
    unittest.main()
