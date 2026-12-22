"""ptxsem: parser, static checker and exact interpreter for a small PTX subset.

Subset: 32-bit registers used as f32 or integer, predicates, structured or unstructured branches,
loads from [in] and stores to [out]. Everything else raises Unsupported, so a kernel is either
modelled exactly or not at all.

Values are 32-bit integers (bit patterns) or one of two markers:
  ANY  some NaN whose sign and payload the PTX manual leaves unspecified
       ("Single-precision instructions return an unspecified NaN", abs/neg of NaN, selp.f32 of a NaN)
  UNK  a value the manual does not pin down: it depends on an unspecified NaN's bits, on whether an
       unmarked mul+add was fused, on the tie case of .ftz underflow, or on integer division by zero
A build is wrong for an output word only if it contradicts a concrete value, or stores a non-NaN where
the interpreter says ANY. UNK words are never compared.
"""
import math, re, struct
from fractions import Fraction

ANY, UNK = -1, -2
M32, SIGN, MARK = 0xFFFFFFFF, 0x80000000, 0xA5A5A5A5
QNAN = 0x7FFFFFFF


class Unsupported(Exception): pass      # outside the modelled subset
class Invalid(Exception): pass          # the kernel itself is not well defined


# ---------------------------------------------------------------- program text <-> list of items
class Ins:
    """One instruction: optional guard ('%p1' or '!%p1'), full opcode ('setp.eq.ftz.f32'), operand strings."""
    __slots__ = ("guard", "op", "args")
    def __init__(self, op, args, guard=None): self.guard, self.op, self.args = guard, op, list(args)
    def text(self):
        g = f"@{self.guard} " if self.guard else ""
        return f"\t{g}{self.op} {', '.join(self.args)};" if self.args else f"\t{g}{self.op};"
    def copy(self): return Ins(self.op, self.args, self.guard)
    @property
    def base(self): return self.op.split(".")[0]


class Label:
    __slots__ = ("name",)
    def __init__(self, name): self.name = name
    def text(self): return f"{self.name}:"
    def copy(self): return Label(self.name)


class Kernel:
    """A parsed kernel: header settings, register declarations and the body as a list of Ins/Label."""
    def __init__(self, text=None):
        self.nin, self.nout, self.values, self.entry = 2, 1, "floats", "k"
        self.comments, self.regs, self.items, self.params = [], {}, [], ["in", "out"]
        if text is not None: self._parse(text)

    def _parse(self, text):
        m = re.search(r"//\s*words:\s*in=(\d+)\s+out=(\d+)", text)
        if m: self.nin, self.nout = int(m[1]), int(m[2])
        m = re.search(r"//\s*values:\s*([a-z ]+)", text)
        if m: self.values = m[1].strip()
        m = re.search(r"\.entry\s+(\w+)\s*\(([^)]*)\)\s*\{", text)
        if not m: raise Unsupported("no .entry")
        self.entry = m[1]
        self.params = re.findall(r"(\w+)\s*(?:,|$)", re.sub(r"\.param\s+\.\w+(\s+\.ptr\s+\.\w+\s+\.align\s+\d+)?", "", m[2]).strip())
        if len(self.params) != 2: raise Unsupported("entry needs two parameters")
        self.comments = [l for l in text[:m.start()].splitlines() if l.startswith("//") and not re.match(r"//\s*(words|values):", l)]
        body = text[m.end():]
        end = body.find("\n}")
        if end < 0: raise Unsupported("no closing brace")
        if re.search(r"\.(entry|func)\b", body[end:]): raise Unsupported("more than one function")
        for raw in body[:end].split("\n"):
            line = raw.split("//")[0].strip()
            while line:
                m = re.match(r"([\w$]+):\s*", line)
                if m: self.items.append(Label(m[1])); line = line[m.end():]; continue
                stmt, _, line = line.partition(";"); stmt, line = stmt.strip(), line.strip()
                if not stmt: continue
                if stmt.startswith(".reg"):
                    m = re.match(r"\.reg\s+\.(\w+)\s+(.*)", stmt)
                    for name in m[2].split(","):
                        r = re.match(r"\s*(%\w+?)<(\d+)>\s*$", name)
                        if r:
                            for i in range(int(r[2])): self.regs[f"{r[1]}{i}"] = m[1]
                        else: self.regs[name.strip()] = m[1]
                    continue
                if stmt.startswith("."): raise Unsupported(stmt.split()[0])
                guard = None
                m = re.match(r"@(!?%\w+)\s+", stmt)
                if m: guard = m[1]; stmt = stmt[m.end():]
                op, _, rest = stmt.partition(" ")
                op = op.strip(); rest = rest.strip()
                self.items.append(Ins(op, [a.strip() for a in rest.split(",")] if rest else [], guard))

    def text(self):
        decl = {}
        for name, ty in self.regs.items(): decl.setdefault(ty, []).append(name)
        out = list(self.comments) + [".version 7.8", ".target sm_89", ".address_size 64", "",
               f"// words: in={self.nin} out={self.nout}", f"// values: {self.values}",
               f".visible .entry {self.entry}(.param .u64 {self.params[0]}, .param .u64 {self.params[1]})", "{"]
        for ty, names in decl.items():
            for i in range(0, len(names), 12): out.append(f"\t.reg .{ty} {', '.join(names[i:i + 12])};")
        out += [it.text() for it in self.items] + ["}", ""]
        return "\n".join(out)

    def copy(self):
        k = Kernel(); k.nin, k.nout, k.values, k.entry = self.nin, self.nout, self.values, self.entry
        k.comments, k.regs, k.params = list(self.comments), dict(self.regs), list(self.params)
        k.items = [it.copy() for it in self.items]
        return k

    def fresh(self, ty, prefix):
        i = 0
        while f"%{prefix}{i}" in self.regs: i += 1
        self.regs[f"%{prefix}{i}"] = ty
        return f"%{prefix}{i}"


