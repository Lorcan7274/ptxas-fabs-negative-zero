"""llgen: the LLVM route. Random LLVM IR built from the intrinsics that led to the known ptxas bugs
(is.fpclass, copysign, fabs, every fcmp predicate, select, minnum/maxnum, bit casts with icmp),
then opt (sometimes) and llc for nvptx64. The PTX that comes out is what gets tested; the IR's own
semantics do not matter to the oracle, which interprets the PTX.
"""
import os, subprocess, tempfile
BIN = os.environ.get("LLVM_BIN", "")       # folder with opt and llc, ending in "/"; empty: use PATH
FC = ["0.0", "-0.0", "1.0", "-1.0", "2.0", "-2.0", "5.000000e-01", "0x7FF0000000000000", "0xFFF0000000000000", "0x7FF8000000000000",
      "0x3810000000000000", "0xB810000000000000", "0x36A0000000000000", "0x380FFFFFC0000000", "0x47EFFFFFE0000000", "0x41E0000000000000"]
IC = [0, 1, -1, 0x7FFFFFFF, -0x80000000, 0x7F800000, 0x007FFFFF, 0x00800000, 0x3F800000, 0x7FC00000, 0x00400000, -8388608, 23, 31]
FCMP = ["oeq", "one", "olt", "ole", "ogt", "oge", "ueq", "une", "ult", "ule", "ugt", "uge", "ord", "uno"]
ICMP = ["eq", "ne", "slt", "sle", "sgt", "sge", "ult", "ule", "ugt", "uge"]
DECL = """declare float @llvm.fabs.f32(float)
declare float @llvm.copysign.f32(float, float)
declare float @llvm.minnum.f32(float, float)
declare float @llvm.maxnum.f32(float, float)
declare float @llvm.sqrt.f32(float)
declare float @llvm.fma.f32(float, float, float)
declare float @llvm.fmuladd.f32(float, float, float)
declare float @llvm.floor.f32(float)
declare float @llvm.ceil.f32(float)
declare float @llvm.trunc.f32(float)
declare float @llvm.rint.f32(float)
declare i1 @llvm.is.fpclass.f32(float, i32 immarg)
declare i32 @llvm.ctpop.i32(i32)
"""


