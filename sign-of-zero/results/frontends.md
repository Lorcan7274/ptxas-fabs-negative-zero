# Front ends

The kernel of `repro.cu` compiled to PTX by each front end, then assembled and run on the GPU (`sm_89`).
Each ptxas cell is the number of wrong values out of 12 at -O0 / -O3; n/a means that ptxas rejects the PTX.
A cell marked * used the PTX with its `.version` line lowered, because that release rejects the version the
front end wrote. Nothing else in the PTX was changed.

| front end | pattern in the PTX | ptxas 12.0.140 | ptxas 12.1.105 | ptxas 12.2.91 | ptxas 12.2.140 | ptxas 12.3.107 | ptxas 12.4.131 | ptxas 12.5.82 | ptxas 12.6.85 | ptxas 12.8.93 | ptxas 12.9.86 | ptxas 13.0.88 | ptxas 13.1.115 | ptxas 13.2.86 | ptxas 13.3.73 | ptxas 13.4.92 | ptxas 13.5.79 | driver JIT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nvcc 13.5.79 (default) | `abs.f32 %f2, %f1; abs.f32 %f4, %f1; selp.f32 %f1, 0f80000000, 0f40000000, %p2` | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0 / 6 | 6 |
| nvcc 13.5.79 -O0 | `abs.f32 %f2, %f1; abs.f32 %f4, %f1; selp.f32 %f1, 0f80000000, 0f40000000, %p2` | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0 / 6 | 6 |
| nvcc 13.5.79 -O3 | `abs.f32 %f2, %f1; abs.f32 %f4, %f1; selp.f32 %f1, 0f80000000, 0f40000000, %p2` | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0* / 6* | 0 / 6 | 6 |
| clang -O0 | `abs.f32 %r13, %r12; abs.f32 %r16, %r15; copysign.f32 %r24, %r23, %r22; selp.f32 %r10, 0f40000000, 0f80000000, %p2` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0 / 0 | 0 / 0 | 0 |
| clang -O1 | `selp.f32 %r7, 0f00000000, 0f40000000, %p2` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0 / 0 | 0 / 0 | 0 |
| clang -O2 | `selp.f32 %r7, 0f00000000, 0f40000000, %p2` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0 / 0 | 0 / 0 | 0 |
| clang -O3 | `selp.f32 %r7, 0f00000000, 0f40000000, %p2` | n/a / n/a | n/a / n/a | n/a / n/a | n/a / n/a | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0* / 0* | 0 / 0 | 0 / 0 | 0 |
