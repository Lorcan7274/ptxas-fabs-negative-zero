# ptxfuzz: a fuzzer for miscompiles in NVIDIA ptxas

Generates small PTX kernels in the style of LLVM's NVPTX backend, builds each with ptxas 13.5.79 and
12.9.86 at -O0..-O3 (one in eight also through the driver JIT), runs every build on the GPU over a grid of
special values (zeros, subnormals, infinities, NaNs) and compares the results with an exact interpreter.
A build that contradicts the interpreter is triaged: either it is a known bug (counted) or it is new
(reduced to a few lines and written to `findings/`).

## What it needs

An NVIDIA GPU with the driver's `libcuda.so`, Python 3, and ptxas 13.5.79 and 12.9.86 unpacked under
`~/ptxas-versions/<version>/` (the layout `../ptxdiff.py` describes). It was only run on sm_89.
The `llvm` generator needs `opt` and `llc` with the NVPTX target in PATH, or in the folder named by `LLVM_BIN`.

The bucket names carry numbers from our notes: 1 is `nan-compare/`, 3 is the copysign bug (NVIDIA bug 7342840,
in its own repository), 4 is `flush-to-zero/`, 5 and 6 are `sign-of-zero/`, 7 and 8 are the two predicated
kernels in `found-by-fuzzer/`.

## Run it

    python3 ptxfuzz.py --minutes 30 --seed 1                    # all three generators, 7 worker processes + 1
    python3 ptxfuzz.py --minutes 600 --seed 1 --generator ptx   # one generator: ptx | llvm | mutate
    python3 ptxfuzz.py --replay FILE.ptx                        # judge one kernel: every build against the interpreter
    python3 ptxfuzz.py --triage FILE.ptx                        # classify and reduce one kernel
    python3 selftest.py [--guarded]                             # check the interpreter against the GPU, one instruction at a time

Output goes to `--out DIR` (default: this folder; use `--out runs/NAME` to keep runs apart): `log.csv` (one row per kernel: seed, generator, index,
verdict, bucket), `STATUS.md` (rewritten every minute), `findings/<bucket>/`.
A run is reproducible: kernel number i of generator g under seed s is `random.Random("s/g/i")`.
(Reproducible for a given version of the generator code: changing a generator changes its kernels.)
It can be interrupted at any time; the next start with the same seed continues after the last index in
`log.csv`. A supervisor process restarts the worker if a kernel hangs the GPU (logged as `hang`).
ptxas gets 20 seconds per file; a timeout or a crash of ptxas is a finding (`PTXAS-TIMEOUT`, `PTXAS-CRASH`).

## What to look at

`STATUS.md`, then every folder under `findings/` whose name starts with `NEW`, `PTXAS`, `GPU-FAULT`,
`STATIC`, `variant` or `known-several`. Each NEW folder has
`repro.ptx` (reduced, with the expected values as comments), `cmd.txt`, `table.txt` (which builds are wrong, and
the ptxdiff.py table), `sass.O0.txt`, `sass.O3.txt`, `info.json`, `examples/` (the original kernels).
Before reporting a NEW bucket: read `repro.ptx`, work out the expected value by hand for two inputs, and run
the command in `cmd.txt`. Note that ptxdiff.py compares with -O0; for a bug that -O0 has too it prints "ok", and
`ptxfuzz.py --replay` is the check to use.

Verdicts in log.csv: `ok`; `permitted` (builds differ but only where the PTX manual allows it); `hit` (a build
contradicts the interpreter; see bucket); `static` (results agree but the SASS reads an unwritten register);
`ptxas-failed`; `gpu-fault`; `hang`; `ok-unmodelled` / `diff-unmodelled` (LLVM route produced an instruction the
interpreter does not model; plain -O0 comparison was used instead); `gen-error`; `nobuild`.

## Files

