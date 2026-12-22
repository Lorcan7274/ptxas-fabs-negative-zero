# Found by a fuzzer

Not yet reported to NVIDIA.

Kernels found by a random PTX generator that compares ptxas -O0 with -O1 to -O3 on the
GPU. Each was then run with all 16 releases, 12.0.140 through 13.5.79
([results.txt](results.txt), printed by `tools/run-all.sh found-by-fuzzer`). The expected
value is worked out in the comment at the top of each file. I have reduced them only as
far as the files show, and I have not looked for the C++ that would reach them.

| file | what goes wrong at -O1 and above | releases |
|---|---|---|
| `loop-reorder.ptx` | In a loop, `and.b32 t, w, 0x7fffffff` is merged into a later `min.f32` as an absolute value of `w`, and runs after `w` has been overwritten. Ordinary values are wrong | 13.1.115 to 13.5.79. Correct up to 13.0.88 |
| `abs-phi-icmp.ptx` | `abs.f32`, a merge point, then `setp.eq.b32 x, 0` on the bits: the `abs` is done as an integer `IABS`, so -0.0 is not turned into +0.0 | all 16 |
| `selb32-fcmp.ptx` | `selp.b32 m, -1, 0, p` then `setp.equ.f32 q, m, 0.0`: answered as the integer test `m == 0`, but ffffffff is a NaN and `equ` is true for NaN | all 16 |
| `selb32-floor-fuzz.ptx` | An integer 0 or 1 from `selp.b32`, rounded down as a float with `cvt.rmi.f32.f32`, becomes 1.0. Not reduced | all 16 |
| `predset.ptx` | `@p set.neu.f32.f32 d, ...` changes `d` when `p` is false | all 16, and at -O0 too |
| `predtestp.ptx` | `@p testp.finite.f32 q, x` changes `q` when `p` is false | all 16, and at -O0 too |

The last two are wrong at every level, so they are compared with the `-ref` file beside
them, which writes the guard as a branch. nvcc and LLVM do not put a guard on these
instructions as far as I have seen, so only hand-written PTX is affected.

Other people fuzz ptxas as well, and some of these may already be known to NVIDIA. None
of them is among the 87 cases FuzzX publishes; see the top-level README.

## Not verified

- Any GPU other than an RTX 4070 Laptop (sm_89, driver 620.85.02).
