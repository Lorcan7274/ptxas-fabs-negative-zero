#!/usr/bin/env python3
"""Compile the kernel of repro.cu with nvcc and with clang, assemble the PTX with each ptxas
at -O0 and -O3, hand it to the driver JIT, and run every build on the GPU.

A front end writes a recent `.version` into its PTX, which older ptxas releases reject. For
those the PTX is assembled again with only that line lowered, to 8.3 and then 7.8.

usage: python3 frontends.py [--arch sm_89] [--ptxas PATH]... [--clang PATH] [--clang-args "..."]
                            [--write results/frontends.md]
       default ptxas: every ~/ptxas-versions/**/ptxas, else ptxas in PATH
       default clang: the build used for this repo's results; pass --clang "" to skip it
exit status: 0 if every front end produced PTX, 2 if one failed
"""
import argparse, ctypes, glob, os, re, shlex, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FLAGS = [0, 1, 0, 7]
cuda = ctypes.CDLL("libcuda.so.1")


def ck(r, what):
    if r != 0: sys.exit(f"{what} failed: {r}")


def expected():
    # out[i], out[n+i], out[2n+i] = fabsf(s), 1/fabsf(s), copysignf(s, 1) for s = flag ? 2.0 : -0.0
    cols = [[0x40000000 if f else 0 for f in FLAGS], [0x3F000000 if f else 0x7F800000 for f in FLAGS], [0x40000000 if f else 0 for f in FLAGS]]
    return [w for c in cols for w in c]


def run(image, entry, din, dout):
    mod, fn = ctypes.c_void_p(), ctypes.c_void_p()
    if cuda.cuModuleLoadData(ctypes.byref(mod), image) != 0: return None
    ck(cuda.cuModuleGetFunction(ctypes.byref(fn), mod, entry.encode()), "function")
    n = len(FLAGS)
    ck(cuda.cuMemcpyHtoD_v2(din, struct.pack(f"<{n}i", *FLAGS), 4 * n), "HtoD")
    ck(cuda.cuMemcpyHtoD_v2(dout, struct.pack(f"<{3 * n}I", *[0x40E00000] * (3 * n)), 12 * n), "HtoD")
    a, b, c = ctypes.c_uint64(din.value), ctypes.c_uint64(dout.value), ctypes.c_int(n)
    args = (ctypes.c_void_p * 3)(ctypes.addressof(a), ctypes.addressof(b), ctypes.addressof(c))
    ck(cuda.cuLaunchKernel(fn, 1, 1, 1, 32, 1, 1, 0, None, args, None), "launch"); ck(cuda.cuCtxSynchronize(), "sync")
    buf = ctypes.create_string_buffer(12 * n); ck(cuda.cuMemcpyDtoH_v2(buf, dout, 12 * n), "DtoH")
    got = list(struct.unpack(f"<{3 * n}I", buf.raw)); cuda.cuModuleUnload(mod)
    return sum(g != e for g, e in zip(got, expected()))


