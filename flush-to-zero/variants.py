#!/usr/bin/env python3
"""Run small variations of repro.ptx on the GPU to find what triggers the bug.

Every variant is a kernel k(in, out) that reads three words (y, w, z) and stores one
result. w is the guard: unless a variant says otherwise, the block is skipped when w is
negative and the kernel stores 0. Each variant is built with every ptxas given at -O0 to
-O3 and by the driver JIT, run on 300 inputs, and compared with the value computed here in
Python under flush-to-zero rules. Releases whose wrong results are identical on every
variant and level are grouped.

usage: python3 variants.py [--ptxas PATH]... [--arch sm_89] [--write results/variants.md]
       default ptxas: every ~/ptxas-versions/**/ptxas, else ptxas in PATH
exit status: 0 if every build was assembled and run, 2 if some were not
"""
import argparse, ctypes, glob, math, os, re, shutil, struct, subprocess, sys, tempfile

ANY_NAN = "any NaN"
INF = 0x7F800000
fl = lambda b: b & 0x80000000 if (b & 0x7F800000) == 0 else b      # zero or subnormal -> zero with the same sign
isnan = lambda b: (b & 0x7FFFFFFF) > INF
val = lambda b: struct.unpack("<f", struct.pack("<I", b))[0]
bits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
skip = lambda w: w >= 0x80000000


def cmp(op, a, b):
    """PTX float compare on bit patterns that are already flushed."""
    un, x, y = isnan(a) or isnan(b), val(a), val(b)
    if op in ("num", "nan"): return un == (op == "nan")
    base = {"eq": x == y, "ne": x != y, "lt": x < y, "le": x <= y, "gt": x > y, "ge": x >= y}
    return (not un) and base[op] if op in base else un or base[op[:-1]]


GUARD = "setp.lt.s32 %p2, %r2, 0;\n\t@%p2 bra DONE;"
USE = "selp.b32 %r8, 1, 0, %p1;\n\tadd.s32 %r9, %r8, 33;"
V = []
def add(name, group, body, exp, **kw): V.append(dict(name=name, group=group, body=body, exp=exp, **kw))


for op in "eq ne lt le gt ge equ neu ltu leu gtu geu num nan".split():
    add(f"y {op} 0", "compare against zero", f"{GUARD}\n\tsetp.{op}.ftz.f32 %p1, %r1, 0f00000000;\n\t{USE}",
        lambda y, w, z, op=op: 0 if skip(w) else 33 + cmp(op, fl(y), 0))
add("y eq 1e-45 (a subnormal constant)", "other operands", f"{GUARD}\n\tsetp.eq.ftz.f32 %p1, %r1, 0f00000001;\n\t{USE}",
    lambda y, w, z: 0 if skip(w) else 33 + cmp("eq", fl(y), 0))
add("y gt -1e-45", "other operands", f"{GUARD}\n\tsetp.gt.ftz.f32 %p1, %r1, 0f80000001;\n\t{USE}",
    lambda y, w, z: 0 if skip(w) else 33 + cmp("gt", fl(y), 0x80000000))
add("y lt FLT_MIN", "other operands", f"{GUARD}\n\tsetp.lt.ftz.f32 %p1, %r1, 0f00800000;\n\t{USE}",
    lambda y, w, z: 0 if skip(w) else 33 + cmp("lt", fl(y), 0x00800000))
for op in ("eq", "gt", "neu"):
    add(f"y {op} z (two registers)", "other operands", f"{GUARD}\n\tsetp.{op}.ftz.f32 %p1, %r1, %r3;\n\t{USE}",
        lambda y, w, z, op=op: 0 if skip(w) else 33 + cmp(op, fl(y), fl(z)))
EQ = "setp.eq.ftz.f32 %p1, %r1, 0f00000000;"
e33 = lambda y: 33 + cmp("eq", fl(y), 0)
add("control: no branch around the compare", "block shape", f"{EQ}\n\t{USE}", lambda y, w, z: e33(y))
add("if without else", "block shape", f"{GUARD}\n\t{EQ}\n\t{USE}", lambda y, w, z: 0 if skip(w) else e33(y))
add("if/else, compare in both arms", "block shape",
    f"setp.lt.s32 %p2, %r2, 0;\n\t@%p2 bra ELSE;\n\t{EQ}\n\t{USE}\n\tbra.uni DONE;\nELSE:\n\tsetp.neu.ftz.f32 %p1, %r1, 0f00000000;\n\tselp.b32 %r8, 1, 0, %p1;\n\tadd.s32 %r9, %r8, 77;",
    lambda y, w, z: 77 + cmp("neu", fl(y), 0) if skip(w) else e33(y))
