#!/usr/bin/env python3
"""Run small variations of repro.ptx on the GPU to find what triggers the bug.

Every variant is a kernel k(in, out) that reads four words (flag, sign, 0x3F800000,
0x80000000) and stores one result. Each is built with every ptxas given at -O0 and -O3
and by the driver JIT, run on six inputs, and compared with the value computed here in
Python. Releases that behave the same on every variant are grouped.

usage: python3 variants.py [--ptxas PATH]... [--arch sm_89] [--write results/variants.md]
       default ptxas: every ~/ptxas-versions/**/ptxas, else ptxas in PATH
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
V = []
for a, b, n in [(ONE, NZ, "1.0 : -0.0"), (NZ, ONE, "-0.0 : 1.0"), (TWO, NZ, "2.0 : -0.0"), (NZ, TWO, "-0.0 : 2.0"),
                (0x3F000000, NZ, "0.5 : -0.0"), (0x40400000, NZ, "3.0 : -0.0"), (0x42280000, NZ, "42.0 : -0.0"),
                (0x7F7FFFFF, NZ, "FLT_MAX : -0.0"), (0x00800000, NZ, "FLT_MIN : -0.0"), (0x00000001, NZ, "1e-45 : -0.0"),
                (INF, NZ, "+inf : -0.0"), (MONE, NZ, "-1.0 : -0.0"), (PZ, NZ, "+0.0 : -0.0"), (QNAN, NZ, "NaN : -0.0"),
                (ONE, MTWO, "1.0 : -2.0"), (MONE, MTWO, "-1.0 : -2.0"), (ONE, NSUB, "1.0 : -1e-45"), (MONE, PZ, "-1.0 : +0.0")]:
    V.append(v(f"abs(flag ? {n})", sel(a, b), *ABS, "constants"))
for a, b, n in [(MONE, PZ, "-1.0 : +0.0"), (MTWO, PZ, "-2.0 : +0.0"), (PZ, MTWO, "+0.0 : -2.0"), (0xFF800000, PZ, "-inf : +0.0"),
                (ONE, PZ, "1.0 : +0.0"), (MONE, NZ, "-1.0 : -0.0")]:
    V.append(v(f"neg(abs(flag ? {n}))", sel(a, b), "abs.f32 %r8, %r5;\n\tneg.f32 %r9, %r8;", lambda x, fl, sg: ng(ab(x)), "constants, neg(abs)"))
V += [
    v("neg(flag ? 1.0 : +0.0)", sel(ONE, PZ), "neg.f32 %r9, %r5;", lambda x, fl, sg: ng(x), "operation"),
    v("abs(neg(flag ? 1.0 : +0.0))", sel(ONE, PZ), "neg.f32 %r8, %r5;\n\tabs.f32 %r9, %r8;", lambda x, fl, sg: ab(ng(x)), "operation"),
    v("abs(abs(flag ? 1.0 : -0.0))", sel(ONE, NZ), "abs.f32 %r8, %r5;\n\tabs.f32 %r9, %r8;", lambda x, fl, sg: ab(x), "operation"),
    v("copysign(flag ? 1.0 : -0.0, +1.0)", sel(ONE, NZ), f"mov.f32 %r8, {f(ONE)};\n\tcopysign.f32 %r9, %r8, %r5;", lambda x, fl, sg: ab(x), "operation"),
    v("copysign(flag ? 1.0 : -0.0, variable sign)", sel(ONE, NZ), "copysign.f32 %r9, %r2, %r5;", lambda x, fl, sg: ab(x) | (sg & 0x80000000), "operation"),
    v("control: (flag ? 1.0 : -0.0) & 0x7fffffff", sel(ONE, NZ), "and.b32 %r9, %r5, 2147483647;", lambda x, fl, sg: ab(x), "operation"),
    v("control: (flag ? 1.0 : +0.0) ^ 0x80000000", sel(ONE, PZ), "xor.b32 %r9, %r5, 2147483648;", lambda x, fl, sg: ng(x), "operation"),
    v("abs(flag & 1 ? 1.0 : -0.0)", sel(ONE, NZ, "and1"), *ABS, "condition"),
    v("abs((int)flag < 0 ? 1.0 : -0.0)", sel(ONE, NZ, "lt0"), *ABS, "condition"),
    v("abs of selp.b32 on the bit patterns", (f"{PRED['ne0'][0]}\n\tselp.b32 %r5, {ONE}, {NZ}, %p1;", lambda fl, sg: ONE if fl else NZ), *ABS, "where the constants come from"),
    v("abs after a branch that picks the constant", (f"{PRED['ne0'][0]}\n\tmov.f32 %r5, {f(NZ)};\n\t@!%p1 bra L1;\n\tmov.f32 %r5, {f(ONE)};\nL1:", lambda fl, sg: ONE if fl else NZ), *ABS, "where the constants come from"),
    v("abs(flag ? 1.0 : -0.0), both loaded from memory", (f"{PRED['ne0'][0]}\n\tselp.f32 %r5, %r3, %r4, %p1;", lambda fl, sg: ONE if fl else NZ), *ABS, "where the constants come from"),
    v("abs(flag ? loaded 1.0 : -0.0)", (f"{PRED['ne0'][0]}\n\tselp.f32 %r5, %r3, {f(NZ)}, %p1;", lambda fl, sg: ONE if fl else NZ), *ABS, "where the constants come from"),
    v("abs(flag ? 1.0 : loaded -0.0)", (f"{PRED['ne0'][0]}\n\tselp.f32 %r5, {f(ONE)}, %r4, %p1;", lambda fl, sg: ONE if fl else NZ), *ABS, "where the constants come from"),
    v("1.0 / abs(flag ? 1.0 : -0.0)", sel(ONE, NZ), f"abs.f32 %r8, %r5;\n\tmov.f32 %r7, {f(ONE)};\n\tdiv.rn.f32 %r9, %r7, %r8;", lambda x, fl, sg: ONE if ab(x) == ONE else INF, "what uses the result"),
    v("copysign(1.0, abs(flag ? 1.0 : -0.0))", sel(ONE, NZ), f"abs.f32 %r8, %r5;\n\tmov.f32 %r7, {f(ONE)};\n\tcopysign.f32 %r9, %r8, %r7;", lambda x, fl, sg: ONE, "what uses the result"),
    v("sign bit of abs(flag ? 1.0 : -0.0)", sel(ONE, NZ), "abs.f32 %r8, %r5;\n\tshr.u32 %r9, %r8, 31;", lambda x, fl, sg: 0, "what uses the result"),
    dict(name="f64: abs(flag ? 1.0 : -0.0)", group="type", f64=True,
         body=f"{PRED['ne0'][0]}\n\tselp.f64 %fd1, 0d3FF0000000000000, 0d8000000000000000, %p1;\n\tabs.f64 %fd2, %fd1;", exp=lambda fl, sg: 0x3FF0000000000000 if fl else 0),
    dict(name="f16: abs(flag ? 1.0 : -0.0)", group="type",
         body=f"{PRED['ne0'][0]}\n\tselp.b16 %h1, 15360, 32768, %p1;\n\tabs.f16 %h2, %h1;\n\tcvt.u32.u16 %r9, %h2;", exp=lambda fl, sg: 0x3C00 if fl else 0),
]
INPUTS = [(fl, sg) for fl in (0, 1, 0x80000000) for sg in (0, 0x80000000)]


def ptx(var, arch):
    store = "st.global.f64 [%rd2], %fd2;" if var.get("f64") else "st.global.b32 [%rd2], %r9;"
    return f""".version 7.8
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
    """Returns None if it will not load, else a list of (input, got) for wrong results."""
    mod, fn = ctypes.c_void_p(), ctypes.c_void_p()
    if cuda.cuModuleLoadData(ctypes.byref(mod), image) != 0: return None
    ck(cuda.cuModuleGetFunction(ctypes.byref(fn), mod, b"k"), "function")
    bad = []
    for fl, sg in INPUTS:
        ck(cuda.cuMemcpyHtoD_v2(dout, struct.pack("<Q", 0xA5A5A5A5A5A5A5A5), 8), "HtoD")
        ck(cuda.cuMemcpyHtoD_v2(din, struct.pack("<IIII", fl, sg, ONE, NZ), 16), "HtoD")
        a, b = ctypes.c_uint64(din.value), ctypes.c_uint64(dout.value)
        args = (ctypes.c_void_p * 2)(ctypes.addressof(a), ctypes.addressof(b))
        ck(cuda.cuLaunchKernel(fn, 1, 1, 1, 1, 1, 1, 0, None, args, None), "launch"); ck(cuda.cuCtxSynchronize(), "sync")
        buf = ctypes.create_string_buffer(8); ck(cuda.cuMemcpyDtoH_v2(buf, dout, 8), "DtoH")
        got = struct.unpack("<Q", buf.raw)[0] if var.get("f64") else struct.unpack("<I", buf.raw[:4])[0]
        want = var["exp"](fl, sg)
        ok = (got & 0x7FFFFFFF) > INF if want == ANY_NAN else got == want
        if not ok: bad.append(((fl, sg), got, want))
    cuda.cuModuleUnload(mod)
    return bad