| file | what |
|---|---|
| `ptxfuzz.py` | entry point: worker pool, GPU loop, log, status, findings, supervisor |
| `ptxsem.py` | PTX parser, static "written before read" check, interpreter |
| `ptxgen.py` | generator `ptx`: typed random PTX |
| `llgen.py` | generator `llvm`: random LLVM IR -> opt -> llc -> PTX |
| `mutate.py` | generator `mutate`: random edits of the kernels in `seeds/` |
| `oracle.py` | build with ptxas, run on the GPU (uses `../ptxdiff.py`'s `Gpu`), compare |
| `triage.py` | known-bug rewrites, classifier, reducer |
| `selftest.py` | interpreter versus GPU for every instruction form |

## The three oracles

1. Interpreter (`ptxsem.py`). Bit-exact for integer and bit operations, compares, selects, conversions; float
   arithmetic is correctly rounded in all four rounding modes (exact rationals), with `.ftz`. It knows three kinds
   of value: a bit pattern, "some NaN" (the manual: "Single-precision instructions return an unspecified NaN"; also
   abs/neg of NaN and `selp.f32`/`slct` of a NaN), and "unspecified" (depends on an unspecified NaN's bits, on
   whether an unmarked `mul.f32` was fused into an unmarked `add.f32`/`sub.f32`, on the rounding tie of `.ftz`
   underflow, on division by zero or abs(INT_MIN)). Unspecified words are never compared, so the permitted
   differences are excluded by the semantics and not by a pattern filter. Anything outside the subset raises
   `Unsupported`; then the kernel is only compared with -O0, NaN payloads ignored.
   Because the interpreter is independent of ptxas, it also catches bugs that -O0 has (two were found that way).
2. Differential: all eight ptxas builds and the JIT against each other; differences the interpreter allows are
   logged as `permitted`.
3. Static: `../sasscheck.py` on one kernel in four, -O3 SASS of both
   releases; skipped silently if that file is missing.

## Triage: how known bugs are kept apart from new ones

`triage.py` has one meaning-preserving rewrite per known bug. If a difference disappears after exactly one
rewrite, it is that bug:

| rewrite | what it changes | bucket |
|---|---|---|
| `cmpnum` | ordered lt/le/gt/ge compare gets an explicit `setp.num` and `and.pred` | known1-nan-compare-fold |
| `copysign` | `copysign.f32` written as and/and/or on the bits | known3-copysign |
| `ftz` | operands of a `.ftz` compare flushed with integer code first | known4-ftz-dropped |
| `opaque` | constants of `selp.f32` and float `slct` hidden from ptxas (xor with `%tid.x`, which is 0: one thread per launch) | known5-abs-of-select / known6-select-fold |
| `predset` | `@p set.CMP.f32.T` computed unguarded, then `@p mov` | known7-predicated-set-float |
| `predtestp` | `@p testp` computed unguarded, merged with predicate logic | known8-predicated-testp |

Number 2 (select becomes FMNMX; only the NaN payload differs, which the manual allows) never reaches triage: the interpreter says "some NaN" for
`selp.f32` of a NaN, so it is logged as `permitted-nan-payload`.
Fixed by several rewrites: `known-several:a+b`. Fixed only by all together: `known-combination`.
Fixed by none: NEW. A NEW kernel is reduced with all rewrites applied at every step, so the reduced kernel cannot
slide into a known bug; its bucket name is `NEW-<kind of wrong word>-<optimized-only|all-levels>-<opcodes left>`.
The first three hits of each known bucket are reduced as well (the test there: still wrong, and still fixed by
that bucket's rewrite); later hits are only counted.

When a NEW bucket has been understood, add a rewrite for it to `triage.py` (`rewrite()`, `REWRITES`, `KNOWN`) so
that it stops costing reduction time. That is how known7 and known8 were added.

## Adding a generator

Write `mygen.py` with `gen(rng, opts)` that returns a `ptxsem.Kernel` or PTX text, and add it to `generators()`
in `ptxfuzz.py` (and to `MIX` if `--generator all` should use it). Requirements: entry
`NAME(.param .u64 in, .param .u64 out)`; header comments `// words: in=N out=M` and `// values: floats flags ints`
(one value set per input word, as in ptxdiff.py); 32-bit loads from `[in]`, 32-bit stores to `[out]`. Use only
`rng` for randomness. A kernel that reads a register it may not have written is rejected (`gen-error`).

## Tuning

`ptxgen.WEIGHTS` holds the weight of every instruction kind and control-flow shape; override on the command line
with `--weights '{"copysign": 20, "loop": 0}'`. `--max-cases` (default 384) is the number of inputs per kernel;
`--reduce-budget` (default 400) the number of reduction steps per finding; `--no-reduce` turns reduction off.

## Limits

- f32 and 32-bit integers only: no f64, f16, 64-bit integer arithmetic, vectors, shared/local memory, atomics,
  calls, `.sat`, `.approx`, `div.full`, `mul.hi`, `mad`, `bfe`/`bfi`, `lop3`, `prmt`, carry instructions.
- One thread per launch; inputs come from ptxdiff's fixed sets (32 float patterns), not random bit patterns.
- Registers are untyped `.b32` as LLVM writes them; nvcc-style typed `.f32` registers are not generated.
- sm_89 only.
