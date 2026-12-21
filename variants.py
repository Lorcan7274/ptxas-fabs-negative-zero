#!/usr/bin/env python3
"""Run small variations of repro.ptx on the GPU to find what triggers the bug.

Every variant is a kernel k(in, out) that reads four words (flag, sign, 2.0, -0.0) and
stores one result. Each is built with every ptxas given at -O0 to -O3 and by the driver
JIT, run on six inputs, and compared with the value computed here in Python. Releases
whose wrong results are identical on every variant and level are grouped.

usage: python3 variants.py [--ptxas PATH]... [--arch sm_89] [--write results/variants.md]
       default ptxas: every ~/ptxas-versions/**/ptxas, else ptxas in PATH
exit status: 0 if every build was assembled and run, 2 if some were not
"""
import argparse, ctypes, glob, os, re, shutil, struct, subprocess, sys, tempfile

ONE, MONE, TWO, MTWO, PZ, NZ, INF, QNAN, NSUB = (0x3F800000, 0xBF800000, 0x40000000, 0xC0000000,
                                                 0x00000000, 0x80000000, 0x7F800000, 0x7FC00000, 0x80000001)
ANY_NAN = "any NaN"
f = lambda b: "0f%08X" % b
ab = lambda b: b & 0x7FFFFFFF
ng = lambda b: b ^ 0x80000000
PRED = {"ne0": ("setp.ne.b32 %p1, %r1, 0;", lambda fl: fl != 0),
        "and1": ("and.b32 %r7, %r1, 1;\n\tsetp.ne.b32 %p1, %r7, 0;", lambda fl: fl & 1 != 0),
        "lt0": ("setp.lt.s32 %p1, %r1, 0;", lambda fl: fl >= 0x80000000)}


def sel(a, b, pred="ne0"):
    return f"{PRED[pred][0]}\n\tselp.f32 %r5, {f(a)}, {f(b)}, %p1;", lambda fl, sg: a if PRED[pred][1](fl) else b


def v(name, pre, ops, fn, group):
    """pre = (ptx computing %r5, python value); ops = ptx taking %r5 to %r9; fn = python for ops."""
    return dict(name=name, group=group, body=pre[0] + "\n\t" + ops, exp=lambda fl, sg: fn(pre[1](fl, sg), fl, sg))


ABS = ("abs.f32 %r9, %r5;", lambda x, fl, sg: ANY_NAN if ab(x) > INF else ab(x))
NEGABS = ("abs.f32 %r8, %r5;\n\tneg.f32 %r9, %r8;", lambda x, fl, sg: ng(ab(x)))
STORE = ("mov.b32 %r9, %r5;", lambda x, fl, sg: x)
V = []
# The select stored as it is, with no abs or neg. This is the baseline for every pair used below, and it
# shows a second fold: with -1.0 or 1.0 next to -0.0 the select itself loses the sign of zero.
for a, b, n in [(TWO, NZ, "2.0 : -0.0"), (MTWO, NZ, "-2.0 : -0.0"), (MTWO, PZ, "-2.0 : +0.0"), (TWO, PZ, "2.0 : +0.0"), (PZ, NZ, "+0.0 : -0.0"),
                (MONE, NZ, "-1.0 : -0.0"), (NZ, MONE, "-0.0 : -1.0"), (ONE, NZ, "1.0 : -0.0"), (NZ, ONE, "-0.0 : 1.0"), (ONE, PZ, "1.0 : +0.0"), (MONE, PZ, "-1.0 : +0.0")]:
    V.append(v(f"store (flag ? {n})", sel(a, b), *STORE, "plain select, no abs"))
