# GPU results

NVIDIA GeForce RTX 4070 Laptop GPU, 620.85.02 (sm_89). Other architectures were not run; see `coverage.md` for what their SASS shows.

## repro.ptx with every ptxas release

```
$ python3 run.py --ptxas <each release>
ptxas 12.0.140 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.0.140 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.0.140 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.0.140 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.1.105 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.1.105 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.1.105 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.1.105 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.2.91 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.2.91 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.2.91 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.2.91 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.2.140 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.2.140 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.2.140 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.2.140 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.3.107 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.3.107 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.3.107 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.3.107 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.4.131 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.4.131 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.4.131 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.4.131 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.5.82 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.5.82 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.5.82 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.5.82 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.6.85 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.6.85 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.6.85 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.6.85 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.8.93 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.8.93 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.8.93 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.8.93 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.9.86 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.9.86 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.9.86 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.9.86 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.0.88 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.0.88 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.0.88 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.0.88 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.1.115 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.1.115 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.1.115 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.1.115 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.2.86 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.2.86 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.2.86 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.2.86 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.3.73 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.3.73 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.3.73 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.3.73 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.4.92 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.4.92 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.4.92 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.4.92 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.5.79 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O3: 1/6 inputs wrong over 3 runs
driver JIT: 1/6 inputs wrong over 3 runs
    flag=0x00000000: got 80000000, expected 00000000
```

Five separate runs of `python3 run.py --runs 1 --verbose`, values stored for flag = 0 at -O1, -O2, -O3 and by the
driver JIT in each run:

```
got 80000000 got 80000000 got 80000000 got 80000000 
got 80000000 got 80000000 got 80000000 got 80000000 
got 80000000 got 80000000 got 80000000 got 80000000 
got 80000000 got 80000000 got 80000000 got 80000000 
got 80000000 got 80000000 got 80000000 got 80000000 
```

## select.ptx (the second fold) with every ptxas release

```
$ python3 run.py --ptx select.ptx --ptxas <each release>
ptxas 12.0.140 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.0.140 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.0.140 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.0.140 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.1.105 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.1.105 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.1.105 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.1.105 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.2.91 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.2.91 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.2.91 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.2.91 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.2.140 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.2.140 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.2.140 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.2.140 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.3.107 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.3.107 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.3.107 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.3.107 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.4.131 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.4.131 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.4.131 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.4.131 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.5.82 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.5.82 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.5.82 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.5.82 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.6.85 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.6.85 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.6.85 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.6.85 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.8.93 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.8.93 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.8.93 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.8.93 -O3: 1/6 inputs wrong over 3 runs
ptxas 12.9.86 -O0: 0/6 inputs wrong over 3 runs
ptxas 12.9.86 -O1: 1/6 inputs wrong over 3 runs
ptxas 12.9.86 -O2: 1/6 inputs wrong over 3 runs
ptxas 12.9.86 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.0.88 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.0.88 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.0.88 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.0.88 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.1.115 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.1.115 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.1.115 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.1.115 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.2.86 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.2.86 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.2.86 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.2.86 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.3.73 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.3.73 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.3.73 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.3.73 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.4.92 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.4.92 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.4.92 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.4.92 -O3: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O0: 0/6 inputs wrong over 3 runs
ptxas 13.5.79 -O1: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O2: 1/6 inputs wrong over 3 runs
ptxas 13.5.79 -O3: 1/6 inputs wrong over 3 runs
driver JIT: 1/6 inputs wrong over 3 runs
    flag=0x00000000: got 00000000, expected 80000000
```

## repro.cu

