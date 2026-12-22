#!/usr/bin/env python3
"""sasscheck: find SASS that reads a register nothing wrote. No GPU and no expected values needed.

One ptxas bug (copysign + eq-0 compare + selp + branch, NVIDIA bug 7342840) makes ptxas emit code that reads a general
register and a predicate register that no instruction in the kernel wrote. This tool looks for
that class of broken code in any cubin.

Python:
    from sasscheck import check_cubin, check_ptx
    r = check_cubin("k.cubin")                      # nvdisasm is chosen automatically
    r = check_ptx("k.ptx", "13.5.79", arch="sm_89", level=3)   # ptxas: a release under
                                                    # ~/ptxas-versions or a path; PTX text also works
    r.status   "clean"    nothing found
               "unwritten" a register is read and NO write reaches that read on any path <- finding
               "crash"    ptxas died on a signal (r.signal)                       <- finding
               "timeout"  ptxas ran longer than `timeout` seconds                 <- finding
               "partial"  a register is read, and written on some paths to the read but not on
                          all. Weaker: real code has this on paths that cannot run (see Limits).
                          Not counted in r.hit; look at it by hand or on the GPU.
               "asm-error" ptxas rejected the PTX (r.message); not a finding
               "unknown"  the SASS could not be analysed (r.message); not a finding
    r.hit      True for unwritten / crash / timeout
    r.regs     e.g. ["P1", "R0"]: registers read that nothing wrote (certain)
    r.partial  registers written on some paths only (may be empty or not, whatever r.regs is)
    r.findings one dict per register: reg, certain, addr, func, instr (the first reading
               instruction), kind ("select" | "branch" | "guard" | "compare" | "other"), path_guard
    r.sass     the instruction lines (for reports)
    str(r)     one line

Command line:
    sasscheck.py FILE.cubin ...
    sasscheck.py FILE.ptx ... --ptxas 13.5.79 [--ptxas 12.1.105 ...] [--arch sm_89] [--levels 1,2,3]
    options: -v (print the reading instructions), --sass (print the listing of every hit)
    exit status: 0 nothing found, 1 at least one finding, 2 something could not be checked

How it works. `nvdisasm -c -plr -lrm narrow` prints, for every instruction, which registers it
assigns (^), uses (v) or both (x). Only those three marks are taken from nvdisasm; its liveness
(:) is ignored because it reports a register written and read under the same guard as live-in.
sasscheck builds its own control flow graph for each kernel (BRA, BRX jump tables, EXIT, RET,
BSSY/BSYNC, CALL.REL into the helper functions ptxas appends to a kernel, analysed per call
site) and runs a forward "definitely written" analysis. For each register the state is either
WRITTEN or a set of predicate literals L meaning "if L holds now, the register is written":
  - `@P0 op R5` adds P0 to R5's set; a later `@P0 use R5` is then fine, `use R5` or `@P1 use R5`
    is not. Both `@P0 op R5` and `@!P0 op R5` make R5 WRITTEN.
  - taking `@P0 BRA` turns every "P0 -> written" into WRITTEN and adds "!P0 -> written" to the
    rest (vacuously true), and the reverse on the fall-through edge. That keeps a register
    written in one arm of a diamond and read later under the same condition from being reported.
  - writing a predicate drops every fact that mentions it.
Nothing is assumed written at kernel entry: in several thousand correct kernels (ptxas 12.1 to
13.5, -O0 to -O3) ptxas always writes R1 (stack pointer, from c[0x0][0x28]) and every other
register before reading it. RZ, PT, URZ, UPT and c[..][..] are not registers in the table.
Only `.entry` kernels are checked: a `.func` gets its arguments in registers.

Two instructions are patched by hand because nvdisasm does not mark their predicate bank operand:
`R2P PR, Rs, MASK` writes and `P2R Rd, PR, Rs, MASK` reads the predicates in MASK.

Limits: "partial" has known false positives. ptxas turns a small local array indexed at run time
(the sinf/cosf slow path of libdevice at -O1) into a chain of `@Pn MOV R15, ...` over the valid
indices; the path where no guard holds cannot run, but the analysis does not know that.
A read of a register that holds a *stale* value (written, but by the wrong instruction)
is not detected; that needs the GPU. A PTX file that itself reads a register it never wrote is
reported like a ptxas bug, and -O0 does not show it: call `ptx_reads_unwritten(text)` first.
"""
import glob, os, re, subprocess, sys, tempfile

