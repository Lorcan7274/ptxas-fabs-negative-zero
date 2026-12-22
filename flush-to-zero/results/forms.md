# C++ source forms

`forms.cu` writes a guarded compare in different ways and tries three workarounds. Every form is its own kernel.
Each row prints six counts: three sets of values with every guard taken, then the same sets with some guards
not taken. NVIDIA GeForce RTX 4070 Laptop GPU, 620.85.02 (sm_89), nvcc V13.5.79.

```
$ nvcc --ftz=true -arch=sm_89 forms.cu -o forms && ./forms
if (g) n += (x == 0.0f), three times             got 2 1 1 2 1 0   expected 3 3 1 2 2 0   WRONG
if (g) n += (x != 0.0f), three times             got 1 2 2 0 1 2   expected 0 0 2 0 0 2   WRONG
if (g) n += !x, three times                      got 2 1 1 2 1 0   expected 3 3 1 2 2 0   WRONG
if (g) n += (x > 0.0f), three times              got 0 1 1 0 1 1   expected 0 0 1 0 0 1   WRONG
one guarded x == 0.0f                            got 1 1 1 1 1 0   expected 1 1 1 1 1 0   ok
if (g) { if (x == 0.0f) ... else ... }           got 5 5 5 5 5 0   expected 5 5 5 5 5 0   ok
loop: n += (p[i] == 0.0f)                        got 3 3 1 1 3 1   expected 3 3 1 1 3 1   ok
loop with a guard inside                         got 2 1 1 2 1 0   expected 3 3 1 2 2 0   WRONG
if (g) n += (a == 0.0f); else n += (b == 0.0f)   got 1 1 1 1 1 0   expected 1 1 1 1 1 0   ok
ternaries instead of ifs                         got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
control: no guards                               got 3 3 1 3 3 1   expected 3 3 1 3 3 1   ok
workaround: compare before the ifs               got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
workaround: test the exponent bits               got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
workaround: fabsf(x) < FLT_MIN                   got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
5 of 14 forms wrong

$ nvcc --ftz=true -Xptxas -O0 -arch=sm_89 forms.cu -o forms && ./forms
if (g) n += (x == 0.0f), three times             got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
if (g) n += (x != 0.0f), three times             got 0 0 2 0 0 2   expected 0 0 2 0 0 2   ok
if (g) n += !x, three times                      got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
if (g) n += (x > 0.0f), three times              got 0 0 1 0 0 1   expected 0 0 1 0 0 1   ok
one guarded x == 0.0f                            got 1 1 1 1 1 0   expected 1 1 1 1 1 0   ok
if (g) { if (x == 0.0f) ... else ... }           got 5 5 5 5 5 0   expected 5 5 5 5 5 0   ok
loop: n += (p[i] == 0.0f)                        got 3 3 1 1 3 1   expected 3 3 1 1 3 1   ok
loop with a guard inside                         got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
if (g) n += (a == 0.0f); else n += (b == 0.0f)   got 1 1 1 1 1 0   expected 1 1 1 1 1 0   ok
ternaries instead of ifs                         got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
control: no guards                               got 3 3 1 3 3 1   expected 3 3 1 3 3 1   ok
workaround: compare before the ifs               got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
workaround: test the exponent bits               got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
workaround: fabsf(x) < FLT_MIN                   got 3 3 1 2 2 0   expected 3 3 1 2 2 0   ok
0 of 14 forms wrong

```