add("two nested ifs", "block shape", f"{GUARD}\n\tsetp.eq.s32 %p3, %r3, 5;\n\t@%p3 bra DONE;\n\t{EQ}\n\t{USE}", lambda y, w, z: 0 if skip(w) or z == 5 else e33(y))
add("the guard is a float compare (z > 0.5)", "block shape", f"setp.gt.f32 %p2, %r3, 0f3F000000;\n\t@%p2 bra DONE;\n\t{EQ}\n\t{USE}",
    lambda y, w, z: 0 if cmp("gt", z, 0x3F000000) else e33(y))
add("predicated instructions instead of a branch", "block shape",
    f"setp.lt.s32 %p2, %r2, 0;\n\t@!%p2 setp.eq.ftz.f32 %p1, %r1, 0f00000000;\n\t@!%p2 selp.b32 %r8, 1, 0, %p1;\n\t@!%p2 add.s32 %r9, %r8, 33;", lambda y, w, z: 0 if skip(w) else e33(y))
add("loop body, run (w & 3) times", "block shape",
    "and.b32 %r7, %r2, 3;\n\tsetp.eq.s32 %p2, %r7, 0;\n\t@%p2 bra DONE;\nLOOP:\n\t" + EQ + "\n\tselp.b32 %r8, 1, 0, %p1;\n\tadd.s32 %r9, %r9, %r8;\n\tadd.s32 %r9, %r9, 33;\n\tsub.s32 %r7, %r7, 1;\n\tsetp.gt.s32 %p3, %r7, 0;\n\t@%p3 bra LOOP;",
    lambda y, w, z: (w & 3) * e33(y))
