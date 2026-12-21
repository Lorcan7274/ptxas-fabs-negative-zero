# ptxas-fabs-negative-zero

Reported to NVIDIA as bug <BUG_ID> (<DATE>).

At -O1 and above, ptxas removes the `abs` from "absolute value of a value chosen between
two float constants" when one constant is -0.0 and the other is a positive finite number.
The result is -0.0 where it must be +0.0. Ordinary CUDA C++ built with `nvcc` at its
default settings is affected: `fabsf` returns a negative zero, and `1.0f / fabsf(s)` gives
-inf instead of +inf. PTX loaded through the driver's JIT compiler is affected too. All
16 ptxas releases I tried, 12.0.140 through 13.5.79, do this. -O0 is correct.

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

[repro.ptx](repro.ptx) is the same thing in seven instructions. It stores
`abs(flag ? 2.0 : -0.0)`:

```
ld.global.b32 %r1, [%rd1];                    // flag
setp.ne.b32 %p1, %r1, 0;
selp.f32 %r2, 0f40000000, 0f80000000, %p1;    // 2.0 or -0.0
abs.f32 %r3, %r2;
st.global.b32 [%rd2], %r3;
```

For flag = 0 the stored word should be 00000000. ptxas at -O1 and above gives 80000000.

[run.py](run.py) builds the PTX with ptxas at -O0 to -O3, also hands it to the driver
JIT, and runs each build on the GPU for six flag values. [check.sh](check.sh) needs no
GPU: it assembles the PTX and looks in the SASS for the absolute value.

```
$ python3 run.py
ptxas 13.5.79 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.5.79 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O3: 1/6 inputs wrong over 3 runs
driver JIT: 1/6 inputs wrong over 3 runs
    flag=0x00000000: got 80000000, expected 00000000

$ ARCHS=sm_89 ./check.sh /opt/cuda/bin/ptxas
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

Dropping the `abs` would be valid if both constants were known to have a clear sign bit.
-0.0 compares equal to zero but its sign bit is set. I have not verified that this is
how ptxas decides.

## What triggers it

`abs.f32` of a `selp.f32` between two constants, where one is -0.0 and the other is
positive and finite. I tried 0.5, 2.0, 3.0, 42.0, FLT_MAX, FLT_MIN and the smallest
subnormal: all of them fail with every release. For 2.0 I also put the zero in the other
arm, which fails the same way.

The mirror image fails too: `neg(abs(x))` of a select between +0.0 and a negative finite
constant gives +0.0 instead of -0.0. So does `neg(abs(x))` of a select between -1.0 and
-0.0.

These are correct:

- The other constant is +inf, NaN, +0.0 or negative.
- Neither constant is a zero.
- Either value comes from a register or from memory instead of a constant.
- The select is `selp.b32` on the same bit patterns, or a branch that picks the constant.
- `abs` written as `and.b32` with 0x7fffffff.
- A plain `neg.f32` of the select, and `copysign.f32`.
- f64 and f16.

One case depends on the release. With exactly 1.0 as the other constant, ptxas 12.0.140
to 12.6.85 give the right answer for some conditions and the wrong one for others, and
12.8.93 to 13.5.79 are always wrong. [results/variants.md](results/variants.md) has all
43 variants, each run on the GPU with all 16 releases at -O0 and -O3.

In C++ the same pattern is reached by a ternary, by an `if`/`else` that assigns the two
constants, and by an inlined helper that returns them. `-fabsf(c ? -2.0f : 0.0f)` and
`copysignf(c ? 2.0f : -0.0f, 1.0f)` fail as well, the second because nvcc turns it into
an `abs`. A lookup table, a variable in one arm, a `fabsf` inside a function that is not
inlined, and `double` are correct ([results/forms.md](results/forms.md)).

## Affected versions

| ptxas | -O0 | -O1, -O2, -O3 |
|---|---|---|
| 12.0.140 through 13.5.79 (16 releases) | correct | **wrong** |

That row is from running `repro.ptx` on an RTX 4070 Laptop (sm_89) with each release
([results/gpu.md](results/gpu.md)). The driver's JIT compiler (driver 620.85.02) is wrong
too. I did not find a release that is correct, so I cannot say when this started.

For other architectures I have only the SASS: every release drops the `abs` on every
architecture it supports, sm_75 to sm_120 ([results/coverage.md](results/coverage.md)).
I have not run those on hardware.

The PTX that nvcc 13.5.79 emits for `repro.cu` fails with all 16 releases at -O3 and
passes at -O0. Upstream clang folds the `fabsf` itself and emits a select between +0.0
and 2.0, so its output is correct ([results/frontends.md](results/frontends.md)). I did
not try older nvcc front ends.

## What the documentation says

The PTX ISA 9.5 manual describes `abs` as "Take the absolute value of a and store the
result in d", with the semantics `d = |a|;`. Its only exception is for NaN: "For abs.f32,
NaN input yields unspecified NaN." It says nothing that allows a negative zero result.
Source: https://docs.nvidia.com/cuda/parallel-thread-execution/index.html

The libdevice guide for `__nv_fabsf` says "__nv_fabsf( ± 0 ) returns 0."
Source: https://docs.nvidia.com/cuda/archive/11.5.1/libdevice-users-guide/__nv_fabsf.html

## Workaround

- `-Xptxas -O0` gives correct results. It turns ptxas optimization off for every kernel
  in the file. I did not measure the slowdown. `-G` is correct for the same reason.
- In source, clearing the sign bit through the integer bits is correct, and so is
  `fabsf(s) + 0.0f`. Both are in [forms.cu](forms.cu).

## More

- [results/variants.md](results/variants.md): every PTX variant, by release.
- [results/forms.md](results/forms.md): C++ forms and workarounds.
- [results/frontends.md](results/frontends.md): nvcc and clang PTX with each ptxas.
- [results/coverage.md](results/coverage.md): each release, architecture and -O level, from SASS.
- [results/gpu.md](results/gpu.md): full GPU output, nvcc flags, and checks on the scripts.
- [results/environment.md](results/environment.md): tool versions and checksums.
