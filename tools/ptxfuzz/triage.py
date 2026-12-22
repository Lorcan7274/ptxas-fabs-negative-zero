"""triage: decide whether a difference is one of the known ptxas bugs or new, and reduce it.

Known bugs are recognised by a rewrite that keeps the meaning of the kernel and removes exactly one
known trigger. If the difference disappears after the rewrite, the difference is that bug:
  cmpnum    ordered lt/le/gt/ge compare gets an explicit `num` test       -> bug 1 (NaN compare fold)
  copysign  copysign.f32 written as and/or on the bits                    -> bug 3 (copysign, unwritten registers)
  ftz       .ftz compare: operands flushed with integer code first        -> bug 4 (.ftz dropped)
  opaque    constants of selp.f32 (and slct with f32 result) made invisible to ptxas (xor with %tid.x, which is 0 at run time)
                                                                          -> bugs 5 and 6 (select of constants)
  predset   `@p set.CMP.f32.T d, a, b` computed unguarded into a temporary, then `@p mov`
                                                                          -> bug 7 (found by this tool: predicated set)
  predtestp `@p testp` computed unguarded, then merged with predicate logic -> bug 8 (found by this tool)
A difference that survives all four rewrites together is NEW and is reduced in rewritten form, so
the reduced kernel cannot slide back into a known bug.
"""
import re
import oracle as O, ptxsem as S
from ptxsem import Ins, Label

REWRITES = ["cmpnum", "copysign", "ftz", "opaque", "predset", "predtestp"]
KNOWN = {"cmpnum": "known1-nan-compare-fold", "copysign": "known3-copysign", "ftz": "known4-ftz-dropped", "opaque": "known56-select-constants",
         "predset": "known7-predicated-set-float", "predtestp": "known8-predicated-testp"}


def _imm_int(x): return str(int(x[2:], 16)) if re.fullmatch(r"0[fF][0-9a-fA-F]{8}", x) else x


def rewrite(k, which):
    """Semantics-preserving rewrite. Returns a new Kernel (the same object content if nothing applies)."""
    k = k.copy(); out = []; zero = None
    for it in k.items:
        if isinstance(it, Label): out.append(it); continue
        parts = it.op.split("."); base = parts[0]; a = it.args; g = it.guard
        if which == "cmpnum" and base == "setp" and parts[-1] == "f32" and parts[1] in ("lt", "le", "gt", "ge") and "|" not in a[0]:
            q = k.fresh("pred", "q"); out.append(Ins("setp.num.f32", [q, a[1], a[2]]))
            if len(a) == 3: out += [it, Ins("and.pred", [a[0], a[0], q], g)]
            else:
                t = k.fresh("pred", "q"); c = a[3]
                if c.startswith("!"):
                    c2 = k.fresh("pred", "q"); out.append(Ins("not.pred", [c2, c[1:]])); c = c2
                ftz = ".ftz" if "ftz" in parts else ""
                out += [Ins(f"setp.{parts[1]}{ftz}.f32", [t, a[1], a[2]]), Ins("and.pred", [t, t, q]), Ins(f"{parts[2]}.pred", [a[0], t, c], g)]
        elif which == "copysign" and base == "copysign":
            t1, t2 = k.fresh("b32", "x"), k.fresh("b32", "x")
            out += [Ins("and.b32", [t1, _imm_int(a[1]), "2147483648"]), Ins("and.b32", [t2, _imm_int(a[2]), "2147483647"]), Ins("or.b32", [a[0], t1, t2], g)]
        elif which == "ftz" and base == "setp" and "ftz" in parts and parts[-1] == "f32" and "|" not in a[0]:
            ops = []
            for x in a[1:3]:
                if x.startswith("%"):
                    e, s, x2, q = k.fresh("b32", "x"), k.fresh("b32", "x"), k.fresh("b32", "x"), k.fresh("pred", "q")
                    out += [Ins("and.b32", [e, x, "2139095040"]), Ins("setp.eq.b32", [q, e, "0"]), Ins("and.b32", [s, x, "2147483648"]), Ins("selp.b32", [x2, s, x, q])]
                    ops.append(x2)
                else: ops.append(f"0f{S.flush(int(x[2:], 16)):08X}" if x.startswith("0f") else x)
            out.append(Ins(it.op.replace(".ftz", ""), [a[0]] + ops + a[3:], g))
        elif which == "opaque" and (it.op == "selp.f32" or (base == "slct" and parts[-2] == "f32")) and any(x.startswith("0f") for x in a[1:3]):
            if zero is None:
                zero = k.fresh("b32", "x"); out.insert(0, Ins("mov.u32", [zero, "%tid.x"]))
            ops = []
            for x in a[1:3]:
                if x.startswith("0f"):
                    c = k.fresh("b32", "x"); out.append(Ins("xor.b32", [c, zero, _imm_int(x)])); ops.append(c)
                else: ops.append(x)
            out.append(Ins(it.op, [a[0]] + ops + [a[3]], g))
        elif which == "predset" and base == "set" and g and parts[-2] == "f32":
            t = k.fresh("b32", "x"); out += [Ins(it.op, [t] + a[1:]), Ins("mov.b32", [a[0], t], g)]
        elif which == "predtestp" and base == "testp" and g:
            # q = guard ? test : q, written with predicate logic only
            t, u, v, ng = (k.fresh("pred", "q") for _ in range(4)); G = g.lstrip("!")
            out += [Ins(it.op, [t] + a[1:]), Ins("not.pred", [ng, G])]
            yes, no = (ng, G) if g.startswith("!") else (G, ng)
            out += [Ins("and.pred", [u, t, yes]), Ins("and.pred", [v, a[0], no]), Ins("or.pred", [a[0], u, v])]
        else: out.append(it)
    k.items = out
    return k


