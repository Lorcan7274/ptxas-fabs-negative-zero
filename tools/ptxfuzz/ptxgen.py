"""ptxgen: random PTX kernels in the style of LLVM's NVPTX backend (untyped .b32 registers shared by
float and integer instructions), weighted toward shapes that have broken ptxas before.

gen(rng, opts) -> ptxsem.Kernel.  Every kernel is  .entry k(.param .u64 in, .param .u64 out),
loads nin 32-bit words, stores nout words, writes every register before reading it on every path
and uses no instruction whose result the PTX manual leaves undefined.
"""
import ptxsem as S
from ptxsem import Ins, Label

# special constants (float bit patterns), heavier on the ones optimizers treat specially
FCONST = ([0x00000000, 0x80000000] * 6 + [0x3F800000, 0xBF800000] * 4 + [0x7F800000, 0xFF800000] * 3 +
          [0x00800000, 0x80800000] * 2 + [0x40000000, 0xC0000000, 0x3F000000, 0xBF000000, 0x00000001, 0x80000001,
           0x007FFFFF, 0x807FFFFF, 0x7F7FFFFF, 0xFF7FFFFF, 0x7FC00000, 0xFFC00000, 0x7F800001, 0x7FFFFFFF,
           0x4B000000, 0x4B800000, 0x4F000000, 0xCF000000, 0x4F800000, 0x3FC00000, 0x40400000, 0x42280000])
ICONST = [0] * 6 + [1] * 3 + [0xFFFFFFFF, 0x80000000, 0x7FFFFFFF] * 3 + [0x7F800000] * 3 + [
    0xFF800000, 0x007FFFFF, 0x00800000, 0x3F800000, 0x7FC00000, 0x00400000, 0x807FFFFF, 2, 3, 23, 31, 32, 33, 255]
BITMASK = [0x7FFFFFFF, 0x80000000, 0x7F800000, 0x007FFFFF, 0xFF800000, 0x00400000, 0x807FFFFF]
FCMPS = ["eq", "ne", "lt", "le", "gt", "ge", "equ", "neu", "ltu", "leu", "gtu", "geu", "num", "nan"]
SCMPS = ["eq", "ne", "lt", "le", "gt", "ge"]; UCMPS = ["eq", "ne", "lo", "ls", "hi", "hs"]
TESTP = ["finite", "infinite", "number", "notanumber", "normal", "subnormal"]
RND = ["", "", "", "rn", "rn", "rz", "rm", "rp"]            # "" = no modifier (may be fused into an FMA)

# default weights; a generator option can override any of them (see README "Tuning")
WEIGHTS = {
    # float results
    "abs": 7, "neg": 6, "arith": 10, "div": 2, "sqrt": 2, "minmax": 4, "fma": 2, "copysign": 5, "roundf": 2,
    "selp_f": 9, "i2f": 2, "fbits": 6, "set_f": 1, "slct": 1, "mov": 1,
    # integer results
    "int": 6, "f2i": 2, "selp_i": 5, "set_i": 1, "intun": 1, "divrem": 1,
    # predicates
    "fcmp": 14, "icmp": 7, "testp": 3, "predop": 4,
    # control flow
    "guard": 5, "diamond": 3, "selbr": 4, "loop": 2, "predicated": 2, "cond_store": 1,
}


def fimm(b): return f"0f{b:08X}"