SPECIAL = {"%tid.x": 0, "%tid.y": 0, "%tid.z": 0, "%ctaid.x": 0, "%ctaid.y": 0, "%ctaid.z": 0,
           "%ntid.x": 1, "%ntid.y": 1, "%ntid.z": 1, "%nctaid.x": 1, "%nctaid.y": 1, "%nctaid.z": 1}
NO_DST = {"st", "bra", "ret", "exit"}


def defs_uses(ins):
    """Registers an instruction writes and reads (guard and memory base included in reads)."""
    a = ins.args; d = []; u = []
    if ins.guard: u.append(ins.guard.lstrip("!"))
    if ins.base in NO_DST: src = a
    else:
        d = [x.strip() for x in a[0].split("|")]; src = a[1:]
    for x in src:
        for r in re.findall(r"%[\w.]+", x):
            if r not in SPECIAL: u.append(r)
    return d, u


def check_defined(k):
    """Static check: on every path, each register is written before it is read. Raises Invalid."""
    items = k.items; n = len(items)
    labels = {it.name: i for i, it in enumerate(items) if isinstance(it, Label)}
    succ = []
    for i, it in enumerate(items):
        if isinstance(it, Label): succ.append([i + 1]); continue
        if it.base == "bra":
            if it.args[0] not in labels: raise Invalid(f"unknown label {it.args[0]}")
            succ.append([labels[it.args[0]]] + ([i + 1] if it.guard else []))
        elif it.base in ("ret", "exit") and not it.guard: succ.append([])
        else: succ.append([i + 1])
    IN = [None] * (n + 1); IN[0] = frozenset(); work = [0]
    while work:
        i = work.pop()
        if i >= n: continue
        cur = IN[i]; it = items[i]
        if isinstance(it, Label): out = cur
        else:
            d, u = defs_uses(it)
            for r in u:
                if r not in cur: raise Invalid(f"{r} may be read before it is written: {it.text().strip()}")
            for r in d:
                if r not in k.regs: raise Invalid(f"{r} is not declared")
            out = cur if it.guard and it.base != "bra" else cur | frozenset(d)
        for s in succ[i]:
            new = out if IN[s] is None else IN[s] & out
            if new != IN[s]: IN[s] = new; work.append(s)
    if IN[n] is not None: raise Invalid("control can fall off the end without ret")


