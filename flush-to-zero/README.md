# Flush-to-zero lost on float compares

Reported to NVIDIA as bug 7347327 (2026-12-22).

A float compare marked `.ftz` must treat subnormal inputs as zero. At -O1 and above,
ptxas emits such a compare without the flag when it sits inside a conditional block and
its result is turned into an integer and added to something. A subnormal then no longer
compares equal to zero. The same compare outside a block keeps the flag, so one program
gives two answers for the same value. CUDA C++ built with `nvcc --ftz=true` or
`--use_fast_math` is affected, and so is PTX loaded through the driver's JIT compiler.
All 16 ptxas releases I tried, 12.0.140 through 13.5.79, do this. -O0 is correct. (One
variant, a loop, is correct at -O1 and wrong only at -O2 and -O3.)

This is the best-studied case of a wider problem. ptxas loses the flag on a compare in at
least three different rewrites, and two of them need no conditional block. They are listed
under [More ways the flag is lost](#more-ways-the-flag-is-lost). One of them makes a
division guard fail: [more/guard.cu](more/guard.cu) returns NaN where 0 is due.

## The C++ that triggers it

This is the kernel in [repro.cu](repro.cu):

```cpp
__global__ void k(const float* f, const unsigned* sel, unsigned* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    const float* p = f + 3 * i;
    unsigned guarded = 0;
    if (sel[i] & 1) guarded += (p[0] == 0.0f);
    if (sel[i] & 2) guarded += (p[1] == 0.0f);
    if (sel[i] & 4) guarded += (p[2] == 0.0f);
    out[i] = guarded;
    out[n + i] = (p[0] == 0.0f) + (p[1] == 0.0f) + (p[2] == 0.0f);
}
```

It counts how many of three values are zero, once with each compare inside an `if` and
once without. `sel` is 7, so every `if` is taken and the two counts must be equal. With
flush-to-zero on, a subnormal counts as zero.

```
$ nvcc --ftz=true -arch=sm_89 repro.cu -o repro && ./repro
values 0            1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  -1.00053e-42 0            zeros counted inside ifs: 2  without ifs: 3  expected 3  WRONG
values 1.4013e-45   1e-39        -9.99967e-42 zeros counted inside ifs: 1  without ifs: 3  expected 3  WRONG
FAIL: 2 of 4 rows wrong

$ nvcc --ftz=true -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro
...
PASS: 0 of 4 rows wrong
```

Change `-arch` to match your GPU. `--use_fast_math` fails the same way, and so does every
`nvcc -O` level ([results/gpu.md](results/gpu.md)). The counts are what you get if the
first compare keeps the flag and the second and third lose it.

A row is WRONG when the two counts differ. Built without `--ftz=true` the program has
nothing to test: the counts agree on every row, and it prints NOT TESTED.

## The minimal PTX

[repro.ptx](repro.ptx) has one guarded compare. It stores 0 when `w` is negative, and
otherwise 33 plus the result of `y == 0`:

```
ld.global.b32 %r1, [%rd1];              // y
ld.global.b32 %r2, [%rd1+4];            // w
mov.b32 %r4, 0;
setp.lt.s32 %p2, %r2, 0;
@%p2 bra DONE;
setp.eq.ftz.f32 %p1, %r1, 0f00000000;
selp.b32 %r3, 1, 0, %p1;
add.s32 %r4, %r3, 33;
DONE:
st.global.b32 [%rd2], %r4;
```

For a subnormal `y` and `w` = 0 the stored value should be 34. ptxas at -O1 and above
gives 33.

[run.py](run.py) builds the PTX with ptxas at -O0 to -O3, also hands it to the driver
JIT, and runs each build on the GPU for 36 inputs. [check.sh](check.sh) is for readers
without a matching GPU: it assembles the PTX and looks in the SASS for a float compare
without `.FTZ`.

```
$ python3 run.py
ptxas 13.5.79 -O0: 0/36 inputs wrong over 3 runs
ptxas 13.5.79 -O1: 8/36 inputs wrong over 3 runs
ptxas 13.5.79 -O2: 8/36 inputs wrong over 3 runs
ptxas 13.5.79 -O3: 8/36 inputs wrong over 3 runs
driver JIT: 8/36 inputs wrong over 3 runs
    y=00000001 w=00000000: got 33, expected 34
    y=00000001 w=00000001: got 33, expected 34
    ... 6 more, see --verbose

$ ARCHS=sm_89 ./check.sh "$(command -v ptxas)"
| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V13.5.79 | sm_89 | PASS (FSETP.EQ.FTZ.AND) | FAIL (FSETP.NEU.AND) | FAIL (FSETP.NEU.AND) | FAIL (FSETP.NEU.AND) |
```

The 8 wrong inputs are the four subnormal values of `y`, each with the two values of `w`
that run the block. `python3 run.py --verbose` lists them all.

## What ptxas emits

`repro.ptx` for sm_89 with ptxas 13.5.79, without the loads and address setup.

At -O0 the branch is kept and the compare has `.FTZ`:

```
ISETP.LT.AND P0, PT, R2, RZ, PT ;
@P0 BRA `(.L_x_0) ;
FSETP.EQ.FTZ.AND P0, PT, R0, RZ, PT ;
SEL R0, RZ, 0x1, !P0 ;
IADD3 R0, R0, 0x21, RZ ;
```

At -O3 the branch is gone. The guard has become the last operand of the compare, and the
compare has lost `.FTZ`:

```
ISETP.GE.AND P0, PT, R4, RZ, PT ;         // guard
FSETP.NEU.AND P1, PT, R0, RZ, P0 ;        // compare ANDed with the guard, no .FTZ
@P0 MOV R0, 0x22 ;
@P1 IADD3 R0, RZ, 0x21, RZ ;
```

A variant where the select produces 34 or 33 directly is compiled correctly. There the
compare stays a separate predicated instruction and keeps the flag:

```
ISETP.GE.AND P0, PT, R4, RZ, PT ;
@P0 FSETP.NEU.FTZ.AND P1, PT, R0, RZ, PT ;
```

I looked at the -O3 SASS of all 51 variants below (ptxas 13.5.79). Every variant that
gives wrong results has a compare with the guard folded in as its last operand and no
`.FTZ`. No variant that gives right results has one, apart from three whose answer does
not depend on the flag (`num`, `nan` and `y < FLT_MIN`). The variant whose PTX itself
combines the compare with a predicate (`setp.le.and.ftz.f32`) keeps the flag, but that
does not hold in general (see `more/f1-and-branch.ptx` below). So the flag is lost
where ptxas folds the guard into the compare. I have not verified this for other
releases or levels.

## What triggers it

A `setp` with `.ftz` on f32 whose result is turned into an integer by `selp` and then
added to or subtracted from something, where the add sits in a block that a branch can
skip. The compare and the select do not have to be inside the block: with either of them
placed before the guard the result is still wrong (`more/f3-compare-before-guard.ptx`,
`more/f3-select-before-guard.ptx`).

- Twelve compare operators fail: eq, ne, lt, le, gt, ge and the six unordered forms.
  `num` and `nan` give the same answer with or without the flag, so they cannot show it.
- The second operand can be zero, a subnormal constant, or a register.
- The block can be an `if`, the arms of an `if`/`else`, nested `if`s, or a loop body. The
  guard can be an integer compare or a float compare.
- The select can produce 1 or 0, or 5 or 9. What is added can be a constant or a
  register. Subtracting 33 fails as well.

These are correct:

- The same compare with no branch around it.
- Predicated instructions (`@!%p2 setp...`) in place of the branch.
- The select's 1 or 0 stored as it is, or followed by `or`, `xor` or `shl`.
- A select that produces the two final values directly, or a branch on the compare.
- The compare chained with a second `.ftz` compare through `setp...and`.
- Other `.ftz` instructions inside the block: add, sub, mul, div, fma, sqrt, abs, neg,
  min, max, and a conversion to f64 and back.
- `setp.eq.ftz.f16`.

[results/variants.md](results/variants.md) has all 51 variants. Each was run on the GPU
with all 16 releases at -O0 to -O3 and with the driver JIT, on 300 inputs. The releases
all give identical results. -O1 and -O2 match -O3 with one exception: the loop variant
is correct at -O1 and wrong at -O2 and -O3. One row there, `y lt FLT_MIN`, passes without
telling us anything: a subnormal is below FLT_MIN with or without the flag.

In C++ under `--ftz=true`, three guarded compares in a row fail for `==`, `!=`, `!x` and
`>`, and so does a loop with a guarded compare inside. A single guarded compare, a
guarded `if`/`else` on the compare, a compare in both arms of an `if`/`else`, a loop
without a guard, and ternaries in place of the `if`s are correct. Every form is its own
kernel in [forms.cu](forms.cu); the output is in [results/forms.md](results/forms.md).

## Affected versions

| ptxas | -O0 | -O1, -O2, -O3 |
|---|---|---|
| 12.0.140 through 13.5.79 (16 releases) | correct | **wrong** |

That row is from running `repro.ptx` on an RTX 4070 Laptop (sm_89) with each release
([results/gpu.md](results/gpu.md)). The driver's JIT compiler (driver 620.85.02) is wrong
too. I did not find a release that is correct, so I cannot say when this started.

For other architectures I have only the SASS of `repro.ptx`, and none of it was run
([results/coverage.md](results/coverage.md)):

- sm_70 to sm_121: every release emits the compare without `.FTZ` at -O1 to -O3 on every
  architecture it supports.
- sm_50 to sm_62, which only the 12.x releases support: for `repro.ptx` the compare keeps the flag
  (`FSET.EQ.FTZ.AND`), so going by the SASS these are not affected.

The PTX that nvcc 13.5.79 emits for `repro.cu` fails with all 16 releases at -O3 and
passes at -O0. For the 15 older releases the script lowers the `.version` line of that
PTX, because they reject the version nvcc 13.5 writes. I did not try older nvcc front
ends.

The PTX from upstream clang with `-fcuda-flush-denormals-to-zero`, at -O0 to -O3, fails
the same way with the 12 releases from 12.3.107 on. Clang's PTX needs PTX version 8.3,
which ptxas 12.0 to 12.2 do not accept ([results/frontends.md](results/frontends.md)).

## What the documentation says

The PTX ISA 9.5 manual, on `setp`: "setp.ftz.dtype.f32 flushes subnormal inputs to
sign-preserving zero."
Source: https://docs.nvidia.com/cuda/parallel-thread-execution/index.html

The nvcc documentation: "--ftz=true flushes denormal values to zero and --ftz=false
preserves denormal values. --use_fast_math implies --ftz=true."
Source: https://docs.nvidia.com/cuda/cuda-compiler-driver-nvcc/index.html

## More ways the flag is lost

Each file in [more/](more/) is a small kernel, run on the GPU with all 16 releases
([more/results.txt](more/results.txt)). Unless noted, each is wrong at -O1 to -O3 with all
16 releases and with the driver JIT, and correct at -O0.

| file | PTX | SASS at -O3 | note |
|---|---|---|---|
| `f1-and-branch.ptx` | `setp.eq.and.ftz.f32 p1, y, 0, p2` then `@p1 bra` | `FSETP.EQ.AND` without `.FTZ` and a branch on two predicates | the control writes the same test with `and.pred` and is correct |
| `f4-two-answers.ptx` | one `.ftz` compare used by a select and by a branch | the compare is emitted twice, once with `.FTZ` and once without | |
| `ftz-select-minmax.ptx` | `setp.gt.ftz.f32 p, y, 0` then `selp.f32 r, y, 0, p` | `FMNMX` without `.FTZ` | no branch. Wrong from 12.5.82; 12.0.140 to 12.4.131 are correct |
| `ftz-neg1.ptx` | the same compare, then `selp.f32 -1.0, 0.0` | `FSETP.GT` without `.FTZ` | no branch. `ftz-pos1.ptx` (1.0 in place of -1.0) is correct |
| `ftz-branch.ptx` | the same compare, then a branch that sets 1.0 | `FSET.BF.GT` without `.FTZ` | |
| `ftz-set-cnot.ptx` | `set.ltu.ftz.u32.f32` then `cnot.b32` | `FSETP.LE` without `.FTZ` | no branch |

Some more need PTX that mixes instructions with and without `.ftz`, which I did not see
nvcc emit: `ftz-mulzero-eq-subnormal.ptx`, `ftz-mulzero-neu-subnormal.ptx`,
`ftz-range-subnormal-const.ptx` and `ftz-add-compare.ptx`. In each, ptxas reasons about
the unflushed value and then applies the answer to a `.ftz` compare. `ftz-setp-sum.ptx`
and `ftz-set-sum.ptx` (found by the fuzzer) are the other way round: `x + x < 0` with a
`.ftz` compare is answered by testing `x`, which is flushed, although `x + x` is a normal
number.

From C++:

- [more/guard.cu](more/guard.cu) is a weighted mean whose division is guarded by a count of
  the non-zero weights. With `nvcc --ftz=true` or `--use_fast_math` it returns NaN for
  subnormal weights where 0 is due; with `-Xptxas -O0` it is correct.
- `x <= 0.0f ? x : 0.0f` under `--ftz=true` returns 0 for a positive subnormal x where x
  is due (the min/max row, from ptxas 12.5.82).
- I did not see nvcc emit the `setp...and` form of the first row. Upstream clang with
  `-fcuda-flush-denormals-to-zero` does emit it for `if (a == 0.0f && b == 0.0f)`. I did
  not run that case myself.

## Workaround

- `-Xptxas -O0` gives correct results. It turns ptxas optimization off for every kernel
  in the file. I did not measure the slowdown. `-G` is correct as well.
- For PTX loaded through the driver, `CU_JIT_OPTIMIZATION_LEVEL` 0 gave correct results
  for every file here.
- In source, three changes gave correct results: doing the compares before the `if`s
  (this works because nvcc then emits no inner branch, not because of where the compare is),
  testing the exponent bits, and writing `fabsf(x) < FLT_MIN`. The last two do not
  depend on flush-to-zero at all. All three are in [forms.cu](forms.cu), each in its own
  kernel.

## How it was found

By fuzz testing a change to LLVM's NVPTX backend. Randomly generated float functions
were compiled with `llc`, assembled with ptxas and run on the GPU. Some results were
wrong with and without the change, and the same PTX was right at ptxas -O0. This is one
of those, cut down by hand.

## Environment

RTX 4070 Laptop GPU (sm_89), driver 620.85.02, Linux. nvcc, ptxas and nvdisasm from CUDA
13.5 (ptxas 13.5.79), plus 15 older ptxas releases from NVIDIA's PyPI wheels. Versions
and checksums are in [results/environment.md](results/environment.md).

`./make-results.sh` regenerates everything under `results/` except `environment.md`.

## More

- [results/variants.md](results/variants.md): every PTX variant, by release.
- [results/forms.md](results/forms.md): C++ forms and workarounds.
- [results/frontends.md](results/frontends.md): nvcc and clang PTX with each ptxas.
- [results/coverage.md](results/coverage.md): each release, architecture and -O level, from SASS.
- [results/gpu.md](results/gpu.md): full GPU output, nvcc flags, and checks on the scripts.
- [results/environment.md](results/environment.md): tool versions and checksums.
- [controls/](controls): two kernels that show the scripts can tell right from wrong.

## Not verified

- Any GPU other than sm_89. Other architectures were checked in SASS only. The fuzz
  kernel this came from failed on sm_89 but gave the right answer on an H200 (sm_90), so
  the SASS of `repro.ptx` for sm_90 may not tell the whole story there.
- nvcc front ends other than 13.5.79, and NVRTC.
- f64 compares.
- The cost of the workarounds.

## License

MIT. See [LICENSE](../LICENSE).
