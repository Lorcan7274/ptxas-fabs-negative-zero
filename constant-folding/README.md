# Constants folded with the wrong result

Not yet reported to NVIDIA.

Two cases where ptxas at -O1 and above computes a constant expression itself and stores a
different value from the one the GPU computes at -O0. The driver's JIT compiler does the
same.

| file | PTX | expected | stored | releases |
|---|---|---|---|---|
| `fold-excess.ptx` | `add.rn.f32` of 16777218.0 and 1.0, then `sub.rn.f32` of 1.0 | 4b800002 | 4b800001 | 12.0.140 to 12.9.86 and 13.5.79. Correct in 13.0.88 to 13.4.92 |
| `fold-ftz.ptx` | `mul.ftz.f32` of 1.4e-45 and +inf | NaN (the subnormal is flushed to 0) | +inf | all 16 |

Controls that are correct: `fold-one.ptx` (the add alone), `fold-excess-ctl.ptx` (the same
expression with x loaded from memory), `fold-ftz-rn.ptx` (`mul.rn.ftz.f32`).

For the first row, round-to-nearest gives 16777218 + 1 = 16777220 and then
16777220 - 1 = 16777220 (4b800002). ptxas stores 16777219 (4b800001), which is the result
with no rounding of the intermediate value. I found only this pair of constants and its
sign and order variants, and I do not know the rule.

`tools/run-all.sh constant-folding` prints the tables in [results.txt](results.txt).

## Not verified

- Any GPU other than an RTX 4070 Laptop (sm_89, driver 620.85.02).
- Whether C++ compiled by nvcc can reach either case. nvcc folds constants itself.
