# ptxas miscompiles

Wrong code from NVIDIA's `ptxas` at -O1 and above, which is what `nvcc` uses by default.
One folder per bug: a README, small PTX files that show it, and C++ where I found some.

Tested on one GPU, an RTX 4070 Laptop (sm_89, driver 620.85.02), with 16 ptxas releases
from 12.0.140 to 13.5.79 and the driver's JIT compiler. -O0 is correct unless a row says
otherwise.

Reported to NVIDIA: nan-compare (bug 7347323) and flush-to-zero (bug 7347327). The rest
are not reported yet.

| folder | what goes wrong | C++ (default nvcc flags unless noted) | releases |
|---|---|---|---|
| [sign-of-zero](sign-of-zero/) | A select between 1.0 or -1.0 and -0.0 stores +0.0 | `-(c ? 1.0f : 0.0f)` gives +0.0, and dividing by it gives +inf | all 16 |
| [sign-of-zero](sign-of-zero/) | `abs` is dropped from a value ptxas takes to be non-negative, so -0.0 stays -0.0 | `fabsf(c ? 2.0f : -0.0f)` gives -0.0 | all 16 |
| [flush-to-zero](flush-to-zero/) | A `.ftz` compare is emitted without the flag, in at least three ways | with `--ftz=true` or `--use_fast_math`, a division guard returns NaN | all 16; one way only from 12.5.82 |
| [nan-compare](nan-compare/) | An ordered compare is folded to true for NaN | `w = x*x; if (!(w >= 0.0f)) w = 0.0f;` lets NaN through | all 16 |
| [clamp](clamp/) | `max(min(x, 1), 0)` becomes a saturating add | `fmaxf(fminf(NaN, 1.0f), 0.0f)` gives 0, should be 1 | all 16 |
| [constant-folding](constant-folding/) | Two constant expressions are folded to the wrong value | `__fsub_rn(__fadd_rn(16777218.0f, 1.0f), 1.0f)` gives 16777219, should be 16777220. With `--ftz=true`, `1.4e-45f * inf` gives inf, should be NaN | all 16; the first one is correct in 13.0.88 to 13.4.92 |
| [overwritten-register](overwritten-register/) | An `and` or `xor` on the sign bit is folded into a later float instruction and reads its register after it was overwritten. sqrt(1.0) comes out as 0.5 | none found in six tries | 13.1.115 to 13.5.79 |
| [found-by-fuzzer](found-by-fuzzer/) | Eleven kernels from a random PTX generator. One rounds a conversion the wrong way, two are wrong at -O0 too | none found for the rounding one in nine tries; not tried for the rest | see the folder |

One more bug, where SASS reads registers that nothing wrote, has its own repository:
https://github.com/Lorcan7274/ptxas-copysign-unwritten-predicate

## Running the PTX files

[tools/ptxdiff.py](tools/ptxdiff.py) builds a PTX file at -O0 to -O3, runs every build and
the driver JIT on the GPU, and counts the inputs where a build differs from -O0:

```
$ python3 tools/ptxdiff.py clamp/clamp-nan.ptx
== clamp/clamp-nan.ptx  (entry k, in=1 out=1, 32 cases, sm_89, reference: 13.5.79 -O0)
ptxas     -O0        -O1        -O2        -O3
12.1.105  ok         5          5          5
12.6.85   ok         5          5          5
12.9.86   ok         5          5          5
13.5.79   ok         5          5          5
driver JIT: 5    driver JIT at optimization level 0: ok
differences first seen in 12.1.105 -O1 (5 cases):
   in=[7fc00000] want=[3f800000] got=[00000000]
```

It needs Python 3 and an NVIDIA driver. It looks for releases under
`~/ptxas-versions/<version>/nvidia/cuda_nvcc/bin/ptxas` (the layout of the
`nvidia-cuda-nvcc` wheels) and falls back to the `ptxas` in PATH. `--all` uses every
release, `--arch` sets the target, `--sass 13.5.79:3` prints the SASS.

- `tools/run-all.sh FOLDER` runs every file in a folder. Its output is that folder's
  `results.txt`.
- [tools/ptxfuzz](tools/ptxfuzz/) is the fuzzer behind `found-by-fuzzer/` and
  `overwritten-register/`. It has its own README.
- `tools/sasscheck.py` reports SASS that reads a register nothing wrote.

`sign-of-zero` and `flush-to-zero` were written first and have their own scripts and a
`results/` folder.

## Workarounds

- `nvcc -Xptxas -O0` fixed every C++ example here. It turns ptxas optimization off for the
  whole file.
- For PTX loaded through the driver, `CU_JIT_OPTIMIZATION_LEVEL` 0 fixed every file except
  the two that are wrong at -O0.
- Each folder lists the source changes I found for its case.

## Other work on ptxas

Other fuzzers for ptxas that I know of: CUDAsmith, FuzzX, and Zhang et al. 2026
("Optimization-Targeted Fuzzing of Closed-Source CUDA Compilers with Parameterized
Templates").

I read the 87 cases FuzzX publishes (commit ee2d7ca, 6 August 2026) without running them.
Two files in `found-by-fuzzer/` look like theirs, and both are fixed from 13.4.92:
`set-int-eq-one.ptx` (their m013) and `branch-one-or-ones.ptx` (their m085). Nothing else
here matched. I have not checked the other two projects, so NVIDIA may already know some
of these.

## Not verified

- Any GPU other than sm_89. Where a folder mentions other architectures, that comes from
  reading SASS.
- ptxas releases older than 12.0.140, and 12.7.
- nvcc front ends other than 13.5.79.

## License

MIT. See [LICENSE](LICENSE).