```
$ nvcc  -arch=sm_89 repro.cu -o repro && ./repro
flag=0 s=-0   fabsf(s)            got -0    (80000000)  expected 0     (00000000)  WRONG
flag=0 s=-0   1.0f / fabsf(s)     got -inf  (ff800000)  expected inf   (7f800000)  WRONG
flag=0 s=-0   copysignf(s, 1.0f)  got -0    (80000000)  expected 0     (00000000)  WRONG
flag=1 s=2    fabsf(s)            got 2     (40000000)  expected 2     (40000000)  ok
flag=1 s=2    1.0f / fabsf(s)     got 0.5   (3f000000)  expected 0.5   (3f000000)  ok
flag=1 s=2    copysignf(s, 1.0f)  got 2     (40000000)  expected 2     (40000000)  ok
flag=0 s=-0   fabsf(s)            got -0    (80000000)  expected 0     (00000000)  WRONG
flag=0 s=-0   1.0f / fabsf(s)     got -inf  (ff800000)  expected inf   (7f800000)  WRONG
flag=0 s=-0   copysignf(s, 1.0f)  got -0    (80000000)  expected 0     (00000000)  WRONG
flag=7 s=2    fabsf(s)            got 2     (40000000)  expected 2     (40000000)  ok
flag=7 s=2    1.0f / fabsf(s)     got 0.5   (3f000000)  expected 0.5   (3f000000)  ok
flag=7 s=2    copysignf(s, 1.0f)  got 2     (40000000)  expected 2     (40000000)  ok
FAIL: 6 of 12 wrong

$ nvcc -Xptxas -O0 -arch=sm_89 repro.cu -o repro && ./repro
flag=0 s=-0   fabsf(s)            got 0     (00000000)  expected 0     (00000000)  ok
flag=0 s=-0   1.0f / fabsf(s)     got inf   (7f800000)  expected inf   (7f800000)  ok
flag=0 s=-0   copysignf(s, 1.0f)  got 0     (00000000)  expected 0     (00000000)  ok
flag=1 s=2    fabsf(s)            got 2     (40000000)  expected 2     (40000000)  ok
flag=1 s=2    1.0f / fabsf(s)     got 0.5   (3f000000)  expected 0.5   (3f000000)  ok
flag=1 s=2    copysignf(s, 1.0f)  got 2     (40000000)  expected 2     (40000000)  ok
flag=0 s=-0   fabsf(s)            got 0     (00000000)  expected 0     (00000000)  ok
flag=0 s=-0   1.0f / fabsf(s)     got inf   (7f800000)  expected inf   (7f800000)  ok
flag=0 s=-0   copysignf(s, 1.0f)  got 0     (00000000)  expected 0     (00000000)  ok
flag=7 s=2    fabsf(s)            got 2     (40000000)  expected 2     (40000000)  ok
flag=7 s=2    1.0f / fabsf(s)     got 0.5   (3f000000)  expected 0.5   (3f000000)  ok
flag=7 s=2    copysignf(s, 1.0f)  got 2     (40000000)  expected 2     (40000000)  ok
PASS: 0 of 12 wrong

```

## nvcc flags

`repro.cu` built with each flag:

| nvcc flags | result |
|---|---|
| (none) | FAIL: 6 of 12 wrong |
| -O0 | FAIL: 6 of 12 wrong |
| -O1 | FAIL: 6 of 12 wrong |
| -O2 | FAIL: 6 of 12 wrong |
| -O3 | FAIL: 6 of 12 wrong |
| -Xptxas -O1 | FAIL: 6 of 12 wrong |
| -Xptxas -O2 | FAIL: 6 of 12 wrong |
| -Xptxas -O3 | FAIL: 6 of 12 wrong |
| --use_fast_math | FAIL: 6 of 12 wrong |
| -Xptxas -O0 | PASS: 0 of 12 wrong |
| -G | PASS: 0 of 12 wrong |

`-G` builds for debugging, and `ptxas -g` keeps the absolute value. I did not check what nvcc promises about the
sign of zero under `--use_fast_math`, so that row may not count as the bug.

## Checks on the scripts

Two controls in `controls/`, to show the scripts can tell right from wrong. `control-pass.ptx` is `repro.ptx` with
the absolute value written as `and.b32` with 0x7fffffff, which ptxas keeps. `control-fail.ptx` is `repro.ptx` with
the `abs` removed, so storing -0.0 is what the PTX asks for.

| control | check.sh, sm_89, -O0 to -O3 | run.py, inputs wrong at -O0, -O1, -O2, -O3, driver JIT |
|---|---|---|
| control-pass | PASS (abs kept), PASS (abs kept), PASS (abs kept), PASS (abs kept) | 0/6, 0/6, 0/6, 0/6, 0/6 |
| control-fail | FAIL (stores -0.0), FAIL (stores -0.0), FAIL (stores -0.0), FAIL (stores -0.0) | 1/6, 1/6, 1/6, 1/6, 1/6 |
