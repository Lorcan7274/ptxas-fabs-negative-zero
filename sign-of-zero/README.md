# Sign of zero: two ptxas folds

Not yet reported to NVIDIA.

At -O1 and above, ptxas removes the `abs` from "absolute value of a value chosen between
two float constants" when one constant is -0.0 and the other is a positive finite number.
The result is -0.0 where it must be +0.0. Ordinary CUDA C++ built with `nvcc` at its
default settings is affected: `fabsf` returns a negative zero, and `1.0f / fabsf(s)` gives
-inf instead of +inf. PTX loaded through the driver's JIT compiler is affected too. All
16 ptxas releases I tried, 12.0.140 through 13.5.79, do this. -O0 is correct.

There is a second, separate fold with no `abs` at all. A select between 1.0 or -1.0 and
-0.0 stores +0.0. Ordinary C++ reaches it without writing -0.0: `-(c ? 1.0f : 0.0f)`
returns +0.0, and dividing by it gives +inf where -inf is due. It is described under
[A second fold](#a-second-fold-the-select-alone), and it is the one more likely to be
met in real code.

## The C++ that triggers it

This is the kernel in [repro.cu](repro.cu):

```cpp
__global__ void k(const int* flag, float* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    float s = flag[i] ? 2.0f : -0.0f;
    out[i] = fabsf(s);                    // +0.0 when flag is 0
    out[n + i] = 1.0f / fabsf(s);         // +inf when flag is 0
    out[2 * n + i] = copysignf(s, 1.0f);  // +0.0 when flag is 0
}
```

`repro.cu` runs it on four flags and checks every result by its bits.

```
$ nvcc -arch=sm_89 repro.cu -o repro && ./repro
flag=0 s=-0   fabsf(s)            got -0    (80000000)  expected 0     (00000000)  WRONG
flag=0 s=-0   1.0f / fabsf(s)     got -inf  (ff800000)  expected inf   (7f800000)  WRONG
flag=0 s=-0   copysignf(s, 1.0f)  got -0    (80000000)  expected 0     (00000000)  WRONG
flag=1 s=2    fabsf(s)            got 2     (40000000)  expected 2     (40000000)  ok
...
FAIL: 6 of 12 wrong

$ nvcc -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro
...
PASS: 0 of 12 wrong
```

The output is shortened. Change `-arch` to match your GPU. `nvcc -O0` to `-O3` all fail
the same way ([results/gpu.md](results/gpu.md)).

## The minimal PTX

[repro.ptx](repro.ptx) is the same thing in eight instructions. It stores
`abs(flag ? 2.0 : -0.0)`. These are the five that matter:

```
ld.global.b32 %r1, [%rd1];                    // flag
setp.ne.b32 %p1, %r1, 0;
selp.f32 %r2, 0f40000000, 0f80000000, %p1;    // 2.0 or -0.0
abs.f32 %r3, %r2;
st.global.b32 [%rd2], %r3;
```

For flag = 0 the stored word should be 00000000. ptxas at -O1 and above gives 80000000.

[run.py](run.py) builds the PTX with ptxas at -O0 to -O3, also hands it to the driver
JIT, and runs each build on the GPU for six flag values. [check.sh](check.sh) is for
readers without a matching GPU: it assembles the PTX and looks in the SASS for the
absolute value.

```
$ python3 run.py
ptxas 13.5.79 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.5.79 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O3: 1/6 inputs wrong over 3 runs
driver JIT: 1/6 inputs wrong over 3 runs
    flag=0x00000000: got 80000000, expected 00000000

$ ARCHS=sm_89 ./check.sh "$(command -v ptxas)"
| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V13.5.79 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
```

The one wrong input is flag = 0, the only one that selects the zero. The other five
select 2.0, where the missing `abs` makes no difference.

## What ptxas emits

`repro.ptx` for sm_89 with ptxas 13.5.79, without the address setup.

At -O0 the select is followed by the absolute value:

```
ISETP.NE.U32.AND P0, PT, R2, RZ, PT ;
FSEL R0, -RZ, 2, !P0 ;          // -0.0 or 2.0
FADD R0, -RZ, |R0| ;            // abs
STG.E [R2.64], R0 ;
```

At -O3 the absolute value is gone and the -0.0 is stored as it is:

```
ISETP.NE.U32.AND P0, PT, R2, RZ, PT ;
FSEL R7, -RZ, 2, !P0 ;          // -0.0 or 2.0
STG.E [R4.64], R7 ;
```

Storing the same select without an `abs` gives the right bits (80000000 or 40000000), so
the select is fine here and the `abs` is what goes missing.

Dropping the `abs` would be valid if both constants were known to have a clear sign bit.
-0.0 compares equal to zero but its sign bit is set. I have not verified that this is
how ptxas decides.

## What triggers it

The form I studied most is `abs.f32` of a `selp.f32` between two constants, where one is
-0.0 and the other is positive and finite. I tried 0.5, 2.0, 3.0, 42.0, FLT_MAX, FLT_MIN and the smallest
subnormal: all of them fail with every release at -O1, -O2 and -O3. For 2.0 I also put
the zero in the other arm, and changed the condition to `flag & 1` and to
`(int)flag < 0`. Those fail the same way, and so does `abs(abs(x))`.

The mirror image fails too: `neg(abs(x))` of a select between +0.0 and a negative finite
constant (-2.0 in either arm, and -0.5) gives +0.0 instead of -0.0.

The wrong zero reaches whatever reads the result: `1.0 / abs(x)` gives -inf,
`copysign(1.0, abs(x))` gives -1.0, the sign bit reads as 1, and `abs(x) * 1.0` is still
-0.0. `abs(x) + 0.0` is correct.

It is not limited to constants, and no -0.0 has to be written. The files in
[more/](more/) each fail with all 16 releases at -O1 to -O3 and with the driver JIT
([more/results.txt](more/results.txt)):

| file | what it computes | stored for the zero case |
|---|---|---|
| `abs-reg-arm.ptx` | `abs(flag ? x*x : -0.0)` | -0.0 |
| `abs-negabs-reg-arm.ptx` | `-abs(flag ? -abs(x) : +0.0)` | +0.0 |
| `abs-no-negzero.ptx` | `abs((flag ? -1.0 : +0.0) * -2.0)` | -0.0 |
| `abs-absneg.ptx` | `abs(neg(flag ? 2.0 : -0.0))` | -0.0 |
| `abs-min-negzero.ptx` | `abs(min(abs(x), -0.0))` | -0.0 |
| `abs-copysign-value.ptx` | `copysign(x, abs(flag ? 2.0 : -0.0))` | -\|x\| where \|x\| is due |

What these have in common: ptxas can tell the sign of the value from how it was made (a
square, an `abs`, constants of one sign), it counts -0.0 as "not negative" and +0.0 as
"not positive", and it then leaves out the `abs` or the `neg(abs)`. The same files are
correct when the multiply is written `mul.rn.f32`, when an arm is +inf, or when both arms
are zeros (the `-control-` files).

These are correct:

- `abs` when the other constant is +inf, NaN, +0.0 or -2.0.
- `neg(abs(x))` when the other constant is -inf or 2.0, or when the pair is -2.0 and -0.0.
- Neither constant is a zero.
- Either value is loaded from memory and used as it is. (A square or an `abs` of a loaded
  value is not enough: see the table above.)
- The select is `selp.b32` on the same bit patterns, or a branch that picks the constant.
- `abs` written as `and.b32` with 0x7fffffff.
- A plain `neg.f32` of the select, `abs(neg(x))` for the pair 2.0 and +0.0, and `copysign.f32`.
- f64. For f16 there is no `selp.f16`, so the nearest test is `abs.f16` of a `selp.b16`.
  That is correct, but it is not the same pattern.

Pairs with 1.0 or -1.0 also hit the second fold below, so their results mix two effects.
They are in their own group in [results/variants.md](results/variants.md), which has all
60 variants. Each was run on the GPU with all 16 releases at -O0 to -O3 and with the
driver JIT. -O1 and -O2 gave the same results as -O3 everywhere.

In C++ the same pattern is reached by a ternary, by an `if`/`else` that assigns the two
constants, and by an inlined helper that returns them. `-fabsf(c ? -2.0f : 0.0f)` and
`copysignf(c ? 2.0f : -0.0f, 1.0f)` fail as well, the second because nvcc turns it into
an `abs`. A lookup table, a variable in one arm (but `fabsf(c ? x*x : -0.0f)` fails), a `fabsf` inside a function that is not
inlined, `copysignf` with a variable sign, and `double` are correct. Every form is its
own kernel in [forms.cu](forms.cu); the output is in [results/forms.md](results/forms.md).

## A second fold: the select alone

[select.ptx](select.ptx) stores `flag ? -1.0 : -0.0` and has no `abs`:

```
selp.f32 %r2, 0fBF800000, 0f80000000, %p1;    // -1.0 or -0.0
st.global.b32 [%rd2], %r2;
```

For flag = 0 the stored word should be 80000000. ptxas at -O1 and above stores 00000000.

```
$ python3 run.py --ptx select.ptx
ptxas 13.5.79 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.5.79 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O3: 1/6 inputs wrong over 3 runs
driver JIT: 1/6 inputs wrong over 3 runs
    flag=0x00000000: got 00000000, expected 80000000
```

At -O0 the SASS is `FSEL R5, -RZ, -1, !P0`. At -O3 the float select has become an integer
select between 0 and -1, converted to float:

```
SEL R7, RZ, 0xffffffff, !P0 ;
I2FP.F32.S32 R7, R7 ;
STG.E [R4.64], R7 ;
```

Integer 0 converts to +0.0, so the sign of the zero is lost.

| select, stored as it is | ptxas 12.0.140 to 12.6.85 | ptxas 12.8.93 to 13.5.79 | driver JIT |
|---|---|---|---|
| -1.0 and -0.0, either arm | **wrong** | **wrong** | **wrong** |
| 1.0 and -0.0, condition from a float compare (`more/select-fsetbf.ptx`) | **wrong** | **wrong** | **wrong** |
| 1.0 and -0.0, condition from an integer compare | **wrong** | correct | correct |
| 1.0 or -1.0 with +0.0 | correct | correct | correct |
| 2.0 or -2.0 with either zero | correct | correct | correct |

With a float compare the SASS is a single `FSET.BF`, which writes 1.0 or +0.0. With an
integer compare on the older releases it is `SEL R7, RZ, 0x3f800000`. A sweep of 42
constants against each other found only the pairs of 1.0 or -1.0 with -0.0; 2.0, 3.0 and
other whole numbers are not folded. The fold does not happen when the condition is two
compares joined with `and.pred` (`more/select-control-and-pred.ptx`), for f64, or for
`selp.b32` on the same bits. `slct.f32.s32` is folded too (`more/select-slct.ptx`), and so
is the 1.0 or 0.0 that `set.lt.f32.f32` writes (`more/select-set-neg.ptx`).

In C++ no -0.0 has to be written, because nvcc moves a negation into the select.
[more/natural.cu](more/natural.cu), nvcc 13.5.79 at its default settings:

```
-(c ? 1.0f : 0.0f), c = 0                  00000000  expected 80000000
-(x > y ? 1.0f : 0.0f), x = 2.5, y = 3     00000000  expected 80000000
2.5f / -(c ? 1.0f : 0.0f), c = 0           inf       expected -inf
copysignf(2.5f, -(c ? 1.0f : 0.0f)), c = 0 2.5       expected -2.5
FAIL: 4 of 4 wrong
```

With `-Xptxas -O0` all four are right. `-(float)c` and `-(float)(x < y)` are correct.

This is why the main reproducer uses 2.0. With 1.0 the two folds can cancel: ptxas
12.0.140 to 12.6.85 give the right answer for `abs(flag ? 1.0 : -0.0)`. For 12.6.85 the
SASS is a select between +0.0 and 1.0 with no `abs`.

`PTX=select.ptx ./check.sh` judges this fold from the SASS. A pull request in another project mentions
"ptxas FSET.BF and SEL+I2FP folds that turn -0.0f into +0.0f", which reads like the same
thing. I did not compare their code with mine.
Source: https://github.com/KrispWaffle/intellect/pull/378

## Affected versions

| ptxas | -O0 | -O1, -O2, -O3 |
|---|---|---|
| 12.0.140 through 13.5.79 (16 releases) | correct | **wrong** |

That row holds for both `repro.ptx` and `select.ptx`. It is from running them on an RTX
4070 Laptop (sm_89) with each release ([results/gpu.md](results/gpu.md)). The driver's
JIT compiler (driver 620.85.02) is wrong too. I did not find a release that is correct,
so I cannot say when this started.

For other architectures I have only the SASS of `repro.ptx`, and none of it was run
([results/coverage.md](results/coverage.md)):

- sm_70 to sm_121: every release drops the `abs` on every architecture it supports
  (sm_107 included).
- sm_50 to sm_62, which only the 12.x releases support: the code has a different shape,
  an integer select between 2.0 and a word read from the constant bank, with no `abs`.
  For ptxas 12.9.86 on sm_60 I read the bank by hand and it holds 80000000, so that
  build also stores -0.0. `check.sh` does not decode the bank and prints `?` for these
  rows.

The PTX that nvcc 13.5.79 emits for `repro.cu` fails with all 16 releases at -O3 and
passes at -O0. For the 15 older releases the script lowers the `.version` line of that
PTX, because they reject the version nvcc 13.5 writes. I did not try older nvcc front
ends.

Upstream clang at -O1 to -O3 folds the `fabsf` itself and emits a select between +0.0
and 2.0, so its output is correct. At -O0 its PTX does contain the select and the `abs`,
with the value passing through stack memory between them, and that is correct as well.
Clang's PTX needs PTX version 8.3, which ptxas 12.0 to 12.2 do not accept, so those rows
are for the 12 releases from 12.3.107 on ([results/frontends.md](results/frontends.md)).

## What the documentation says

The PTX ISA 9.5 manual describes `abs` as "Take the absolute value of a and store the
result in d", with the semantics `d = |a|;`. The only special case it gives for `abs.f32`
is "For abs.f32, NaN input yields unspecified NaN." It says nothing that allows a
negative zero result.
Source: https://docs.nvidia.com/cuda/parallel-thread-execution/index.html

The libdevice guide for `__nv_fabsf` says "__nv_fabsf( ± 0 ) returns 0."
Source: https://docs.nvidia.com/cuda/archive/11.5.1/libdevice-users-guide/__nv_fabsf.html

## Workaround

- `-Xptxas -O0` gives correct results for both folds. It turns ptxas optimization off for
  every kernel in the file. I did not measure the slowdown. `-G` is correct as well.
- For the `abs`, clearing the sign bit through the integer bits is correct, and so is
  `fabsf(s) + 0.0f`. `fabsf(s) * 1.0f` does not help. All three are in
  [forms.cu](forms.cu), each in its own kernel. The `+ 0.0f` form works by arithmetic:
  the `abs` is still dropped, and -0.0 + 0.0 is +0.0.
- For the select alone, `-(float)c` in place of `-(c ? 1.0f : 0.0f)` is correct. I did
  not try other rewrites.
- For PTX loaded through the driver, `CU_JIT_OPTIMIZATION_LEVEL` 0 gave correct results
  for every file here.

## How it was found

By fuzz testing a change to LLVM's NVPTX backend. Randomly generated float functions
were compiled with `llc`, assembled with ptxas and run on the GPU. Some results were
wrong with and without the change, and the same PTX was right at ptxas -O0. This is one
of those, cut down by hand. The second fold turned up when a review of this repo checked
why the tests with 1.0 behaved differently from the ones with 2.0.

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

## Others who met it

https://github.com/KrispWaffle/intellect/pull/378 (December 2026) describes "`ptxas`
`FSET.BF` and `SEL+I2FP` folds that turn `-0.0f` into `+0.0f`" and works around them. I
read the pull request; I did not run its code. It does not say the fold was reported to
NVIDIA.

## Not verified

- Any GPU other than sm_89. Other architectures were checked in SASS only, and sm_50 to
  sm_62 only by hand for one build.
- nvcc front ends other than 13.5.79, and NVRTC.
- How ptxas decides to drop the `abs`.
- The second fold beyond the pairs listed above.
- The cost of the workarounds.
- What nvcc promises about the sign of zero under `--use_fast_math`. `repro.cu` fails
  with that flag too, but that may be allowed.

## License

MIT. See [LICENSE](../LICENSE).