# ---------------------------------------------------------------- float helpers (bit patterns)
_pf, _pi = struct.Struct("<f"), struct.Struct("<I")
def b2f(b): return _pf.unpack(_pi.pack(b))[0]
def f2b(x):
    """Python float to f32 bits, round to nearest even (overflow gives infinity)."""
    try: return _pi.unpack(_pf.pack(x))[0]
    except OverflowError: return 0x7F800000 if x > 0 else 0xFF800000
def isnan(b): return (b & 0x7FFFFFFF) > 0x7F800000
def isinf(b): return (b & 0x7FFFFFFF) == 0x7F800000
def iszero(b): return (b & 0x7FFFFFFF) == 0
def flush(b): return b & SIGN if (b & 0x7F800000) == 0 else b
def s32(b): return b - (1 << 32) if b & SIGN else b


def frac(b):
    e = (b >> 23) & 0xFF; m = b & 0x7FFFFF
    if e: m |= 0x800000
    else: e = 1
    q = Fraction(m << (e - 1), 1 << 149)
    return -q if b & SIGN else q


def round_frac(q, mode, zero_neg):
    """Exact rational to f32 bits under rn/rz/rm/rp. zero_neg is the sign to use for an exact zero."""
    if q == 0: return SIGN if zero_neg else 0
    neg = q < 0; a = -q if neg else q
    n, d = a.numerator, a.denominator
    e = n.bit_length() - d.bit_length()
    if (n < (d << e)) if e >= 0 else ((n << -e) < d): e -= 1
    e = max(e, -126); sh = e - 23
    num, den = (n << -sh, d) if sh < 0 else (n, d << sh)
    kq, rem = divmod(num, den)
    if rem:
        if mode == "rn": up = 2 * rem > den or (2 * rem == den and kq & 1)
        elif mode == "rz": up = False
        elif mode == "rm": up = neg
        else: up = not neg
        if up: kq += 1
    if kq == 1 << 24: kq >>= 1; e += 1
    if e > 127:
        big = mode == "rn" or (mode == "rm" and neg) or (mode == "rp" and not neg)
        bits = 0x7F800000 if big else 0x7F7FFFFF
    elif kq < (1 << 23): bits = kq
    else: bits = ((e + 127) << 23) | (kq - (1 << 23))
    return bits | (SIGN if neg else 0)


def fp_arith(op, a, b, mode, ftz, c=None):
    """add/sub/mul/div/fma on f32 bit patterns. Returns bits, ANY or UNK."""
    if a == UNK or b == UNK or c == UNK: return UNK
    if a == ANY or b == ANY or c == ANY: return ANY
    if ftz:
        a, b = flush(a), flush(b)
        if c is not None: c = flush(c)
    if isnan(a) or isnan(b) or (c is not None and isnan(c)): return ANY
    if op == "sub": b ^= SIGN; op = "add"
    x, y = b2f(a), b2f(b)
    special = isinf(a) or isinf(b) or (c is not None and isinf(c))
    if op == "div" and iszero(b):
        if iszero(a): return ANY
        return 0x7F800000 | ((a ^ b) & SIGN)
    if special or (mode == "rn" and op != "fma"):
        if op == "add": r = x + y
        elif op == "mul": r = x * y
        elif op == "div": r = x / y
        else: r = x * y + b2f(c)          # only reached with an infinite operand: the result is inf or NaN
        if r != r: return ANY
        bits = f2b(r)
        if ftz and op != "add" and (bits & 0x7FFFFFFF) == 0x00800000 and not special: return UNK   # underflow tie: before or after rounding
    else:
        fa, fb = frac(a), frac(b)
        if op == "add": q = fa + fb; zn = (a & b & SIGN) != 0 if ((a ^ b) & SIGN) == 0 else mode == "rm"
        elif op == "mul": q = fa * fb; zn = ((a ^ b) & SIGN) != 0
        elif op == "div": q = fa / fb; zn = ((a ^ b) & SIGN) != 0
        else:
            q = fa * fb + frac(c); ps = (a ^ b) & SIGN
            zn = ps != 0 if ps == (c & SIGN) else mode == "rm"
        bits = round_frac(q, mode, zn)
        if ftz and (bits & 0x7FFFFFFF) == 0x00800000 and abs(q) < Fraction(1, 1 << 126): return UNK
    return flush(bits) if ftz else bits


