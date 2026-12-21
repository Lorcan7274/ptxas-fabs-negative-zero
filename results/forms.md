# C++ source forms

`forms.cu` writes the pattern in different ways and tries three workarounds. One kernel computes every row; the
printed rows are for `c == false`, where the zero is selected. RTX 4070 Laptop (sm_89), nvcc 13.5.79.

```
$ nvcc -arch=sm_89 forms.cu -o forms && ./forms
flag=0 fabsf(c ? 2.0f : -0.0f)                        got 80000000  expected 00000000  WRONG
flag=0 if/else assignment, then fabsf                 got 80000000  expected 00000000  WRONG
flag=0 fabsf(inlined helper returning the constants)  got 80000000  expected 00000000  WRONG
flag=0 fabsf(c ? 1.0f : -0.0f)                        got 80000000  expected 00000000  WRONG
flag=0 -fabsf(c ? -2.0f : 0.0f)                       got 00000000  expected 80000000  WRONG
flag=0 copysignf(c ? 2.0f : -0.0f, 1.0f)              got 80000000  expected 00000000  WRONG
flag=0 copysignf(c ? 2.0f : -0.0f, y)                 got 00000000  expected 00000000  ok
flag=0 fabsf(table[c])                                got 00000000  expected 00000000  ok
flag=0 fabsf inside a noinline function               got 00000000  expected 00000000  ok
flag=0 fabsf(c ? x : -0.0f)                           got 00000000  expected 00000000  ok
flag=0 fabsf(c ? 2.0f : -3.0f)                        got 40400000  expected 40400000  ok
flag=0 workaround: fabsf(s) + 0.0f                    got 00000000  expected 00000000  ok
flag=0 workaround: clear the sign bit                 got 00000000  expected 00000000  ok
flag=0 fabsf(s) * 1.0f                                got 00000000  expected 00000000  ok
flag=0 double: fabs(c ? 2.0 : -0.0)                   got 0000000000000000  expected 0000000000000000  ok
6 wrong

$ nvcc -arch=sm_89 -Xptxas -O0 forms.cu -o forms && ./forms
flag=0 fabsf(c ? 2.0f : -0.0f)                        got 00000000  expected 00000000  ok
flag=0 if/else assignment, then fabsf                 got 00000000  expected 00000000  ok
flag=0 fabsf(inlined helper returning the constants)  got 00000000  expected 00000000  ok
flag=0 fabsf(c ? 1.0f : -0.0f)                        got 00000000  expected 00000000  ok
flag=0 -fabsf(c ? -2.0f : 0.0f)                       got 80000000  expected 80000000  ok
flag=0 copysignf(c ? 2.0f : -0.0f, 1.0f)              got 00000000  expected 00000000  ok
flag=0 copysignf(c ? 2.0f : -0.0f, y)                 got 00000000  expected 00000000  ok
flag=0 fabsf(table[c])                                got 00000000  expected 00000000  ok
flag=0 fabsf inside a noinline function               got 00000000  expected 00000000  ok
flag=0 fabsf(c ? x : -0.0f)                           got 00000000  expected 00000000  ok
flag=0 fabsf(c ? 2.0f : -3.0f)                        got 40400000  expected 40400000  ok
flag=0 workaround: fabsf(s) + 0.0f                    got 00000000  expected 00000000  ok
flag=0 workaround: clear the sign bit                 got 00000000  expected 00000000  ok
flag=0 fabsf(s) * 1.0f                                got 00000000  expected 00000000  ok
flag=0 double: fabs(c ? 2.0 : -0.0)                   got 0000000000000000  expected 0000000000000000  ok
0 wrong
```