HOME = os.path.expanduser("~")
NVDISASM = [__import__("shutil").which("nvdisasm") or "/opt/cuda/bin/nvdisasm",
            HOME + "/ptxas-versions/nvdisasm-12.9.88/cuda_nvdisasm-linux-x86_64-12.9.88-archive/bin/nvdisasm"]
RELEASES = {p.split("/ptxas-versions/")[1].split("/")[0]: p for p in glob.glob(HOME + "/ptxas-versions/*/nvidia/*/bin/ptxas")}
FULL = -1                      # register state: written on every path
KINDS = {"GPR": "R", "PRED": "P", "UGPR": "UR", "UPRED": "UP"}
ABI_DEFINED = frozenset()      # registers assumed written at kernel entry (none are needed, see docstring)
# control flow opcodes this file models; anything nvdisasm calls control flow that is not here -> "unknown"
FALLTHROUGH_CF = {"BSSY", "BREAK", "BMOV", "WARPSYNC", "YIELD", "NOP", "BPT"}
SELECT_OPS = {"SEL", "FSEL", "USEL", "FCMP", "CMP", "DSEL", "FMNMX", "IMNMX"}


class Result:
    def __init__(self, status, findings=(), message="", signal=0, sass="", funcs=0, instrs=0):
        self.status, self.findings, self.message, self.signal, self.sass = status, list(findings), message, signal, sass
        self.funcs, self.instrs = funcs, instrs
        order = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r)))
        self.regs = sorted({f["reg"] for f in self.findings if f["certain"]}, key=order)
        self.partial = sorted({f["reg"] for f in self.findings if not f["certain"]}, key=order)
        self.hit = status in ("unwritten", "crash", "timeout")

    def __str__(self):
        if self.status == "unwritten": return "unwritten " + " ".join(self.regs) + (" (partial: " + " ".join(self.partial) + ")" if self.partial else "")
        if self.status == "partial": return "partial " + " ".join(self.partial)
        if self.status == "crash": return f"crash (signal {self.signal})"
        return self.status + (f" ({self.message})" if self.message and self.status != "clean" else "")

    def __repr__(self): return f"<sasscheck {self}>"


class Unknown(Exception):
    pass


def _lit(text):
    """'P0' / '!UP3' -> (register name, literal bit index, bit index of the opposite literal)."""
    neg = text.startswith("!"); name = text.lstrip("!")
    idx = int(re.sub(r"\D", "", name)) + (7 if name.startswith("UP") else 0)
    return name, 2 * idx + neg, 2 * idx + (not neg)


class Ins:
    __slots__ = ("addr", "text", "guard", "op", "base", "args", "uses", "defs", "label")


