# A folded sign operation reads its register after it was overwritten

Not yet reported to NVIDIA.

At -O1 and above, ptxas folds an `and.b32` with 0x7fffffff, or an `xor.b32` with 0x80000000,
into the float instruction that uses the result, as an absolute value or a negation of the
source register (`|R|` or `-R` in the SASS). When the source register is assigned again
between the two instructions, the float instruction reads the new value. Ordinary numbers
come out wrong: sqrt(1.0) is 0.5 and sqrt(0.5) is 0.354 in the first file.

This is new in 13.1.115. The five releases from 13.1.115 through 13.5.79 and the driver's
JIT compiler do it; the eleven from 12.0.140 through 13.0.88 are correct. -O0 is correct.

| file | PTX | result |
|---|---|---|
| `sqrt-after-overwrite.ptx` | `and.b32 t, x, 0x7fffffff`, then `x = 0` on one path, then `sqrt.rn.f32` of `t` | sqrt(1.0) = 0.5, sqrt(0.5) = 0.354 |
| `loop-reorder.ptx` | the `and` and `w = 0` in a loop, `min.f32` of `t` after it | 0 where 1.4e-45 and other values are expected |
| `add-after-loop.ptx` | the `and`, then `selp.b32 w, 0, w, p` in a loop, then `add.f32` of `t` | 0 where 1.4e-45 is expected |
| `neg-min-in-loop.ptx` | `xor.b32 t, w, 0x80000000`, then `min.f32 m, t, w` and `w = 1.0` in a loop | min(-1.0, 1.0) in place of min(-x, 1.0). -O1 only |
| `sqrt-abs-ok.ptx` | the first file with `abs.f32` in place of the `and` | correct |
| `sqrt-no-store-ok.ptx` | the first file without its guarded store | correct |

`tools/run-all.sh overwritten-register` prints the tables in [results.txt](results.txt).
The expected value is worked out in the comment at the top of each file.

## What the SASS shows

`add-after-loop.ptx`, ptxas 13.5.79 -O3. R5 holds `w`. The `and` is gone, and the add reads
`|R5|` after the `SEL` has written the new `w` to R5:

```
SEL R5, R5, RZ, !P0 ;
...
FADD R7, RZ, |R5| ;
```

`neg-min-in-loop.ptx`, ptxas 13.5.79 -O1. R4 holds `w`. The `xor` before the loop is gone,
and each pass negates whatever R4 holds at that time:

```
FMNMX R5, -R4, R4, PT ;
IMAD.MOV.U32 R4, RZ, RZ, 0x3f800000 ;
```

## What triggers it

All four files assign the source register a second time, as hand-written PTX and PTX with
loops do. I have not found the smallest form. Two changes to `sqrt-after-overwrite.ptx`
make it correct, and both are in this folder: `abs.f32` in place of the `and`, and leaving
out the guarded store that comes before the `and`.

## C++

Not found. I wrote six CUDA C++ kernels in these shapes (the mask or the sign flip through
`__float_as_uint`, a conditional or a loop that assigns the variable again, then `sqrtf` or
`fminf`) and compared nvcc 13.5.79 at its default settings with `-Xptxas -O0` over 5,880
inputs. The results were the same. That does not show nvcc cannot reach it.

## How they were found

`sqrt-after-overwrite.ptx` and `loop-reorder.ptx` come from the first overnight run of
[tools/ptxfuzz](../tools/ptxfuzz/) (seed 2), `add-after-loop.ptx` and `neg-min-in-loop.ptx`
from a second run (seed 3, about 402,000 kernels). The fuzzer reduced them; I renumbered
the inputs of the last two and did not reduce any of them further.

## Workarounds

- `-O0` for ptxas, or `CU_JIT_OPTIMIZATION_LEVEL` 0 for PTX loaded through the driver.
- A ptxas release up to 13.0.88.
- In PTX, `abs.f32` in place of the `and` made the first file correct. I did not try
  `neg.f32` in place of the `xor`.

## Not verified

- Any GPU other than an RTX 4070 Laptop (sm_89, driver 620.85.02).
- That the four files are one bug. They share the SASS pattern above and the release where
  they start; I have not seen ptxas's own passes.
- 12.7, and releases between 13.0.88 and 13.1.115 if there are any.