def version(p):
    m = re.search(r"V(\d+\.\d+\.\d+)", subprocess.run([p, "--version"], capture_output=True, text=True).stdout)
    return m[1] if m else p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", default="sm_89"); ap.add_argument("--write"); ap.add_argument("--ptxas", action="append")
    ap.add_argument("--clang", default=os.path.expanduser("~/nvptx-fpclass-scratch/bin/clang.old"))
    ap.add_argument("--clang-args", default="--target=x86_64-unknown-linux-gnu -resource-dir " + os.path.expanduser("~/nvptx-fpclass-scratch/build/lib/clang/24") + " --cuda-path=/opt/cuda -Wno-unknown-cuda-version")
    a = ap.parse_args()
    cuda.cuMemAlloc_v2.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t]
    cuda.cuMemcpyHtoD_v2.argtypes = [ctypes.c_uint64, ctypes.c_char_p, ctypes.c_size_t]
    cuda.cuMemcpyDtoH_v2.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.c_size_t]
    ck(cuda.cuInit(0), "cuInit"); dev, ctx = ctypes.c_int(), ctypes.c_void_p()
    ck(cuda.cuDeviceGet(ctypes.byref(dev), 0), "device"); ck(cuda.cuDevicePrimaryCtxRetain(ctypes.byref(ctx), dev), "context"); ck(cuda.cuCtxSetCurrent(ctx), "context")
    din, dout = ctypes.c_uint64(), ctypes.c_uint64()
    ck(cuda.cuMemAlloc_v2(ctypes.byref(din), 64), "alloc"); ck(cuda.cuMemAlloc_v2(ctypes.byref(dout), 256), "alloc")
    ptxas = a.ptxas or sorted(glob.glob(os.path.expanduser("~/ptxas-versions/*/nvidia/*/bin/ptxas"))) or [shutil.which("ptxas")]
    ptxas = [p for p in ptxas if p]
    if not ptxas: sys.exit("no ptxas found: pass --ptxas PATH")
    ptxas = sorted({version(p): p for p in ptxas}.items(), key=lambda kv: [int(x) for x in kv[0].split(".")]); status = 0
    src = os.path.join(HERE, "repro.cu"); out = ["# Front ends\n", f"The kernel of `repro.cu` compiled to PTX by each front end, then assembled and run on the GPU (`{a.arch}`).",
                                                 f"Each ptxas cell is the number of wrong values out of {3 * len(FLAGS)} at -O0 / -O3; n/a means that ptxas rejects the PTX.",
                                                 "A cell marked * used the PTX with its `.version` line lowered, because that release rejects the version the",
                                                 "front end wrote. Nothing else in the PTX was changed.\n"]
    with tempfile.TemporaryDirectory() as tmp:
        fe = []
        for o in ("", "-O0", "-O3"):
            p = os.path.join(tmp, f"nvcc{o}.ptx")
            r = subprocess.run(["nvcc", *o.split(), f"-arch={a.arch}", "-ptx", src, "-o", p], capture_output=True, text=True)
            if r.returncode == 0: fe.append((f"nvcc {version('nvcc')} {o or '(default)'}", p))
            else: out.append(f"nvcc {o} failed: {(r.stderr.strip().splitlines() or [''])[-1]}\n"); status = 2
        if a.clang and not os.path.exists(a.clang): out.append(f"clang not found at {a.clang}; its rows are missing.\n"); status = 2
        if a.clang and os.path.exists(a.clang):
            for o in ("-O0", "-O1", "-O2", "-O3"):
                p = os.path.join(tmp, f"clang{o}.ptx")
                r = subprocess.run([a.clang, *shlex.split(a.clang_args), "-x", "cuda", "--cuda-device-only", f"--cuda-gpu-arch={a.arch}", "-S", o, src, "-o", p], capture_output=True, text=True)
                if r.returncode == 0: fe.append((f"clang {o}", p))
                else: out.append(f"clang {o} failed: {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ''}\n"); status = 2
        out.append("| front end | pattern in the PTX | " + " | ".join(f"ptxas {v}" for v, _ in ptxas) + " | driver JIT |"); out.append("|---|---|" + "---|" * (len(ptxas) + 1))
        for name, p in fe:
            t = open(p).read(); entry = re.search(r"\.entry (\w+)", t)[1]
            pat = "; ".join(sorted(set(re.sub(r"\s+", " ", m).strip() for m in re.findall(r"(?:selp\.f32|abs\.f32|copysign\.f32|and\.b32)\s[^;]*", t))))
            lows = [t] + [re.sub(r"(?m)^\.version \S+", ".version " + pv, t) for pv in ("8.3", "7.8")]; cells = []
            for v, px in ptxas:
                r2 = []
                for lvl in (0, 3):
                    c = os.path.join(tmp, "a.cubin"); ok = False
                    for k, text in enumerate(lows):  # as emitted, then with .version lowered for older ptxas
                        q = os.path.join(tmp, "a.ptx"); open(q, "w").write(text)
                        if subprocess.run([px, f"-arch={a.arch}", f"-O{lvl}", q, "-o", c], capture_output=True).returncode == 0: ok = True; break
                    if not ok: r2.append("n/a"); continue
                    w = run(open(c, "rb").read(), entry, din, dout); r2.append("n/a" if w is None else str(w) + ("*" if k else ""))
                cells.append(f"{r2[0]} / {r2[1]}")
            j = run(t.encode() + b"\0", entry, din, dout)
            out.append(f"| {name} | `{pat}` | " + " | ".join(cells) + f" | {'n/a' if j is None else j} |")
    text = "\n".join(out) + "\n"; print(text)
    if a.write: open(a.write, "w").write(text)
    return status


if __name__ == "__main__":
    sys.exit(main())