def parse(listing):
    """nvdisasm -c -plr -lrm narrow output -> list of sections:
    {name, entry(bool: has a STO_CUDA_ENTRY function), funcs{name: first instr index}, entries[names], ins[Ins], labels{name: index}}"""
    sections, sec, cols = [], None, None
    for line in listing.splitlines():
        m = re.match(r"\s*\.section\s+(\S+?),", line)
        if m:
            sec = {"name": m[1], "funcs": {}, "entries": [], "ins": [], "labels": {}, "types": set(), "pending": []}
            sections.append(sec); cols = None; continue
        if sec is None: continue
        code, _, table = line.partition("//")
        if cols is None or not sec["ins"]:
            # header rows of the life range table
            if re.search(r"\|\s*(GPR|PRED|UGPR|UPRED)\b", table) and "#" not in table:
                sec["kinds"] = [KINDS.get(s.strip()) for s in table.split("|")]
            elif re.search(r"\|\s*#\s*0", table) and "kinds" in sec:
                cols = [(k, s.index("0"), len(s.rstrip()) - s.index("0")) if k and "0" in s else None
                        for k, s in zip(sec["kinds"], table.split("|"))]
                sec["cols"] = cols
        m = re.match(r"\s*\.type\s+(\S+),@function", code)
        if m: sec["types"].add(m[1]); continue
        m = re.match(r"\s*\.other\s+(\S+),@\"([^\"]*)\"", code)
        if m:
            if "STO_CUDA_ENTRY" in m[2]: sec["entries"].append(m[1])
            continue
        m = re.match(r"(\S+):\s*$", code)
        if m:
            sec["pending"].append(m[1]); continue
        m = re.match(r"\s*/\*([0-9a-f]+)\*/\s+(.*?)\s*$", code)
        if not m: continue
        text = re.sub(r"\s*;\s*$", "", m[2]).strip()
        note = re.search(r"\(\*\"(.*?)\"\*\)", text)
        text = re.sub(r"\s*\(\*\".*?\"\*\)\s*;?", "", text).strip()
        i = Ins(); i.addr = int(m[1], 16); i.text = text; i.guard = None; i.label = None
        g = re.match(r"@(!?U?P\d+)\s+(.*)", text)
        body = text
        if g: i.guard = g[1]; body = g[2]
        i.op, _, i.args = body.partition(" "); i.base = i.op.split(".")[0]; i.args = i.args.strip()
        if note: i.args += " (*" + note[1] + "*)"
        i.uses, i.defs = [], []
        if i.base != "NOP":
            if cols is None: raise Unknown("no register life range table (nvdisasm dataflow disabled?)")
            segs = table.split("|")
            for c, s in zip(cols, segs):
                if not c: continue
                kind, zero, n = c
                for k, ch in enumerate(s[zero:zero + n]):
                    if ch in "vx": i.uses.append(f"{kind}{k}")
                    if ch in "^x": i.defs.append(f"{kind}{k}")
        if i.base in ("R2P", "P2R"):
            # nvdisasm leaves the predicate bank operand PR unmarked: R2P PR, Rs, MASK writes the
            # predicates in MASK, P2R Rd, PR, Rs, MASK reads them
            m = re.search(r",\s*(0x[0-9a-f]+|\d+)\s*$", i.args)
            mask = int(m[1], 0) if m else 0x7f
            (i.defs if i.base == "R2P" else i.uses).extend(f"P{k}" for k in range(7) if mask >> k & 1 and f"P{k}" not in i.defs + i.uses)
            sec["pr"] = max(sec.get("pr", 0), mask.bit_length())
        for name in sec["pending"]:
            sec["labels"][name] = len(sec["ins"])
            if name in sec["types"]: sec["funcs"][name] = len(sec["ins"])
        sec["pending"] = []
        sec["ins"].append(i)
    return [s for s in sections if s["ins"]]


def _universe(sec):
    regs = []
    for c in sec.get("cols") or []:
        if c: regs += [f"{c[0]}{k}" for k in range(c[2])]
    return regs + [f"P{k}" for k in range(sec.get("pr", 0)) if f"P{k}" not in regs]


