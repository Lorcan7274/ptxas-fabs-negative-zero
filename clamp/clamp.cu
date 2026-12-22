// A [0, 1] clamp written with fminf and fmaxf. fminf(NaN, 1) is 1, so the result for NaN must be 1.
//   nvcc -arch=sm_89 clamp.cu -o clamp && ./clamp                  0
//   nvcc -arch=sm_89 -Xptxas -O0 clamp.cu -o clamp && ./clamp      1
#include <cstdio>
#include <cmath>
#include <cuda_runtime.h>
__global__ void k(const float* x, float* out) { out[0] = fmaxf(fminf(x[0], 1.0f), 0.0f); }
int main() {
    float* x; float* o; cudaMallocManaged(&x, 4); cudaMallocManaged(&o, 4);
    x[0] = NAN; o[0] = 7; k<<<1, 1>>>(x, o); cudaDeviceSynchronize();
    printf("fmaxf(fminf(NaN, 1.0f), 0.0f) = %g  expected 1\n%s\n", o[0], o[0] == 1.0f ? "PASS" : "FAIL");
    return o[0] != 1.0f;
}
