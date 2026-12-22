#!/usr/bin/env python3
"""Run repro.ptx (or a control) on the GPU and compare against the expected result.

Builds the kernel with ptxas at -O0 to -O3 and also hands the PTX to the driver's JIT
compiler. Needs an NVIDIA driver; ptxas is only needed for the cubins (pass --ptxas, or it
is looked up in PATH and /opt/cuda/bin). Give --ptxas several times to compare releases.

usage: python3 run.py [--ptx repro.ptx] [--ptxas PATH]... [--arch sm_89] [--runs 3] [--verbose]
exit status: 0 every build correct, 1 a build gave a wrong result, 2 a build could not be
             assembled or loaded
"""
import argparse, ctypes, os, re, shutil, struct, subprocess, sys, tempfile

cuda = ctypes.CDLL("libcuda.so.1")


def ck(r, what):
    if r != 0:
        s = ctypes.c_char_p()
        cuda.cuGetErrorString(r, ctypes.byref(s))
        sys.exit(f"{what} failed: {r} {s.value.decode() if s.value else ''}")


def expected(y, w):
    # out[0] = w < 0 ? 0 : 33 + (y == 0 under flush-to-zero); a subnormal y counts as zero
    if w & 0x80000000:
        return 0
    return 34 if (y & 0x7F800000) == 0 else 33


YS = [0x00000000, 0x80000000, 0x00000001, 0x80000001, 0x007FFFFF, 0x807FFFFF,  # zeros and subnormals
      0x00800000, 0x80800000, 0x3F800000, 0x7F800000, 0xFF800000, 0x7FC00000]  # FLT_MIN, 1.0, inf, NaN
INPUTS = [(y, w) for y in YS for w in (0, 1, 0xFFFFFFFF)]


def load(image):
    mod = ctypes.c_void_p()
    if cuda.cuModuleLoadData(ctypes.byref(mod), image) != 0:
        return None
    fn = ctypes.c_void_p()
    ck(cuda.cuModuleGetFunction(ctypes.byref(fn), mod, b"k"), "cuModuleGetFunction")
    return fn


def run(fn, y, w, din, dout):
    # fill out with a marker so a skipped store is visible
    ck(cuda.cuMemcpyHtoD_v2(dout, struct.pack("<I", 0xA5A5A5A5), 4), "HtoD out")
    ck(cuda.cuMemcpyHtoD_v2(din, struct.pack("<II", y, w), 8), "HtoD in")
    a, b = ctypes.c_uint64(din.value), ctypes.c_uint64(dout.value)
    args = (ctypes.c_void_p * 2)(ctypes.addressof(a), ctypes.addressof(b))
    ck(cuda.cuLaunchKernel(fn, 1, 1, 1, 1, 1, 1, 0, None, args, None), "cuLaunchKernel")
    ck(cuda.cuCtxSynchronize(), "cuCtxSynchronize")
    buf = ctypes.create_string_buffer(4)
    ck(cuda.cuMemcpyDtoH_v2(buf, dout, 4), "DtoH")
    return struct.unpack("<I", buf.raw)[0]


def version(ptxas):
    m = re.search(r"V(\d+\.\d+\.\d+)", subprocess.run([ptxas, "--version"], capture_output=True, text=True).stdout)
    return m[1] if m else ptxas


def retarget(text, arch, ptx_version):
    return re.sub(r"(?m)^\.target \S+", ".target " + arch, re.sub(r"(?m)^\.version \S+", ".version " + ptx_version, text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ptx", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "repro.ptx"))
    ap.add_argument("--ptxas", action="append")
    ap.add_argument("--arch", default="sm_89")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--verbose", action="store_true", help="print every wrong value")
    a = ap.parse_args()
    ptxas = a.ptxas or [p for p in (shutil.which("ptxas"), "/opt/cuda/bin/ptxas") if p and os.path.exists(p)][:1]
    if not ptxas:
        print("no ptxas found: only the driver JIT will be tested (pass --ptxas PATH)")

    ck(cuda.cuInit(0), "cuInit")
    dev, ctx = ctypes.c_int(), ctypes.c_void_p()
    ck(cuda.cuDeviceGet(ctypes.byref(dev), 0), "cuDeviceGet")
    ck(cuda.cuDevicePrimaryCtxRetain(ctypes.byref(ctx), dev), "cuDevicePrimaryCtxRetain")
    ck(cuda.cuCtxSetCurrent(ctx), "cuCtxSetCurrent")
    din, dout = ctypes.c_uint64(), ctypes.c_uint64()
    cuda.cuMemAlloc_v2.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t]
    cuda.cuMemcpyHtoD_v2.argtypes = [ctypes.c_uint64, ctypes.c_char_p, ctypes.c_size_t]
    cuda.cuMemcpyDtoH_v2.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.c_size_t]
    ck(cuda.cuMemAlloc_v2(ctypes.byref(din), 16), "cuMemAlloc")
    ck(cuda.cuMemAlloc_v2(ctypes.byref(dout), 16), "cuMemAlloc")

    text = open(a.ptx).read()
    builds = []  # (name, image or None, reason)
    with tempfile.TemporaryDirectory() as tmp:
        for p in ptxas:
            for o in range(4):
                src, cubin, err = os.path.join(tmp, "k.ptx"), os.path.join(tmp, "k.cubin"), ""
                for pv in ("7.8", "8.6", "8.7"):  # the newest architectures need a newer PTX version
                    open(src, "w").write(retarget(text, a.arch, pv))
                    r = subprocess.run([p, f"-arch={a.arch}", f"-O{o}", src, "-o", cubin], capture_output=True, text=True)
                    if r.returncode == 0:
                        break
                    err = (r.stderr.strip().splitlines() or ["ptxas failed"])[0]
                builds.append((f"ptxas {version(p)} -O{o}", open(cubin, "rb").read() if r.returncode == 0 else None, err))
    builds.append(("driver JIT", retarget(text, a.arch, "7.8").encode() + b"\0", ""))

    status = 0
    for name, image, err in builds:
        fn = load(image) if image else None
        if fn is None:
            print(f"{name}: could not {'build' if image is None else 'load'}{': ' + err if err else ''}")
            status = 2
            continue
        wrong, seen = set(), {}
        for _ in range(a.runs):
            for y, w in INPUTS:
                got = run(fn, y, w, din, dout)
                if got != expected(y, w):
                    wrong.add((y, w))
                    seen.setdefault((y, w), set()).add(got)
        print(f"{name}: {len(wrong)}/{len(INPUTS)} inputs wrong over {a.runs} runs")
        if a.verbose or name == "driver JIT":
            lines = [f"    y={y:08x} w={w:08x}: got {g}, expected {expected(y, w)}" for y, w in sorted(seen) for g in sorted(seen[(y, w)])]
            shown = lines if a.verbose else lines[:2]
            print("\n".join(shown + ([f"    ... {len(lines) - len(shown)} more, see --verbose"] if len(lines) > len(shown) else [])))
        if wrong:
            status = max(status, 1)
    return status


if __name__ == "__main__":
    sys.exit(main())
