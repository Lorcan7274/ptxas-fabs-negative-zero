# A [0, 1] clamp becomes a saturating add

Not yet reported to NVIDIA.

At -O1 and above, ptxas turns `max(min(x, 1.0), 0.0)` into one `FADD.SAT` instruction.
That instruction gives 0 for NaN. `min.f32` returns the operand that is not NaN, so the
PTX asks for `max(min(NaN, 1.0), 0.0)` = 1. All 16 ptxas releases I tried, 12.0.140
through 13.5.79, and the driver's JIT compiler do this. -O0 is correct.

[clamp.cu](clamp.cu), nvcc 13.5.79 at its default settings:

```
$ nvcc -arch=sm_89 clamp.cu -o clamp && ./clamp
fmaxf(fminf(NaN, 1.0f), 0.0f) = 0  expected 1
$ nvcc -arch=sm_89 -Xptxas -O0 clamp.cu -o clamp && ./clamp
fmaxf(fminf(NaN, 1.0f), 0.0f) = 1  expected 1
```

| file | PTX | result at -O1 and above |
|---|---|---|
| `clamp-nan.ptx` | `min.f32 t, x, 1.0` then `max.f32 r, t, 0.0` | 0 for NaN, 1 expected |
| `clamp-negzero.ptx` | `max.f32 t, x, -0.0` then `min.f32 r, t, 1.0` | +0.0 for x <= -0.0, -0.0 expected |
| `clamp-ok.ptx` | `max.f32 t, x, 0.0` then `min.f32 r, t, 1.0` | correct: this order gives 0 for NaN |
| `clamp-2.ptx` | upper bound 2.0 | correct: not rewritten |

`tools/run-all.sh clamp` prints the tables in [results.txt](results.txt).

Whether this matters depends on what a program expects of NaN. Many clamps are written to
turn NaN into a bound, and which bound differs between the two orders.

## Not verified

- Any GPU other than an RTX 4070 Laptop (sm_89, driver 620.85.02).
- f64. Another test suggested the f64 NaN case is wrong too; it is not in this folder.