class _Analysis:
    def __init__(self, sec):
        self.sec, self.ins = sec, sec["ins"]
        self.regs = _universe(sec); self.ix = {r: n for n, r in enumerate(self.regs)}
        self.found = {}                       # reg -> finding
        self.memo = {}
        starts = sorted(sec["funcs"].values())
        self.fend = {s: (starts[n + 1] if n + 1 < len(starts) else len(self.ins)) for n, s in enumerate(starts)}
        self.fname = {v: k for k, v in sec["funcs"].items()}
        self.bssy = {}                        # B register -> set of sync target labels
        for i in self.ins:
            if i.base == "BSSY":
                m = re.match(r"(B\d+),\s*`\((\S+?)\)", i.args)
                if not m: raise Unknown("BSSY form: " + i.text)
                self.bssy.setdefault(m[1], set()).add(m[2])

    def target(self, i):
        m = re.search(r"`\((\S+?)\)", i.args)
        if not m or m[1] not in self.sec["labels"]: raise Unknown("branch target: " + i.text)
        return self.sec["labels"][m[1]]

    def assume(self, state, lits):
        """state on an edge where the predicate literals `lits` (as text, e.g. '!P0') are known to hold"""
        if not lits: return state
        st = list(state[0])
        for t in lits:
            _, bit, opp = _lit(t)
            for n, m in enumerate(st):
                if m == FULL: continue
                st[n] = FULL if (m >> bit) & 1 else m | (1 << opp)
        return (tuple(st), state[1])

    @staticmethod
    def meet(a, b):
        return (tuple(x & y for x, y in zip(a[0], b[0])), a[1] | b[1])

    def report(self, reg, i, func, certain):
        old = self.found.get(reg)
        if old and (old["certain"], -old["addr"]) >= (certain, -i.addr): return
        kind = ("guard" if i.guard and i.guard.lstrip("!") == reg else "branch" if i.base in ("BRA", "BRX", "EXIT", "RET", "CALL", "BREAK")
                else "select" if i.base in SELECT_OPS else "compare" if re.match(r"[IFDU]?[IFD]?SETP|PLOP3|UPLOP3", i.base) else "other")
        self.found[reg] = {"reg": reg, "addr": i.addr, "func": func, "instr": i.text, "kind": kind, "path_guard": i.guard or "", "certain": certain}

    def step(self, n, st, func, stack):
        """transfer function of instruction n. Returns (list of (successor index, state), exit state or None)."""
        i = self.ins[n]; ix = self.ix
        if i.base == "NOP": return [(n + 1, st)], None
        gname = gbit = gopp = None
        if i.guard: gname, gbit, gopp = _lit(i.guard)
        must, may = st
        for r in i.uses:
            m = must[ix[r]]
            if m == FULL: continue
            if gbit is not None and r != gname and (m >> gbit) & 1: continue
            self.report(r, i, func, certain=not (may >> ix[r]) & 1)
        # ---- control flow
        b = i.base
        if b == "CALL":
            if not i.op.startswith("CALL.REL") or "`(" not in i.args: raise Unknown("indirect call: " + i.text)
            t = self.target(i)
            if t not in self.fend: raise Unknown("call into the middle of a function: " + i.text)
            if t in stack: raise Unknown("recursion: " + i.text)
            ret = self.run(t, self.assume(st, [i.guard] if i.guard else []), stack + [t])
            if i.guard:
                skip = self.assume(st, [_neg(i.guard)])
                ret = skip if ret is None else self.meet(ret, skip)
            return ([(n + 1, ret)] if ret is not None else []), None
        if b in ("EXIT", "KILL", "TRAP"):
            return ([(n + 1, self.assume(st, [_neg(i.guard)]))] if i.guard else []), None
        if b == "RET":
            return ([(n + 1, self.assume(st, [_neg(i.guard)]))] if i.guard else []), self.assume(st, [i.guard] if i.guard else [])
        if b == "BRA":
            t = self.target(i); conds = [i.guard] if i.guard else []
            m = re.match(r"(!?U?P\d+)\s*,", i.args)
            if m: conds.append(m[1])
            elif not i.args.startswith("`("): raise Unknown("branch form: " + i.text)
            if i.op != "BRA":                 # BRA.DIV, BRA.CONV, ...: taken or not for reasons not modelled
                return [(t, st), (n + 1, st)], None
            if not conds: return [(t, st)], None
            return [(t, self.assume(st, conds)), (n + 1, self.assume(st, [_neg(conds[0])]) if len(conds) == 1 else st)], None
        if b == "BRX":
            m = re.search(r"\(\*BRANCH_TARGETS\s+([^*]*?)\s*\*\)", i.args)
            if not m: raise Unknown("jump table without targets: " + i.text)
            ts = []
            for name in m[1].split(","):
                if name.strip() not in self.sec["labels"]: raise Unknown("jump table target: " + i.text)
                ts.append(self.sec["labels"][name.strip()])
            return [(t, st) for t in ts] + ([(n + 1, st)] if i.guard else []), None
        if b == "BSYNC":
            want = self.bssy.get(i.args.strip(), set())
            here = {k for k, v in self.sec["labels"].items() if v == n + 1}
            if i.guard or not want: raise Unknown("BSYNC form: " + i.text)
            if want & here: return [(n + 1, st)], None
            return [(self.sec["labels"][k], st) for k in want if k in self.sec["labels"]], None
        if b in ("JMP", "JMX", "JCAL", "BRXU", "PBK", "PCNT", "SSY", "SYNC", "BRK", "CONT", "PRET", "CAL", "LONGJMP", "PLONGJMP"):
            raise Unknown("control flow not modelled: " + i.text)
        # ---- ordinary instruction
        st = list(must)
        for r in i.defs: may |= 1 << ix[r]
        pd = [r for r in i.defs if r[0] == "P" or r.startswith("UP")]
        if pd:
            mask = 0
            for p in pd: mask |= 3 << _lit(p)[1]
            for k, m in enumerate(st):
                if m != FULL: st[k] = m & ~mask
        for r in i.defs:
            k = ix[r]
            if gbit is None: st[k] = FULL
            elif gname in i.defs: pass        # the instruction rewrites its own guard: learn nothing
            elif st[k] != FULL:
                m = st[k] | (1 << gbit)
                st[k] = FULL if (m >> gopp) & 1 else m
        return [(n + 1, (tuple(st), may))], None

    def run(self, start, st0, stack):
        """analyse the function starting at index `start` from state st0; returns the state at its RETs (None if it never returns)"""
        key = (start, st0)
        if key in self.memo: return self.memo[key]
        end = self.fend[start]; func = self.fname[start]
        IN = {start: st0}; work = [start]; out = None
        while work:
            n = work.pop()
            succs, ret = self.step(n, IN[n], func, stack)
            if ret is not None: out = ret if out is None else self.meet(out, ret)
            for s, st in succs:
                if not (start <= s < end): raise Unknown(f"control leaves function {func} at {self.ins[n].text}")
                old = IN.get(s)
                new = st if old is None else self.meet(old, st)
                if new != old: IN[s] = new; work.append(s)
        self.memo[key] = out
        return out