for a, b, n in [(TWO, NZ, "2.0 : -0.0"), (NZ, TWO, "-0.0 : 2.0"), (0x3F000000, NZ, "0.5 : -0.0"), (0x40400000, NZ, "3.0 : -0.0"),
                (0x42280000, NZ, "42.0 : -0.0"), (0x7F7FFFFF, NZ, "FLT_MAX : -0.0"), (0x00800000, NZ, "FLT_MIN : -0.0"), (0x00000001, NZ, "1e-45 : -0.0"),
                (INF, NZ, "+inf : -0.0"), (MTWO, NZ, "-2.0 : -0.0"), (PZ, NZ, "+0.0 : -0.0"), (QNAN, NZ, "NaN : -0.0"),
                (TWO, MTWO, "2.0 : -2.0"), (0xC0400000, MTWO, "-3.0 : -2.0"), (TWO, NSUB, "2.0 : -1e-45"), (MTWO, PZ, "-2.0 : +0.0")]:
    V.append(v(f"abs(flag ? {n})", sel(a, b), *ABS, "abs: constants"))
for a, b, n in [(MTWO, PZ, "-2.0 : +0.0"), (PZ, MTWO, "+0.0 : -2.0"), (0xBF000000, PZ, "-0.5 : +0.0"), (0xFF800000, PZ, "-inf : +0.0"),
                (TWO, PZ, "2.0 : +0.0"), (MTWO, NZ, "-2.0 : -0.0")]:
    V.append(v(f"neg(abs(flag ? {n}))", sel(a, b), *NEGABS, "neg(abs): constants"))
# 1.0 and -1.0 are affected by the second fold as well, so their results mix two effects.
for a, b, n in [(ONE, NZ, "1.0 : -0.0"), (NZ, ONE, "-0.0 : 1.0")]:
    V.append(v(f"abs(flag ? {n})", sel(a, b), *ABS, "with 1.0 or -1.0 (two folds at once)"))
for a, b, n in [(MONE, PZ, "-1.0 : +0.0"), (MONE, NZ, "-1.0 : -0.0")]:
    V.append(v(f"neg(abs(flag ? {n}))", sel(a, b), *NEGABS, "with 1.0 or -1.0 (two folds at once)"))
