#!/usr/bin/env python3
"""selftest: check the interpreter one instruction at a time against the GPU.

For every instruction form the generator can emit, build a one-instruction kernel, run it at -O0 and
-O3 over all pairs of special values, and compare with ptxsem. A mismatch at both levels is most
likely an interpreter mistake (or a ptxas bug at every level); a mismatch at -O3 only is a ptxas bug.
usage: selftest.py [--guarded] [substring of the opcode to test]
--guarded tests every form as a predicated instruction (@p op), where a false guard must leave the destination alone.
"""
import itertools, os, sys, tempfile
import oracle as O, ptxgen as G, ptxsem as S

def forms():
    F = []
    for ftz in ("", ".ftz"):
        for u in ("abs", "neg"): F.append((f"{u}{ftz}.f32", 1, {}))
        F.append((f"sqrt.rn{ftz}.f32", 1, {}))
        for b in ("add", "sub", "mul"):
            for r in ("", ".rn", ".rz", ".rm", ".rp"): F.append((f"{b}{r}{ftz}.f32", 2, {}))
        for r in (".rn", ".rz", ".rm", ".rp"):
            F.append((f"div{r}{ftz}.f32", 2, {})); F.append((f"fma{r}{ftz}.f32", 3, {}))
        for b in ("min", "max"): F.append((f"{b}{ftz}.f32", 2, {}))
        for c in G.FCMPS:
            F.append((f"setp.{c}{ftz}.f32", 2, {"pred_dst": True}))
            F.append((f"set.{c}{ftz}.f32.f32", 2, {})); F.append((f"set.{c}{ftz}.u32.f32", 2, {}))
            for bop in ("and", "or", "xor"): F.append((f"setp.{c}.{bop}{ftz}.f32", 2, {"pred_dst": True, "pred_src": True}))
        for r in ("rni", "rzi", "rmi", "rpi"):
            for t in ("s32", "u32"): F.append((f"cvt.{r}{ftz}.{t}.f32", 1, {}))
        F.append((f"slct{ftz}.f32.f32", 3, {})); F.append((f"slct{ftz}.b32.f32", 3, {}))
    F.append(("copysign.f32", 2, {}))
    for r in ("rni", "rzi", "rmi", "rpi"): F.append((f"cvt.{r}.f32.f32", 1, {}))
    for r in ("rn", "rz", "rm", "rp"):
        for t in ("s32", "u32"): F.append((f"cvt.{r}.f32.{t}", 1, {}))
    for t in G.TESTP: F.append((f"testp.{t}.f32", 1, {"pred_dst": True}))
    for op in ("selp.f32", "selp.b32"): F.append((op, 2, {"pred_src": True}))
    F += [("slct.f32.s32", 3, {}), ("slct.b32.s32", 3, {}), ("mov.b32", 1, {}), ("mov.f32", 1, {})]
    for op in ("add.s32", "sub.s32", "and.b32", "or.b32", "xor.b32", "mul.lo.s32", "shl.b32", "shr.u32", "shr.s32", "min.s32", "max.s32",
               "min.u32", "max.u32", "div.u32", "rem.u32"): F.append((op, 2, {}))
    for op in ("not.b32", "neg.s32", "abs.s32", "popc.b32", "clz.b32", "cnot.b32", "brev.b32"): F.append((op, 1, {}))
    for ty, cs in (("s32", G.SCMPS), ("u32", G.UCMPS + ["lt", "le", "gt", "ge"]), ("b32", ["eq", "ne"])):
        for c in cs: F.append((f"setp.{c}.{ty}", 2, {"pred_dst": True}))
    return F

def main():
    guarded = "--guarded" in sys.argv; args = [x for x in sys.argv[1:] if x != "--guarded"]
    want = args[0] if args else ""
    gpu = O.P.Gpu(); bad = 0; n = 0
    vals = O.P.SETS["all"]
    with tempfile.TemporaryDirectory() as tmp:
        for op, nsrc, kw in forms():
            if want not in op: continue
            k = G.single(op, nsrc, guarded=guarded, **kw); k.values = k.values.replace("floats", "all")
            cases = O.cases_for(k, 3000 if nsrc < 3 else 6000); text = k.text(); n += 1
            try: exp = S.expected(k, cases)
            except (S.Unsupported, S.Invalid) as e: print(f"{op:28} interpreter: {e!r}"); bad += 1; continue
            b = O.build(text, tmp, "s", [(O.NEW, 0), (O.NEW, 3), (O.OLD, 3)])
            res, _ = O.run_builds(gpu, k, text, cases, b)
            j = O.judge(exp, res)
            unk = sum(w == S.UNK for e in exp for w in e)
            if j["status"]: print(f"{op:28} did not build/run: {j['status']} {b[(O.NEW, 0)][2]}"); bad += 1; continue
            if not j["viol"]:
                if unk: print(f"{op:28} ok ({unk} of {len(cases)} cases not modelled)")
                continue
            bad += 1
            print(f"{op:28} MISMATCH " + ", ".join(f"{O.name(c)}: {len(v)}" for c, v in j["viol"].items()))
            cfg, v = next(iter(j["viol"].items()))
            for c in v[:4]: print("      in", " ".join("%08x" % w for w in cases[c]), " interpreter", exp[c], [("%08x" % w) if w >= 0 else w for w in exp[c]], " gpu", "%08x" % res[cfg][c][0])
    print(f"{n} forms tested, {bad} with a mismatch")

if __name__ == "__main__": main()