class G:
    def __init__(self, r): self.r = r; self.n = 0; self.L = []; self.f = []; self.i = []; self.b = []
    def v(self): self.n += 1; return f"%v{self.n}"
    def c(self, p): return self.r.random() < p
    def pick(self, pool): return pool[-1 - min(int(self.r.expovariate(0.6)), len(pool) - 1)] if self.c(0.7) else self.r.choice(pool)
    def fo(self, const=0.2): return self.r.choice(FC) if self.c(const) else self.pick(self.f)
    def io(self, const=0.3): return str(self.r.choice(IC)) if self.c(const) or not self.i else self.pick(self.i)
    def bo(self): return self.pick(self.b) if self.b and self.c(0.6) else self.cmp()
    def emit(self, s): self.L.append("  " + s)
    def cmp(self):
        r = self.r; d = self.v(); k = r.random()
        if k < 0.45: self.emit(f"{d} = fcmp {r.choice(FCMP)} float {self.pick(self.f)}, {self.fo(0.6)}")
        elif k < 0.65: self.emit(f"{d} = call i1 @llvm.is.fpclass.f32(float {self.pick(self.f)}, i32 {r.choice([3, 4, 8, 16, 32, 64, 96, 128, 144, 240, 256, 264, 504, 512, 516, 1020, r.randrange(1, 1023)])})")
        elif k < 0.9:
            x = self.v(); self.emit(f"{x} = bitcast float {self.pick(self.f)} to i32"); self.i.append(x)
            self.emit(f"{d} = icmp {r.choice(ICMP)} i32 {x}, {self.io(0.8)}")
        elif len(self.b) >= 1: self.emit(f"{d} = {r.choice(['and', 'or', 'xor'])} i1 {self.pick(self.b)}, {self.pick(self.b) if self.c(0.7) else 'true'}")
        else: self.emit(f"{d} = fcmp uno float {self.pick(self.f)}, 0.0")
        self.b.append(d); return d
    def fop(self):
        r = self.r; d = self.v(); k = r.choice(["fabs", "fabs", "fneg", "copysign", "copysign", "arith", "arith", "minmax", "select", "select", "select",
                                               "sqrt", "fma", "round", "i2f", "bits", "bits", "div"])
        fm = r.choice(["", "", "contract ", "nsz "])
        if k == "fabs": self.emit(f"{d} = call float @llvm.fabs.f32(float {self.pick(self.f)})")
        elif k == "fneg": self.emit(f"{d} = fneg float {self.pick(self.f)}")
        elif k == "copysign": a, b = self.pick(self.f), self.fo(); a, b = (b, a) if self.c(0.3) else (a, b); self.emit(f"{d} = call float @llvm.copysign.f32(float {a}, float {b})")
        elif k == "arith": self.emit(f"{d} = {r.choice(['fadd', 'fsub', 'fmul'])} {fm}float {self.pick(self.f)}, {self.fo()}")
        elif k == "div": self.emit(f"{d} = fdiv float {self.fo()}, {self.pick(self.f)}")
        elif k == "minmax": self.emit(f"{d} = call float @llvm.{r.choice(['minnum', 'maxnum'])}.f32(float {self.pick(self.f)}, float {self.fo(0.4)})")
        elif k == "select":
            a, b = (r.choice(FC), r.choice(FC)) if self.c(0.45) else (self.fo(0.4), self.pick(self.f))
            self.emit(f"{d} = select i1 {self.bo()}, float {a}, float {b}")
        elif k == "sqrt": self.emit(f"{d} = call float @llvm.sqrt.f32(float {self.pick(self.f)})")
        elif k == "fma": self.emit(f"{d} = call float @llvm.{r.choice(['fma', 'fmuladd'])}.f32(float {self.pick(self.f)}, float {self.fo()}, float {self.fo()})")
        elif k == "round": self.emit(f"{d} = call float @llvm.{r.choice(['floor', 'ceil', 'trunc', 'rint'])}.f32(float {self.pick(self.f)})")
        elif k == "i2f" and self.i: self.emit(f"{d} = {r.choice(['sitofp', 'uitofp'])} i32 {self.pick(self.i)} to float")
        else:
            x, y = self.v(), self.v(); self.emit(f"{x} = bitcast float {self.pick(self.f)} to i32")
            self.emit(f"{y} = {r.choice(['and', 'and', 'or', 'xor'])} i32 {x}, {r.choice([0x7FFFFFFF, -0x80000000, 0x7F800000, 0x007FFFFF])}"); self.emit(f"{d} = bitcast i32 {y} to float")
        self.f.append(d); return d
    def iop(self):
        r = self.r; d = self.v(); k = r.choice(["bits", "bits", "zext", "select", "arith", "f2i", "popc"])
        if k == "bits": self.emit(f"{d} = bitcast float {self.pick(self.f)} to i32")
        elif k == "zext": self.emit(f"{d} = {r.choice(['zext', 'sext'])} i1 {self.bo()} to i32")
        elif k == "select": self.emit(f"{d} = select i1 {self.bo()}, i32 {self.io(0.6)}, i32 {self.io(0.6)}")
        elif k == "f2i": self.emit(f"{d} = {r.choice(['fptosi', 'fptoui'])} float {self.pick(self.f)} to i32")
        elif k == "popc" and self.i: self.emit(f"{d} = call i32 @llvm.ctpop.i32(i32 {self.pick(self.i)})")
        elif self.i: self.emit(f"{d} = {r.choice(['add', 'sub', 'and', 'or', 'xor', 'mul'])} i32 {self.pick(self.i)}, {self.io()}")
        else: self.emit(f"{d} = bitcast float {self.pick(self.f)} to i32")
        self.i.append(d); return d
    def any(self):
        k = self.r.random()
        return self.fop() if k < 0.55 else self.iop() if k < 0.75 else self.cmp()


