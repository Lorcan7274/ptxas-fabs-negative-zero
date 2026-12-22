# Coverage

Output of `./check.sh` on `repro.ptx`: every ptxas release, architecture and -O level. This table comes from
inspecting the SASS and nothing in it was run. A row is missing where a release does not support that
architecture. `?` marks sm_50 to sm_62 at -O1 and above, where the zero comes from a constant bank that the
script does not decode. `run.py` ran the sm_89 rows on a GPU (see `gpu.md`).

| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V12.0.140 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.0.140 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.0.140 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.0.140 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.0.140 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.0.140 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.0.140 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.0.140 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.1.105 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.1.105 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.1.105 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.1.105 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.1.105 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.1.105 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.1.105 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.2.91 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.2.91 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.2.91 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.2.91 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.2.91 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.2.91 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.91 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.2.140 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.2.140 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.2.140 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.2.140 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.2.140 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.2.140 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.2.140 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.3.107 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.3.107 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.3.107 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.3.107 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.3.107 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.3.107 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.3.107 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.4.131 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.4.131 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.4.131 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.4.131 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.4.131 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.4.131 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.4.131 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.5.82 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.5.82 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.5.82 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.5.82 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.5.82 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.5.82 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.5.82 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.6.85 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.6.85 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.6.85 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.6.85 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.6.85 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.6.85 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.6.85 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.8.93 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.8.93 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.8.93 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.8.93 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.8.93 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.8.93 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_101 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.8.93 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_50 | PASS (abs kept) | ? | ? | ? |
| V12.9.86 | sm_52 | PASS (abs kept) | ? | ? | ? |
| V12.9.86 | sm_53 | PASS (abs kept) | ? | ? | ? |
| V12.9.86 | sm_60 | PASS (abs kept) | ? | ? | ? |
| V12.9.86 | sm_61 | PASS (abs kept) | ? | ? | ? |
| V12.9.86 | sm_62 | PASS (abs kept) | ? | ? | ? |
| V12.9.86 | sm_70 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_72 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_101 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_103 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V12.9.86 | sm_121 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_88 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_103 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_110 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.0.88 | sm_121 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_88 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_103 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_110 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.1.115 | sm_121 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_88 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_103 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_110 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.2.86 | sm_121 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_88 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_103 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_110 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.3.73 | sm_121 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_88 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_103 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_107 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_110 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.4.92 | sm_121 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_75 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_80 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_86 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_87 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_88 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_89 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_90 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_100 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_103 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_107 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_110 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_120 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
| V13.5.79 | sm_121 | PASS (abs kept) | FAIL (stores -0.0) | FAIL (stores -0.0) | FAIL (stores -0.0) |
