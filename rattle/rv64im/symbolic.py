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


class RV64(RV32):
    """The same instruction shapes, with OP-32 for a u32."""
    register = 8
    value = Extended
    imports = "use {library}.Usize as U\n"
    arithmetic = {0x33, 0x3b}

    def input(self):
        return self.value("v0", WORDS, encoded="(Exit.input v0.n (C.small v0))")


class RV64Long(RV64):
    """The proofs for a u64 input."""
    imports = RV64.imports + "from {library}.Word use registers\n"
    entry = "Longs"
    limit = "registers"
    main = "_long"

    def input(self):
        return self.value("v0", USIZES, kind="usize", encoded="(Exit.input_long v0.n (U.small v0))")
