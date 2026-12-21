// Which ways of writing "fabs of a value chosen between constants" hit the bug, and which workarounds avoid it.
//   nvcc -arch=sm_89 forms.cu -o forms && ./forms               (ptxas -O3, the default)
//   nvcc -arch=sm_89 -Xptxas -O0 forms.cu -o forms && ./forms   (all rows should be ok)
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cmath>
#define NF 14

static __forceinline__ __device__ __host__ float pick(bool c) { return c ? 2.0f : -0.0f; }
static __noinline__ __device__ __host__ float abs_call(float s) { return fabsf(s); }

// One row per form. c is false for the row that is printed, x is 3.0, y is +5.0.
static __device__ __host__ void forms(bool c, float x, float y, float* o, double* od) {
    const float table[2] = {-0.0f, 2.0f};
    float s = c ? 2.0f : -0.0f, t;
    if (c) t = 2.0f; else t = -0.0f;
    o[0] = fabsf(c ? 2.0f : -0.0f);
    o[1] = fabsf(t);
    o[2] = fabsf(pick(c));
    o[3] = fabsf(c ? 1.0f : -0.0f);
    o[4] = -fabsf(c ? -2.0f : 0.0f);
    o[5] = copysignf(c ? 2.0f : -0.0f, 1.0f);
    o[6] = copysignf(c ? 2.0f : -0.0f, y);
    o[7] = fabsf(table[c]);
    o[8] = abs_call(s);
    o[9] = fabsf(c ? x : -0.0f);
    o[10] = fabsf(c ? 2.0f : -3.0f);
    o[11] = __builtin_fabsf(s) + 0.0f;                                   // workaround: add +0.0
    uint32_t u; memcpy(&u, &s, 4); u &= 0x7fffffffu; memcpy(&o[12], &u, 4);  // workaround: clear the sign bit
    o[13] = fabsf(s) * 1.0f;
    od[0] = fabs(c ? 2.0 : -0.0);
}

__global__ void k(const int* flag, const float* xy, float* out, double* outd, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    forms(flag[i] != 0, xy[0], xy[1], out + NF * i, outd + i);
}

static uint32_t b(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static uint64_t bd(double f) { uint64_t u; memcpy(&u, &f, 8); return u; }

int main() {
    const int n = 2; int flag[n] = {0, 1}; float xy[2] = {3.0f, 5.0f}, out[NF * n], *dxy, *dout; double outd[n], *doutd; int* dflag;
    cudaMalloc(&dflag, sizeof flag); cudaMalloc(&dxy, sizeof xy); cudaMalloc(&dout, sizeof out); cudaMalloc(&doutd, sizeof outd);
    cudaMemcpy(dflag, flag, sizeof flag, cudaMemcpyHostToDevice); cudaMemcpy(dxy, xy, sizeof xy, cudaMemcpyHostToDevice);
    k<<<1, 32>>>(dflag, dxy, dout, doutd, n);
    if (cudaDeviceSynchronize() != cudaSuccess) { printf("CUDA error\n"); return 2; }
    cudaMemcpy(out, dout, sizeof out, cudaMemcpyDeviceToHost); cudaMemcpy(outd, doutd, sizeof outd, cudaMemcpyDeviceToHost);
    const char* name[NF] = {"fabsf(c ? 2.0f : -0.0f)", "if/else assignment, then fabsf", "fabsf(inlined helper returning the constants)",
        "fabsf(c ? 1.0f : -0.0f)", "-fabsf(c ? -2.0f : 0.0f)", "copysignf(c ? 2.0f : -0.0f, 1.0f)", "copysignf(c ? 2.0f : -0.0f, y)",
        "fabsf(table[c])", "fabsf inside a noinline function", "fabsf(c ? x : -0.0f)", "fabsf(c ? 2.0f : -3.0f)",
        "workaround: fabsf(s) + 0.0f", "workaround: clear the sign bit", "fabsf(s) * 1.0f"};
    int bad = 0;
    for (int i = 0; i < n; i++) {
        float want[NF]; double wantd[1];
        forms(flag[i] != 0, xy[0], xy[1], want, wantd);
        for (int j = 0; j < NF; j++) {
            bool ok = b(out[NF * i + j]) == b(want[j]); bad += !ok;
            if (i == 0 || !ok) printf("flag=%d %-46s got %08x  expected %08x  %s\n", flag[i], name[j], b(out[NF * i + j]), b(want[j]), ok ? "ok" : "WRONG");
        }
        bool ok = bd(outd[i]) == bd(wantd[0]); bad += !ok;
        if (i == 0 || !ok) printf("flag=%d %-46s got %016llx  expected %016llx  %s\n", flag[i], "double: fabs(c ? 2.0 : -0.0)", (unsigned long long)bd(outd[i]), (unsigned long long)bd(wantd[0]), ok ? "ok" : "WRONG");
    }
    printf("%d wrong\n", bad);
    return bad ? 1 : 0;
}