def rewrite_all(k, names=REWRITES):
    for n in names: k = rewrite(k, n)
    return k


# ---------------------------------------------------------------- evaluating one kernel
class Eval:
    """Builds and runs kernels during triage (main process: it owns the GPU)."""
    def __init__(self, gpu, tmp, max_cases=O.MAX_CASES):
        from concurrent.futures import ThreadPoolExecutor
        self.gpu, self.tmp, self.max_cases, self.count, self.pool = gpu, tmp, max_cases, 0, ThreadPoolExecutor(8)

    def __call__(self, k, configs, jit=False, cases=None, meaning=None):
        """Returns None if the kernel is not usable (not well defined, not modelled, does not build), else a
        dict: cases, exp, res, viol {cfg: [case]}, unstable. cases: explicit input list (default: the header's)."""
        self.count += 1
        try:
            if cases is None: cases = O.cases_for(k, self.max_cases)
            exp = S.expected(k, cases)
            if meaning is not None:
                # k is a rewrite of `meaning`: same semantics, but the rewrite's integer code makes the interpreter
                # give up on "some NaN" values. Judge the builds of k against the original's expectation.
                exp0 = S.expected(meaning, cases)
                if any(a != b and a != S.UNK for x, y in zip(exp, exp0) for a, b in zip(x, y)): return None     # rewrite changed the meaning
                exp = exp0
        except (S.Invalid, S.Unsupported, KeyError, ValueError): return None
        text = k.text()
        builds = O.build(text, self.tmp, f"t{self.count}", configs, self.pool)
        if any(st != "ok" for st, _, _ in builds.values()): return None
        res, unstable = O.run_builds(self.gpu, k, text, cases, builds, jit=jit)
        j = O.judge(exp, res)
        if j["status"]: return None
        return {"cases": cases, "exp": exp, "res": res, "viol": j["viol"], "raw": j["raw"], "unstable": unstable}


