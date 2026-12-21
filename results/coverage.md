# Coverage

Output of `./check.sh` on `repro.ptx`: every ptxas release, architecture and -O level. This table comes from
inspecting the SASS and nothing in it was run. A row is missing where a release does not support that
architecture. `run.py` ran the sm_89 rows on a GPU and agrees with all of them (see `gpu.md`).

Summary: all 16 releases store -0.0 at -O1, -O2 and -O3 on every architecture they support (sm_75 to sm_120).
At -O0 all of them keep the absolute value.

| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V12.0.140 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