class Gen:
    def __init__(self, rng, opts=None):
        self.r = rng; self.o = dict(opts or {})
        self.w = dict(WEIGHTS); self.w.update(self.o.get("weights", {}))
        self.ftz_p = self.o.get("ftz", 0.3)              # chance that a float instruction carries .ftz
        self.k = S.Kernel(); self.k.items = []
        self.cnt = {"r": 0, "p": 0, "L": 0}
        self.F, self.I, self.P = [], [], []              # registers in scope holding float bits / integers / predicates
        self.used = set(); self.depth = 0; self.outer = None; self.force = None; self.nstore = 0

    # ---- registers and operands
    def newr(self):
        self.cnt["r"] += 1; n = f"%r{self.cnt['r']}"; self.k.regs[n] = "b32"; return n
    def newp(self):
        self.cnt["p"] += 1; n = f"%p{self.cnt['p']}"; self.k.regs[n] = "pred"; return n
    def label(self):
        self.cnt["L"] += 1; return f"L{self.cnt['L']}"
    def emit(self, op, *args, guard=None):
        for a in (args if op.split(".")[0] in S.NO_DST else args[1:]):
            if a.startswith("%") or a.startswith("!%"): self.used.add(a.lstrip("!"))
        if guard: self.used.add(guard.lstrip("!"))
        self.k.items.append(Ins(op, args, guard))
    def chance(self, p): return self.r.random() < p
    def pick(self, pool):
        """Prefer recently created values, so that chains form."""
        return pool[-1 - min(int(self.r.expovariate(0.6)), len(pool) - 1)] if self.chance(0.7) else self.r.choice(pool)
    def freg(self):
        if self.I and self.chance(0.08): return self.pick(self.I)
        return self.pick(self.F)
    def fop(self, const=0.15): return fimm(self.r.choice(FCONST)) if self.chance(const) else self.freg()
    def ireg(self):
        if self.F and (not self.I or self.chance(0.4)): return self.pick(self.F)
        return self.pick(self.I)
    def iop(self, const=0.25): return str(self.r.choice(ICONST)) if self.chance(const) else self.ireg()
    def ftz(self): return ".ftz" if self.chance(self.ftz_p) else ""
    def dst(self, kind):
        """A new register, or (inside a block) sometimes an outer register of the same kind: a phi."""
        if self.force and self.force[0] == kind:
            d = self.force[1]; self.force = None; return d, False
        pool = {"F": self.F, "I": self.I, "P": self.P}[kind]
        outer = [x for x in pool[:self.outer[kind]]] if self.outer else []
        if outer and self.chance(0.4 if self.depth else 0.04): return self.r.choice(outer), False
        return (self.newp() if kind == "P" else self.newr()), True
    def done(self, kind, d, new):
        if new: {"F": self.F, "I": self.I, "P": self.P}[kind].append(d)
        return d

    # ---- one instruction of each kind; each returns the destination
    def float_ins(self, which=None, guard=None):
        r = self.r; w = which or self.weighted(["abs", "neg", "arith", "div", "sqrt", "minmax", "fma", "copysign", "roundf",
                                                 "selp_f", "i2f", "fbits", "set_f", "slct", "mov"])
        args = None
        if w in ("abs", "neg"): op, args = f"{w}{self.ftz()}.f32", [self.freg()]
        elif w == "arith":
            rnd = r.choice(RND); op = f"{r.choice(['add', 'sub', 'mul', 'mul'])}{'.' + rnd if rnd else ''}{self.ftz()}.f32"
            a = self.freg(); args = [a, a if self.chance(0.12) else self.fop()]
            if self.chance(0.3): args.reverse()
        elif w == "div": op, args = f"div.{r.choice(['rn', 'rn', 'rz', 'rm', 'rp'])}{self.ftz()}.f32", [self.fop(), self.freg()]
        elif w == "sqrt": op, args = f"sqrt.rn{self.ftz()}.f32", [self.freg()]
        elif w == "minmax":
            op, args = f"{r.choice(['min', 'max'])}{self.ftz()}.f32", [self.freg(), self.fop(0.4)]
            if self.chance(0.3): args.reverse()
        elif w == "fma": op, args = f"fma.{r.choice(['rn', 'rn', 'rz', 'rm', 'rp'])}{self.ftz()}.f32", [self.freg(), self.fop(), self.fop()]
        elif w == "copysign":
            op, args = "copysign.f32", [self.freg(), self.fop()]
            if self.chance(0.3): args = [self.fop(), self.freg()]
        elif w == "roundf": op, args = f"cvt.{r.choice(['rni', 'rzi', 'rmi', 'rpi'])}.f32.f32", [self.freg()]
        elif w == "selp_f":
            p = self.pred()
            if self.chance(0.45): args = [fimm(r.choice(FCONST)), fimm(r.choice(FCONST)), p]
            else:
                args = [self.fop(0.4), self.freg(), p]
                if self.chance(0.5): args[0], args[1] = args[1], args[0]
            op = "selp.f32" if self.chance(0.8) else "selp.b32"
        elif w == "i2f": op, args = f"cvt.{r.choice(['rn', 'rn', 'rz', 'rm', 'rp'])}.f32.{r.choice(['s32', 'u32'])}", [self.ireg()]
        elif w == "fbits":
            op = r.choice(["and.b32", "and.b32", "or.b32", "xor.b32"])
            args = [self.freg(), str(r.choice(BITMASK)) if self.chance(0.8) else self.ireg()]
        elif w == "set_f": op, args = f"set.{r.choice(FCMPS)}{self.ftz()}.f32.f32", [self.freg(), self.fop(0.5)]
        elif w == "slct":
            if self.chance(0.6): op, args = f"slct{self.ftz()}.f32.f32", [self.fop(0.3), self.fop(0.3), self.freg()]
            else: op, args = "slct.f32.s32", [self.fop(0.3), self.fop(0.3), self.ireg()]
        else: op, args = r.choice(["mov.b32", "mov.f32"]), [self.freg()]
        d, new = self.dst("F"); self.emit(op, d, *args, guard=guard); return self.done("F", d, new)

    def int_ins(self, which=None, guard=None):
        r = self.r; w = which or self.weighted(["int", "f2i", "selp_i", "set_i", "intun", "divrem"])
        if w == "int":
            base = r.choice(["add.s32", "sub.s32", "and.b32", "or.b32", "xor.b32", "mul.lo.s32", "shl.b32", "shr.u32", "shr.s32",
                             "min.s32", "max.s32", "min.u32", "max.u32"])
            b = str(r.choice([1, 23, 31, 8, 16, 32])) if base.startswith("sh") and self.chance(0.8) else self.iop()
            op, args = base, [self.ireg(), b]
        elif w == "f2i": op, args = f"cvt.{r.choice(['rzi', 'rzi', 'rni', 'rmi', 'rpi'])}{self.ftz()}.{r.choice(['s32', 'u32'])}.f32", [self.freg()]
        elif w == "selp_i":
            a, b = r.choice([("1", "0"), ("0", "1"), ("34", "33"), ("-1", "0"), (self.iop(), self.iop())])
            op, args = "selp.b32", [a, b, self.pred()]
        elif w == "set_i":
            if self.chance(0.6): op, args = f"set.{r.choice(FCMPS)}{self.ftz()}.u32.f32", [self.freg(), self.fop(0.5)]
            else: op, args = f"set.{r.choice(SCMPS)}.u32.s32", [self.ireg(), self.iop(0.5)]
        elif w == "intun": op, args = r.choice(["not.b32", "neg.s32", "popc.b32", "clz.b32", "cnot.b32"]), [self.ireg()]
        else: op, args = r.choice(["div.u32", "rem.u32"]), [self.ireg(), str(r.choice([2, 3, 5, 7, 10, 255, 0x7FFFFFFF]))]
        d, new = self.dst("I"); self.emit(op, d, *args, guard=guard); return self.done("I", d, new)

    def pred_ins(self, which=None, on=None, guard=None):
        r = self.r; w = which or self.weighted(["fcmp", "icmp", "testp", "predop"])
        if w == "predop" and not self.P: w = "fcmp"
        if w == "fcmp":
            cmp = r.choice(FCMPS); a = on or self.freg()
            b = fimm(r.choice(FCONST)) if self.chance(0.6) else self.freg()
            args = [a, b] if self.chance(0.8) else [b, a]
            if args[0].startswith("0f") and args[1].startswith("0f"): args[0] = self.freg()
            if self.P and self.chance(0.2):
                op = f"setp.{cmp}.{r.choice(['and', 'or', 'xor'])}{self.ftz()}.f32"; args.append(("!" if self.chance(0.3) else "") + self.pick(self.P))
            else: op = f"setp.{cmp}{self.ftz()}.f32"
        elif w == "icmp":
            ty = r.choice(["s32", "u32", "b32"]); cmp = r.choice({"s32": SCMPS, "u32": UCMPS, "b32": ["eq", "ne"]}[ty])
            op, args = f"setp.{cmp}.{ty}", [on or self.ireg(), self.iop(0.75)]
        elif w == "testp": op, args = f"testp.{r.choice(TESTP)}.f32", [on or self.freg()]
        else:
            if self.chance(0.25): op, args = "not.pred", [self.pick(self.P)]
            else: op, args = r.choice(["and.pred", "or.pred", "xor.pred"]), [self.pick(self.P), self.pick(self.P)]
        d, new = self.dst("P"); self.emit(op, d, *args, guard=guard); return self.done("P", d, new)

    def pred(self, fresh=0.35):
        if not self.P or self.chance(fresh): return self.pred_ins(self.weighted(["fcmp", "icmp", "testp"]))
        return self.pick(self.P)

    # ---- structure
    def weighted(self, names):
        ws = [self.w.get(n, 0) for n in names]
        return self.r.choices(names, ws)[0] if sum(ws) else names[0]

    def simple(self, guard=None):
        fam = self.r.choices(["F", "I", "P"], [sum(self.w[n] for n in ("abs", "neg", "arith", "div", "sqrt", "minmax", "fma", "copysign",
                             "roundf", "selp_f", "i2f", "fbits", "set_f", "slct", "mov")),
                             sum(self.w[n] for n in ("int", "f2i", "selp_i", "set_i", "intun", "divrem")),
                             sum(self.w[n] for n in ("fcmp", "icmp", "testp", "predop"))])[0]
        return {"F": self.float_ins, "I": self.int_ins, "P": self.pred_ins}[fam](guard=guard), fam

    def block(self, n):
        """n statements in a nested scope; registers created inside are not visible afterwards."""
        saved = (len(self.F), len(self.I), len(self.P)); prev = self.outer
        if self.outer is None or self.depth == 0: self.outer = {"F": saved[0], "I": saved[1], "P": saved[2]}
        self.depth += 1
        for _ in range(n): self.stmt()
        self.depth -= 1; self.outer = prev
        return saved
    def leave(self, saved):
        del self.F[saved[0]:]; del self.I[saved[1]:]; del self.P[saved[2]:]

    def stmt(self):
        r = self.r
        kinds = ["simple"] * 40 if self.depth >= 2 else ["simple"] * 40 + sum(([n] * self.w[n] for n in ("guard", "diamond", "selbr", "loop", "predicated", "cond_store")), [])
        w = r.choice(kinds)
        if w == "simple": self.simple(); return
        if w == "predicated":
            # @p instruction: needs an existing destination of that kind
            p = ("!" if self.chance(0.3) else "") + self.pred()
            fam = r.choice(["F", "I", "P"]); pool = {"F": self.F, "I": self.I, "P": [x for x in self.P if x != p.lstrip("!")]}[fam]
            if not pool: return
            self.force = (fam, r.choice(pool))
            if fam == "P": self.pred_ins(self.weighted(["fcmp", "icmp", "testp"]), guard=p)
            else: (self.float_ins if fam == "F" else self.int_ins)(guard=p)
            self.force = None; return
        if w == "cond_store":
            # a store that only happens on some paths; the word keeps its initial value otherwise
            if self.nstore >= 2: return
            p = ("!" if self.chance(0.3) else "") + self.pred(); v = self.ireg()
            self.emit("st.global.b32", f"[%rd2+{4 * self.nstore}]", v, guard=p if self.chance(0.7) or not self.depth else None); self.nstore += 1; return
        if w == "guard":
            p = ("!" if self.chance(0.3) else "") + self.pred(); L = self.label()
            self.emit("bra", L, guard=p); self.leave(self.block(r.randint(1, 4))); self.k.items.append(Label(L)); return
        if w == "selbr":
            # one predicate used by a select and by a branch
            v = self.freg(); p = self.pred_ins(self.weighted(["fcmp", "icmp", "testp"]), on=v) if self.chance(0.7) else self.pred(0.0)
            d = self.newr(); isf = self.chance(0.7)
            a, b = (self.fop(0.6), v) if isf else (self.iop(0.6), self.ireg())
            if self.chance(0.4): a, b = b, a
            self.emit("selp.f32" if isf and self.chance(0.8) else "selp.b32", d, a, b, p); (self.F if isf else self.I).append(d)
            L = self.label(); self.emit("bra", L, guard=("!" if self.chance(0.3) else "") + p)
            saved = (len(self.F), len(self.I), len(self.P)); self.depth += 1; prev = self.outer; self.outer = {"F": saved[0], "I": saved[1], "P": saved[2]}
            self.force = ("F" if isf else "I", d)
            if isf: self.float_ins()
            else: self.int_ins()
            if self.force:      # the instruction did not take the forced destination: write it explicitly
                self.force = None; self.emit("add.s32", d, d, "1")
            for _ in range(r.randint(0, 2)): self.stmt()
            self.depth -= 1; self.outer = prev; self.leave(saved); self.k.items.append(Label(L)); return
        if w == "diamond":
            p = ("!" if self.chance(0.3) else "") + self.pred(); Le, Ld = self.label(), self.label()
            fam = r.choice(["F", "F", "I"]); m = self.newr()
            self.emit("bra", Le, guard=p)
            for arm in (0, 1):
                saved = self.block(r.randint(0, 3))
                src = self.fop(0.3) if fam == "F" else self.iop(0.3)
                self.emit("mov.b32", m, src if src.startswith("%") or fam == "I" else str(int(src[2:], 16)))
                self.leave(saved)
                if arm == 0: self.emit("bra", Ld); self.k.items.append(Label(Le))
            self.k.items.append(Label(Ld)); (self.F if fam == "F" else self.I).append(m); return
        if w == "loop":
            i = self.newr(); pl = self.newp(); L = self.label(); trip = str(r.randint(1, 4))
            if self.I and self.chance(0.4):
                t = self.newr(); self.emit("and.b32", t, self.pick(self.I), "3"); trip = t
            self.emit("mov.b32", i, "0"); self.k.items.append(Label(L))
            self.leave(self.block(r.randint(1, 4)))
            self.emit("add.s32", i, i, "1"); self.emit("setp.lt.s32", pl, i, trip); self.emit("bra", L, guard=pl); return


