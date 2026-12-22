# GPU results

NVIDIA GeForce RTX 4070 Laptop GPU, 620.85.02 (sm_89). Other architectures were not run; see `coverage.md` for what their SASS shows.

## repro.ptx with every ptxas release

```
$ python3 run.py --ptxas <each release>
ptxas 12.0.140 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.0.140 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.0.140 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.0.140 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.1.105 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.1.105 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.1.105 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.1.105 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.2.91 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.2.91 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.2.91 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.2.91 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.2.140 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.2.140 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.2.140 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.2.140 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.3.107 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.3.107 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.3.107 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.3.107 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.4.131 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.4.131 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.4.131 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.4.131 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.5.82 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.5.82 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.5.82 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.5.82 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.6.85 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.6.85 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.6.85 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.6.85 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.8.93 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.8.93 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.8.93 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.8.93 -O3: 8/36 inputs wrong over 3 runs
ptxas 12.9.86 -O0: 0/36 inputs wrong over 3 runs
ptxas 12.9.86 -O1: 8/36 inputs wrong over 3 runs
ptxas 12.9.86 -O2: 8/36 inputs wrong over 3 runs
ptxas 12.9.86 -O3: 8/36 inputs wrong over 3 runs
ptxas 13.0.88 -O0: 0/36 inputs wrong over 3 runs
ptxas 13.0.88 -O1: 8/36 inputs wrong over 3 runs
ptxas 13.0.88 -O2: 8/36 inputs wrong over 3 runs
ptxas 13.0.88 -O3: 8/36 inputs wrong over 3 runs
ptxas 13.1.115 -O0: 0/36 inputs wrong over 3 runs
ptxas 13.1.115 -O1: 8/36 inputs wrong over 3 runs
ptxas 13.1.115 -O2: 8/36 inputs wrong over 3 runs
ptxas 13.1.115 -O3: 8/36 inputs wrong over 3 runs
ptxas 13.2.86 -O0: 0/36 inputs wrong over 3 runs
ptxas 13.2.86 -O1: 8/36 inputs wrong over 3 runs
ptxas 13.2.86 -O2: 8/36 inputs wrong over 3 runs
ptxas 13.2.86 -O3: 8/36 inputs wrong over 3 runs
ptxas 13.3.73 -O0: 0/36 inputs wrong over 3 runs
ptxas 13.3.73 -O1: 8/36 inputs wrong over 3 runs
ptxas 13.3.73 -O2: 8/36 inputs wrong over 3 runs
ptxas 13.3.73 -O3: 8/36 inputs wrong over 3 runs
ptxas 13.4.92 -O0: 0/36 inputs wrong over 3 runs
ptxas 13.4.92 -O1: 8/36 inputs wrong over 3 runs
ptxas 13.4.92 -O2: 8/36 inputs wrong over 3 runs
ptxas 13.4.92 -O3: 8/36 inputs wrong over 3 runs
ptxas 13.5.79 -O0: 0/36 inputs wrong over 3 runs
ptxas 13.5.79 -O1: 8/36 inputs wrong over 3 runs
ptxas 13.5.79 -O2: 8/36 inputs wrong over 3 runs
ptxas 13.5.79 -O3: 8/36 inputs wrong over 3 runs
driver JIT: 8/36 inputs wrong over 3 runs
    y=00000001 w=00000000: got 33, expected 34
    y=00000001 w=00000001: got 33, expected 34
    ... 6 more, see --verbose
```

Every wrong value, from `python3 run.py --verbose` with the system ptxas:

```
ptxas 13.5.79 -O0: 0/36 inputs wrong over 3 runs

ptxas 13.5.79 -O1: 8/36 inputs wrong over 3 runs
    y=00000001 w=00000000: got 33, expected 34
    y=00000001 w=00000001: got 33, expected 34
    y=007fffff w=00000000: got 33, expected 34
    y=007fffff w=00000001: got 33, expected 34
    y=80000001 w=00000000: got 33, expected 34
    y=80000001 w=00000001: got 33, expected 34
    y=807fffff w=00000000: got 33, expected 34
    y=807fffff w=00000001: got 33, expected 34
ptxas 13.5.79 -O2: 8/36 inputs wrong over 3 runs
    y=00000001 w=00000000: got 33, expected 34
    y=00000001 w=00000001: got 33, expected 34
    y=007fffff w=00000000: got 33, expected 34
    y=007fffff w=00000001: got 33, expected 34
    y=80000001 w=00000000: got 33, expected 34
    y=80000001 w=00000001: got 33, expected 34
    y=807fffff w=00000000: got 33, expected 34
    y=807fffff w=00000001: got 33, expected 34
ptxas 13.5.79 -O3: 8/36 inputs wrong over 3 runs
    y=00000001 w=00000000: got 33, expected 34
    y=00000001 w=00000001: got 33, expected 34
    y=007fffff w=00000000: got 33, expected 34
    y=007fffff w=00000001: got 33, expected 34
    y=80000001 w=00000000: got 33, expected 34
    y=80000001 w=00000001: got 33, expected 34
    y=807fffff w=00000000: got 33, expected 34
    y=807fffff w=00000001: got 33, expected 34
driver JIT: 8/36 inputs wrong over 3 runs
    y=00000001 w=00000000: got 33, expected 34
    y=00000001 w=00000001: got 33, expected 34
    y=007fffff w=00000000: got 33, expected 34
    y=007fffff w=00000001: got 33, expected 34
    y=80000001 w=00000000: got 33, expected 34
    y=80000001 w=00000001: got 33, expected 34
    y=807fffff w=00000000: got 33, expected 34
    y=807fffff w=00000001: got 33, expected 34
```