def fp_minmax(op, a, b, ftz, nanmod):
    if a == UNK or b == UNK: return UNK
    na = a == ANY or isnan(a); nb = b == ANY or isnan(b)
    if (na or nb) and nanmod: return ANY
    if na and nb: return ANY
    if ftz:
        if not na: a = flush(a)
        if not nb: b = flush(b)
    if na: return b
    if nb: return a
    if iszero(a) and iszero(b): return (a | b) if op == "min" else (a & b)       # +0.0 > -0.0
    x, y = b2f(a), b2f(b)
    return (a if x <= y else b) if op == "min" else (a if x >= y else b)


FCMP = {"eq": (lambda x, y: x == y, False), "ne": (lambda x, y: x != y, False), "lt": (lambda x, y: x < y, False),
        "le": (lambda x, y: x <= y, False), "gt": (lambda x, y: x > y, False), "ge": (lambda x, y: x >= y, False),
        "equ": (lambda x, y: x == y, True), "neu": (lambda x, y: x != y, True), "ltu": (lambda x, y: x < y, True),
        "leu": (lambda x, y: x <= y, True), "gtu": (lambda x, y: x > y, True), "geu": (lambda x, y: x >= y, True),
        "num": (lambda x, y: True, False), "nan": (lambda x, y: False, True)}
ICMP = {"eq": lambda x, y: x == y, "ne": lambda x, y: x != y, "lt": lambda x, y: x < y, "le": lambda x, y: x <= y,
        "gt": lambda x, y: x > y, "ge": lambda x, y: x >= y, "lo": lambda x, y: x < y, "ls": lambda x, y: x <= y,
        "hi": lambda x, y: x > y, "hs": lambda x, y: x >= y}


def fp_cmp(cmp, a, b, ftz):
    if a == UNK or b == UNK: return UNK
    f, on_nan = FCMP[cmp]
    if a == ANY or b == ANY or isnan(a) or isnan(b): return on_nan
    if ftz: a, b = flush(a), flush(b)
    return f(b2f(a), b2f(b))


def int_cmp(cmp, a, b, ty):
    if a < 0 or b < 0: return UNK
    if ty == "s32":
        if cmp not in ("eq", "ne", "lt", "le", "gt", "ge"): raise Unsupported(f"setp.{cmp}.s32")
        return ICMP[cmp](s32(a), s32(b))
    if ty == "b32" and cmp not in ("eq", "ne"): raise Unsupported(f"setp.{cmp}.b32")
    return ICMP[cmp](a, b)


def b_and(x, y): return False if x is False or y is False else (UNK if x == UNK or y == UNK else True)
def b_or(x, y): return True if x is True or y is True else (UNK if x == UNK or y == UNK else False)
def b_xor(x, y): return UNK if x == UNK or y == UNK else x != y
def b_not(x): return UNK if x == UNK else not x
BOOL = {"and": b_and, "or": b_or, "xor": b_xor}


def round_int(x, mode):
    """Python float to integer under rni/rzi/rmi/rpi."""
    if mode == "rni": return round(x)
    if mode == "rzi": return math.trunc(x)
    return math.floor(x) if mode == "rmi" else math.ceil(x)


def int_unary(base, a, ty):
    if a < 0: return UNK
    if base == "not": return a ^ M32
    if base == "cnot": return int(a == 0)
    if base == "neg": return -a & M32
    if base == "abs": return UNK if a == SIGN else abs(s32(a))
    if base == "popc": return bin(a).count("1")
    if base == "clz": return 32 - a.bit_length()
    if base == "brev": return int(f"{a:032b}"[::-1], 2)
    raise Unsupported(base)


