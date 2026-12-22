"""oracle: build a kernel with several ptxas releases and levels, run on the GPU, compare with the interpreter."""
import hashlib, os, re, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ptxdiff as P
import ptxsem as S

NEW, OLD = "13.5.79", "12.9.86"
CONFIGS = [(NEW, 0), (NEW, 1), (NEW, 2), (NEW, 3), (OLD, 0), (OLD, 1), (OLD, 2), (OLD, 3)]
MAX_CASES = 384
name = lambda cfg: f"{cfg[0]} -O{cfg[1]}" if cfg[1] != "" else cfg[0]


def cases_for(k, max_cases=MAX_CASES, seed=1):
    """The same cases ptxdiff.py would use for this header (a prefix of them when max_cases is smaller)."""
    sets = k.values.split()
    return P.make_cases([P.SETS[sets[min(i, len(sets) - 1)]] for i in range(k.nin)], max_cases, seed)


TIMEOUT = 20


def assemble(ptxas, text, level, out):
    """Like ptxdiff.assemble, with a short timeout: ptxas itself can hang on some inputs."""
    src = out + ".ptx"; open(src, "w").write(text)
    try: r = subprocess.run([ptxas, "-arch=sm_89", f"-O{level}", src, "-o", out], capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired: return "TIMEOUT", ""
    if r.returncode == 0: return "ok", ""
    if r.returncode < 0: return f"CRASH({-r.returncode})", ""
    msg = (r.stdout + r.stderr).strip()
    return "n/a", msg.splitlines()[0][:200] if msg else ""


def _one(text, tmp, tag, cfg):
    path = os.path.join(tmp, f"{tag}.{cfg[0]}.O{cfg[1]}.cubin")
    st, msg = assemble(P.RELEASES[cfg[0]], text, cfg[1], path)
    out = (st, open(path, "rb").read() if st == "ok" else None, msg)
    for f in (path, path + ".ptx"):
        try: os.unlink(f)
        except OSError: pass
    return out


def build(text, tmp, tag, configs=CONFIGS, pool=None):
    """Assemble with every (release, level). Returns {cfg: (status, cubin bytes or None, message)}."""
    if pool is None: return {cfg: _one(text, tmp, tag, cfg) for cfg in configs}
    return dict(zip(configs, pool.map(lambda cfg: _one(text, tmp, tag, cfg), configs)))


def code_key(cubin):
    """Hash of a cubin without the toolkit note (which records the command line): -O2 and -O3 usually match."""
    try:
        shoff = struct.unpack_from("<Q", cubin, 0x28)[0]; es, n, sx = struct.unpack_from("<HHH", cubin, 0x3A)
        secs = [struct.unpack_from("<IIQQQQ", cubin, shoff + i * es) for i in range(n)]; so = secs[sx][4]; h = hashlib.sha1()
        for nm, typ, fl, addr, off, size in secs:
            sname = cubin[so + nm:cubin.index(b"\0", so + nm)]
            if sname != b".note.nv.tkinfo" and typ != 8: h.update(sname); h.update(cubin[off:off + size])
        return h.digest()
    except Exception: return hashlib.sha1(cubin).digest()


def run_builds(gpu, k, text, cases, builds, jit=False, runs=2):
    """Run every build. Returns {cfg: status or list of output-word tuples}, plus the set of unstable cfgs."""
    res, unstable, cache = {}, set(), {}
    def go(cfg, image, opt0=False):
        key = (code_key(image) if image[:4] == b"\x7fELF" else hashlib.sha1(image).digest()) + bytes([opt0])
        if key not in cache: cache[key] = gpu.run(image, k.entry, cases, k.nin, k.nout, runs, opt0=opt0)
        st, outs = cache[key]
        if st != "ran": res[cfg] = st; return
        if any(o != outs[0] for o in outs): unstable.add(cfg)
        res[cfg] = [struct.unpack_from(f"<{k.nout}I", outs[0], i * k.nout * 4) for i in range(len(cases))]
    for cfg, (st, image, msg) in builds.items():
        if st != "ok": res[cfg] = st
        else: go(cfg, image)
    if jit:
        img = P.retarget(text, "sm_89").encode() + b"\0"
        go(("JIT", ""), img); go(("JIT-O0", ""), img, True)
    return res, unstable


def violations(exp, got):
    """Cases where a build contradicts the interpreter: list of case indexes."""
    return [i for i, (e, g) in enumerate(zip(exp, got)) if any(not S.matches(w, x) for w, x in zip(e, g))]


def judge(exp, res, ref=(NEW, 0)):
    """Compare every build with the interpreter (when exp is given) and with the reference build.
    Returns dict: viol {cfg: [case]}, raw {cfg: [case]} (differs from ref bit for bit), status {cfg: str}."""
    viol, raw, status = {}, {}, {}
    refw = res.get(ref) if isinstance(res.get(ref), list) else None
    for cfg, got in res.items():
        if not isinstance(got, list): status[cfg] = got; continue
        if exp is not None:
            v = violations(exp, got)
            if v: viol[cfg] = v
        if refw is not None and cfg != ref:
            d = [i for i in range(len(got)) if got[i] != refw[i]]
            if d: raw[cfg] = d
    return {"viol": viol, "raw": raw, "status": status}


def sass_of(text, cfg, tmp):
    path = os.path.join(tmp, "sass.cubin")
    st, msg = assemble(P.RELEASES[cfg[0]], text, cfg[1], path)
    return P.sass(path) if st == "ok" else f"({st} {msg})"