def _neg(lit): return lit[1:] if lit.startswith("!") else "!" + lit


def analyze(listing):
    """life-range listing -> (findings, number of kernels analysed, number of instructions)"""
    findings, nf, ni = [], 0, 0
    for sec in parse(listing):
        if "cols" not in sec: raise Unknown("no register life range table (nvdisasm dataflow disabled?)")
        a = _Analysis(sec)
        for name in sec["entries"]:
            if name not in sec["funcs"]: continue
            st0 = (tuple(FULL if r in ABI_DEFINED else 0 for r in a.regs), sum(1 << n for n, r in enumerate(a.regs) if r in ABI_DEFINED))
            a.run(sec["funcs"][name], st0, [sec["funcs"][name]]); nf += 1
        ni += sum(1 for i in sec["ins"] if i.base != "NOP")
        findings += sorted(a.found.values(), key=lambda f: f["addr"])
    return findings, nf, ni


def disassemble(cubin, nvdisasm=None):
    """-> life range listing. Tries each nvdisasm until one runs its dataflow analysis on this cubin
    (nvdisasm 13 refuses cubins from ptxas 12 and the other way round)."""
    err = ""
    for nd in ([nvdisasm] if nvdisasm else NVDISASM):
        if not os.path.exists(nd): continue
        try: r = subprocess.run([nd, "-c", "-plr", "-lrm", "narrow", cubin], capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired: err = "nvdisasm timed out"; continue
        if r.returncode == 0 and "Dataflow analysis disabled" not in r.stderr and re.search(r"\|\s*#\s*0", r.stdout): return r.stdout
        err = (r.stderr.strip().splitlines() or ["nvdisasm failed"])[0]
    raise Unknown(err or "no nvdisasm")


def _sass(listing):
    out = []
    for l in listing.splitlines():
        code = l.partition("//")[0].rstrip()
        if re.match(r"\s*/\*[0-9a-f]+\*/", code) and "NOP" not in code: out.append(code.strip())
        elif re.match(r"\S+:\s*$", code) and not code.startswith(".text"): out.append(code.strip())
    return "\n".join(out)


def check_cubin(cubin, nvdisasm=None):
    try:
        listing = disassemble(cubin, nvdisasm)
        findings, nf, ni = analyze(listing)
    except Unknown as e:
        return Result("unknown", message=str(e))
    if nf == 0: return Result("unknown", message="no .entry kernel in the cubin", sass=_sass(listing))
    status = "unwritten" if any(f["certain"] for f in findings) else "partial" if findings else "clean"
    return Result(status, findings, sass=_sass(listing), funcs=nf, instrs=ni)


def ptxas_path(ptxas):
    if ptxas in RELEASES: return RELEASES[ptxas]
    if os.path.exists(ptxas): return ptxas
    raise ValueError(f"unknown ptxas '{ptxas}' (have: {' '.join(sorted(RELEASES))})")


_major = {}
def _nvdisasm_for(ptxas):
    if ptxas not in _major:
        m = re.search(r"V(\d+)\.", subprocess.run([ptxas, "--version"], capture_output=True, text=True).stdout)
        _major[ptxas] = int(m[1]) if m else 0
    return NVDISASM[1] if _major[ptxas] == 12 and os.path.exists(NVDISASM[1]) else NVDISASM[0] if _major[ptxas] >= 13 else None


def check_ptx(ptx, ptxas, arch="sm_89", level=3, timeout=60, keep=None, extra=()):
    """Assemble `ptx` (a file name or PTX text) and check the cubin. `keep`: where to leave the cubin."""
    px = ptxas_path(ptxas)
    with tempfile.TemporaryDirectory() as tmp:
        if "\n" in ptx: text = ptx
        else: text = open(ptx).read()         # no newline: a file name (raises if it does not exist)
        src = os.path.join(tmp, "k.ptx"); out = keep or os.path.join(tmp, "k.cubin")
        text = re.sub(r"^\.target\s+\S+", f".target {arch}", text, count=1, flags=re.M)
        first = ""
        # an older ptxas rejects a newer .version line: retry with lower ones, like ptxdiff.py
        for ver in (None, "8.7", "8.6", "8.3", "7.8"):
            open(src, "w").write(re.sub(r"^\.version\s+\S+", f".version {ver}", text, count=1, flags=re.M) if ver else text)
            try: r = subprocess.run([px, f"-arch={arch}", f"-O{level}", *extra, src, "-o", out], capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired: return Result("timeout", message=f"ptxas ran longer than {timeout} s")
            if r.returncode == 0: break
            if r.returncode < 0:
                if ver is None: return Result("crash", signal=-r.returncode)
                continue                      # a crash on a rewritten .version line is not the file's fault
            msg = (r.stdout + r.stderr).strip()
            first = first or (msg.splitlines() or [f"exit {r.returncode}"])[0][:200]
            if "version" not in msg.lower(): break
        if r.returncode != 0: return Result("asm-error", message=first)
        return check_cubin(out, _nvdisasm_for(px))


def ptx_reads_unwritten(text):
    """True if the PTX itself may read a %register on a path where it was not written. A write
    counts for a later read only if it is unguarded and every forward-branch region open at the
    write is still open at the read (so a value made inside an if-block does not count after the
    block). ptxas does not flag such reads, not even at -O0, and a kernel that has one proves
    nothing: drop it (the reducer and the front end scan use this)."""
    special = re.compile(r"%(tid|ntid|ctaid|nctaid|warpid|nwarpid|smid|nsmid|gridid|laneid|clock|clock64|pm\d|envreg\d+)\b")
    regs = lambda t: [r for r in re.findall(r"%[A-Za-z_]\w*", t) if not special.match(r)]
    lines = [l.split("//")[0].strip() for l in text.splitlines()]
    labels = {l[:-1]: n for n, l in enumerate(lines) if re.fullmatch(r"[\w$.]+:", l)}
    open_, written = set(), {}                 # written: reg -> list of frozenset(open regions at the write)
    for n, line in enumerate(lines):
        if line.endswith(":") and line[:-1] in labels: open_.discard(line[:-1]); continue
        m = re.match(r"(?:@!?(%\w+)\s+)?([a-z][\w.]*)\s*(.*?);", line)
        if not m or m[2].startswith("."): continue
        guard, op, rest = m[1], m[2], m[3]
        ops = [o.strip() for o in re.split(r",(?![^\[{]*[\]}])", rest)] if rest else []
        nodest = op.startswith(("st.", "bra", "ret", "exit", "trap", "call", "prefetch", "bar", "membar", "brx"))
        need = ([guard] if guard else []) + [r for o in (ops if nodest else ops[1:]) for r in regs(o)]
        if not nodest and ops and "[" in ops[0]: need += regs(ops[0])
        for r in need:
            if not any(w <= open_ for w in written.get(r, [])): return True
        if op.startswith("bra") and ops:
            if labels.get(ops[-1], -1) > n: open_.add(ops[-1])
        elif not nodest and ops and not guard:
            for r in regs(ops[0].split("[")[0]): written.setdefault(r, []).append(frozenset(open_))
    return False


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="find SASS that reads registers nothing wrote (see the docstring)")
    ap.add_argument("files", nargs="+"); ap.add_argument("--ptxas", action="append"); ap.add_argument("--arch", default="sm_89")
    ap.add_argument("--levels", default="1,2,3"); ap.add_argument("-O", dest="level"); ap.add_argument("-v", action="store_true")
    ap.add_argument("--sass", action="store_true"); ap.add_argument("--timeout", type=int, default=60)
    a = ap.parse_args(argv)
    levels = [int(a.level)] if a.level else [int(x) for x in a.levels.split(",")]
    hit = unknown = False
    def show(tag, r):
        nonlocal hit, unknown
        hit |= r.hit; unknown |= r.status in ("unknown", "asm-error", "partial")
        print(f"{tag}: {r}")
        if a.v or a.sass:
            for f in r.findings: print(f"    {f['reg']:<4} {'never written, ' if f['certain'] else 'written on some paths only, '}read at {f['addr']:04x} in {f['func']}: {f['instr']}   [{f['kind']}]")
        if a.sass and r.hit and r.sass: print("    " + r.sass.replace("\n", "\n    "))
    for f in a.files:
        if open(f, "rb").read(4) == b"\x7fELF": show(f, check_cubin(f)); continue
        if not a.ptxas: sys.exit(f"{f}: a PTX file needs --ptxas VERSION_OR_PATH")
        for px in a.ptxas:
            for o in levels: show(f"{f} {px} -O{o}", check_ptx(f, px, a.arch, o, a.timeout))
    return 1 if hit else 2 if unknown else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
