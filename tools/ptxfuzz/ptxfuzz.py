#!/usr/bin/env python3
"""ptxfuzz: fuzz NVIDIA ptxas for miscompiles and report only new, reduced findings.

usage:
  ptxfuzz.py --minutes 30 --seed 1 [--generator ptx|llvm|mutate|all] [--out DIR] [--jobs 7]
  ptxfuzz.py --replay FILE.ptx        judge one kernel: every build against the interpreter
  ptxfuzz.py --triage FILE.ptx        classify and reduce one kernel, print the result

Each kernel is built by ptxas 13.5.79 and 12.9.86 at -O0..-O3 (one in eight also through the driver
JIT), run on the GPU over a grid of special values and compared with an exact interpreter (ptxsem.py).
A build that contradicts the interpreter is triaged (triage.py): known bug, or NEW and reduced.
Output in DIR (default: this folder): log.csv (every kernel), STATUS.md, findings/<bucket>/.
The run is reproducible from --seed, can be interrupted at any time and continues where log.csv ends.
"""
import argparse, collections, csv, json, multiprocessing, os, random, re, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oracle as O, ptxsem as S

MIX = ["ptx", "ptx", "llvm", "mutate"]            # --generator all
REDUCE_PER_KNOWN = 3                              # reduce this many examples of each known bucket, then only count
EXAMPLES = 5
LOG_COLS = ["utc", "elapsed_s", "seed", "generator", "idx", "verdict", "bucket", "cases", "wrong_builds", "detail"]


def generators():
    """name -> function(rng, opts) returning a ptxsem.Kernel or PTX text. Add new generators here."""
    import ptxgen, llgen, mutate
    return {"ptx": ptxgen.gen, "llvm": llgen.gen, "mutate": mutate.gen}


def static_check(builds, tmp):
    """Third oracle, no GPU: SASS that reads a register nothing wrote (../sasscheck.py). Returns a one-line description or "" when clean or when the checker is missing."""
    try:
        sys.path.insert(0, os.path.dirname(HERE))
        import sasscheck
    except Exception: return ""
    for cfg in ((O.NEW, 3), (O.OLD, 3)):
        st, image, _ = builds.get(cfg, ("", None, ""))
        if st != "ok": continue
        path = os.path.join(tmp, "static.cubin"); open(path, "wb").write(image)
        try: r = sasscheck.check_cubin(path)
        except Exception: continue
        if r.status == "unwritten": return f"{O.name(cfg)}: {r}"
    return ""


def work(job):
    """Runs in a worker process: generate one kernel, interpret it, assemble it with every ptxas."""
    seed, gname, idx, opts = job
    out = {"idx": idx, "gen": gname, "text": None, "exp": None, "err": "", "builds": {}, "cases": None}
    tmp = tempfile.mkdtemp(prefix="ptxfuzz-w-")
    try:
        rng = random.Random(f"{seed}/{gname}/{idx}")
        got = generators()[gname](rng, opts)
        text = got if isinstance(got, str) else got.text()
        out["text"] = text
        try:
            k = got if not isinstance(got, str) else S.Kernel(text)
            out["cases"] = O.cases_for(k, opts.get("max_cases", O.MAX_CASES)); out["exp"] = S.expected(k, out["cases"])
        except S.Invalid as e: out["err"] = f"invalid: {e}"; return out
        except S.Unsupported as e: out["err"] = f"unsupported: {e}"
        out["builds"] = O.build(text, tmp, "k")
        if idx % opts.get("static_every", 4) == 0: out["static"] = static_check(out["builds"], tmp)
    except Exception as e:
        out["err"] = f"generator: {type(e).__name__}: {e}"
    finally: shutil.rmtree(tmp, ignore_errors=True)
    return out


class Meta:
    """Header facts for a kernel the interpreter cannot parse."""
    def __init__(self, text): self.nin, self.nout, _, self.entry = O.P.header(text); m = re.search(r"//\s*values:\s*([a-z ]+)", text); self.values = m[1].strip() if m else "floats"


