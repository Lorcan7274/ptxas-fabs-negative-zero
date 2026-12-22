# Ordered compare folded to true for NaN

Reported to NVIDIA as bug 7347323 (2026-12-22).

An ordered float compare is false when either operand is NaN. At -O1 and above, ptxas
replaces some ordered compares by "true" when it knows the range of the operand, and
forgets that the operand can be NaN. Code that tests for NaN this way is removed. All 16
ptxas releases I tried, 12.0.140 through 13.5.79, and the driver's JIT compiler do this.
-O0 is correct.

## C++

[scrub.cu](scrub.cu), nvcc 13.5.79 at its default settings:

```cpp
float w = x[0] * x[0];
if (!(w >= 0.0f)) w = 0.0f;     // replace a NaN by 0
```

```
$ nvcc -arch=sm_89 scrub.cu -o scrub && ./scrub
w = x*x; if (!(w >= 0.0f)) w = 0.0f;  with x = NaN: w = nan  expected 0
FAIL
$ nvcc -arch=sm_89 -Xptxas -O0 scrub.cu -o scrub && ./scrub
w = x*x; if (!(w >= 0.0f)) w = 0.0f;  with x = NaN: w = 0  expected 0
PASS
```

## PTX

| file | PTX | result |
|---|---|---|
| `nan-fold-abs-ge.ptx` | `abs.f32 a, y` then `setp.ge.f32 p, a, 0` | true for NaN |
| `nan-fold-sin-ge.ptx` | `sin.approx.f32 s, y` then `setp.ge.f32 p, s, -1` | true for NaN and for infinite y |
| `nan-fold-control-geu.ptx` | the first file with `geu` (true for NaN by definition) | correct |

`tools/run-all.sh nan-compare` prints the tables in [results.txt](results.txt). The files
ending in `-ref` compute the same thing with integer instructions and are what the others
are compared with.

## What triggers it

From a grid of 79 ways to produce the value and 236 compares, run on the GPU with 13.5.79
and spot-checked on the other releases:

- The value gets a known range from `abs.f32`, `mul.f32 x, x`, `add.f32` or `sub.f32` of
  such values and constants, `sin.approx`, `cos.approx`, `ex2.approx`, or a select between
  such values.
- The compare is `gt`, `ge` or `lt` against a finite constant.
- Not affected: `le`, `eq`, `ne`, the unordered compares, `num`, `nan`, `testp`, compares
  against infinity, f64, and values made with `.rn` instructions, `fma`, `sqrt` or `div`.

The `.rn` exception matters for C++: nvcc emits `fma.rn` for `x*x + y*y`, so
`x*x + y*y >= 0.0f` is not folded, while `x*x >= 0.0f` and `fabsf(x) >= 0.0f` are.
`-fmad=false` makes nvcc emit `mul.rn` and avoids the `x*x` case.

## Others who met it

Two other projects describe the same fold and work around it in their own code generators.
I read both pull requests; I did not run their code. Neither says it was reported to NVIDIA.

- https://github.com/beehive-lab/TornadoVM/pull/1337 (November 2026, CUDA 12.6, RTX 4090):
  "NVIDIA's PTX assembler folds a comparison like this to `true` and drops the NaN case",
  with `fabsf(x) > -1`, `fabsf(x) >= 0` and `x * x >= 0` among the cases. Found by their
  own fuzzer.
- https://github.com/KrispWaffle/intellect/pull/378 (December 2026, sm_86 and sm_120):
  "`ptxas` folds `abs.f32` into ordered comparisons assuming `|x| >= 0`". The same pull
  request also works around the sign-of-zero fold in [../sign-of-zero](../sign-of-zero/).

## Not verified

- Any GPU other than an RTX 4070 Laptop (sm_89, driver 620.85.02).
- The full grid on releases other than 13.5.79.
