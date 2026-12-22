"""mutate: start from a known reproducer (seeds/*.ptx) and apply a few random edits.
The edits need not keep the meaning: the interpreter gives the expected values for whatever comes out.
Edits: new constant, other compare operator, toggle .ftz, abs<->neg, swap operands, insert a random
instruction from ptxgen, wrap a run of instructions in a guard, add a second use of a predicate.
"""
import glob, os, re
import ptxgen as G, ptxsem as S
from ptxsem import Ins, Label
SEEDS = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "seeds", "*.ptx")))
_cache = {}


def _edit(k, r):
    items = k.items; body = [i for i, it in enumerate(items) if isinstance(it, Ins) and it.base not in ("ld", "st", "ret")]
    if not body: return
    i = r.choice(body); it = items[i]; e = r.choice(["const", "cmp", "ftz", "absneg", "swap", "insert", "insert", "guard", "reuse"])
    if e == "const":
        js = [j for j in range(1, len(it.args)) if re.fullmatch(r"0[fF][0-9a-fA-F]{8}|-?\d+", it.args[j])]
        if js:
            j = r.choice(js); it.args[j] = G.fimm(r.choice(G.FCONST)) if it.args[j].startswith("0f") else str(r.choice(G.ICONST))
    elif e == "cmp" and it.base == "setp":
        p = it.op.split("."); pool = G.FCMPS if p[-1] == "f32" else G.SCMPS if p[-1] == "s32" else ["eq", "ne"]
        p[1] = r.choice(pool); it.op = ".".join(p)
    elif e == "ftz" and it.op.endswith(".f32") and it.base in ("setp", "abs", "neg", "add", "sub", "mul", "min", "max"):
        it.op = it.op.replace(".ftz", "") if ".ftz" in it.op else it.op[:-4] + ".ftz.f32"
    elif e == "absneg" and it.base in ("abs", "neg") and it.op.endswith("f32"): it.op = ("neg" if it.base == "abs" else "abs") + it.op[3:]
    elif e == "swap" and len(it.args) >= 3 and it.base not in ("selp", "slct", "bra"): it.args[1], it.args[2] = it.args[2], it.args[1]
    elif e in ("insert", "reuse"):
        # run ptxgen for one instruction with the registers defined so far (straight-line prefix only)
        g = G.Gen(r); g.k = k; g.cnt = {"r": 100 + len(k.regs), "p": 100 + len(k.regs), "L": 100 + len(k.regs)}
        for x in items[:i + 1]:
            if isinstance(x, Ins) and x.base not in S.NO_DST and not x.guard:
                d = x.args[0]
                if k.regs.get(d) == "pred": g.P.append(d)
                elif k.regs.get(d) == "b32": g.F.append(d); g.I.append(d)
        if not g.F: return
        saved = k.items; k.items = []
        if e == "reuse" and g.P: g.float_ins("selp_f") if r.random() < 0.5 else g.pred_ins("predop")
        else: d, fam = g.simple()
        new = k.items; k.items = saved
        # give the new value a use: feed it into a later instruction that reads a register of that type
        k.items[i + 1:i + 1] = new
        if new:
            d = new[-1].args[0]
            for x in k.items[i + 1 + len(new):]:
                if isinstance(x, Ins) and x.base != "ld":
                    js = [j for j in range(0 if x.base in S.NO_DST else 1, len(x.args)) if x.args[j].startswith("%") and k.regs.get(x.args[j]) == k.regs.get(d)]
                    if js and r.random() < 0.6: x.args[r.choice(js)] = d; break
    elif e == "guard":
        ps = [x.args[0] for x in items[:i] if isinstance(x, Ins) and x.base in ("setp", "testp") and not x.guard]
        j = min(len(items) - 2, i + r.randint(0, 2))
        if ps and all(isinstance(x, Ins) and x.base not in ("bra", "ret", "ld") for x in items[i:j + 1]):
            L = f"M{len(k.regs)}_{i}"; k.items[j + 1:j + 1] = [Label(L)]; k.items[i:i] = [Ins("bra", [L], ("!" if r.random() < 0.3 else "") + r.choice(ps))]


def gen(rng, opts=None):
    for _ in range(30):
        path = rng.choice(SEEDS)
        if path not in _cache: _cache[path] = S.Kernel(open(path).read())
        k = _cache[path].copy(); k.comments = [f"// mutated from seeds/{os.path.basename(path)}"]
        for _ in range(rng.randint(1, 4)): _edit(k, rng)
        try: S.check_defined(k); S.compile_kernel(k); return k
        except (S.Invalid, S.Unsupported, KeyError, IndexError): continue
    raise RuntimeError("no valid mutant in 30 tries")