V += [
    v("neg(flag ? 2.0 : +0.0)", sel(TWO, PZ), "neg.f32 %r9, %r5;", lambda x, fl, sg: ng(x), "operation"),
    v("neg(flag ? 2.0 : -0.0)", sel(TWO, NZ), "neg.f32 %r9, %r5;", lambda x, fl, sg: ng(x), "operation"),
    v("neg(flag ? -2.0 : -0.0)", sel(MTWO, NZ), "neg.f32 %r9, %r5;", lambda x, fl, sg: ng(x), "operation"),
    v("abs(neg(flag ? 2.0 : +0.0))", sel(TWO, PZ), "neg.f32 %r8, %r5;\n\tabs.f32 %r9, %r8;", lambda x, fl, sg: ab(ng(x)), "operation"),
    v("abs(abs(flag ? 2.0 : -0.0))", sel(TWO, NZ), "abs.f32 %r8, %r5;\n\tabs.f32 %r9, %r8;", lambda x, fl, sg: ab(x), "operation"),
    v("copysign(flag ? 2.0 : -0.0, +1.0)", sel(TWO, NZ), f"mov.f32 %r8, {f(ONE)};\n\tcopysign.f32 %r9, %r8, %r5;", lambda x, fl, sg: ab(x), "operation"),
    v("copysign(flag ? 2.0 : -0.0, variable sign)", sel(TWO, NZ), "copysign.f32 %r9, %r2, %r5;", lambda x, fl, sg: ab(x) | (sg & 0x80000000), "operation"),
    v("control: (flag ? 2.0 : -0.0) & 0x7fffffff", sel(TWO, NZ), "and.b32 %r9, %r5, 2147483647;", lambda x, fl, sg: ab(x), "operation"),
    v("control: (flag ? 2.0 : +0.0) ^ 0x80000000", sel(TWO, PZ), "xor.b32 %r9, %r5, 2147483648;", lambda x, fl, sg: ng(x), "operation"),
    v("abs(flag & 1 ? 2.0 : -0.0)", sel(TWO, NZ, "and1"), *ABS, "condition"),
    v("abs((int)flag < 0 ? 2.0 : -0.0)", sel(TWO, NZ, "lt0"), *ABS, "condition"),
    v("abs of selp.b32 on the bit patterns of 2.0 and -0.0", (f"{PRED['ne0'][0]}\n\tselp.b32 %r5, {TWO}, {NZ}, %p1;", lambda fl, sg: TWO if fl else NZ), *ABS, "where the constants come from"),
    v("abs after a branch that picks 2.0 or -0.0", (f"{PRED['ne0'][0]}\n\tmov.f32 %r5, {f(NZ)};\n\t@!%p1 bra L1;\n\tmov.f32 %r5, {f(TWO)};\nL1:", lambda fl, sg: TWO if fl else NZ), *ABS, "where the constants come from"),
    v("abs(flag ? 2.0 : -0.0), both loaded from memory", (f"{PRED['ne0'][0]}\n\tselp.f32 %r5, %r3, %r4, %p1;", lambda fl, sg: TWO if fl else NZ), *ABS, "where the constants come from"),
    v("abs(flag ? loaded 2.0 : -0.0)", (f"{PRED['ne0'][0]}\n\tselp.f32 %r5, %r3, {f(NZ)}, %p1;", lambda fl, sg: TWO if fl else NZ), *ABS, "where the constants come from"),
    v("abs(flag ? 2.0 : loaded -0.0)", (f"{PRED['ne0'][0]}\n\tselp.f32 %r5, {f(TWO)}, %r4, %p1;", lambda fl, sg: TWO if fl else NZ), *ABS, "where the constants come from"),
    v("1.0 / abs(flag ? 2.0 : -0.0)", sel(TWO, NZ), f"abs.f32 %r8, %r5;\n\tmov.f32 %r7, {f(ONE)};\n\tdiv.rn.f32 %r9, %r7, %r8;", lambda x, fl, sg: 0x3F000000 if ab(x) == TWO else INF, "what uses the result"),
    v("copysign(1.0, abs(flag ? 2.0 : -0.0))", sel(TWO, NZ), f"abs.f32 %r8, %r5;\n\tmov.f32 %r7, {f(ONE)};\n\tcopysign.f32 %r9, %r8, %r7;", lambda x, fl, sg: ONE, "what uses the result"),
    v("sign bit of abs(flag ? 2.0 : -0.0)", sel(TWO, NZ), "abs.f32 %r8, %r5;\n\tshr.u32 %r9, %r8, 31;", lambda x, fl, sg: 0, "what uses the result"),
    v("abs(flag ? 2.0 : -0.0) + 0.0", sel(TWO, NZ), f"abs.f32 %r8, %r5;\n\tadd.rn.f32 %r9, %r8, {f(PZ)};", lambda x, fl, sg: ab(x), "what uses the result"),
    v("abs(flag ? 2.0 : -0.0) * 1.0", sel(TWO, NZ), f"abs.f32 %r8, %r5;\n\tmul.rn.f32 %r9, %r8, {f(ONE)};", lambda x, fl, sg: ab(x), "what uses the result"),
    dict(name="f64: abs(flag ? 2.0 : -0.0)", group="type", f64=True,
         body=f"{PRED['ne0'][0]}\n\tselp.f64 %fd1, 0d4000000000000000, 0d8000000000000000, %p1;\n\tabs.f64 %fd2, %fd1;", exp=lambda fl, sg: 0x4000000000000000 if fl else 0),
    dict(name="f16: abs of selp.b16 on 2.0 and -0.0 (there is no selp.f16)", group="type",
         body=f"{PRED['ne0'][0]}\n\tselp.b16 %h1, 16384, 32768, %p1;\n\tabs.f16 %h2, %h1;\n\tcvt.u32.u16 %r9, %h2;", exp=lambda fl, sg: 0x4000 if fl else 0),
]
INPUTS = [(fl, sg) for fl in (0, 1, 0x80000000) for sg in (0, 0x80000000)]
LEVELS = (0, 1, 2, 3)


def pack(inp):
    """The 16 input bytes for one case: flag, sign, and the two constants some variants load."""
    return struct.pack("<IIII", inp[0], inp[1], TWO, NZ)


