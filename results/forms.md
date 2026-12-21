# C++ source forms

`forms.cu` writes the pattern in different ways and tries two workarounds. Every form is its own kernel. The
printed rows are for `c == false`, where the zero is selected. NVIDIA GeForce RTX 4070 Laptop GPU, 620.85.02 (sm_89), V13.5.79.

```
$ nvcc  -arch=sm_89 forms.cu -o forms && ./forms
flag=0 fabsf(c ? 2.0f : -0.0f)                      got 80000000  expected 00000000  WRONG
flag=0 if/else assignment, then fabsf               got 80000000  expected 00000000  WRONG
flag=0 fabsf(inlined helper returning constants)    got 80000000  expected 00000000  WRONG
flag=0 1.0f / fabsf(c ? 2.0f : -0.0f)               got ff800000  expected 7f800000  WRONG
flag=0 -fabsf(c ? -2.0f : 0.0f)                     got 00000000  expected 80000000  WRONG
flag=0 copysignf(c ? 2.0f : -0.0f, 1.0f)            got 80000000  expected 00000000  WRONG
flag=0 copysignf(c ? 2.0f : -0.0f, y)               got 00000000  expected 00000000  ok
flag=0 fabsf(c ? 2.0f : -0.0f) * 1.0f               got 80000000  expected 00000000  WRONG
flag=0 fabsf(table[c])                              got 00000000  expected 00000000  ok
flag=0 fabsf inside a noinline function             got 00000000  expected 00000000  ok
flag=0 fabsf(c ? x : -0.0f)                         got 00000000  expected 00000000  ok
flag=0 fabsf(c ? 2.0f : -3.0f)                      got 40400000  expected 40400000  ok
flag=0 (float)fabs(c ? 2.0 : -0.0), double          got 00000000  expected 00000000  ok
flag=0 workaround: fabsf(c ? 2.0f : -0.0f) + 0.0f   got 00000000  expected 00000000  ok
flag=0 workaround: clear the sign bit               got 00000000  expected 00000000  ok
flag=0 no fabsf: c ? 2.0f : -0.0f                   got 80000000  expected 80000000  ok
flag=0 no fabsf: c ? -1.0f : -0.0f                  got 00000000  expected 80000000  WRONG
flag=0 no fabsf: c ? 1.0f : -0.0f                   got 80000000  expected 80000000  ok
8 wrong values in 18 forms

$ nvcc -Xptxas -O0 -arch=sm_89 forms.cu -o forms && ./forms
flag=0 fabsf(c ? 2.0f : -0.0f)                      got 00000000  expected 00000000  ok
flag=0 if/else assignment, then fabsf               got 00000000  expected 00000000  ok
flag=0 fabsf(inlined helper returning constants)    got 00000000  expected 00000000  ok
flag=0 1.0f / fabsf(c ? 2.0f : -0.0f)               got 7f800000  expected 7f800000  ok
flag=0 -fabsf(c ? -2.0f : 0.0f)                     got 80000000  expected 80000000  ok
flag=0 copysignf(c ? 2.0f : -0.0f, 1.0f)            got 00000000  expected 00000000  ok
flag=0 copysignf(c ? 2.0f : -0.0f, y)               got 00000000  expected 00000000  ok
flag=0 fabsf(c ? 2.0f : -0.0f) * 1.0f               got 00000000  expected 00000000  ok
flag=0 fabsf(table[c])                              got 00000000  expected 00000000  ok
flag=0 fabsf inside a noinline function             got 00000000  expected 00000000  ok
flag=0 fabsf(c ? x : -0.0f)                         got 00000000  expected 00000000  ok
flag=0 fabsf(c ? 2.0f : -3.0f)                      got 40400000  expected 40400000  ok
flag=0 (float)fabs(c ? 2.0 : -0.0), double          got 00000000  expected 00000000  ok
flag=0 workaround: fabsf(c ? 2.0f : -0.0f) + 0.0f   got 00000000  expected 00000000  ok
flag=0 workaround: clear the sign bit               got 00000000  expected 00000000  ok
flag=0 no fabsf: c ? 2.0f : -0.0f                   got 80000000  expected 80000000  ok
flag=0 no fabsf: c ? -1.0f : -0.0f                  got 80000000  expected 80000000  ok
flag=0 no fabsf: c ? 1.0f : -0.0f                   got 80000000  expected 80000000  ok
0 wrong values in 18 forms

```