def int_binary(base, a, b, ty, mods):
    if a < 0 or b < 0: return UNK
    if base == "add": return (a + b) & M32
    if base == "sub": return (a - b) & M32
    if base == "and": return a & b
    if base == "or": return a | b
    if base == "xor": return a ^ b
    if base == "mul":
        if "lo" not in mods: raise Unsupported("mul without .lo")
        return (a * b) & M32
    if base == "shl": return (a << b) & M32 if b < 32 else 0
    if base == "shr":
        if ty == "s32": return (s32(a) >> min(b, 31)) & M32
        return a >> b if b < 32 else 0
    if base in ("min", "max"):
        f = min if base == "min" else max
        return f(s32(a), s32(b)) & M32 if ty == "s32" else f(a, b)
    if base in ("div", "rem"):
        if ty != "u32": raise Unsupported(f"{base}.{ty}")
        if b == 0: return UNK
        return a // b if base == "div" else a % b
    raise Unsupported(base)


# ---------------------------------------------------------------- compile to closures
def _operand(s):
    """Operand string to a getter R -> value."""
    s = s.strip()
    if s.startswith("%"):
        if s in SPECIAL:
            v = SPECIAL[s]; return lambda R: v
        return lambda R: R[s]
    m = re.fullmatch(r"0[fF]([0-9a-fA-F]{8})", s)
    if m:
        v = int(m[1], 16); return lambda R: v
    if re.fullmatch(r"-?\d+|-?0[xX][0-9a-fA-F]+", s):
        v = int(s, 0) & M32; return lambda R: v
    raise Unsupported(f"operand {s}")


def _mem(s):
    m = re.fullmatch(r"\[\s*([%\w.$]+)\s*(?:\+\s*(-?\d+))?\s*\]", s.strip())
    if not m: raise Unsupported(f"address {s}")
    return m[1], int(m[2] or 0)


FTYPES = {"f32"}; ITYPES = {"b32", "u32", "s32"}
ROUND = {"rn", "rz", "rm", "rp"}; IROUND = {"rni", "rzi", "rmi", "rpi"}


