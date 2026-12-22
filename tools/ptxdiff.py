#!/usr/bin/env python3
"""ptxdiff: build PTX kernels with many ptxas releases and levels, run them on the GPU, compare.

Each PTX file must define  .visible .entry NAME(.param .u64 in, .param .u64 out)  (any NAME).
The kernel reads `in` words (32 bits each) from [in] and writes `out` words to [out].
Optional header comments in the PTX file:
    // words: in=3 out=1          (default in=2 out=1)
    // values: floats flags ints  (value set per input word; the last one repeats; default floats)
Value sets: floats (32 patterns: zeros, subnormals, normals, inf, NaNs), ints, flags, all.
Cases are the full product of the sets, or a seeded random sample when that exceeds --max-cases.

The reference is --ref REF.ptx built at -O0 by the newest ptxas if given, else the file
itself built at -O0 by the newest ptxas. Every other build is compared with it:
ptxas -O0..-O3 for each release, the driver JIT, and the driver JIT at optimization level 0.

Cells: ok | N (cases that differ) | N* (differs and changes from run to run) | n/a (did not
assemble or load) | CRASH(sig) | TIMEOUT | FAULT (the kernel crashed on the GPU).

usage: ptxdiff.py FILE.ptx... [--all | --ptxas VERSION_OR_PATH ...] [--levels 0,1,2,3] [--no-jit]
                  [--ref REF.ptx] [--inputs CASES.txt] [--max-cases 2000] [--seed 1] [--runs 2]
                  [--nan-loose] [--arch sm_89] [--show 4] [--json OUT.json] [--sass VERSION:LEVEL ...]
default releases: 12.1.105 12.6.85 12.9.86 13.5.79 (--all: every release under ~/ptxas-versions/<version>/nvidia/cuda_nvcc/bin/ptxas);
                  with no such folders, the ptxas in PATH
--nan-loose treats any two NaN bit patterns as equal: use it only when the outputs are floats
exit status: 0 no differences, 1 differences, 2 a build was missing/crashed, 3 usage error
"""
import argparse, concurrent.futures, ctypes, glob, itertools, json, os, random, re, struct, subprocess, sys, tempfile

HOME = os.path.expanduser("~")
RELEASES = {p.split("/ptxas-versions/")[1].split("/")[0]: p for p in glob.glob(HOME + "/ptxas-versions/*/nvidia/*/bin/ptxas")}
QUICK = ["12.1.105", "12.6.85", "12.9.86", "13.5.79"]
if not RELEASES:   # no release folders: use the ptxas in PATH
    import shutil
    if shutil.which("ptxas"): RELEASES, QUICK = {"PATH": shutil.which("ptxas")}, ["PATH"]
NVDISASM = [__import__("shutil").which("nvdisasm") or "/opt/cuda/bin/nvdisasm", HOME + "/ptxas-versions/nvdisasm-12.9.88/cuda_nvdisasm-linux-x86_64-12.9.88-archive/bin/nvdisasm"]
vkey = lambda v: [int(x) for x in v.split(".")] if v[0].isdigit() else [0]

FLOATS = [0x00000000, 0x80000000, 0x00000001, 0x80000001, 0x007FFFFF, 0x807FFFFF, 0x00800000, 0x80800000,
          0x3F000000, 0xBF000000, 0x3F800000, 0xBF800000, 0x40000000, 0xC0000000, 0x40490FDB, 0xC0490FDB,
          0x42280000, 0x4B800000, 0xCB800000, 0x4F000000, 0xCF000000, 0x7F7FFFFF, 0xFF7FFFFF, 0x7F800000,
          0xFF800000, 0x7FC00000, 0xFFC00000, 0x7F800001, 0xFF800001, 0x7FFFFFFF, 0x12345678, 0xDEADBEEF]
INTS = [0, 1, 2, 3, 5, 7, 31, 32, 33, 255, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFE, 0xFFFFFFFF]
FLAGS = [0, 1, 2, 7, 0x80000000, 0xFFFFFFFF]
SETS = {"floats": FLOATS, "ints": INTS, "flags": FLAGS, "all": FLOATS + [v for v in INTS if v not in FLOATS]}
MARK = 0xA5A5A5A5
isnan = lambda w: (w & 0x7FFFFFFF) > 0x7F800000


