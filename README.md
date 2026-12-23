# ptxas miscompiles

Places where NVIDIA's `ptxas` produces wrong code at -O1 and above, which is what `nvcc`
uses by default. Each folder holds one family: a README, small PTX files that show it, and
where I found one, the CUDA C++ that reaches it. Reported to NVIDIA: the NaN compare fold as bug 7347323 and the flush-to-zero
compares as bug 7347327. The others are not reported yet.

Everything was run on one GPU, an RTX 4070 Laptop (sm_89, driver 620.85.02), with 16 ptxas
releases from 12.0.140 to 13.5.79 and with the driver's JIT compiler. -O0 is correct in
every case except the two marked below.

| folder | what goes wrong | C++ at default nvcc flags | releases |
|---|---|---|---|
| [sign-of-zero](sign-of-zero/) | A select between 1.0 or -1.0 and -0.0 stores +0.0 | `-(c ? 1.0f : 0.0f)` gives +0.0; dividing by it gives +inf where -inf is due | all 16 |
| [sign-of-zero](sign-of-zero/) | `abs` is dropped from a value ptxas takes to be non-negative, so -0.0 stays -0.0 | `fabsf(c ? 2.0f : -0.0f)` gives -0.0 | all 16 |
| [flush-to-zero](flush-to-zero/) | A `.ftz` compare is emitted without the flag, in at least three ways | with `--ftz=true` or `--use_fast_math`, a division guard returns NaN | all 16; one way only from 12.5.82 |
| [nan-compare](nan-compare/) | An ordered compare is folded to true for NaN | `w = x*x; if (!(w >= 0.0f)) w = 0.0f;` lets NaN through | all 16 |
| [clamp](clamp/) | `max(min(x, 1), 0)` becomes a saturating add | `fmaxf(fminf(NaN, 1.0f), 0.0f)` gives 0, not 1 | all 16 |
| [constant-folding](constant-folding/) | Two constant expressions are folded to the wrong value | not looked for | all 16; one case correct in 13.0.88 to 13.4.92 |
| [overwritten-register](overwritten-register/) | An `and` or `xor` on the sign bit is folded into a later float instruction and reads its register after it was overwritten: sqrt(1.0) comes out as 0.5 | not found in six tries | 13.1.115 to 13.5.79 |
| [found-by-fuzzer](found-by-fuzzer/) | Eleven kernels from a random PTX generator, among them a conversion that rounds the wrong way and two that are wrong at -O0 too | not looked for | see the folder |

A separate bug, where SASS reads registers that nothing wrote, has its own repository:
https://github.com/Lorcan7274/ptxas-copysign-unwritten-predicate

## Running the PTX files

[tools/ptxdiff.py](tools/ptxdiff.py) builds a PTX file with ptxas at -O0 to -O3, loads it
through the driver JIT as well, runs every build on the GPU over a grid of inputs and
prints how many inputs differ from the -O0 build:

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

It needs Python 3 and an NVIDIA driver, nothing else. It looks for releases under
`~/ptxas-versions/<version>/nvidia/cuda_nvcc/bin/ptxas` (the layout of the
`nvidia-cuda-nvcc` wheels) and falls back to the `ptxas` in PATH. `--arch` sets the
target, `--all` uses every release, `--sass 13.5.79:3` prints the SASS.
`tools/run-all.sh FOLDER` runs every file of a folder; its output is the `results.txt`
in each folder.

[tools/ptxfuzz](tools/ptxfuzz/) is the fuzzer that found the kernels in `found-by-fuzzer/`.
It generates random PTX, runs every build on the GPU and compares the results with its own
interpreter of PTX. Its README says what it needs and how to read its output.
`tools/sasscheck.py` reads the SASS of a cubin and reports a read of a register that nothing wrote.

The `sign-of-zero` and `flush-to-zero` folders were written first and have their own
scripts and a `results/` folder as well.

## Workarounds

- `nvcc -Xptxas -O0` gave correct results for every C++ example here. It turns ptxas
  optimization off for the whole file.
- For PTX loaded through the driver, `CU_JIT_OPTIMIZATION_LEVEL` 0 gave correct results
  for every file here except the two that are wrong at -O0.
- Each folder lists the source changes I found for that case.

## Other work on ptxas

Projects I know of that test ptxas with generated programs: CUDAsmith, FuzzX, and
"Optimization-Targeted Fuzzing of Closed-Source CUDA Compilers with Parameterized
Templates" (Zhang et al., 2026).

I read the 87 ptxas cases FuzzX publishes (its `ptx/known-miscompiles` folder, commit
ee2d7ca of 6 August 2026). Almost all of them are about integer instructions and loops;
none uses a NaN, a negative zero, a subnormal or `copysign`. Two files in
`found-by-fuzzer/` look like bugs FuzzX already lists, and both are correct from 13.4.92:

- `set-int-eq-one.ptx` looks like m013, where the ffffffff that `set` writes is taken
  for 1. m047 is the same with `selp.b32`.
- `branch-one-or-ones.ptx` looks like m085, where a register set to the bits of 1.0f
  keeps or loses that value across a branch.

The other files in `found-by-fuzzer/` that involve `set` or `selp.b32` are still wrong
with 13.5.79 and go wrong in a float instruction, which none of the FuzzX cases does. I
count them as related but not the same. I found nothing in FuzzX's list that matches the
other folders. m061 is a guarded `neg.f32` that is wrong at -O0, like the two guarded
kernels in `found-by-fuzzer/`; a guarded `neg.f32` gave correct results in my test, so I
count it as a different bug.

This was a comparison by reading, not by running their files. I have not compared with
the bugs the other two projects found, so some of these may still be known to NVIDIA.

## Not verified

- Any GPU other than sm_89. Where a folder mentions other architectures, that comes from
  reading SASS, not from running it.
- ptxas releases older than 12.0.140, and 12.7.
- nvcc front ends other than 13.5.79.

## License

MIT. See [LICENSE](LICENSE).
