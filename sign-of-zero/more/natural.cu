// Ordinary C++ that reaches the select fold: a negated 0/1 indicator. No -0.0f appears in the source.
//   nvcc -arch=sm_89 natural.cu -o natural && ./natural                  wrong
//   nvcc -arch=sm_89 -Xptxas -O0 natural.cu -o natural && ./natural      correct
#include <cstdio>
#include <cstring>
#include <cuda_runtime.h>
__global__ void k_neg(const int* c, float* out) { out[0] = -(c[0] ? 1.0f : 0.0f); }
__global__ void k_cmp(const float* x, float* out) { out[0] = -(x[0] > x[1] ? 1.0f : 0.0f); }
__global__ void k_div(const int* c, const float* x, float* out) { out[0] = x[0] / -(c[0] ? 1.0f : 0.0f); }
__global__ void k_csn(const int* c, const float* x, float* out) { out[0] = copysignf(x[0], -(c[0] ? 1.0f : 0.0f)); }
static unsigned bits(float f) { unsigned u; memcpy(&u, &f, 4); return u; }
int main() {
    int* c; float* x; float* o; int bad = 0;
    cudaMallocManaged(&c, 4); cudaMallocManaged(&x, 8); cudaMallocManaged(&o, 4);
    c[0] = 0; x[0] = 2.5f; x[1] = 3.0f;
    o[0] = 7; k_neg<<<1, 1>>>(c, o); cudaDeviceSynchronize(); bad += bits(o[0]) != 0x80000000u;
    printf("-(c ? 1.0f : 0.0f), c = 0                  %08x  expected 80000000\n", bits(o[0]));
    o[0] = 7; k_cmp<<<1, 1>>>(x, o); cudaDeviceSynchronize(); bad += bits(o[0]) != 0x80000000u;
    printf("-(x > y ? 1.0f : 0.0f), x = 2.5, y = 3     %08x  expected 80000000\n", bits(o[0]));
    o[0] = 7; k_div<<<1, 1>>>(c, x, o); cudaDeviceSynchronize(); bad += !(o[0] < 0);
    printf("2.5f / -(c ? 1.0f : 0.0f), c = 0           %-8g  expected -inf\n", o[0]);
    o[0] = 7; k_csn<<<1, 1>>>(c, x, o); cudaDeviceSynchronize(); bad += o[0] != -2.5f;
    printf("copysignf(2.5f, -(c ? 1.0f : 0.0f)), c = 0 %-8g  expected -2.5\n", o[0]);
    printf("%s: %d of 4 wrong\n", bad ? "FAIL" : "PASS", bad);
    return bad ? 1 : 0;
}