class Gpu:
    def __init__(self):
        c = self.c = ctypes.CDLL("libcuda.so.1")
        c.cuMemAlloc_v2.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t]
        c.cuMemFree_v2.argtypes = [ctypes.c_uint64]
        c.cuMemcpyHtoD_v2.argtypes = [ctypes.c_uint64, ctypes.c_char_p, ctypes.c_size_t]
        c.cuMemcpyDtoH_v2.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.c_size_t]
        self.ck(c.cuInit(0), "cuInit")
        self.dev = ctypes.c_int(); self.ck(c.cuDeviceGet(ctypes.byref(self.dev), 0), "cuDeviceGet")
        self.ctx = None; self.nbytes = (0, 0)

    def ck(self, r, what):
        if r != 0: sys.exit(f"{what} failed: CUDA error {r}")

    def open(self, nin, nout):
        c = self.c
        self.ctx = ctypes.c_void_p()
        self.ck(c.cuDevicePrimaryCtxRetain(ctypes.byref(self.ctx), self.dev), "context"); self.ck(c.cuCtxSetCurrent(self.ctx), "context")
        self.din, self.dout = ctypes.c_uint64(), ctypes.c_uint64(); self.nbytes = (nin, nout)
        self.ck(c.cuMemAlloc_v2(ctypes.byref(self.din), max(nin, 16)), "alloc"); self.ck(c.cuMemAlloc_v2(ctypes.byref(self.dout), max(nout, 16)), "alloc")

    def reset(self):
        # a kernel that faulted leaves the context unusable: reset the primary context and allocate again
        c = self.c
        c.cuDevicePrimaryCtxRelease_v2(self.dev); c.cuDevicePrimaryCtxReset_v2(self.dev)
        self.open(*self.nbytes)

    def run(self, image, entry, cases, nin, nout, runs, opt0=False):
        """Returns ('n/a'|'FAULT', None) or ('ran', [bytes per run])."""
        c = self.c
        if self.nbytes != (len(cases) * nin * 4, len(cases) * nout * 4):
            if self.ctx is not None: c.cuMemFree_v2(self.din); c.cuMemFree_v2(self.dout)
            if self.ctx is None: self.open(len(cases) * nin * 4, len(cases) * nout * 4)
            else:
                self.nbytes = (len(cases) * nin * 4, len(cases) * nout * 4)
                self.ck(c.cuMemAlloc_v2(ctypes.byref(self.din), max(self.nbytes[0], 16)), "alloc"); self.ck(c.cuMemAlloc_v2(ctypes.byref(self.dout), max(self.nbytes[1], 16)), "alloc")
        mod, fn = ctypes.c_void_p(), ctypes.c_void_p()
        if opt0:
            opts = (ctypes.c_int * 1)(7); vals = (ctypes.c_void_p * 1)(0)   # CU_JIT_OPTIMIZATION_LEVEL = 0
            r = c.cuModuleLoadDataEx(ctypes.byref(mod), image, 1, opts, vals)
        else:
            r = c.cuModuleLoadData(ctypes.byref(mod), image)
        if r != 0: return "n/a", None
        if c.cuModuleGetFunction(ctypes.byref(fn), mod, entry.encode()) != 0:
            c.cuModuleUnload(mod); return "n/a", None
        inbuf = b"".join(struct.pack(f"<{nin}I", *cs) for cs in cases)
        outs = []
        for _ in range(runs):
            self.ck(c.cuMemcpyHtoD_v2(self.dout, struct.pack("<I", MARK) * (len(cases) * nout), self.nbytes[1]), "HtoD")
            self.ck(c.cuMemcpyHtoD_v2(self.din, inbuf, self.nbytes[0]), "HtoD")
            r = 0
            for i in range(len(cases)):
                a, b = ctypes.c_uint64(self.din.value + i * nin * 4), ctypes.c_uint64(self.dout.value + i * nout * 4)
                args = (ctypes.c_void_p * 2)(ctypes.addressof(a), ctypes.addressof(b))
                r = c.cuLaunchKernel(fn, 1, 1, 1, 1, 1, 1, 0, None, args, None)
                if r != 0: break
            r = r or c.cuCtxSynchronize()
            if r != 0:
                self.reset(); return "FAULT", None
            buf = ctypes.create_string_buffer(self.nbytes[1]); self.ck(c.cuMemcpyDtoH_v2(buf, self.dout, self.nbytes[1]), "DtoH")
            outs.append(buf.raw)
        c.cuModuleUnload(mod)
        return "ran", outs


def header(text):
    nin, nout, sets = 2, 1, ["floats"]
    m = re.search(r"//\s*words:\s*in=(\d+)\s+out=(\d+)", text)
    if m: nin, nout = int(m[1]), int(m[2])
    m = re.search(r"//\s*values:\s*([a-z ]+)", text)
    if m: sets = m[1].split()
    for s in sets:
        if s not in SETS: sys.exit(f"unknown value set '{s}' (have: {' '.join(SETS)})")
    m = re.search(r"\.entry\s+(\w+)\s*\(", text)
    if not m: sys.exit("no .entry found")
    return nin, nout, [SETS[sets[min(i, len(sets) - 1)]] for i in range(nin)], m[1]


