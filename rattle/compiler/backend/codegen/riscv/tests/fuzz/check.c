// Calls each function of the file that `riscv_fuzz` prints, and compares its result and the memory
// that it leaves with the interpreter's. It also checks that the function keeps the registers that a callee has to keep, and
// the caller's stack.
//
// It runs on QEMU's `virt` board with no firmware, and ends through its test device.

typedef unsigned long word;

// A kind is the type's width, plus 1 if it is signed. It is 2 for a pointer this far into `memory`,
// and 0 for a struct's first word. An argument of 64 bits may be the address of a larger struct.
struct value { word kind, bits; };
struct call {
  // The masks have the bits of the two result registers that the function has to give.
  void (*code)(void); struct value result; word second, masks[2]; word count;
  struct value arguments[8];
  word before[2], after[2];
};
extern const struct call calls[];

// The functions have the middle two words.
static _Alignas(16) word memory[6];

// The conversions are GCC's, so what it does with a register is what the convention asks.
static word widen(struct value v) {
  switch (v.kind) {
    case 1: return (_Bool)v.bits;
    case 2: return (word)&memory[2] + v.bits;
    case 8: return (unsigned char)v.bits;
    case 9: return (long)(signed char)v.bits;
    case 16: return (unsigned short)v.bits;
    case 17: return (long)(short)v.bits;
    case 32: return (long)(int)v.bits;  // LP64 sign-extends an `unsigned`, too.
    case 33: return (long)(int)v.bits;
    default: return v.bits;
  }
}

static void put(const char *text) {
  for (; *text; text++) *(volatile char *)0x10000000 = *text;
}

static void put_number(word n) {
  char digits[21], *at = digits + 20;
  *at = 0;
  do *--at = '0' + n % 10; while (n /= 10);
  put(at);
}

// Gives the first changed register's number, or 100 if the stack changed, or 0.
word call(void (*code)(void), const word *arguments, word *result);
asm(
    ".globl call\ncall: addi sp, sp, -256\n"
    "sd ra, 128(sp)\nsd a2, 136(sp)\nsd s0, 144(sp)\nsd s1, 152(sp)\nsd s2, 160(sp)\nsd s3, 168(sp)\n"
    "sd s4, 176(sp)\nsd s5, 184(sp)\nsd s6, 192(sp)\nsd s7, 200(sp)\nsd s8, 208(sp)\nsd s9, 216(sp)\n"
    "sd s10, 224(sp)\nsd s11, 232(sp)\nsd gp, 240(sp)\nsd tp, 248(sp)\n"
    "la t0, saved\nsd sp, 0(t0)\n"
    // The lowest 128 bytes hold their own addresses.
    "addi t0, sp, 128\n1: addi t0, t0, -8\nsd t0, 0(t0)\nbne t0, sp, 1b\n"
    ".irp r, gp, tp, s0, s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11\nla \\r, call\nadd \\r, \\r, sp\n.endr\n"
    "addi gp, gp, 3\naddi tp, tp, 4\naddi s0, s0, 8\naddi s1, s1, 9\n"
    ".irp n, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27\naddi x\\n, x\\n, \\n\n.endr\n"
    "mv t1, a0\nmv t2, a1\n"
    ".irp n, 0, 1, 2, 3, 4, 5, 6, 7\nld a\\n, 8*\\n(t2)\n.endr\n"
    "jalr t1\n"
    "la t0, saved\nld t0, 0(t0)\nmv t1, a0\nmv t3, a1\nli a0, 2\nbne t0, sp, 3f\n"
    ".irp n, 3, 4, 8, 9, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27\n"
    "la t2, call\nadd t2, t2, t0\naddi t2, t2, \\n\nli a0, \\n\nbne t2, x\\n, 3f\n.endr\n"
    "li a0, 100\naddi t2, t0, 128\n2: addi t2, t2, -8\nld a1, 0(t2)\nbne a1, t2, 3f\nbne t2, t0, 2b\n"
    "li a0, 0\n3: mv sp, t0\nld a2, 136(sp)\nsd t1, 0(a2)\nsd t3, 8(a2)\n"
    "ld ra, 128(sp)\nld s0, 144(sp)\nld s1, 152(sp)\nld s2, 160(sp)\nld s3, 168(sp)\nld s4, 176(sp)\n"
    "ld s5, 184(sp)\nld s6, 192(sp)\nld s7, 200(sp)\nld s8, 208(sp)\nld s9, 216(sp)\nld s10, 224(sp)\n"
    "ld s11, 232(sp)\nld gp, 240(sp)\nld tp, 248(sp)\naddi sp, sp, 256\nret\n"
    ".bss\n.balign 8\nsaved: .zero 8\n.text\n");

void check(void) {
  word done = 0, failed = 0;
  for (const struct call *it = calls; it->code; it++, done++) {
    word arguments[8], result[2];
    for (word i = 0; i < 8; i++)
      arguments[i] = i < it->count ? widen(it->arguments[i]) : 0x5a5a5a5a5a5a5a5a;
    for (word i = 0; i < 6; i++) memory[i] = i / 2 == 1 ? it->before[i - 2] : ~i;
    word changed = call(it->code, arguments, result), wrong = 0;
    for (word i = 0; i < 6; i++) wrong += memory[i] != (i / 2 == 1 ? it->after[i - 2] : ~i);
    word different = (result[0] ^ widen(it->result)) & it->masks[0];
    different |= (result[1] ^ it->second) & it->masks[1];
    if (!changed && !wrong && !different) continue;
    failed++;
    put("function "), put_number(done), put(" gives "), put_number(result[0]);
    put(" and "), put_number(result[1]);
    put(", changed "), put_number(changed);
    put(", wrong words "), put_number(wrong), put("\n");
  }
  put_number(done), put(" calls, "), put_number(failed), put(" failed\n");
  *(volatile unsigned *)0x100000 = failed || !done ? 0x13333 : 0x5555;
  for (;;);
}

// A trap ends the run as a failure.
asm(".section .start, \"ax\"\n.globl _start\n_start: la sp, _start\nli t0, 0x4000000\nadd sp, sp, t0\n"
    "la t0, trap\ncsrw mtvec, t0\ncall check\n.balign 4\ntrap: li t0, 0x23333\nli t1, 0x100000\n"
    "sw t0, 0(t1)\nj trap\n.text\n");
