"""Words and machine states on which the AnTT model is compared with Sail's Lean output.

`decoding(rng)` gives instruction words, `executing(rng)` gives (pc, word, address, doubleword, x1..x31).
Everything follows from the seed. No encoder is used: the words are put together field by field.
"""
RAM = 0x80000000
MASK = 2**64 - 1
EDGES = [0, 1, 2, 5, 31, 32, 63, 64, 2**31 - 1, 2**31, 2**32 - 1, 2**32, 2**63 - 1, 2**63, MASK, MASK - 1,
         2**64 - 2**31, 2**64 - 2**31 - 1, 0xFFFFFFFF80000000, 0x80000000FFFFFFFF, 0x123456789ABCDEF0]
OPCODES = [0x37, 0x17, 0x6F, 0x67, 0x63, 0x13, 0x33, 0x03, 0x23, 0x1B, 0x3B, 0x0F]


def word(f7, rs2, rs1, f3, rd, opcode):
    return f7 << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | rd << 7 | opcode


def decoding(rng):
    reg = lambda: rng.choice([0, 0, 1, 2, 3, 4, 5, 6, 31, rng.randrange(32)])
    # Every function field of every opcode in the subset, then everything else.
    for opcode in OPCODES:
        for f3 in range(8):
            for f7 in range(128):
                yield word(f7, reg(), reg(), f3, reg(), opcode)
    # The words that another instruction takes, and their neighbours.
    for rs2 in range(32):
        for rs1, rd in (0, 0), (0, 1), (1, 0):
            yield word(0, rs2, rs1, 0, rd, 0x33)
            yield word(rng.randrange(128), rs2, rs1, 6, rd, 0x13)
            yield word(rng.randrange(128), rs2, rs1, rng.randrange(8), rd, 0x17)
    for f7 in range(128):
        for rs2 in rng.sample(range(32), 6) + [0, 16, 19]:
            yield word(f7, rs2, 0, 0, 0, 0x0F)
    for _ in range(4000):
        yield rng.randrange(2**30) << 2 | 3
    for _ in range(3000):
        yield rng.randrange(2**25) << 7 | rng.choice(OPCODES)


def executing(rng):
    def value():
        k = rng.randrange(5)
        if k < 2:
            return rng.choice(EDGES)
        if k == 2:
            return rng.randrange(256) - 128 & MASK
        return rng.randrange(2**64) if k == 3 else rng.randrange(2**32)

    def state(w, base=None, address=None, pc=None):
        regs = [value() for _ in range(31)]
        if base is not None and base[0]:
            regs[base[0] - 1] = base[1] & MASK
        if address is None:
            address = RAM + 0x20000
        if pc is None:
            pc = RAM + 4 * rng.randrange(1, 0x4000)
        return pc, w, address & ~7, rng.randrange(2**64), regs

    reg = lambda: rng.choice([0, 1, 2, 5, 10, 31, rng.randrange(32)])
    signed12 = lambda n: n - 4096 if n >= 2048 else n
    plain = [(op, f3, f7) for op, f7s in ((0x33, (0, 1)), (0x3B, (0, 1))) for f3 in range(8) for f7 in f7s]
    plain += [(0x33, 0, 32), (0x33, 5, 32), (0x3B, 0, 32), (0x3B, 5, 32)]
    plain = [p for p in plain if p[0] == 0x33 or p[1] in ((0, 1, 5) if p[2] == 0 else (0, 4, 5, 6, 7) if p[2] == 1 else (0, 5))]
    for op, f3, f7 in plain:
        for _ in range(24):
            yield state(word(f7, reg(), reg(), f3, reg(), op))
    # The pairs on which division is special.
    for op in 0x33, 0x3B:
        for f3 in 4, 5, 6, 7:
            for a in 0, 1, 2**63, 2**31, MASK, 7, MASK - 6:
                for b in 0, 1, MASK, 2**32, 2, MASK - 1:
                    s = state(word(1, 2, 1, f3, 3, op))
                    s[4][0], s[4][1] = a, b
                    yield s
    for f3 in range(8):
        for _ in range(24):
            f7 = rng.randrange(128) if f3 not in (1, 5) else rng.choice([0, 1] if f3 == 1 else [0, 1, 32, 33])
            yield state(word(f7, rng.randrange(32), reg(), f3, reg(), 0x13))
    for f3, f7s in (0, range(128)), (1, [0]), (5, [0, 32]):
        for _ in range(24):
            yield state(word(rng.choice(f7s), rng.randrange(32), reg(), f3, reg(), 0x1B))
    for op in 0x37, 0x17, 0x6F:
        for _ in range(40):
            yield state(rng.randrange(2**25) << 7 | op)
    for _ in range(40):
        yield state(word(rng.randrange(128), rng.randrange(32), reg(), 0, reg(), 0x67))
    for f3 in 0, 1, 4, 5, 6, 7:
        for k in range(30):
            a, b = rng.randrange(1, 32), rng.randrange(32)
            s = state(word(rng.randrange(128), b, a, f3, rng.randrange(32), 0x63))
            if b and k % 3 == 0:
                s[4][a - 1] = s[4][b - 1]
            yield s
    for op, f3s in (0x03, range(7)), (0x23, range(4)):
        for f3 in f3s:
            size = 2 ** (f3 % 4)
            for k in range(24):
                a, r, n = rng.randrange(1, 32), reg(), rng.randrange(4096)
                address = RAM + 0x20000 + 8 * rng.randrange(64) + size * rng.randrange(8 // size)
                if k >= 21:  # nothing is mapped here
                    address = 0x40000000 + 8 * k
                w = word(n >> 5, n & 31, a, f3, r, op) if op == 3 else word(n >> 5, r, a, f3, n & 31, op)
                s = state(w, (a, address - signed12(n)), address)
                yield s
    for _ in range(40):
        yield state(word(rng.randrange(8), rng.randrange(32), 0, 0, 0, 0x0F))