def version(p):
    m = re.search(r"V(\d+\.\d+\.\d+)", subprocess.run([p, "--version"], capture_output=True, text=True).stdout)
    return m[1] if m else p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ptxas", action="append"); ap.add_argument("--arch", default="sm_89"); ap.add_argument("--write")
    a = ap.parse_args()
    ptxas = a.ptxas or sorted(glob.glob(os.path.expanduser("~/ptxas-versions/*/nvidia/*/bin/ptxas"))) or [shutil.which("ptxas")]
    ptxas = sorted({version(p): p for p in ptxas}.items(), key=lambda kv: [int(x) for x in kv[0].split(".")])
    din, dout = gpu_init(); res = {}
    with tempfile.TemporaryDirectory() as tmp:
        for i, var in enumerate(V):
            src = os.path.join(tmp, "v.ptx"); open(src, "w").write(ptx(var, a.arch))
            for ver, p in ptxas:
                for o in (0, 3):
                    cub = os.path.join(tmp, "v.cubin")
                    r = subprocess.run([p, f"-arch={a.arch}", f"-O{o}", src, "-o", cub], capture_output=True)
                    res[(i, ver, o)] = run_all(open(cub, "rb").read(), var, din, dout) if r.returncode == 0 else None
            res[(i, "JIT", 3)] = run_all(ptx(var, a.arch).encode() + b"\0", var, din, dout)
    vers = [ver for ver, _ in ptxas]
    sig = lambda ver: tuple(None if res[(i, ver, 3)] is None else bool(res[(i, ver, 3)]) for i in range(len(V)))
    groups = []
    for ver in vers:
        if groups and sig(groups[-1][0]) == sig(ver): groups[-1].append(ver)
        else: groups.append([ver])
    gname = lambda g: g[0] if len(g) == 1 else f"{g[0]} to {g[-1]}"
    def cell(r):
        if r is None: return "n/a"
        if not r: return "ok"
        (fl, sg), got, want = r[0]
        w = want if want == ANY_NAN else "%x" % want
        return f"**wrong** ({len(r)}/{len(INPUTS)}; flag={fl:#x}: got {got:x}, want {w})"
    out = [f"# Variants\n\nGPU results for `{a.arch}`. Each cell is the -O3 build; `ok` means all {len(INPUTS)} inputs matched the value computed in",
           "Python. Every -O0 build was also run: " + ("all were correct." if all(not res[(i, ver, 0)] for i in range(len(V)) for ver in vers if res[(i, ver, 0)] is not None) else "SOME WERE WRONG, see below."), ""]
    out.append("| variant | " + " | ".join("ptxas " + gname(g) for g in groups) + " | driver JIT |"); out.append("|---|" + "---|" * (len(groups) + 1))
    last = None
    for i, var in enumerate(V):
        if var["group"] != last: last = var["group"]; out.append(f"| **{last}** |" + " |" * (len(groups) + 1))
        out.append(f"| `{var['name']}` | " + " | ".join(cell(res[(i, g[0], 3)]) for g in groups) + f" | {cell(res[(i, 'JIT', 3)])} |")
    for i, var in enumerate(V):
        for ver in vers:
            if res[(i, ver, 0)]: out.append(f"\n-O0 wrong: `{var['name']}` with ptxas {ver}: {cell(res[(i, ver, 0)])}")
    text = "\n".join(out) + "\n"; print(text)
    if a.write: open(a.write, "w").write(text)


if __name__ == "__main__":
    main()
