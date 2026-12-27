"""RV64-specific hints for shared word certificate generation."""
from dataclasses import replace

from embedded.symbolic import USIZES, Unsupported, Value, WORDS
from rv32im.symbolic import RV32


class Extended(Value):
    """A register holds a u32 sign-extended, so its number needs two shifts."""

    @property
    def calc(self):
        return "U" if self.kind == "usize" else "C"

    @property
    def suffix(self):
        return "_usize" if self.kind == "usize" else ""

    @property
    def words(self):
        return USIZES if self.kind == "usize" else WORDS

    @property
    def integer(self):
        return "u64" if self.kind == "usize" else self.kind

    def as_cell(self):
        if self.kind == "usize":
            return f"(U.cell {self.name}.n {self.small()})"
        return super().as_cell()

    def representation(self):
        if self.encoded:
            return self.encoded
        if self.kind == "u32":
            return f"(Exit.result {self.name}.n {self.small()})"
        fits = self.small() if self.kind == "usize" else f"(Exit.wider {self.small()})"
        return f"(Exit.from_word {self.loads} {self.name}.n {fits})"

    def number(self):
        if self.kind == "u32":
            return f"(Exit.cleared {self.representation()} {self.small()})"
        return self.representation()

    def loaded(self):
        if self.kind in {"aggregate", "pointer", "unit"}:
            return super().loaded()
        return replace(self, encoded=f"(Exit.read {self.representation()})", packed=None)

    def stored(self, addressed):
        if addressed and self.kind == "u32":
            return self.unpacked(f"(Exit.store {self.representation()} {self.small()})")
        return super().stored(addressed)

    def unpacked(self, packed):
        return replace(self, packed=packed, encoded=f"(Exit.unpack {packed} {self.small()})")

    def copied_word(self):
        if self.kind == "u32":
            if self.packed is None:
                raise Unsupported("a u32 is copied from its four bytes in memory")
            return self.unpacked(f"(Exit.copy_pack {self.packed})")
        packed = (f"(Exit.copy_usize {self.packed})" if self.packed else
                  f"(Exit.pack_usize {self.representation()})")
        return replace(self, packed=packed, encoded=f"(Exit.unpack_usize {packed})")

    def extended(self, source=None):
        source = source or self
        if self.kind == "u32":
            rule = "copy" if source.kind == "u32" else "widen"
            return replace(self, packed=None,
                           encoded=f"(Exit.{rule} {source.representation()} {self.small()})")
        if self.kind == "usize" and source.kind == "u32":
            return replace(self, packed=None, encoded=f"(Exit.read {source.number()})")
        return super().extended(source)

    def inverted(self):
        if self.kind == "usize":
            return f"(I.flip {self.representation()})"
        if self.kind == "u32":
            return f"(I.invert {self.representation()} {self.small()})"
        return super().inverted()

    def register(self):
        return f"(Exit.loaded {self.representation()})"

    def operand(self):
        if self.kind in {"u32", "usize"}:
            return self.register()
        return f"(R.narrow_operand {self.half()} {self.register()})"

    def count(self):
        if self.cap > 64:
            raise Unsupported("cannot prove shift count in 0..63")
        rule = {"u32": "R.small_count", "usize": "R.narrow_operand"}.get(self.kind)
        return f"({rule} (omega {self.name}.below) {self.register()})" if rule else self.register()


STACK = 65536  # Addresses in a path are relative to the end of the stack region.


def immediate(word):
    return (word >> 20 & 2047) - (word >> 31 << 11)


def store_offset(word):
    return (word >> 25 & 63) << 5 | word >> 7 & 31


def store_word(offset):
    """sd t0, offset(sp)"""
    return offset >> 5 << 25 | 5 << 20 | 2 << 15 | 3 << 12 | (offset & 31) << 7 | 0x23


def is_load(word, register):
    """ld register, _(sp)"""
    return word & 0xfffff == 2 << 15 | 3 << 12 | register << 7 | 3


def jump(word):
    offset = ((word >> 21 & 1023) << 1 | (word >> 20 & 1) << 11 | (word >> 12 & 255) << 12) - (word >> 31 << 20)
    return offset // 4


def whole_words(value, at=0):
    """Offsets of the doublewords that a u64 was stored to as one."""
    if value.kind == "aggregate":
        fields = zip(value.shape.variants[value.variant], value.fields, strict=True)
        return {n for (shift, _), field in fields for n in whole_words(field, at + shift)}
    return {at} if value.kind == "usize" and value.packed is None else set()


class RV64(RV32):
    """The same instruction shapes, with OP-32 for a u32."""
    register = 8
    value = Extended
    imports = "use {library}.Usize as U\nuse {library}.Crossing as X\nfrom {library}.Word use registers\n"
    arithmetic = {0x33, 0x3b}
    calls = True
    by_value = 16

    def crossing(self, builder, count, pc, moved, returning):
        words = [(place + n, v, n) for place, v in moved for n in range(self.words_of(v.shape))]
        if not words:
            return
        # The words are loaded just before the call or return. The receiver
        # unpacks each one in turn, with no branch but the stack check.
        if returning:
            leave = immediate(self.words[pc - 1])
            lower, upper = STACK - self.used - leave, STACK - self.used
            start = self.returns
        else:
            lower = STACK - self.used
            start = pc + jump(self.words[pc])
            upper = lower + immediate(self.words[start])
        serial = builder.crossings
        builder.crossings += 1
        before, after = f"sent{serial}", f"received{serial}"
        steps, at = [], start
        for place, v, n in words:
            register = 10 + place if place < 8 else 5
            source = pc
            if place >= 8:
                while self.words[source] != store_word(8 * (place - 8)):
                    source -= 1
            while not is_load(self.words[source], register):
                source -= 1
            wanted = 0x00000293 | (register if place < 8 else 7) << 15  # addi t0, register, 0
            while self.words[at] != wanted:
                at += 1
            size = min(8, v.shape.size - 8 * n)
            steps.append((lower + immediate(self.words[source]),
                          upper + store_offset(self.words[at + 1]), size, 1 if place < 8 else 2,
                          8 * n in whole_words(v)))
            at += 1 + 2 * size
        arrived = count + 1 + at - start - (not returning)  # The trap's JAL is skipped.
        builder.route.extend([
            f"    let {before} = R.forward {builder.path} {count - builder.executed} refl in",
            f"    let {after} = R.forward {before} {arrived - count} refl in",
        ])
        path = after
        for k, (source, target, size, loads, whole) in enumerate(steps):
            data, small = f"bytes{serial}_{k}", f"small{serial}_{k}"
            join = "(X.whole _ omega)" if whole else "refl"
            builder.route.extend([
                f"    let {data} = X.bytes {before}.cursor {source} in",
                f"    let {small} : X.Small {data} = ({', '.join(['omega'] * 8)}) in",
            ])
            for i in range(size):
                name = f"received{serial}_{k}_{i}"
                builder.route.append(
                    f"    let {name} = X.place {path} {target + i} ({data} {i} % registers % 256) refl\n"
                    f"      (X.same_byte {data} {small} {loads} _ {join} {i} omega) in")
                path = name
        builder.path, builder.executed = path, arrived

    def input(self):
        return self.value("v0", WORDS, encoded="(Exit.input v0.n (C.small v0))")


class RV64Long(RV64):
    """The proofs for a u64 input."""
    imports = RV64.imports
    entry = "Longs"
    limit = "registers"
    main = "_long"

    def input(self):
        return self.value("v0", USIZES, kind="usize", encoded="(Exit.input_long v0.n (U.small v0))")