def ir(r):
    g = G(r); nf = r.choice([1, 2, 2, 3]); extra = r.choice([[], ["flags"], ["flags"], ["ints"]]); roles = ["floats"] * nf + extra
    g.L.append("entry:")
    for n, role in enumerate(roles):
        p = g.v(); d = g.v(); g.emit(f"{p} = getelementptr i32, ptr addrspace(1) %in, i64 {n}")
        if role == "floats": g.emit(f"{d} = load float, ptr addrspace(1) {p}"); g.f.append(d)
        else:
            g.emit(f"{d} = load i32, ptr addrspace(1) {p}"); g.i.append(d)
            if g.c(0.6): t, b = g.v(), g.v(); g.emit(f"{t} = and i32 {d}, 1"); g.emit(f"{b} = icmp ne i32 {t}, 0"); g.b.append(b)
    for _ in range(r.choice([2, 3, 4, 5, 6, 8, 12])): g.any()
    outs = []
    nb = 0
    for _ in range(r.choice([0, 1, 1, 2])):
        # a branch on a predicate that a select also uses, a guarded block, or a diamond with a phi
        nb += 1; c = g.bo(); kind = r.choice(["selbr", "selbr", "guard", "diamond"])
        saved = (len(g.f), len(g.i), len(g.b)); cur = f"m{nb}" if nb > 1 else "entry"
        if kind == "selbr":
            base = g.v(); x = g.pick(g.f); g.emit(f"{base} = select i1 {c}, float {g.fo(0.7)}, float {x}"); g.f.append(base); saved = (len(g.f), len(g.i), len(g.b))
        else: base = g.pick(g.f)
        T, E, M = f"t{nb}", f"e{nb}", f"m{nb + 1}"
        if kind == "diamond":
            g.emit(f"br i1 {c}, label %{T}, label %{E}"); g.L.append(f"{T}:")
            for _ in range(r.randint(1, 3)): g.any()
            a = g.fop(); del g.f[saved[0]:], g.i[saved[1]:], g.b[saved[2]:]
            g.emit(f"br label %{M}"); g.L.append(f"{E}:")
            for _ in range(r.randint(0, 3)): g.any()
            b = g.fop(); del g.f[saved[0]:], g.i[saved[1]:], g.b[saved[2]:]
            g.emit(f"br label %{M}"); g.L.append(f"{M}:"); d = g.v(); g.emit(f"{d} = phi float [ {a}, %{T} ], [ {b}, %{E} ]")
        else:
            t, e = (T, M) if g.c(0.5) else (M, T)
            g.emit(f"br i1 {c}, label %{t}, label %{e}"); g.L.append(f"{T}:")
            if kind == "selbr" and g.c(0.6):
                x, y, a = g.v(), g.v(), g.v(); g.emit(f"{x} = bitcast float {base} to i32"); g.emit(f"{y} = add i32 {x}, 1"); g.emit(f"{a} = bitcast i32 {y} to float")
            else:
                for _ in range(r.randint(0, 3)): g.any()
                g.f.append(base); a = g.fop()
            del g.f[saved[0]:], g.i[saved[1]:], g.b[saved[2]:]
            g.emit(f"br label %{M}"); g.L.append(f"{M}:"); d = g.v(); g.emit(f"{d} = phi float [ {a}, %{T} ], [ {base}, %{cur} ]")
        g.f.append(d)
        for _ in range(r.randint(0, 3)): g.any()
    text = "\n".join(g.L)
    used = lambda x: text.count(x + ",") + text.count(x + " ") + text.count(x + ")") + text.count(x + "\n") > 1
    leaves = [(x, "float") for x in reversed(g.f) if not used(x)][:3] + [(x, "i32") for x in reversed(g.i) if not used(x)][:2]
    for x in [x for x in reversed(g.b) if not used(x)][:2]:
        d = g.v(); g.emit(f"{d} = zext i1 {x} to i32"); leaves.append((d, "i32"))
    if not leaves: leaves = [(g.f[-1], "float")]
    for n, (x, ty) in enumerate(leaves):
        p = g.v(); g.emit(f"{p} = getelementptr i32, ptr addrspace(1) %out, i64 {n}"); g.emit(f"store {ty} {x}, ptr addrspace(1) {p}")
    g.emit("ret void")
    body = "\n".join(g.L)
    return (f'target triple = "nvptx64-nvidia-cuda"\ndefine ptx_kernel void @k(ptr addrspace(1) %in, ptr addrspace(1) %out) {{\n{body}\n}}\n{DECL}',
            len(roles), len(leaves), " ".join(roles))


def gen(rng, opts=None):
    src, nin, nout, values = ir(rng)
    passes = rng.choice([None, None, "instcombine", "default<O2>", "default<O2>", "simplifycfg,instcombine", "early-cse,simplifycfg"])
    olevel = rng.choice(["-O0", "-O2", "-O2", "-O3"])
    with tempfile.TemporaryDirectory(prefix="ptxfuzz-ll-") as tmp:
        ll = os.path.join(tmp, "k.ll"); open(ll, "w").write(src)
        if passes:
            r = subprocess.run([BIN + "opt", "-S", f"-passes={passes}", ll, "-o", ll + ".opt.ll"], capture_output=True, text=True, timeout=60)
            if r.returncode: raise RuntimeError("opt: " + r.stderr[:300])
            ll += ".opt.ll"
        r = subprocess.run([BIN + "llc", "-mtriple=nvptx64-nvidia-cuda", "-mcpu=sm_89", olevel, ll, "-o", "-"], capture_output=True, text=True, timeout=60)
        if r.returncode: raise RuntimeError("llc: " + r.stderr[:300])
    return f"// LLVM route: opt {passes}, llc {olevel}\n// words: in={nin} out={nout}\n// values: {values}\n" + r.stdout