Five more runs of `python3 run.py --runs 1`, inputs wrong at -O0, -O1, -O2, -O3 and with the driver JIT:

```
0/36 8/36 8/36 8/36 8/36 
0/36 8/36 8/36 8/36 8/36 
0/36 8/36 8/36 8/36 8/36 
0/36 8/36 8/36 8/36 8/36 
0/36 8/36 8/36 8/36 8/36 
```

## repro.cu

```
$ nvcc --ftz=true -arch=sm_89 repro.cu -o repro && ./repro
values 0            1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  -1.00053e-42 0            zeros counted inside ifs: 2  without ifs: 3  expected 3  WRONG
values 1.4013e-45   1e-39        -9.99967e-42 zeros counted inside ifs: 1  without ifs: 3  expected 3  WRONG
FAIL: 2 of 4 rows wrong
exit status 1

$ nvcc --ftz=true -Xptxas -O0 -arch=sm_89 repro.cu -o repro && ./repro
values 0            1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  -1.00053e-42 0            zeros counted inside ifs: 3  without ifs: 3  expected 3  ok
values 1.4013e-45   1e-39        -9.99967e-42 zeros counted inside ifs: 3  without ifs: 3  expected 3  ok
PASS: 0 of 4 rows wrong
exit status 0

$ nvcc -arch=sm_89 repro.cu -o repro && ./repro
values 0            1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  1            2            zeros counted inside ifs: 0  without ifs: 0  expected 1  not flushed
values 9.99995e-41  -1.00053e-42 0            zeros counted inside ifs: 1  without ifs: 1  expected 3  not flushed
values 1.4013e-45   1e-39        -9.99967e-42 zeros counted inside ifs: 0  without ifs: 0  expected 3  not flushed
NOT TESTED: subnormals were not flushed to zero. Build with --ftz=true.
exit status 2

```

The last build has no flush-to-zero flag. Its two counts agree on every row, which is the control: without
`.ftz` in the PTX there is nothing to lose.

## nvcc flags

`repro.cu` built with each set of flags:

| nvcc flags | result |
|---|---|
| --ftz=true | FAIL: 2 of 4 rows wrong |
| --ftz=true -O0 | FAIL: 2 of 4 rows wrong |
| --ftz=true -O1 | FAIL: 2 of 4 rows wrong |
| --ftz=true -O2 | FAIL: 2 of 4 rows wrong |
| --ftz=true -O3 | FAIL: 2 of 4 rows wrong |
| --use_fast_math | FAIL: 2 of 4 rows wrong |
| --ftz=true -Xptxas -O1 | FAIL: 2 of 4 rows wrong |
| --ftz=true -Xptxas -O2 | FAIL: 2 of 4 rows wrong |
| --ftz=true -Xptxas -O3 | FAIL: 2 of 4 rows wrong |
| --ftz=true -Xptxas -O0 | PASS: 0 of 4 rows wrong |
| --ftz=true -G | PASS: 0 of 4 rows wrong |
| (none) | NOT TESTED: subnormals were not flushed to zero. Build with --ftz=true. |
| --ftz=false | NOT TESTED: subnormals were not flushed to zero. Build with --ftz=true. |

## Checks on the scripts

Two controls in `controls/`, to show the scripts can tell right from wrong. `control-pass.ptx` is `repro.ptx` with
the select producing 34 or 33 directly, a shape ptxas compiles correctly. `control-fail.ptx` is `repro.ptx` with
`.ftz` removed from the compare, so comparing the subnormal as itself is what the PTX asks for.

| control | check.sh, sm_89, -O0 to -O3 | run.py, inputs wrong at -O0, -O1, -O2, -O3, driver JIT |
|---|---|---|
| control-pass | PASS (FSETP.EQ.FTZ.AND), PASS (FSETP.NEU.FTZ.AND), PASS (FSETP.NEU.FTZ.AND), PASS (FSETP.NEU.FTZ.AND) | 0/36, 0/36, 0/36, 0/36, 0/36 |
| control-fail | FAIL (FSETP.EQ.AND), FAIL (FSETP.NEU.AND), FAIL (FSETP.NEU.AND), FAIL (FSETP.NEU.AND) | 8/36, 8/36, 8/36, 8/36, 8/36 |