def ptx(var, arch, ptx_version="7.8"):
    store = "st.global.f64 [%rd2], %fd2;" if var.get("f64") else "st.global.b32 [%rd2], %r9;"
    return f""".version {ptx_version}
.target {arch}
.address_size 64
.visible .entry k(.param .u64 in, .param .u64 out)
{{
	.reg .pred %p<3>;
	.reg .b16 %h<3>;
	.reg .b32 %r<10>;
	.reg .b64 %rd<3>;
	.reg .f64 %fd<3>;
	ld.param.u64 %rd1, [in];
	ld.param.u64 %rd2, [out];
	ld.global.b32 %r1, [%rd1];
	ld.global.b32 %r2, [%rd1+4];
	ld.global.b32 %r3, [%rd1+8];
	ld.global.b32 %r4, [%rd1+12];
	{var['body']}
	{store}
	ret;
}}
"""


cuda = ctypes.CDLL("libcuda.so.1")
def ck(r, what):
    if r != 0: sys.exit(f"{what} failed: {r}")


def gpu_init():
    cuda.cuMemAlloc_v2.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t]
    cuda.cuMemcpyHtoD_v2.argtypes = [ctypes.c_uint64, ctypes.c_char_p, ctypes.c_size_t]
    cuda.cuMemcpyDtoH_v2.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.c_size_t]
    ck(cuda.cuInit(0), "cuInit")
    dev, ctx = ctypes.c_int(), ctypes.c_void_p()
    ck(cuda.cuDeviceGet(ctypes.byref(dev), 0), "cuDeviceGet")
    ck(cuda.cuDevicePrimaryCtxRetain(ctypes.byref(ctx), dev), "context")
    ck(cuda.cuCtxSetCurrent(ctx), "context")
    din, dout = ctypes.c_uint64(), ctypes.c_uint64()
    ck(cuda.cuMemAlloc_v2(ctypes.byref(din), 16), "alloc"); ck(cuda.cuMemAlloc_v2(ctypes.byref(dout), 16), "alloc")
    return din, dout


def run_all(image, var, din, dout):
    """Returns None if the image will not load, else a list of (input, got, want) for wrong results."""
    mod, fn = ctypes.c_void_p(), ctypes.c_void_p()
    if cuda.cuModuleLoadData(ctypes.byref(mod), image) != 0: return None
    ck(cuda.cuModuleGetFunction(ctypes.byref(fn), mod, b"k"), "function")
    bad = []
    for inp in INPUTS:
        ck(cuda.cuMemcpyHtoD_v2(dout, struct.pack("<Q", 0xA5A5A5A5A5A5A5A5), 8), "HtoD")
        ck(cuda.cuMemcpyHtoD_v2(din, pack(inp), 16), "HtoD")
        a, b = ctypes.c_uint64(din.value), ctypes.c_uint64(dout.value)
        args = (ctypes.c_void_p * 2)(ctypes.addressof(a), ctypes.addressof(b))
        ck(cuda.cuLaunchKernel(fn, 1, 1, 1, 1, 1, 1, 0, None, args, None), "launch"); ck(cuda.cuCtxSynchronize(), "sync")
        buf = ctypes.create_string_buffer(8); ck(cuda.cuMemcpyDtoH_v2(buf, dout, 8), "DtoH")
        got = struct.unpack("<Q", buf.raw)[0] if var.get("f64") else struct.unpack("<I", buf.raw[:4])[0]
        want = var["exp"](*inp)
        ok = (got & 0x7FFFFFFF) > INF if want == ANY_NAN else got == int(want)
        if not ok: bad.append((inp, got, want))
    cuda.cuModuleUnload(mod)
    return bad


def version(p):
    m = re.search(r"V(\d+\.\d+\.\d+)", subprocess.run([p, "--version"], capture_output=True, text=True).stdout)
    return m[1] if m else p