def _compile(k, ins, labels):
    """Returns f(R) -> None (fall through), an item index to jump to, or -1 for ret."""
    parts = ins.op.split("."); base, mods = parts[0], parts[1:]; a = ins.args
    ty = mods[-1] if mods else ""
    ftz = "ftz" in mods
    if "sat" in mods or "approx" in mods or "full" in mods: raise Unsupported(ins.op)

    if base == "ret": return lambda R: -1
    if base == "bra":
        t = labels[a[0]]; return lambda R: t
    if base == "ld":
        base_, off = _mem(a[1]); d = a[0]
        if mods[0] == "param":
            if base_ not in k.params: raise Unsupported(f"param {base_}")
            p = ("in", "out")[k.params.index(base_)]
            def f(R): R[d] = (p, off)
            return f
        if mods[0] != "global" or ty not in ("b32", "u32", "s32", "f32"): raise Unsupported(ins.op)
        def f(R):
            p, o = R[base_]; o += off
            if p != "in" or o % 4 or not 0 <= o // 4 < len(R["#in"]): raise Invalid(f"load outside the input: {ins.text().strip()}")
            R[d] = R["#in"][o // 4]
        return f
    if base == "st":
        if mods[0] != "global" or ty not in ("b32", "u32", "s32", "f32"): raise Unsupported(ins.op)
        base_, off = _mem(a[0]); g = _operand(a[1])
        def f(R):
            p, o = R[base_]; o += off
            if p != "out" or o % 4 or not 0 <= o // 4 < len(R["#out"]): raise Invalid(f"store outside the output: {ins.text().strip()}")
            R["#out"][o // 4] = g(R)
        return f
    d = a[0]
    if base in ("add", "sub") and ty in ("s64", "u64", "b64") and len(a) == 3 and re.fullmatch(r"-?\d+", a[2]):
        src = a[1]; off = int(a[2]) * (1 if base == "add" else -1)       # pointer plus constant
        def f(R):
            p, o = R[src]; R[d] = (p, o + off)
        return f
    if ty not in FTYPES | ITYPES | {"pred"}: raise Unsupported(ins.op)
    g = [_operand(x) for x in a[1:] if not x.startswith("!")] if base not in ("setp", "set") else None

    if base == "mov":
        g0 = g[0]
        if ty == "pred":
            if not a[1].startswith("%"):
                if a[1] not in ("0", "1", "-1"): raise Unsupported(f"mov.pred {a[1]}")
                val = a[1] != "0"
                def f(R): R[d] = val
                return f
            def f(R):
                v = g0(R)
                if v is not True and v is not False and v != UNK: raise Unsupported("mov.pred of a non-predicate")
                R[d] = v
            return f
        def f(R):
            v = g0(R)
            if type(v) is not int: raise Unsupported("mov of a non-32-bit value")
            R[d] = v
        return f
    if ty == "pred":
        if base == "not":
            g0 = g[0]
            def f(R): R[d] = b_not(g0(R))
        elif base in BOOL:
            bf = BOOL[base]; g0, g1 = g
            def f(R): R[d] = bf(g0(R), g1(R))
        else: raise Unsupported(ins.op)
        return f
    if base in ("setp", "set"):
        cmp = mods[0]; bop = mods[1] if len(mods) > 1 and mods[1] in BOOL else None
        ga, gb = _operand(a[1]), _operand(a[2])
        gc = neg_c = None
        if bop:
            neg_c = a[3].startswith("!"); gc = _operand(a[3].lstrip("!"))
        elif len(a) > 3: raise Unsupported("extra operand")
        sty = ty
        if sty in FTYPES:
            if cmp not in FCMP: raise Unsupported(ins.op)
            test = lambda R: fp_cmp(cmp, ga(R), gb(R), ftz)
        else:
            if cmp not in ICMP or ftz: raise Unsupported(ins.op)
            test = lambda R: int_cmp(cmp, ga(R), gb(R), sty)
        bf = BOOL[bop] if bop else None
        def both(R):
            t = test(R)
            if not bf: return t, b_not(t)
            c = gc(R)
            if neg_c: c = b_not(c)
            return bf(t, c), bf(b_not(t), c)
        if base == "setp":
            ds = [x.strip() for x in d.split("|")]
            def f(R):
                p, q = both(R); R[ds[0]] = p
                if len(ds) > 1: R[ds[1]] = q
        else:
            dty = mods[-2]
            if dty not in FTYPES | ITYPES: raise Unsupported(ins.op)
            one = 0x3F800000 if dty in FTYPES else M32
            def f(R):
                p, _ = both(R); R[d] = UNK if p == UNK else (one if p else 0)
        return f
    if base == "testp":
        kind = mods[0]; g0 = g[0]
        def f(R):
            v = g0(R)
            if v == UNK: R[d] = UNK; return
            nan = v == ANY or isnan(v); inf = not nan and isinf(v)
            sub = not nan and (v & 0x7F800000) == 0 and (v & 0x7FFFFF) != 0
            R[d] = {"finite": not nan and not inf, "infinite": inf, "number": not nan, "notanumber": nan,
                    "normal": not nan and not inf and not sub, "subnormal": sub}[kind]
        if kind not in ("finite", "infinite", "number", "notanumber", "normal", "subnormal"): raise Unsupported(ins.op)
        return f
    if base == "selp":
        ga, gb = _operand(a[1]), _operand(a[2]); gp = _operand(a[3]); isf = ty in FTYPES
        def f(R):
            p = gp(R); x, y = ga(R), gb(R)
            v = (x if x == y else UNK) if p == UNK else (x if p else y)
            if isf and v >= 0 and isnan(v): v = ANY          # selp.f32 of a NaN: bits not guaranteed
            R[d] = v
        return f
    if base == "slct":
        cty = ty; dty = mods[-2]; ga, gb, gc = g
        def f(R):
            c = gc(R); x, y = ga(R), gb(R)
            if c == UNK: v = x if x == y else UNK
            elif cty == "s32": v = UNK if c < 0 else (x if s32(c) >= 0 else y)
            else:
                if c != ANY and ftz: c = flush(c)
                v = y if c == ANY or isnan(c) else (x if b2f(c) >= 0 else y)
            if dty in FTYPES and v >= 0 and isnan(v): v = ANY
            R[d] = v
        if cty not in ("s32", "f32") or dty not in FTYPES | ITYPES: raise Unsupported(ins.op)
        return f
    if base == "cvt":
        dty, sty = mods[-2], mods[-1]; g0 = g[0]
        rnd = next((m for m in mods if m in ROUND | IROUND), None)
        if dty in ITYPES and sty in FTYPES:
            if rnd not in IROUND: raise Unsupported(ins.op)
            lo, hi = (-(1 << 31), (1 << 31) - 1) if dty == "s32" else (0, M32)
            def f(R):
                v = g0(R)
                if v == UNK: R[d] = UNK; return
                if v == ANY or isnan(v): R[d] = 0; return
                if ftz: v = flush(v)
                if isinf(v): R[d] = (lo if v & SIGN else hi) & M32; return
                R[d] = min(max(round_int(b2f(v), rnd), lo), hi) & M32
        elif dty in FTYPES and sty in ITYPES:
            if rnd not in ROUND: raise Unsupported(ins.op)
            def f(R):
                v = g0(R)
                if v < 0: R[d] = UNK; return
                R[d] = round_frac(Fraction(s32(v) if sty == "s32" else v), rnd, False)
        elif dty in FTYPES and sty in FTYPES:
            if rnd not in IROUND or ftz: raise Unsupported(ins.op)
            def f(R):
                v = g0(R)
                if v < 0: R[d] = v; return
                if isnan(v): R[d] = ANY; return
                if (v & 0x7FFFFFFF) >= 0x4B000000: R[d] = v; return           # |x| >= 2^23, or infinity
                R[d] = f2b(float(round_int(b2f(v), rnd))) | (v & SIGN)
        else: raise Unsupported(ins.op)
        return f
    if ty in FTYPES:
        rnd = next((m for m in mods if m in ROUND), None)
        extra = [m for m in mods[:-1] if m not in ROUND and m != "ftz" and m != "NaN"]
        if extra: raise Unsupported(ins.op)
        if base in ("abs", "neg"):
            g0 = g[0]
            def f(R):
                v = g0(R)
                if v < 0: R[d] = v; return
                if isnan(v): R[d] = ANY; return
                if ftz: v = flush(v)
                R[d] = v & 0x7FFFFFFF if base == "abs" else v ^ SIGN
            return f
        if base == "copysign":
            g0, g1 = g
            def f(R):
                s, m = g0(R), g1(R)
                if s < 0 or m == UNK: R[d] = UNK
                elif m == ANY: R[d] = ANY
                else: R[d] = (s & SIGN) | (m & 0x7FFFFFFF)
            return f
        if base in ("min", "max"):
            g0, g1 = g; nanmod = "NaN" in mods
            def f(R): R[d] = fp_minmax(base, g0(R), g1(R), ftz, nanmod)
            return f
        if base == "sqrt":
            if rnd != "rn": raise Unsupported(ins.op)
            g0 = g[0]
            def f(R):
                v = g0(R)
                if v == UNK: R[d] = UNK; return
                if v != ANY and ftz: v = flush(v)
                if v == ANY or isnan(v) or (v & SIGN and not iszero(v)): R[d] = ANY
                elif iszero(v) or isinf(v): R[d] = v
                else: R[d] = f2b(math.sqrt(b2f(v)))
            return f
        if base == "rcp":
            if not rnd: raise Unsupported(ins.op)
            g0 = g[0]
            def f(R): R[d] = fp_arith("div", 0x3F800000, g0(R), rnd, ftz)
            return f
        if base == "fma":
            if not rnd: raise Unsupported(ins.op)
            g0, g1, g2 = g
            def f(R): R[d] = fp_arith("fma", g0(R), g1(R), rnd, ftz, g2(R))
            return f
        if base in ("add", "sub", "mul", "div"):
            if base == "div" and not rnd: raise Unsupported(ins.op)
            g0, g1 = g; mode = rnd or "rn"; s1, s2 = a[1], a[2]
            def f(R):
                x, y = g0(R), g1(R)
                v = fp_arith(base, x, y, mode, ftz)
                if not rnd and v != UNK and x >= 0 and y >= 0:
                    prod = R["#prod"]
                    if v == ANY:
                        # the unfused result is NaN (inf - inf after an overflowing product); a fused one need not be
                        if base != "mul" and (x in prod or y in prod): v = UNK
                    elif base == "mul":
                        # an unmarked product may later be fused into an unmarked add/sub, directly or negated
                        prod.setdefault(v, []).append((x, y, ftz)); prod.setdefault(v ^ SIGN, []).append((x ^ SIGN, y, ftz))
                    elif prod and base != "div":
                        sub = SIGN if base == "sub" else 0
                        for (pa, pb, pftz) in prod.get(x, ()):                      # x*.. (+|-) y
                            if pftz != ftz or fp_arith("fma", pa, pb, "rn", ftz, y ^ sub) != v: v = UNK; break
                        else:
                            for (pa, pb, pftz) in prod.get(y, ()):                  # x (+|-) y*..
                                if pftz != ftz or fp_arith("fma", pa ^ sub, pb, "rn", ftz, x) != v: v = UNK; break
                R[d] = v
            return f
        raise Unsupported(ins.op)
    # integer
    if len(a) == 2:
        g0 = g[0]
        def f(R): R[d] = int_unary(base, g0(R), ty)
        int_unary(base, 1, ty)
        return f
    if len(a) == 3:
        g0, g1 = g; im = mods[:-1]
        def f(R): R[d] = int_binary(base, g0(R), g1(R), ty, im)
        int_binary(base, 1, 1, ty, im)
        return f
    if len(a) == 4 and base == "mad" and "lo" in mods:
        g0, g1, g2 = g
        def f(R):
            x, y, z = g0(R), g1(R), g2(R)
            R[d] = UNK if x < 0 or y < 0 or z < 0 else (x * y + z) & M32
        return f
    raise Unsupported(ins.op)


class UnknownPath(Exception): pass


def compile_kernel(k):
    labels = {it.name: i for i, it in enumerate(k.items) if isinstance(it, Label)}
    code = []
    for it in k.items:
        if isinstance(it, Label): code.append(None); continue
        f = _compile(k, it, labels)
        if it.guard:
            neg = it.guard.startswith("!"); pr = it.guard.lstrip("!"); isbra = it.base == "bra"
            d = None if it.base in NO_DST else it.args[0]
            def gf(R, f=f, neg=neg, pr=pr, isbra=isbra, d=d):
                p = R[pr]
                if p == UNK:
                    if isbra or d is None: raise UnknownPath()
                    R[d] = UNK; return None
                return f(R) if p != neg else None
            code.append(gf)
        else: code.append(f)
    return code


def run(code, inputs, nout, max_steps=20000):
    """Run one case. Returns the output words (ints, ANY or UNK)."""
    R = {"#in": inputs, "#out": [MARK] * nout, "#prod": {}}
    pc, n, steps = 0, len(code), 0
    try:
        while pc < n:
            f = code[pc]
            if f is None: pc += 1; continue
            steps += 1
            if steps > max_steps: raise Invalid("too many steps (loop does not end)")
            t = f(R)
            if t is None: pc += 1
            elif t < 0: return R["#out"]
            else: pc = t
    except UnknownPath: return [UNK] * nout
    except KeyError as e: raise Invalid(f"register {e} read before written")
    except TypeError as e: raise Unsupported(f"type confusion: {e}")
    raise Invalid("fell off the end")


def expected(k, cases):
    """Expected outputs for every case: list of lists. Raises Unsupported or Invalid."""
    check_defined(k)
    code = compile_kernel(k)
    return [run(code, list(cs), k.nout) for cs in cases]


def matches(want, got):
    """Does a result word agree with the interpreter's word?"""
    if want == UNK: return True
    if want == ANY: return isnan(got)
    return want == got
