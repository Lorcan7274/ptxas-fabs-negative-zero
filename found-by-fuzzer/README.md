# Found by a fuzzer

Not yet reported to NVIDIA.

Kernels found by a random PTX generator that compares ptxas -O0 with -O1 to -O3 on the
GPU. Each was then run with all 16 releases, 12.0.140 through 13.5.79
([results.txt](results.txt), printed by `tools/run-all.sh found-by-fuzzer`). The expected
value is worked out in the comment at the top of each file. I have reduced them only as
far as the files show. I looked for C++ only for `cvt-rzi-rounding.ptx` and found none
(see below). For the others I have not looked.

| file | what goes wrong at -O1 and above | releases |
|---|---|---|
| `abs-phi-icmp.ptx` | `abs.f32`, a merge point, then `setp.eq.b32 x, 0` on the bits: the `abs` is done as an integer `IABS`, so -0.0 is not turned into +0.0 | all 16 |
| `selb32-fcmp.ptx` | `selp.b32 m, -1, 0, p` then `setp.equ.f32 q, m, 0.0`: answered as the integer test `m == 0`, but ffffffff is a NaN and `equ` is true for NaN | all 16 |
| `selb32-floor-fuzz.ptx` | An integer 0 or 1 from `selp.b32`, rounded down as a float with `cvt.rmi.f32.f32`, becomes 1.0. Not reduced | all 16 |
| `neg-phi-icmp.ptx` | The same as `abs-phi-icmp.ptx` with `neg.f32` and `setp.lt.s32 x, 0`: the sign bit that `neg` sets is not seen by the integer compare | all 16 |
| `cvt-rzi-rounding.ptx` | `fma.rn.ftz.f32`, `neg.ftz.f32`, `min.ftz.f32 r, t, t`, then `cvt.rzi.u32.f32`: the conversion becomes `F2I.FTZ.U32.NTZ -R0` and rounds to nearest, so 1.57 becomes 2 | all 16 |
| `set-int-as-float.ptx` | `set.eq.u32.s32` writes ffffffff for true. Read by a float compare, that is a NaN; ptxas treats it as a plain "true" | all 16 |
| `set-float-as-int.ptx` | `set.ge.f32.f32` writes 3f800000 for true. Converted with `cvt.rn.f32.u32` that is 1065353216.0; ptxas converts 1. Needs a division after it | all 16 |
| `set-int-eq-one.ptx` | `set.ge.u32.s32` then `setp.eq.b32 s, 1`: ptxas takes the ffffffff of `set` for 1 | 12.0.140 to 13.3.73. Correct from 13.4.92 |
| `branch-one-or-ones.ptx` | A branch that stores 3f800000 on one side and ffffffff on the other stores ffffffff on both | 12.0.140 to 13.3.73. Correct from 13.4.92 |
| `predset.ptx` | `@p set.neu.f32.f32 d, ...` changes `d` when `p` is false | all 16, and at -O0 too |
| `predtestp.ptx` | `@p testp.finite.f32 q, x` changes `q` when `p` is false | all 16, and at -O0 too |

The last two are wrong at every level, so they are compared with the `-ref` file beside
them, which writes the guard as a branch. nvcc and LLVM do not put a guard on these
instructions as far as I have seen, so only hand-written PTX is affected.

Two more kernels from the fuzzer, where a folded `and` or `xor` on the sign bit reads its
register after it was overwritten, have their own folder:
[../overwritten-register](../overwritten-register/).

The four `set` and `selp.b32` files and `branch-one-or-ones.ptx` have one thing in common:
a register that holds one of two constants is handled as a true/false value, and the
instruction that reads it gets "true" in its own type (1, 1.0 or all ones) in place of the
bits that were written.

## C++ for `cvt-rzi-rounding.ptx`

Not found. In PTX the bug needs a `.ftz` add, multiply or fma, then `neg.ftz.f32`, then
`min.ftz.f32` or `max.ftz.f32` of that value with itself, then `cvt.rzi`. `cvt.rzi.ftz` is
wrong as well, and so is a min of two registers that hold the same value. A min against a
constant is correct. nvcc folds `fminf(t, t)` away, and nine kernels that clamp a negated
sum or product before converting it gave the same results as `-Xptxas -O0` at the default
flags, with `--ftz=true` and with `--use_fast_math` (3,249 inputs each).

## The overnight run

One run of `tools/ptxfuzz` (seed 2, generator `ptx`, about 415,000 kernels in 5 hours 40
minutes of fuzzing) put 2,939 wrong kernels into the bugs it already knew and into 136
groups it called new. I ran the reduced kernel of each group again with 12.9.86 and
13.5.79 and sorted them by hand:

- 80 become correct when the two constants of a `set`, a `selp` or a two-sided branch are
  hidden from ptxas. They are the true/false handling above. 20 of the 80 are correct
  with 13.5.79.
- About 20 are the sign-of-zero, flush-to-zero and abs/neg cases of this repository in a
  shape the fuzzer did not recognise. Three of them are new files in `sign-of-zero/more`
  and `flush-to-zero/more`.
- 3 are wrong only with 13.5.79 and not 12.9.86; two of them are the overwritten register
  in [../overwritten-register](../overwritten-register/).
- 2 are an integer `min`/`max` pair that only 12.9.86 gets wrong.
- 22 did not show a difference between -O0 and -O3 when run again. Eight of those are
  large kernels that the fuzzer's interpreter disagrees with at every level, and I have
  not worked out which side is right. The four others I looked at are wrong at -O1 only
  with 12.9.86.
- 2 took too long to run again and I left them.
- I left out a chain of unmarked `mul.f32` that ptxas regroups (the manual allows unmarked
  arithmetic to be optimised), and a `selp.b32` that changes a NaN's payload.

Other people fuzz ptxas as well, and some of these may already be known to NVIDIA.
`set-int-eq-one.ptx` looks like FuzzX's m013 and `branch-one-or-ones.ptx` like its m085;
both are correct from 13.4.92. I found none of the others among the 87 cases
FuzzX publishes; see the top-level README.

## Not verified

- Any GPU other than an RTX 4070 Laptop (sm_89, driver 620.85.02).