def show(inp):
    return f"flag={inp[0]:#x}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ptxas", action="append"); ap.add_argument("--arch", default="sm_89"); ap.add_argument("--write")
    a = ap.parse_args()
    ptxas = a.ptxas or sorted(glob.glob(os.path.expanduser("~/ptxas-versions/*/nvidia/*/bin/ptxas"))) or [shutil.which("ptxas")]
    ptxas = [p for p in ptxas if p]
    if not ptxas: sys.exit("no ptxas found: pass --ptxas PATH")
    ptxas = sorted({version(p): p for p in ptxas}.items(), key=lambda kv: [int(x) for x in kv[0].split(".")])
    din, dout = gpu_init(); res = {}
    with tempfile.TemporaryDirectory() as tmp:
        for i, var in enumerate(V):
            for ver, p in ptxas:
                for o in LEVELS:
                    res[(i, ver, o)] = None
                    for pv in ("7.8", "8.6", "8.7"):  # the newest architectures need a newer PTX version
                        src, cub = os.path.join(tmp, "v.ptx"), os.path.join(tmp, "v.cubin"); open(src, "w").write(ptx(var, a.arch, pv))
                        if subprocess.run([p, f"-arch={a.arch}", f"-O{o}", src, "-o", cub], capture_output=True).returncode == 0:
                            res[(i, ver, o)] = run_all(open(cub, "rb").read(), var, din, dout); break
            res[(i, "JIT", 3)] = run_all(ptx(var, a.arch).encode() + b"\0", var, din, dout)
    vers = [ver for ver, _ in ptxas]
    sig = lambda ver: tuple(None if res[(i, ver, o)] is None else tuple(res[(i, ver, o)]) for i in range(len(V)) for o in LEVELS)
    groups = []
    for ver in vers:
        if groups and sig(groups[-1][0]) == sig(ver): groups[-1].append(ver)
        else: groups.append([ver])
    gname = lambda g: g[0] if len(g) == 1 else f"{g[0]} to {g[-1]}"
    def cell(r):
        if r is None: return "n/a"
        if not r: return "ok"
        inp, got, want = r[0]
        w = want if want == ANY_NAN else "%x" % int(want)
        return f"**wrong** ({len(r)}/{len(INPUTS)}; {show(inp)}: got {got:x}, want {w})"
    o0bad = [(i, ver) for i in range(len(V)) for ver in vers if res[(i, ver, 0)]]
    lower = [(i, g, o) for i in range(len(V)) for g in groups for o in (1, 2) if res[(i, g[0], o)] != res[(i, g[0], 3)]]
    missing = sorted(k for k, r in res.items() if r is None)
    out = [f"# Variants\n\nGPU results for `{a.arch}`. Each cell is the -O3 build; `ok` means all {len(INPUTS)} inputs matched the value computed in",
           "Python (values are hexadecimal). Releases are grouped when their wrong results are identical on every variant at",
           "every level.", "",
           "- -O0: " + ("every build was correct." if not o0bad else "WRONG for " + ", ".join(f"`{V[i]['name']}` ({ver})" for i, ver in o0bad[:10])),
           "- -O1 and -O2: " + ("the same results as -O3 for every variant and release." if not lower else "differ from -O3 for: " +
                                "; ".join(f"`{V[i]['name']}` (ptxas {gname(g)}, -O{o}: {cell(res[(i, g[0], o)])})" for i, g, o in lower)),
           f"- Builds that did not assemble or load: {len(missing)}" + ("" if not missing else " (" + ", ".join(f"{V[i]['name']} {ver} -O{o}" for i, ver, o in missing[:10]) + ")"), ""]
    out.append("| variant | " + " | ".join("ptxas " + gname(g) for g in groups) + " | driver JIT |"); out.append("|---|" + "---|" * (len(groups) + 1))
    last = None
    for i, var in enumerate(V):
        if var["group"] != last: last = var["group"]; out.append(f"| **{last}** |" + " |" * (len(groups) + 1))
        out.append(f"| `{var['name']}` | " + " | ".join(cell(res[(i, g[0], 3)]) for g in groups) + f" | {cell(res[(i, 'JIT', 3)])} |")
    text = "\n".join(out) + "\n"; print(text)
    if a.write: open(a.write, "w").write(text)
    return 2 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