def gen(rng, opts=None):
    g = Gen(rng, opts); r = rng; k = g.k
    nf = r.choice([1, 2, 2, 2, 3]); extra = r.choice([[], ["flags"], ["flags"], ["ints"], ["flags", "ints"]])
    roles = ["floats"] * nf + extra
    k.nin = len(roles); k.values = " ".join(roles)
    k.regs["%rd1"] = k.regs["%rd2"] = "b64"
    g.emit("ld.param.u64", "%rd1", "[in]"); g.emit("ld.param.u64", "%rd2", "[out]")
    for i, role in enumerate(roles):
        d = g.newr(); g.emit("ld.global.b32", d, f"[%rd1+{4 * i}]" if i else "[%rd1]")
        (g.F if role == "floats" else g.I).append(d)
    if g.chance(0.15):
        z = g.newr(); g.emit("mov.u32", z, "%tid.x"); g.I.append(z)        # an opaque zero: one thread per launch
    for role, d in zip(roles, list(g.I)):
        if role != "floats" and g.chance(0.6):
            t = g.newr(); p = g.newp(); g.emit("and.b32", t, d, "1"); g.emit("setp.ne.b32", p, t, "0"); g.P.append(p)
    size = r.choice([r.randint(2, 7)] * 6 + [r.randint(8, 16)] * 3 + [r.randint(17, 30)])
    g.used.clear()
    for _ in range(size): g.stmt()
    # outputs: values nothing else read, most recent first
    leaves = [x for x in reversed(g.F + g.I) if x not in g.used]
    if not leaves: leaves = [(g.F + g.I)[-1]]
    for p in [x for x in reversed(g.P) if x not in g.used][:2]:
        d = g.newr(); g.emit("selp.b32", d, "1", "0", p); leaves.append(d)
    if len(leaves) > 5:                      # fold the rest into one word so that nothing is dead
        acc = leaves[5]
        for v in leaves[6:12]:
            d = g.newr(); g.emit("xor.b32", d, acc, v); acc = d
        leaves = leaves[:5] + [acc]
    n = g.nstore
    for v in leaves:
        g.emit("st.global.b32", f"[%rd2+{4 * n}]", v); n += 1
    k.nout = n
    g.emit("ret")
    return k