def make_cases(sets, max_cases, seed):
    total = 1
    for s in sets: total *= len(s)
    if total <= max_cases: return list(itertools.product(*sets))
    rng = random.Random(seed); seen = {}
    for v in sets[0]: seen[tuple(v if v in s else s[0] for s in sets)] = 1     # every word the same value
    while len(seen) < max_cases: seen[tuple(rng.choice(s) for s in sets)] = 1
    return list(seen)


def retarget(text, arch, version=None):
    text = re.sub(r"^\.target\s+\S+", f".target {arch}", text, count=1, flags=re.M)
    if version: text = re.sub(r"^\.version\s+\S+", f".version {version}", text, count=1, flags=re.M)
    return text


def assemble(ptxas, text, arch, level, out):
    """Returns (status, message). status: 'ok', 'n/a', 'CRASH(n)', 'TIMEOUT'."""
    first, crashed = "", ""
    for ver in (None, "8.7", "8.6", "8.3", "7.8"):
        src = out + ".ptx"; open(src, "w").write(retarget(text, arch, ver))
        try: r = subprocess.run([ptxas, f"-arch={arch}", f"-O{level}", src, "-o", out], capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired: return "TIMEOUT", ""
        if r.returncode == 0: return "ok", ""
        msg = (r.stdout + r.stderr).strip()
        if r.returncode < 0:
            # old releases can crash on a .version newer than they know: only call it a crash if the as-written version is accepted elsewhere
            crashed = crashed or f"CRASH({-r.returncode})"
            if ver is None and not re.search(r"^\.version\s+(8\.[3-9]|9|1\d)", text, flags=re.M): return crashed, ""
            continue
        first = first or (msg.splitlines()[0][:200] if msg else "")
        if "version" not in msg.lower(): break
    return (crashed, "also crashed with every older .version") if crashed and not first else ("n/a", first)


def sass(cubin):
    for nd in NVDISASM:
        r = subprocess.run([nd, "-c", cubin], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return "\n".join(l.strip() for l in r.stdout.splitlines() if re.search(r"/\*[0-9a-f]{4}\*/", l) and "NOP;" not in l)
    return "(nvdisasm could not read the cubin)"


def same(a, b, loose):
    if a == b: return True
    if not loose: return False
    return all(x == y or (isnan(x) and isnan(y)) for x, y in zip(a, b))


def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument("files", nargs="+"); ap.add_argument("--all", action="store_true"); ap.add_argument("--ptxas", action="append")
    ap.add_argument("--levels", default="0,1,2,3"); ap.add_argument("--no-jit", action="store_true"); ap.add_argument("--ref")
    ap.add_argument("--inputs"); ap.add_argument("--max-cases", type=int, default=2000); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--runs", type=int, default=2); ap.add_argument("--nan-loose", action="store_true"); ap.add_argument("--arch", default="sm_89")
    ap.add_argument("--show", type=int, default=4); ap.add_argument("--json"); ap.add_argument("--sass", action="append", default=[])
    a = ap.parse_args()
    rel = {}
    for v in (sorted(RELEASES, key=vkey) if a.all else (a.ptxas or QUICK)):
        if v in RELEASES: rel[v] = RELEASES[v]
        elif os.path.exists(v):
            m = re.search(r"V(\d+\.\d+\.\d+)", subprocess.run([v, "--version"], capture_output=True, text=True).stdout); rel[m[1] if m else v] = v
        else: sys.exit(f"unknown ptxas '{v}' (have: {' '.join(sorted(RELEASES, key=vkey))})")
    vers = sorted(rel, key=vkey); newest = vers[-1]; levels = [int(x) for x in a.levels.split(",")]
    gpu = Gpu(); status = 0; dump = {}
    with tempfile.TemporaryDirectory() as tmp:
        for path in a.files:
            text = open(path).read(); nin, nout, sets, entry = header(text)
            if a.inputs:
                cases = [tuple(int(w, 16) for w in l.split()) for l in open(a.inputs) if l.strip() and not l.startswith("#")]
                if any(len(cs) != nin for cs in cases): sys.exit(f"{a.inputs}: every line needs {nin} hex words")
            else: cases = make_cases(sets, a.max_cases, a.seed)
            jobs = {(v, o): os.path.join(tmp, f"{v}.O{o}.cubin") for v in vers for o in levels}
            if (newest, 0) not in jobs: jobs[(newest, 0)] = os.path.join(tmp, f"{newest}.O0.cubin")
            with concurrent.futures.ThreadPoolExecutor(8) as ex:
                built = dict(zip(jobs, ex.map(lambda k: assemble(rel[k[0]], text, a.arch, k[1], jobs[k]), jobs)))
            cell, res, notes = {}, {}, []
            def record(key, st, outs):
                if st != "ran": cell[key] = st; return
                res[key] = outs
            for k, (st, msg) in built.items():
                if st != "ok":
                    cell[k] = st
                    if msg: notes.append(f"{k[0]} -O{k[1]}: {msg}")
                    continue
                record(k, *gpu.run(open(jobs[k], "rb").read(), entry, cases, nin, nout, a.runs))
            if not a.no_jit:
                img = retarget(text, a.arch).encode() + b"\0"
                record(("JIT", ""), *gpu.run(img, entry, cases, nin, nout, a.runs))
                record(("JIT-O0", ""), *gpu.run(img, entry, cases, nin, nout, a.runs, opt0=True))
            # reference
            if a.ref:
                rtext = open(a.ref).read(); rin, rout, _, rentry = header(rtext)
                if (rin, rout) != (nin, nout): sys.exit(f"{a.ref}: words differ from {path}")
                rc = os.path.join(tmp, "ref.cubin"); st, msg = assemble(rel[newest], rtext, a.arch, 0, rc)
                if st != "ok": sys.exit(f"reference did not assemble: {st} {msg}")
                st, outs = gpu.run(open(rc, "rb").read(), rentry, cases, nin, nout, a.runs)
                if st != "ran": sys.exit(f"reference did not run: {st}")
                ref, refname = outs[0], f"{a.ref} built by {newest} -O0"
                if outs[0] != outs[-1]: notes.append("WARNING: the reference changes from run to run")
            else:
                if (newest, 0) not in res: sys.exit(f"{path}: the reference build ({newest} -O0) did not run: {cell.get((newest, 0))} {' | '.join(notes)}")
                ref, refname = res[(newest, 0)][0], f"{newest} -O0"
            words = lambda raw, i: struct.unpack(f"<{nout}I", raw[i * nout * 4:(i + 1) * nout * 4])
            refw = [words(ref, i) for i in range(len(cases))]
            diffs = {}
            for k, outs in res.items():
                bad = [i for i in range(len(cases)) if any(not same(words(o, i), refw[i], a.nan_loose) for o in outs)]
                unstable = any(o != outs[0] for o in outs)
                cell[k] = "ok" if not bad else f"{len(bad)}{'*' if unstable else ''}"
                if bad: diffs[k] = (bad, outs[0])
            print(f"== {path}  (entry {entry}, in={nin} out={nout}, {len(cases)} cases, {a.arch}, reference: {refname})")
            print(f"{'ptxas':<10}" + "".join(f"{'-O%d' % o:<11}" for o in levels))
            for v in vers: print(f"{v:<10}" + "".join(f"{cell.get((v, o), '?'):<11}" for o in levels))
            if not a.no_jit: print(f"driver JIT: {cell.get(('JIT', ''), '?')}    driver JIT at optimization level 0: {cell.get(('JIT-O0', ''), '?')}")
            for n in notes[:6]: print("note:", n)
            shown = set()
            for k, (bad, out0) in diffs.items():
                sig = (tuple(bad), out0)
                if sig in shown or a.show == 0: continue
                shown.add(sig)
                print(f"differences first seen in {k[0]} {('-O%d' % k[1]) if k[1] != '' else ''} ({len(bad)} cases):")
                for i in bad[:a.show]:
                    print("   in=[" + " ".join(f"{w:08x}" for w in cases[i]) + "] want=[" + " ".join(f"{w:08x}" for w in refw[i]) + "] got=[" + " ".join(f"{w:08x}" for w in words(out0, i)) + "]")
            for spec in a.sass:
                v, o = spec.split(":"); o = int(o); cub = os.path.join(tmp, f"sass.{v}.O{o}.cubin")
                if v not in RELEASES and v not in rel: sys.exit(f"--sass: unknown release {v}")
                st, msg = assemble(rel.get(v) or RELEASES[v], text, a.arch, o, cub)
                print(f"-- SASS {v} -O{o}: " + (st if st != "ok" else "")); print(sass(cub) if st == "ok" else msg)
            if diffs: status = max(status, 1)
            if any(c != "ok" and not c[0].isdigit() for c in cell.values()): status = max(status, 2)
            dump[path] = {"cases": len(cases), "reference": refname, "cells": {f"{k[0]} {('-O%d' % k[1]) if k[1] != '' else ''}".strip(): c for k, c in cell.items()},
                          "diffs": {f"{k[0]} {('-O%d' % k[1]) if k[1] != '' else ''}".strip(): [{"in": ["%08x" % w for w in cases[i]], "want": ["%08x" % w for w in refw[i]], "got": ["%08x" % w for w in words(o0, i)]} for i in bad[:50]] for k, (bad, o0) in diffs.items()}}
            print()
    if a.json: json.dump(dump, open(a.json, "w"), indent=1)
    return status


if __name__ == "__main__":
    sys.exit(main())
