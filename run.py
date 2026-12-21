#!/usr/bin/env python3
"""Run repro.ptx on the GPU and compare against the expected result.

Builds the kernel with ptxas at -O0 to -O3 and also hands the PTX to the driver's JIT
compiler. Needs an NVIDIA driver; ptxas is only needed for the cubins (pass --ptxas, or it
is looked up in PATH and /opt/cuda/bin). Give --ptxas several times to compare releases.

usage: python3 run.py [--ptx repro.ptx] [--ptxas PATH]... [--arch sm_89] [--runs 3]
"""
import argparse, ctypes, os, re, shutil, struct, subprocess, sys, tempfile

cuda = ctypes.CDLL("libcuda.so.1")


def ck(r, what):
    if r != 0:
        s = ctypes.c_char_p()
        cuda.cuGetErrorString(r, ctypes.byref(s))
        sys.exit(f"{what} failed: {r} {s.value.decode() if s.value else ''}")


def expected(flag):
    # out[0] = abs(flag ? 2.0 : -0.0)
    return 0x40000000 if flag else 0x00000000


INPUTS = [0, 1, 2, 0x80000000, 0xFFFFFFFF, 0x3F800000]


def load(image):
    mod = ctypes.c_void_p()
    r = cuda.cuModuleLoadData(ctypes.byref(mod), image)
    if r != 0:
        return None
    fn = ctypes.c_void_p()
    ck(cuda.cuModuleGetFunction(ctypes.byref(fn), mod, b"k"), "cuModuleGetFunction")
    return fn


def run(fn, flag, din, dout):
    # fill out with a marker so a skipped store is visible
    ck(cuda.cuMemcpyHtoD_v2(dout, struct.pack("<I", 0xA5A5A5A5), 4), "HtoD out")
    ck(cuda.cuMemcpyHtoD_v2(din, struct.pack("<I", flag), 4), "HtoD in")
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ptx", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "repro.ptx"))
    ap.add_argument("--ptxas", action="append")
    ap.add_argument("--arch", default="sm_89")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--verbose", action="store_true", help="print every wrong value")
    a = ap.parse_args()
    ptxas = a.ptxas or [p for p in (shutil.which("ptxas"), "/opt/cuda/bin/ptxas") if p and os.path.exists(p)][:1]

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

    ptx = open(a.ptx, "rb").read()
    builds = []
    with tempfile.TemporaryDirectory() as tmp:
        for p in ptxas:
            for o in range(4):
                cubin = os.path.join(tmp, f"k{len(builds)}.cubin")
                r = subprocess.run([p, f"-arch={a.arch}", f"-O{o}", a.ptx, "-o", cubin], capture_output=True)
                builds.append((f"ptxas {version(p)} -O{o}", open(cubin, "rb").read() if r.returncode == 0 else None))
    builds.append(("driver JIT", ptx + b"\0"))

    bad = 0
    for name, image in builds:
        fn = load(image) if image else None
        if fn is None:
            print(f"{name}: could not build or load")
            continue
        wrong, seen = set(), {}
        for _ in range(a.runs):
            for flag in INPUTS:
                got = run(fn, flag, din, dout)
                if got != expected(flag):
                    wrong.add(flag)
                    seen.setdefault(flag, set()).add(got)
        print(f"{name}: {len(wrong)}/{len(INPUTS)} inputs wrong over {a.runs} runs")
        if a.verbose or name == "driver JIT":
            for flag in sorted(seen):
                e = expected(flag)
                for g in sorted(seen[flag]):
                    print(f"    flag={flag:#010x}: got {g:08x}, expected {e:08x}")
        if wrong and not name.endswith("-O0"):
            bad = 1
    return bad


if __name__ == "__main__":
    sys.exit(main())
