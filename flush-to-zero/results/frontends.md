# Front ends

The kernel of `repro.cu` compiled to PTX by each front end, then assembled and run on the GPU (`sm_89`).
Each ptxas cell is the number of wrong values out of 8 at -O0 / -O3; n/a means that ptxas rejects the PTX.
A cell marked * used the PTX with its `.version` line lowered, because that release rejects the version the
front end wrote. Nothing else in the PTX was changed.

The `--ftz=false` row is a control. Its PTX has plain `setp.eq.f32`, so subnormals are compared as themselves
and the counts differ from the flush-to-zero expectation by design, identically at -O0 and -O3.

| front end | pattern in the PTX | ptxas 12.0.140 | ptxas 12.1.105 | ptxas 12.2.91 | ptxas 12.2.140 | ptxas 12.3.107 | ptxas 12.4.131 | ptxas 12.5.82 | ptxas 12.6.85 | ptxas 12.8.93 | ptxas 12.9.86 | ptxas 13.0.88 | ptxas 13.1.115 | ptxas 13.2.86 | ptxas 13.3.73 | ptxas 13.4.92 | ptxas 13.5.79 | driver JIT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nvcc 13.5.79 --ftz=true | `6 x setp.eq.ftz.f32` | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0 / 2 | 2 |
| nvcc 13.5.79 --ftz=true -O3 | `6 x setp.eq.ftz.f32` | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0 / 2 | 2 |
| nvcc 13.5.79 --use_fast_math | `6 x setp.eq.ftz.f32` | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0 / 2 | 2 |
| nvcc 13.5.79 --ftz=false | `6 x setp.eq.f32` | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6* / 6* | 6 / 6 | 6 |
| clang -fcuda-flush-denormals-to-zero -O0 | `6 x setp.eq.ftz.f32` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 3* | 0* / 3* | 0* / 3* | 0* / 3* | 0* / 3* | 0* / 3* | 0* / 3* | 0* / 3* | 0* / 3* | 0* / 3* | 0 / 3 | 0 / 3 | 3 |
| clang -fcuda-flush-denormals-to-zero -O1 | `6 x setp.eq.ftz.f32` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0 / 2 | 0 / 2 | 2 |
| clang -fcuda-flush-denormals-to-zero -O2 | `5 x setp.eq.ftz.f32` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0 / 2 | 0 / 2 | 2 |
| clang -fcuda-flush-denormals-to-zero -O3 | `4 x setp.eq.ftz.f32` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0* / 2* | 0 / 2 | 0 / 2 | 2 |
