# Variants

GPU results for `sm_89`. Each cell is the -O3 build; `ok` means all 6 inputs matched the value computed in
Python (values are hexadecimal). Releases are grouped when their wrong results are identical on every variant at
every level.

- -O0: every build was correct.
- -O1 and -O2: the same results as -O3 for every variant and release.
- Builds that did not assemble or load: 0

| variant | ptxas 12.0.140 to 12.6.85 | ptxas 12.8.93 to 13.5.79 | driver JIT |
|---|---|---|---|
| **plain select, no abs** | | | |
| `store (flag ? 2.0 : -0.0)` | ok | ok | ok |
| `store (flag ? -2.0 : -0.0)` | ok | ok | ok |
| `store (flag ? -2.0 : +0.0)` | ok | ok | ok |
| `store (flag ? 2.0 : +0.0)` | ok | ok | ok |
| `store (flag ? +0.0 : -0.0)` | ok | ok | ok |
| `store (flag ? -1.0 : -0.0)` | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) |
| `store (flag ? -0.0 : -1.0)` | **wrong** (4/6; flag=0x1: got 0, want 80000000) | **wrong** (4/6; flag=0x1: got 0, want 80000000) | **wrong** (4/6; flag=0x1: got 0, want 80000000) |
| `store (flag ? 1.0 : -0.0)` | **wrong** (2/6; flag=0x0: got 0, want 80000000) | ok | ok |
| `store (flag ? -0.0 : 1.0)` | **wrong** (4/6; flag=0x1: got 0, want 80000000) | ok | ok |
| `store (flag ? 1.0 : +0.0)` | ok | ok | ok |
| `store (flag ? -1.0 : +0.0)` | ok | ok | ok |
| **abs: constants** | | | |
| `abs(flag ? 2.0 : -0.0)` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? -0.0 : 2.0)` | **wrong** (4/6; flag=0x1: got 80000000, want 0) | **wrong** (4/6; flag=0x1: got 80000000, want 0) | **wrong** (4/6; flag=0x1: got 80000000, want 0) |
| `abs(flag ? 0.5 : -0.0)` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? 3.0 : -0.0)` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? 42.0 : -0.0)` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? FLT_MAX : -0.0)` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? FLT_MIN : -0.0)` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? 1e-45 : -0.0)` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? +inf : -0.0)` | ok | ok | ok |
| `abs(flag ? -2.0 : -0.0)` | ok | ok | ok |
| `abs(flag ? +0.0 : -0.0)` | ok | ok | ok |
| `abs(flag ? NaN : -0.0)` | ok | ok | ok |
| `abs(flag ? 2.0 : -2.0)` | ok | ok | ok |
| `abs(flag ? -3.0 : -2.0)` | ok | ok | ok |
| `abs(flag ? 2.0 : -1e-45)` | ok | ok | ok |
| `abs(flag ? -2.0 : +0.0)` | ok | ok | ok |
| **neg(abs): constants** | | | |
| `neg(abs(flag ? -2.0 : +0.0))` | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) |
| `neg(abs(flag ? +0.0 : -2.0))` | **wrong** (4/6; flag=0x1: got 0, want 80000000) | **wrong** (4/6; flag=0x1: got 0, want 80000000) | **wrong** (4/6; flag=0x1: got 0, want 80000000) |
| `neg(abs(flag ? -0.5 : +0.0))` | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) |
| `neg(abs(flag ? -inf : +0.0))` | ok | ok | ok |
| `neg(abs(flag ? 2.0 : +0.0))` | ok | ok | ok |
| `neg(abs(flag ? -2.0 : -0.0))` | ok | ok | ok |
| **with 1.0 or -1.0 (two folds at once)** | | | |
| `abs(flag ? 1.0 : -0.0)` | ok | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `abs(flag ? -0.0 : 1.0)` | ok | **wrong** (4/6; flag=0x1: got 80000000, want 0) | **wrong** (4/6; flag=0x1: got 80000000, want 0) |
| `neg(abs(flag ? -1.0 : +0.0))` | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) |
| `neg(abs(flag ? -1.0 : -0.0))` | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) | **wrong** (2/6; flag=0x0: got 0, want 80000000) |
| **operation** | | | |
| `neg(flag ? 2.0 : +0.0)` | ok | ok | ok |
| `neg(flag ? 2.0 : -0.0)` | ok | ok | ok |
| `neg(flag ? -2.0 : -0.0)` | ok | ok | ok |
| `abs(neg(flag ? 2.0 : +0.0))` | ok | ok | ok |
| `abs(abs(flag ? 2.0 : -0.0))` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| `copysign(flag ? 2.0 : -0.0, +1.0)` | ok | ok | ok |
| `copysign(flag ? 2.0 : -0.0, variable sign)` | ok | ok | ok |
| `control: (flag ? 2.0 : -0.0) & 0x7fffffff` | ok | ok | ok |
| `control: (flag ? 2.0 : +0.0) ^ 0x80000000` | ok | ok | ok |
| **condition** | | | |
| `abs(flag & 1 ? 2.0 : -0.0)` | **wrong** (4/6; flag=0x0: got 80000000, want 0) | **wrong** (4/6; flag=0x0: got 80000000, want 0) | **wrong** (4/6; flag=0x0: got 80000000, want 0) |
| `abs((int)flag < 0 ? 2.0 : -0.0)` | **wrong** (4/6; flag=0x0: got 80000000, want 0) | **wrong** (4/6; flag=0x0: got 80000000, want 0) | **wrong** (4/6; flag=0x0: got 80000000, want 0) |
| **where the constants come from** | | | |
| `abs of selp.b32 on the bit patterns of 2.0 and -0.0` | ok | ok | ok |
| `abs after a branch that picks 2.0 or -0.0` | ok | ok | ok |
| `abs(flag ? 2.0 : -0.0), both loaded from memory` | ok | ok | ok |
| `abs(flag ? loaded 2.0 : -0.0)` | ok | ok | ok |
| `abs(flag ? 2.0 : loaded -0.0)` | ok | ok | ok |
| **what uses the result** | | | |
| `1.0 / abs(flag ? 2.0 : -0.0)` | **wrong** (2/6; flag=0x0: got ff800000, want 7f800000) | **wrong** (2/6; flag=0x0: got ff800000, want 7f800000) | **wrong** (2/6; flag=0x0: got ff800000, want 7f800000) |
| `copysign(1.0, abs(flag ? 2.0 : -0.0))` | **wrong** (2/6; flag=0x0: got bf800000, want 3f800000) | **wrong** (2/6; flag=0x0: got bf800000, want 3f800000) | **wrong** (2/6; flag=0x0: got bf800000, want 3f800000) |
| `sign bit of abs(flag ? 2.0 : -0.0)` | **wrong** (2/6; flag=0x0: got 1, want 0) | **wrong** (2/6; flag=0x0: got 1, want 0) | **wrong** (2/6; flag=0x0: got 1, want 0) |
| `abs(flag ? 2.0 : -0.0) + 0.0` | ok | ok | ok |
| `abs(flag ? 2.0 : -0.0) * 1.0` | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) | **wrong** (2/6; flag=0x0: got 80000000, want 0) |
| **type** | | | |
| `f64: abs(flag ? 2.0 : -0.0)` | ok | ok | ok |
| `f16: abs of selp.b16 on 2.0 and -0.0 (there is no selp.f16)` | ok | ok | ok |