def kind_of(ev, cfg):
    """What the wrong words look like, and which input classes the wrong cases have in common."""
    kinds = set(); exp, got, cases = ev["exp"], ev["res"][cfg], ev["cases"]
    for c in ev["viol"][cfg]:
        for w, x in zip(exp[c], got[c]):
            if S.matches(w, x): continue
            if w == S.ANY or S.isnan(w): kinds.add("nan_lost")
            elif S.isnan(x): kinds.add("nan_made")
            elif (w ^ x) == S.SIGN: kinds.add("zero_sign" if S.iszero(w) else "sign")
            else: kinds.add("value")
    kind = kinds.pop() if len(kinds) == 1 else "mixed"
    cls = {"nan": S.isnan, "sub": lambda b: (b & 0x7F800000) == 0 and (b & 0x7FFFFF) != 0, "zero": S.iszero, "inf": S.isinf}
    bad = set(ev["viol"][cfg])
    tags = [n for n, f in cls.items() if all(any(f(w) for w in cases[c]) for c in bad) and not all(any(f(w) for w in cs) for cs in cases)]
    return kind, tags


def primary(viol):
    """The build to reduce against: prefer the newest release at -O3, then any optimized build, then -O0."""
    for cfg in [(O.NEW, 3), (O.OLD, 3), (O.NEW, 2), (O.NEW, 1), (O.OLD, 2), (O.OLD, 1), ("JIT", ""), (O.NEW, 0), (O.OLD, 0), ("JIT-O0", "")]:
        if cfg in viol: return cfg
    return next(iter(viol))


def classify(ev_fn, k, ev):
    """Returns (bucket, info). bucket is a known-bug name or 'NEW'. info records what each rewrite did."""
    cfg = primary(ev["viol"]); o0_wrong = (O.NEW, 0) in ev["viol"]
    configs = [(O.NEW, 0), cfg] if cfg[0] != "JIT" and cfg != (O.NEW, 0) else [(O.NEW, 0)]
    jit = cfg[0].startswith("JIT")
    info = {"primary": O.name(cfg), "o0_wrong": o0_wrong, "fixed_by": [], "rewrite_error": []}
    info["kind"], info["tags"] = kind_of(ev, cfg)
    for name in REWRITES:
        k2 = rewrite(k, name)
        if len(k2.items) == len(k.items) and all(a.text() == b.text() for a, b in zip(k2.items, k.items)): continue      # nothing to rewrite
        e2 = ev_fn(k2, configs, jit=jit, meaning=k)
        if e2 is None: info["rewrite_error"].append(name); continue
        if cfg not in e2["viol"]: info["fixed_by"].append(name)
    if len(info["fixed_by"]) == 1: info["fix"] = info["fixed_by"][0]; return KNOWN[info["fixed_by"][0]], info
    fb = set(info["fixed_by"])
    # the num rewrite changes the shape of a compare, which also hides folds that start from that compare
    # (and the ftz rewrite sends the operands through integer code, which hides what ptxas knew about their sign)
    if fb == {"cmpnum", "opaque"}: info["fix"] = "opaque"; return KNOWN["opaque"], info
    if fb == {"cmpnum", "ftz"}:
        info["fix"] = "ftz" if any(isinstance(it, Ins) and (it.base == "bra" or it.guard) for it in k.items) else "cmpnum"
        return KNOWN[info["fix"]], info
    if fb == {"ftz", "opaque"}: return "variant24-ftz-select-becomes-minmax", info
    if len(fb) > 1: return "known-several:" + "+".join(info["fixed_by"]), info
    e2 = ev_fn(rewrite_all(k), configs, jit=jit, meaning=k)
    if e2 is None: info["rewrite_error"].append("all")
    elif cfg not in e2["viol"]: return "known-combination", info
    return "NEW", info


# ---------------------------------------------------------------- reducer
def _used_labels(items): return {it.args[0] for it in items if isinstance(it, Ins) and it.base == "bra"}


def _is_param(it): return isinstance(it, Ins) and it.op.startswith("ld.param")


def _replacements(k, it):
    """Simpler instructions that define the same register: a copy of one source, or a constant."""
    if isinstance(it, Label) or it.base in S.NO_DST or it.base == "ld" or "|" in it.args[0]: return []
    d = it.args[0]; ty = k.regs.get(d)
    srcs = [x.lstrip("!") for x in it.args[1:] if x.lstrip("!").startswith("%") and x.lstrip("!") not in S.SPECIAL]
    if ty == "pred": reps = [Ins("mov.pred", [d, s]) for s in dict.fromkeys(srcs) if k.regs.get(s) == "pred" and s != d]
    else:
        reps = [] if it.base == "mov" else [Ins("mov.b32", [d, s]) for s in dict.fromkeys(srcs) if k.regs.get(s) == "b32" and s != d]
        if not (it.base == "mov" and not it.args[1].startswith("%")): reps += [Ins("mov.b32", [d, c]) for c in ("0", "1065353216", "2147483648")]
    for r in reps: r.guard = it.guard
    return reps