ev = lambda y: int(cmp("eq", fl(y), 0))
u32 = lambda x: x & 0xFFFFFFFF
add("select 1 or 0, then add 33 (repro.ptx)", "use of the result", f"{GUARD}\n\t{EQ}\n\t{USE}", lambda y, w, z: 0 if skip(w) else e33(y))
add("select 5 or 9, then add 33", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r8, 5, 9, %p1;\n\tadd.s32 %r9, %r8, 33;", lambda y, w, z: 0 if skip(w) else 33 + (5 if ev(y) else 9))
add("select 1 or 0, then add a register (z)", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r8, 1, 0, %p1;\n\tadd.s32 %r9, %r8, %r3;", lambda y, w, z: 0 if skip(w) else u32(z + ev(y)))
add("select 1 or 0, then subtract 33", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r8, 1, 0, %p1;\n\tsub.s32 %r9, %r8, 33;", lambda y, w, z: 0 if skip(w) else u32(ev(y) - 33))
add("select 1 or 0, stored as it is", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r9, 1, 0, %p1;", lambda y, w, z: 0 if skip(w) else ev(y))
add("select 1 or 0, then or 32", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r8, 1, 0, %p1;\n\tor.b32 %r9, %r8, 32;", lambda y, w, z: 0 if skip(w) else ev(y) | 32)
add("select 1 or 0, then xor 33", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r8, 1, 0, %p1;\n\txor.b32 %r9, %r8, 33;", lambda y, w, z: 0 if skip(w) else ev(y) ^ 33)
add("select 1 or 0, then shift left by 5", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r8, 1, 0, %p1;\n\tshl.b32 %r9, %r8, 5;", lambda y, w, z: 0 if skip(w) else ev(y) << 5)
add("select yields 34 or 33 directly, no add", "use of the result", f"{GUARD}\n\t{EQ}\n\tselp.b32 %r9, 34, 33, %p1;", lambda y, w, z: 0 if skip(w) else e33(y))
add("branch on the result", "use of the result", f"{GUARD}\n\t{EQ}\n\tmov.b32 %r9, 33;\n\t@!%p1 bra DONE;\n\tmov.b32 %r9, 34;", lambda y, w, z: 0 if skip(w) else e33(y))
add("result ANDed with a second .ftz compare", "use of the result",
    f"{GUARD}\n\t{EQ}\n\tsetp.le.and.ftz.f32 %p1, %r3, 0f00000000, %p1;\n\t{USE}", lambda y, w, z: 0 if skip(w) else 33 + (cmp("eq", fl(y), 0) and cmp("le", fl(z), 0)))
add("three guarded compares of y, one per bit of w", "use of the result",
    "\n\t".join(f"and.b32 %r7, %r2, {1 << i};\n\tsetp.eq.s32 %p2, %r7, 0;\n\t@%p2 bra L{i};\n\tsetp.eq.ftz.f32 %p1, %r1, 0f00000000;\n\tselp.b32 %r8, {1 << i}, 0, %p1;\n\tadd.s32 %r9, %r9, %r8;\nL{i}:" for i in range(3)),
    lambda y, w, z: sum((1 << i) for i in range(3) if w & (1 << i) and cmp("eq", fl(y), 0)))
ar = lambda f: (lambda y, w, z: 0 if skip(w) else (ANY_NAN if isnan(y) else f(fl(y))))
for name, ins, f in [("add: y + 0.0", "add.ftz.f32 %r9, %r1, 0f00000000;", lambda a: bits(val(a) + 0.0)),
                     ("sub: y - 0.0", "sub.ftz.f32 %r9, %r1, 0f00000000;", lambda a: a),
                     ("mul: y * 1.0", "mul.ftz.f32 %r9, %r1, 0f3F800000;", lambda a: a),
                     ("fma: y * 1.0 + 0.0", "fma.rn.ftz.f32 %r9, %r1, 0f3F800000, 0f00000000;", lambda a: bits(val(a) + 0.0)),
                     ("abs", "abs.ftz.f32 %r9, %r1;", lambda a: a & 0x7FFFFFFF), ("neg", "neg.ftz.f32 %r9, %r1;", lambda a: a ^ 0x80000000),
                     ("max(y, y)", "max.ftz.f32 %r9, %r1, %r1;", lambda a: a), ("min(y, y)", "min.ftz.f32 %r9, %r1, %r1;", lambda a: a),
                     ("div: y / 1.0", "div.rn.ftz.f32 %r9, %r1, 0f3F800000;", lambda a: a),
                     ("sqrt", "sqrt.rn.ftz.f32 %r9, %r1;", lambda a: ANY_NAN if a > 0x80000000 else bits(math.sqrt(val(a)))),
                     ("cvt to f64 and back", "cvt.ftz.f64.f32 %fd1, %r1;\n\tcvt.rn.f32.f64 %r9, %fd1;", lambda a: a)]:
    add(f"{name}", "other .ftz instructions inside the block (result bits)", f"{GUARD}\n\t{ins}", ar(f))
h16 = lambda y: (y & 0x8000) if (y & 0x7C00) == 0 else (y & 0xFFFF)
add("f16: y eq 0", "type", f"{GUARD}\n\tcvt.u16.u32 %h1, %r1;\n\tmov.b16 %h2, 0;\n\tsetp.eq.ftz.f16 %p1, %h1, %h2;\n\t{USE}",
    lambda y, w, z: 0 if skip(w) else 33 + ((h16(y) & 0x7FFF) == 0))
# y: zeros, subnormals (some chosen for their low 16 bits, which the f16 variant reads), FLT_MIN, 1.0, -1.0, inf, NaNs
YS = [0x00000000, 0x80000000, 0x00000001, 0x80000001, 0x007FFFFF, 0x807FFFFF, 0x00400000, 0x000003FF, 0x00008001, 0x00000400,
      0x00003C00, 0x00800000, 0x80800000, 0x3F800000, 0xBF800000, 0x7F800000, 0xFF800000, 0x7FC00000, 0xFFC00000, 0x7F800001]
# z: zero, two subnormals (5 also takes the inner guard of the nested variant), 1.0, NaN
INPUTS = [(y, w, z) for y in YS for w in (0, 7, 0xFFFFFFFF) for z in (0, 1, 5, 0x3F800000, 0x7FC00000)]
LEVELS = (0, 1, 2, 3)


def pack(inp):
    """The 16 input bytes for one case: y, w, z and a zero."""
    return struct.pack("<IIII", inp[0], inp[1], inp[2], 0)


def ptx(var, arch, ptx_version="7.8"):
    return f""".version {ptx_version}
.target {arch}
.address_size 64
.visible .entry k(.param .u64 in, .param .u64 out)
{{
	.reg .pred %p<4>;
	.reg .b16 %h<3>;
	.reg .b32 %r<10>;
	.reg .b64 %rd<3>;
	.reg .f64 %fd<3>;
	ld.param.u64 %rd1, [in];
	ld.param.u64 %rd2, [out];
	ld.global.b32 %r1, [%rd1];
	ld.global.b32 %r2, [%rd1+4];
	ld.global.b32 %r3, [%rd1+8];
	mov.b32 %r9, 0;
	{var['body']}
DONE:
	st.global.b32 [%rd2], %r9;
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
    return f"y={inp[0]:08x} w={inp[1]:x} z={inp[2]:x}"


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
           "Python under flush-to-zero rules (values are hexadecimal). Releases are grouped when their wrong results are identical on every variant at",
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