def opsig(k):
    ops = set()
    for it in k.items:
        if isinstance(it, S.Label): continue
        if it.base in ("ld", "st", "ret", "mov"): continue
        ops.add(it.base)
        if ".ftz" in it.op: ops.add("ftz")
        if it.guard and it.base != "bra": ops.add("guarded")
    return "+".join(sorted(ops)) or "none"


class Fuzzer:
    def __init__(self, a):
        import triage
        self.T = triage; self.a = a; self.out = a.out
        os.makedirs(os.path.join(self.out, "findings"), exist_ok=True); os.makedirs(os.path.join(self.out, "run"), exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="ptxfuzz-")
        self.t0 = time.time(); self.n = 0; self.counts = collections.Counter(); self.buckets = collections.Counter()
        self.first = {}; self.triage_s = 0.0
        self.logpath = os.path.join(self.out, "log.csv")
        new = not os.path.exists(self.logpath)
        self.logf = open(self.logpath, "a", newline=""); self.log = csv.writer(self.logf)
        if new: self.log.writerow(LOG_COLS); self.logf.flush()
        self.gpu = None; self.skip_reduce = None; self.cur = ""

    def start_gpu(self):
        self.gpu = O.P.Gpu(); self.ev = self.T.Eval(self.gpu, self.tmp, self.a.max_cases)
        O.TIMEOUT = 5          # in this process ptxas only runs for triage and reduction: do not wait long for a hang

    def phase(self, what):
        with open(os.path.join(self.out, "run", "phase"), "w") as f: f.write(what)

    def beat(self, what):
        with open(os.path.join(self.out, "run", "heartbeat"), "w") as f: f.write(what)

    def record(self, r, verdict, bucket="", cases=0, wrong="", detail=""):
        self.n += 1; self.counts[verdict] += 1
        if bucket:
            self.buckets[bucket] += 1; self.first.setdefault(bucket, (r["idx"], r["gen"], round(time.time() - self.t0, 1)))
        self.log.writerow([time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), f"{time.time() - self.t0:.1f}", self.a.seed, r["gen"], r["idx"], verdict, bucket, cases, wrong, detail[:300]])
        self.logf.flush()

    # ---- one kernel
    def handle(self, r):
        self.cur = f"{r['gen']} {r['idx']}"; self.beat(self.cur); self.phase("")
        if r["text"]: open(os.path.join(self.out, "run", "current.ptx"), "w").write(r["text"])     # for the supervisor, if this kernel kills us
        if r["text"] is None or r["err"].startswith(("generator", "invalid")): return self.record(r, "gen-error", detail=r["err"])
        text = r["text"]; st = {c: b[0] for c, b in r["builds"].items()}
        bad = {c: s for c, s in st.items() if s != "ok"}
        if bad:
            if all(s == "n/a" for s in st.values()): return self.record(r, "nobuild", detail=next(iter(r["builds"].values()))[2])
            kind = "PTXAS-CRASH" if any(s.startswith("CRASH") for s in bad.values()) else "PTXAS-TIMEOUT" if "TIMEOUT" in bad.values() else "PTXAS-REJECTS-SOME"
            info = {"status": {O.name(c): s for c, s in bad.items()}, "messages": sorted({b[2] for b in r["builds"].values() if b[2]})}
            kmin = None
            if kind != "PTXAS-REJECTS-SOME":
                try: kind, kmin = self.triage_crash(S.Kernel(text), kind, next(iter(bad)), info)
                except Exception as e: info["triage_error"] = f"{type(e).__name__}: {e}"
            self.save(kind, text, r, info)
            if kmin is not None:
                d = os.path.join(self.out, "findings", kind)
                if not os.path.exists(os.path.join(d, "repro.ptx")):
                    open(os.path.join(d, "repro.ptx"), "w").write(kmin.text())
                    open(os.path.join(d, "cmd.txt"), "w").write(f"{O.P.RELEASES[O.NEW]} -arch=sm_89 -O3 {os.path.join(d, 'repro.ptx')} -o /dev/null\n")
            return self.record(r, "ptxas-failed", kind, wrong=" ".join(O.name(c) for c in bad), detail=str(sorted(set(bad.values()))))
        if r["exp"] is None:
            # not modelled: plain differential test against -O0, NaN payloads ignored
            k = Meta(text); cases = O.cases_for(k, self.a.max_cases)
            res, unstable = O.run_builds(self.gpu, k, text, cases, r["builds"], jit=r["idx"] % 8 == 0)
            ref = res[(O.NEW, 0)]; diff = {}
            for cfg, got in res.items():
                if not isinstance(got, list) or not isinstance(ref, list): diff[cfg] = [0]; continue
                d = [i for i in range(len(cases)) if not O.P.same(got[i], ref[i], True)]
                if d: diff[cfg] = d
            if not diff: return self.record(r, "ok-unmodelled", cases=len(cases), detail=r["err"])
            self.save("UNMODELLED-differs-from-O0", text, r, {"why_unmodelled": r["err"], "differs": {O.name(c): len(v) for c, v in diff.items()}})
            return self.record(r, "diff-unmodelled", "UNMODELLED-differs-from-O0", len(cases), " ".join(O.name(c) for c in diff), r["err"])
        k = S.Kernel(text); cases = r["cases"]
        res, unstable = O.run_builds(self.gpu, k, text, cases, r["builds"], jit=r["idx"] % 8 == 0, runs=1)
        j = O.judge(r["exp"], res)
        if j["status"]:
            self.save("GPU-FAULT", text, r, {"status": {O.name(c): s for c, s in j["status"].items()}})
            return self.record(r, "gpu-fault", "GPU-FAULT", len(cases), " ".join(O.name(c) for c in j["status"]))
        if not j["viol"] and r.get("static"):
            # the GPU results agree with the interpreter, but the SASS reads a register nothing wrote
            self.save("STATIC-unwritten-register-results-agree", text, r, {"sasscheck": r["static"]})
            return self.record(r, "static", "STATIC-unwritten-register-results-agree", len(cases), detail=r["static"])
        if not j["viol"]:
            if not j["raw"]: return self.record(r, "ok", cases=len(cases))
            payload = all(all(a == b or (S.isnan(a) and S.isnan(b)) for a, b in zip(res[c][i], res[(O.NEW, 0)][i])) for c, v in j["raw"].items() for i in v)
            return self.record(r, "permitted", "permitted-nan-payload" if payload else "permitted-unspecified", len(cases), " ".join(O.name(c) for c in j["raw"]))
        t = time.time()
        try: bucket, detail = self.triage(k, r)
        except Exception as e: bucket, detail = "TRIAGE-ERROR", f"{type(e).__name__}: {e}"; self.save(bucket, text, r, {"error": detail})
        self.triage_s += time.time() - t
        self.record(r, "hit", bucket, len(cases), " ".join(O.name(c) for c in j["viol"]), detail)

    # ---- triage, reduction, findings
    def triage_crash(self, k, kind, cfg, info):
        """ptxas crashed or hung. Known bug 3 if writing copysign as and/or makes it assemble; else reduce."""
        T = self.T
        def status(c):
            self.beat("crash triage")
            return O.build(c.text(), self.tmp, "c", [cfg])[cfg][0]
        st0 = status(k); info["reproduces"] = st0
        if st0 == "ok": return kind + "-not-reproduced", None
        if status(T.rewrite(k, "copysign")) == "ok": return "known3-copysign-" + ("ptxas-crash" if "CRASH" in kind else "ptxas-hang"), None
        if self.a.no_reduce: return kind, None
        def interesting(c):
            try: S.expected(c, O.cases_for(c, 16))
            except (S.Invalid, S.Unsupported): return False
            return status(T.rewrite(c, "copysign")) == st0
        kmin, tests = T.reduce(k, interesting, 150 if "CRASH" in kind else 25)
        info["reduce_tests"] = tests
        return kind, T.tidy(T.rewrite(kmin, "copysign"))

    def triage(self, k, r, verbose=False):
        T = self.T
        ev = self.ev(k, O.CONFIGS, jit=True)
        if ev is None or not ev["viol"]: return "FLAKY", "did not reproduce on the second run"
        bucket, info = T.classify(self.ev, k, ev)
        cfg = T.primary(ev["viol"]); kind = info["kind"]; o0 = info["o0_wrong"]
        info["unstable"] = [O.name(c) for c in ev["unstable"]]; info["sasscheck"] = r.get("static", "")
        if bucket.startswith("known56"):
            text = k.text()
            bucket = "known5-abs-of-select" if re.search(r"\b(abs|neg)(\.ftz)?\.f32", text) and kind == "zero_sign" else "known6-select-fold" if kind == "zero_sign" else bucket
        elif bucket.startswith("known4") and not any(isinstance(it, S.Ins) and (it.base == "bra" or it.guard) for it in k.items): bucket = "variant4-ftz-dropped-without-branch"
        elif bucket.startswith("known1") and "nan" not in info["tags"]: bucket = "variant1-compare-fold-without-nan-input"
        is_new = bucket == "NEW"
        want_reduce = is_new or self.buckets[bucket] < REDUCE_PER_KNOWN
        kmin = None
        if want_reduce and not self.a.no_reduce and r["idx"] != self.skip_reduce:
            fix = info.get("fix"); self.phase(f"reducing {r['idx']}")
            configs = [(O.NEW, 0)] + ([cfg] if cfg[0] != "JIT" and cfg != (O.NEW, 0) else []); jit = cfg[0].startswith("JIT")
            # reduce on a subset of the inputs: some that are wrong now, some that are right
            bad = ev["viol"][cfg]; sub = [ev["cases"][i] for i in dict.fromkeys(bad[:24] + list(range(0, len(ev["cases"]), max(1, len(ev["cases"]) // 40))))]
            def interesting(c):
                self.beat(self.cur)       # keep the kernel index, so the supervisor can log a hang and the next worker can move on
                cs = sub if c.nin == k.nin else None
                e = self.ev(T.rewrite_all(c), configs, jit=jit, cases=cs, meaning=c) if is_new else self.ev(c, configs, jit=jit, cases=cs)
                if e is None or cfg not in e["viol"]: return False
                if not o0 and (O.NEW, 0) in e["viol"]: return False
                if kind != "mixed" and T.kind_of(e, cfg)[0] != kind: return False
                if fix:
                    e3 = self.ev(T.rewrite(c, fix), configs, jit=jit, cases=cs, meaning=c)
                    if e3 is None or cfg in e3["viol"]: return False
                return True
            kmin, tests = T.reduce(k, interesting, self.a.reduce_budget)
            info["reduce_tests"] = tests
            if is_new:
                bucket = f"NEW-{kind}-{'all-levels' if o0 else 'optimized-only'}-{opsig(kmin)}"[:120]
                plain = self.ev(kmin, configs, jit=jit)
                info["plain_form_also_wrong"] = bool(plain and cfg in plain["viol"])
                if not info["plain_form_also_wrong"]: kmin = T.tidy(T.rewrite_all(kmin))
        self.save(bucket, k.text(), r, info, kmin, ev)
        if verbose: print(bucket, json.dumps(info)); print(kmin.text() if kmin else "(not reduced)")
        return bucket, f"kind={kind} tags={','.join(info['tags'])} fixed_by={','.join(info['fixed_by'])}"

    def save(self, bucket, text, r, info, kmin=None, ev=None):
        d = os.path.join(self.out, "findings", re.sub(r"[^\w.+-]", "_", bucket)); ex = os.path.join(d, "examples")
        os.makedirs(ex, exist_ok=True)
        tag = f"{r['gen']}-seed{self.a.seed}-{r['idx']}"
        if len(os.listdir(ex)) < 2 * EXAMPLES:
            open(os.path.join(ex, tag + ".ptx"), "w").write(text)
            json.dump(info, open(os.path.join(ex, tag + ".json"), "w"), indent=1, default=str)
        if kmin is None or os.path.exists(os.path.join(d, "repro.ptx")):
            if kmin is not None and len(os.listdir(ex)) <= 2 * EXAMPLES: open(os.path.join(ex, tag + ".reduced.ptx"), "w").write(kmin.text())
            return
        # the first reduced example of a bucket becomes its reproducer
        cfg = self.T.primary(ev["viol"]); e = self.ev(kmin, O.CONFIGS, jit=True)
        lines = [f"// found by ptxfuzz: generator {r['gen']}, seed {self.a.seed}, index {r['idx']}; bucket {bucket}",
                 "// expected values below are from the interpreter (ptxsem.py), not from ptxas -O0"]
        table = [f"bucket: {bucket}", f"found: generator {r['gen']} seed {self.a.seed} index {r['idx']}", ""]
        if e:
            h = lambda ws: " ".join(("%08x" % w) if w >= 0 else ("anyNaN" if w == S.ANY else "unspec") for w in ws)
            table.append(f"cases that contradict the interpreter, of {len(e['cases'])}:")
            for c in list(O.CONFIGS) + [("JIT", ""), ("JIT-O0", "")]:
                table.append(f"  {O.name(c):<14} {len(e['viol'].get(c, [])) or 'ok'}{' (changes from run to run)' if c in e['unstable'] else ''}")
            pc = cfg if cfg in e["viol"] else (self.T.primary(e["viol"]) if e["viol"] else None)
            if pc:
                table += ["", f"examples ({O.name(pc)}):"]
                for c in e["viol"][pc][:8]:
                    row = f"in=[{h(e['cases'][c])}] expected=[{h(e['exp'][c])}] got=[{h(e['res'][pc][c])}] -O0=[{h(e['res'][(O.NEW, 0)][c])}]"
                    table.append("  " + row); lines.append("//   " + row)
        kmin = kmin.copy(); kmin.comments = lines + kmin.comments
        open(os.path.join(d, "repro.ptx"), "w").write(kmin.text())
        self.beat("saving"); pd = os.path.join(os.path.dirname(HERE), "ptxdiff.py")
        cmd = f"python3 {pd} {os.path.join(d, 'repro.ptx')} --all --show 6"
        open(os.path.join(d, "cmd.txt"), "w").write(cmd + "\n# interpreter verdict for every build:\npython3 " + os.path.join(HERE, "ptxfuzz.py") + " --replay " + os.path.join(d, "repro.ptx") + "\n")
        try: p = subprocess.run(["python3", pd, os.path.join(d, "repro.ptx"), "--show", "6"], capture_output=True, text=True, timeout=90).stdout
        except Exception as x: p = f"(ptxdiff failed: {x})"
        open(os.path.join(d, "table.txt"), "w").write("\n".join(table) + "\n\nptxdiff.py (reference = ptxas -O0, so a bug present at -O0 shows as ok here):\n" + p)
        ktext = kmin.text()
        open(os.path.join(d, "sass.O0.txt"), "w").write(O.sass_of(ktext, (O.NEW, 0), self.tmp) + "\n")
        oc = cfg if cfg[0] != "JIT" and cfg[1] != 0 else (O.NEW, 3)
        open(os.path.join(d, f"sass.O{oc[1]}.txt"), "w").write(f"// ptxas {oc[0]} -O{oc[1]}\n" + O.sass_of(ktext, oc, self.tmp) + "\n")
        json.dump(info, open(os.path.join(d, "info.json"), "w"), indent=1, default=str)

    # ---- status
    def status(self):
        rows = list(csv.DictReader(open(self.logpath)))
        v = collections.Counter(r["verdict"] for r in rows); b = collections.Counter(r["bucket"] for r in rows if r["bucket"])
        first = {}
        for r in rows:
            if r["bucket"] and r["bucket"] not in first: first[r["bucket"]] = r
        el = time.time() - self.t0
        L = ["# ptxfuzz status", "", f"Updated {time.strftime('%Y-%m-%d %H:%M:%S')}.", "",
             f"- kernels in log.csv (all sessions): {len(rows)}",
             f"- this session: {self.n} kernels in {el / 60:.1f} min = {self.n / max(el, 1) * 60:.0f} kernels per minute ({self.triage_s / max(el, 1) * 100:.0f}% of the time in triage and reduction)",
             "- verdicts: " + ", ".join(f"{k} {n}" for k, n in v.most_common()), "",
             "| bucket | hits | first hit (generator, index, seconds into its session) |", "|---|---|---|"]
        for k, n in sorted(b.items(), key=lambda x: (not x[0].startswith("NEW"), -x[1])):
            f = first[k]; L.append(f"| {k} | {n} | {f['generator']} {f['idx']}, {f['elapsed_s']} s |")
        L += ["", "Buckets starting with NEW survived every known-bug rewrite and were reduced; each has a folder under findings/.",
              "permitted-* are differences the PTX manual allows (NaN payload, values depending on it); they are counted, not kept."]
        open(os.path.join(self.out, "STATUS.md"), "w").write("\n".join(L) + "\n")

    # ---- main loop
    def loop(self):
        a = self.a; gens = MIX if a.generator == "all" else [a.generator]
        done = -1
        for r in csv.DictReader(open(self.logpath)):
            if r["seed"] == str(a.seed) and (a.generator == "all" or r["generator"] == a.generator): done = max(done, int(r["idx"]))
        idx = done + 1
        # the last worker hung while reducing: run that kernel again, this time without reducing it
        ph = os.path.join(self.out, "run", "phase"); rows = list(csv.DictReader(open(self.logpath)))
        if rows and rows[-1]["verdict"] == "hang" and os.path.exists(ph) and open(ph).read() == f"reducing {rows[-1]['idx']}": self.skip_reduce = int(rows[-1]["idx"]); idx = self.skip_reduce
        deadline = self.t0 + a.minutes * 60; opts = {"max_cases": a.max_cases, "weights": json.loads(a.weights) if a.weights else {}}
        if a.count: deadline = float("inf")
        last = idx + a.count if a.count else None
        ctx = multiprocessing.get_context("forkserver")
        with ProcessPoolExecutor(a.jobs, mp_context=ctx) as ex:
            pending = collections.deque(); next_status = time.time() + 60
            self.start_gpu()
            try:
                while True:
                    while len(pending) < 3 * a.jobs and time.time() < deadline and (last is None or idx < last):
                        pending.append(ex.submit(work, (a.seed, gens[idx % len(gens)], idx, opts))); idx += 1
                    if not pending: break
                    self.handle(pending.popleft().result())
                    if time.time() > next_status: self.status(); next_status = time.time() + 60
                    if time.time() > deadline:
                        for f in pending: f.cancel()
                        break
            finally:
                self.status(); shutil.rmtree(self.tmp, ignore_errors=True)


def replay(path, a):
    import triage as T
    k = S.Kernel(open(path).read()); gpu = O.P.Gpu()
    with tempfile.TemporaryDirectory() as tmp:
        ev = T.Eval(gpu, tmp, a.max_cases); e = ev(k, O.CONFIGS, jit=True)
        if e is None: S.expected(k, O.cases_for(k, a.max_cases)); sys.exit("did not build or run")
        h = lambda ws: " ".join(("%08x" % w) if w >= 0 else ("anyNaN" if w == S.ANY else "unspec") for w in ws)
        print(f"{path}: {len(e['cases'])} cases; cases that contradict the interpreter:")
        for c in list(O.CONFIGS) + [("JIT", ""), ("JIT-O0", "")]: print(f"  {O.name(c):<14} {len(e['viol'].get(c, [])) or 'ok'}{' (changes from run to run)' if c in e['unstable'] else ''}")
        for cfg in e["viol"]:
            print(f"examples ({O.name(cfg)}):")
            for c in e["viol"][cfg][:a.show]: print(f"  in=[{h(e['cases'][c])}] expected=[{h(e['exp'][c])}] got=[{h(e['res'][cfg][c])}] -O0=[{h(e['res'][(O.NEW, 0)][c])}]")
            break
        unspec = sum(w == S.UNK for x in e["exp"] for w in x)
        if unspec: print(f"({unspec} output words are unspecified for their inputs and were not compared)")
        return 1 if e["viol"] else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=float, default=30); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--generator", default="all", choices=["ptx", "llvm", "mutate", "all"]); ap.add_argument("--out", default=HERE)
    ap.add_argument("--jobs", type=int, default=7); ap.add_argument("--max-cases", type=int, default=O.MAX_CASES)
    ap.add_argument("--count", type=int, default=0, help="run exactly this many kernels instead of --minutes")
    ap.add_argument("--weights", help='JSON overriding generator weights, e.g. \'{"copysign": 0}\'')
    ap.add_argument("--no-reduce", action="store_true"); ap.add_argument("--reduce-budget", type=int, default=400)
    ap.add_argument("--replay"); ap.add_argument("--triage"); ap.add_argument("--show", type=int, default=8)
    ap.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.jobs = max(1, min(a.jobs, 7)); a.out = os.path.abspath(a.out)
    if a.replay: sys.exit(replay(a.replay, a))
    if a.triage:
        f = Fuzzer(a); f.start_gpu(); k = S.Kernel(open(a.triage).read())
        print(f.triage(k, {"gen": "file", "idx": 0}, verbose=True)); return
    if a.child: Fuzzer(a).loop(); return
    # supervisor: restart the worker loop if a miscompiled kernel hangs the GPU or the process dies
    os.makedirs(os.path.join(a.out, "run"), exist_ok=True)
    hb = os.path.join(a.out, "run", "heartbeat"); end = time.time() + a.minutes * 60; restarts = 0; child = None
    def stop(*_):
        if child and child.poll() is None: child.terminate()
        sys.exit(130)
    signal.signal(signal.SIGINT, stop); signal.signal(signal.SIGTERM, stop)
    while restarts < 500:
        left = (end - time.time()) / 60
        if left <= 0 and not a.count: break
        argv = [sys.executable, os.path.abspath(__file__), "--child"] + [x for x in sys.argv[1:] if x != "--child"]
        if not a.count: argv += ["--minutes", f"{left:.3f}"]
        open(hb, "w").write("start"); child = subprocess.Popen(argv)
        while child.poll() is None:
            time.sleep(2)
            if time.time() - os.path.getmtime(hb) > 180:
                what = open(hb).read(); child.kill(); child.wait()
                with open(os.path.join(a.out, "log.csv"), "a", newline="") as f:
                    g, _, i = what.partition(" ")
                    if i.isdigit(): csv.writer(f).writerow([time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "", a.seed, g, i, "hang", "HANG", 0, "", "no progress for 180 s; worker killed"])
                print(f"ptxfuzz: no progress for 180 s at '{what}', restarting", file=sys.stderr); break
        if child.returncode == 0: break
        if child.returncode not in (None, -9):
            # the worker died: a kernel faulted on the GPU so badly that the context could not be reset. Log it and go on.
            what = open(hb).read(); g, _, i = what.partition(" "); cur = os.path.join(a.out, "run", "current.ptx")
            if i.isdigit():
                text = open(cur).read() if os.path.exists(cur) else ""
                bucket = "GPU-FAULT-fatal-with-copysign" if "copysign" in text else "GPU-FAULT-fatal"
                d = os.path.join(a.out, "findings", bucket, "examples"); os.makedirs(d, exist_ok=True)
                if len(os.listdir(d)) < 10: open(os.path.join(d, f"{g}-seed{a.seed}-{i}.ptx"), "w").write(text)
                with open(os.path.join(a.out, "log.csv"), "a", newline="") as f:
                    csv.writer(f).writerow([time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "", a.seed, g, i, "gpu-fault", bucket, 0, "", f"worker exited with status {child.returncode}; restarted"])
        restarts += 1
    print(open(os.path.join(a.out, "STATUS.md")).read() if os.path.exists(os.path.join(a.out, "STATUS.md")) else "no status written")


if __name__ == "__main__": main()
