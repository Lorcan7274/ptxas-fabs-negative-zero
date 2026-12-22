# Variants

GPU results for `sm_89`. Each cell is the -O3 build; `ok` means all 300 inputs matched the value computed in
Python under flush-to-zero rules (values are hexadecimal). Releases are grouped when their wrong results are identical on every variant at
every level.

- -O0: every build was correct.
- -O1 and -O2: differ from -O3 for: `loop body, run (w & 3) times` (ptxas 12.0.140 to 13.5.79, -O1: ok)
- Builds that did not assemble or load: 0

| variant | ptxas 12.0.140 to 13.5.79 | driver JIT |
|---|---|---|
| **compare against zero** | | |
| `y eq 0` | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) |
| `y ne 0` | **wrong** (90/300; y=00000001 w=0 z=0: got 22, want 21) | **wrong** (90/300; y=00000001 w=0 z=0: got 22, want 21) |
| `y lt 0` | **wrong** (20/300; y=80000001 w=0 z=0: got 22, want 21) | **wrong** (20/300; y=80000001 w=0 z=0: got 22, want 21) |
| `y le 0` | **wrong** (70/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (70/300; y=00000001 w=0 z=0: got 21, want 22) |
| `y gt 0` | **wrong** (70/300; y=00000001 w=0 z=0: got 22, want 21) | **wrong** (70/300; y=00000001 w=0 z=0: got 22, want 21) |
| `y ge 0` | **wrong** (20/300; y=80000001 w=0 z=0: got 21, want 22) | **wrong** (20/300; y=80000001 w=0 z=0: got 21, want 22) |
| `y equ 0` | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) |
| `y neu 0` | **wrong** (90/300; y=00000001 w=0 z=0: got 22, want 21) | **wrong** (90/300; y=00000001 w=0 z=0: got 22, want 21) |
| `y ltu 0` | **wrong** (20/300; y=80000001 w=0 z=0: got 22, want 21) | **wrong** (20/300; y=80000001 w=0 z=0: got 22, want 21) |
| `y leu 0` | **wrong** (70/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (70/300; y=00000001 w=0 z=0: got 21, want 22) |
| `y gtu 0` | **wrong** (70/300; y=00000001 w=0 z=0: got 22, want 21) | **wrong** (70/300; y=00000001 w=0 z=0: got 22, want 21) |
| `y geu 0` | **wrong** (20/300; y=80000001 w=0 z=0: got 21, want 22) | **wrong** (20/300; y=80000001 w=0 z=0: got 21, want 22) |
| `y num 0` | ok | ok |
| `y nan 0` | ok | ok |
| **other operands** | | |
| `y eq 1e-45 (a subnormal constant)` | **wrong** (100/300; y=00000000 w=0 z=0: got 21, want 22) | **wrong** (100/300; y=00000000 w=0 z=0: got 21, want 22) |
| `y gt -1e-45` | **wrong** (90/300; y=00000000 w=0 z=0: got 22, want 21) | **wrong** (90/300; y=00000000 w=0 z=0: got 22, want 21) |
| `y lt FLT_MIN` | ok | ok |
| `y eq z (two registers)` | **wrong** (60/300; y=00000000 w=0 z=1: got 21, want 22) | **wrong** (60/300; y=00000000 w=0 z=1: got 21, want 22) |
| `y gt z (two registers)` | **wrong** (38/300; y=00000001 w=0 z=0: got 22, want 21) | **wrong** (38/300; y=00000001 w=0 z=0: got 22, want 21) |
| `y neu z (two registers)` | **wrong** (60/300; y=00000000 w=0 z=1: got 22, want 21) | **wrong** (60/300; y=00000000 w=0 z=1: got 22, want 21) |
| **block shape** | | |
| `control: no branch around the compare` | ok | ok |
| `if without else` | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) |
| `if/else, compare in both arms` | **wrong** (135/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (135/300; y=00000001 w=0 z=0: got 21, want 22) |
| `two nested ifs` | **wrong** (72/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (72/300; y=00000001 w=0 z=0: got 21, want 22) |
| `the guard is a float compare (z > 0.5)` | **wrong** (108/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (108/300; y=00000001 w=0 z=0: got 21, want 22) |
| `predicated instructions instead of a branch` | ok | ok |
| `loop body, run (w & 3) times` | **wrong** (90/300; y=00000001 w=7 z=0: got 65, want 66) | **wrong** (90/300; y=00000001 w=7 z=0: got 65, want 66) |
| **use of the result** | | |
| `select 1 or 0, then add 33 (repro.ptx)` | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) | **wrong** (90/300; y=00000001 w=0 z=0: got 21, want 22) |
| `select 5 or 9, then add 33` | **wrong** (90/300; y=00000001 w=0 z=0: got 2a, want 26) | **wrong** (90/300; y=00000001 w=0 z=0: got 2a, want 26) |
| `select 1 or 0, then add a register (z)` | **wrong** (90/300; y=00000001 w=0 z=0: got 0, want 1) | **wrong** (90/300; y=00000001 w=0 z=0: got 0, want 1) |
| `select 1 or 0, then subtract 33` | **wrong** (90/300; y=00000001 w=0 z=0: got ffffffdf, want ffffffe0) | **wrong** (90/300; y=00000001 w=0 z=0: got ffffffdf, want ffffffe0) |
| `select 1 or 0, stored as it is` | ok | ok |
| `select 1 or 0, then or 32` | ok | ok |
| `select 1 or 0, then xor 33` | ok | ok |
| `select 1 or 0, then shift left by 5` | ok | ok |
| `select yields 34 or 33 directly, no add` | ok | ok |
| `branch on the result` | ok | ok |
| `result ANDed with a second .ftz compare` | ok | ok |
| `three guarded compares of y, one per bit of w` | **wrong** (90/300; y=00000001 w=7 z=0: got 1, want 7) | **wrong** (90/300; y=00000001 w=7 z=0: got 1, want 7) |
| **other .ftz instructions inside the block (result bits)** | | |
| `add: y + 0.0` | ok | ok |
| `sub: y - 0.0` | ok | ok |
| `mul: y * 1.0` | ok | ok |
| `fma: y * 1.0 + 0.0` | ok | ok |
| `abs` | ok | ok |
| `neg` | ok | ok |
| `max(y, y)` | ok | ok |
| `min(y, y)` | ok | ok |
| `div: y / 1.0` | ok | ok |
| `sqrt` | ok | ok |
| `cvt to f64 and back` | ok | ok |
| **type** | | |
| `f16: y eq 0` | ok | ok |
