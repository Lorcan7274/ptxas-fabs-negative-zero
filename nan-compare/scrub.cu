// Code that replaces a NaN by 0. ptxas decides x*x >= 0 is always true and removes the test.
//   nvcc -arch=sm_89 scrub.cu -o scrub && ./scrub                  nan
//   nvcc -arch=sm_89 -Xptxas -O0 scrub.cu -o scrub && ./scrub      0
#include <cstdio>
#include <cmath>
#include <cuda_runtime.h>
__global__ void k(const float* x, float* out) { float w = x[0] * x[0]; if (!(w >= 0.0f)) w = 0.0f; out[0] = w; }
int main() {
    float* x; float* o; cudaMallocManaged(&x, 4); cudaMallocManaged(&o, 4);
    x[0] = NAN; o[0] = 7; k<<<1, 1>>>(x, o); cudaDeviceSynchronize();
    printf("w = x*x; if (!(w >= 0.0f)) w = 0.0f;  with x = NaN: w = %g  expected 0\n%s\n", o[0], o[0] == 0.0f ? "PASS" : "FAIL");
    return o[0] != 0.0f;
}