def _simpler(k, it):
    """The same instruction with one thing removed: a guard, a modifier, or a register operand made constant."""
    if isinstance(it, Label): return []
    alts = []
    if it.guard and it.base != "bra": alts.append(Ins(it.op, it.args))
    for m in (".ftz", ".rn", ".rz", ".rm", ".rp"):
        if m + "." in it.op and it.base not in ("div", "sqrt", "fma", "cvt"): alts.append(Ins(it.op.replace(m + ".", ".", 1), it.args, it.guard))
    if it.base not in ("ld", "st", "bra", "ret"):
        for j in range(1, len(it.args)):
            x = it.args[j]
            if not x.startswith("%") or k.regs.get(x) != "b32": continue
            for c in ("0f00000000", "0f3F800000") if it.op.endswith("f32") and it.base != "cvt" else ("0", "1"):
                alts.append(Ins(it.op, it.args[:j] + [c] + it.args[j + 1:], it.guard))
    return alts


def reduce(k, interesting, budget=400):
    """Greedy delta debugging in passes: delete runs of items, replace instructions by copies or constants,
    simplify instructions in place. A variant is kept if it is still well defined and still interesting."""
    state = {"tests": 0}
    def ok(items):
        if state["tests"] >= budget: return None
        if any(l not in {x.name for x in items if isinstance(x, Label)} for l in _used_labels(items)): return None
        c = k.copy(); c.items = [x.copy() for x in items]
        try: S.check_defined(c)
        except S.Invalid: return None
        state["tests"] += 1
        return c if interesting(c) else None
    changed = True; rounds = 0
    while changed and rounds < 5 and state["tests"] < budget:
        changed = False; rounds += 1
        for size in (8, 4, 2, 1):                                   # delete runs of items, from the end
            i = len(k.items)
            while i - size >= 0:
                chunk = k.items[i - size:i]
                if any(_is_param(it) or (isinstance(it, Ins) and it.base == "ret") for it in chunk): i -= 1; continue
                c = ok(k.items[:i - size] + k.items[i:])
                if c is not None: k = c; changed = True; i -= size
                else: i -= 1
        for gen_alts in (_replacements, _simpler):
            i = len(k.items) - 1
            while i >= 0:
                if not _is_param(k.items[i]):
                    for alt in gen_alts(k, k.items[i]):
                        c = ok(k.items[:i] + [alt] + k.items[i + 1:])
                        if c is not None: k = c; changed = True; break
                i -= 1
    c = compact(k)
    if c is not None and interesting(c): k = c
    return tidy(k), state["tests"]
def tidy(k):
    """Remove unused labels and unused register declarations (no change in meaning)."""
    k = k.copy(); used = _used_labels(k.items)
    k.items = [it for it in k.items if not (isinstance(it, Label) and it.name not in used)]
    seen = set()
    for it in k.items:
        if isinstance(it, Ins): seen.update(re.findall(r"%[\w]+", " ".join(it.args) + " " + (it.guard or "")))
    k.regs = {r: t for r, t in k.regs.items() if r in seen}
    return k


def compact(k):
    """Renumber the output words that are still stored so that they are consecutive. Returns None if nothing changes."""
    k = k.copy(); offs = sorted({S._mem(it.args[0])[1] for it in k.items if isinstance(it, Ins) and it.base == "st"})
    if not offs or (offs == [4 * i for i in range(len(offs))] and k.nout == len(offs)): return None
    remap = {o: 4 * i for i, o in enumerate(offs)}
    for it in k.items:
        if isinstance(it, Ins) and it.base == "st":
            b, o = S._mem(it.args[0]); it.args[0] = f"[{b}+{remap[o]}]" if remap[o] else f"[{b}]"
    k.nout = len(offs)
    return k