def single(op, nsrc, imm=None, pred_dst=False, pred_src=False, guarded=False):
    """A one-instruction kernel for checking the interpreter: out[0] = op(in[0], in[1], ...).
    guarded: `@p op` with p = (last input word != 0); the destination starts as a copy of in[0]."""
    k = S.Kernel(); roles = ["floats"] * max(nsrc, 1) + (["flags"] if pred_src else []) + (["flags"] if guarded else [])
    k.nin = len(roles); k.nout = 1; k.values = " ".join(roles)
    for n in ["%rd1", "%rd2"]: k.regs[n] = "b64"
    for i in range(8): k.regs[f"%r{i}"] = "b32"
    for p in ("%p1", "%p2", "%p3"): k.regs[p] = "pred"
    it = [Ins("ld.param.u64", ["%rd1", "[in]"]), Ins("ld.param.u64", ["%rd2", "[out]"])]
    for i in range(k.nin): it.append(Ins("ld.global.b32", [f"%r{i}", f"[%rd1+{4 * i}]"]))
    src = [f"%r{i}" for i in range(nsrc)]; g = None
    if imm is not None: src[imm[0]] = imm[1]
    if pred_src: it.append(Ins("setp.ne.b32", ["%p2", f"%r{nsrc}", "0"])); src.append("%p2")
    if guarded:
        it.append(Ins("setp.ne.b32", ["%p3", f"%r{k.nin - 1}", "0"])); g = "%p3"
        it.append(Ins("setp.gt.s32", ["%p1", "%r0", "5"]) if pred_dst else Ins("mov.b32", ["%r7", "%r0"]))
    if pred_dst: it += [Ins(op, ["%p1"] + src, g), Ins("selp.b32", ["%r7", "1", "0", "%p1"])]
    else: it.append(Ins(op, ["%r7"] + src, g))
    it += [Ins("st.global.b32", ["[%rd2]", "%r7"]), Ins("ret", [])]
    k.items = it
    return k
