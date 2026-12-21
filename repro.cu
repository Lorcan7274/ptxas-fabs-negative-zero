// fabsf() returns -0.0 for a value chosen between two constants (ptxas -O1 and above).
//   nvcc -arch=sm_89 repro.cu -o repro && ./repro                  -> wrong
//   nvcc -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro      -> correct
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cmath>

__global__ void k(const int* flag, float* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    float s = flag[i] ? 2.0f : -0.0f;
    out[i] = fabsf(s);                    // +0.0 when flag is 0
    out[n + i] = 1.0f / fabsf(s);         // +inf when flag is 0
    out[2 * n + i] = copysignf(s, 1.0f);  // +0.0 when flag is 0
}

static uint32_t bits(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }

int main() {
    const int n = 4;
    int flag[n] = {0, 1, 0, 7};
    float out[3 * n], *dout; int* dflag;
    for (int i = 0; i < 3 * n; i++) out[i] = 7.0f;
    cudaMalloc(&dflag, sizeof flag); cudaMalloc(&dout, sizeof out);
    cudaMemcpy(dflag, flag, sizeof flag, cudaMemcpyHostToDevice);
    cudaMemcpy(dout, out, sizeof out, cudaMemcpyHostToDevice);
    k<<<1, 32>>>(dflag, dout, n);
    cudaError_t e = cudaDeviceSynchronize();
    if (e != cudaSuccess) { printf("CUDA error: %s\n", cudaGetErrorString(e)); return 2; }
    cudaMemcpy(out, dout, sizeof out, cudaMemcpyDeviceToHost);

    const char* name[3] = {"fabsf(s)", "1.0f / fabsf(s)", "copysignf(s, 1.0f)"};
    int bad = 0;
    for (int i = 0; i < n; i++) {
        float s = flag[i] ? 2.0f : -0.0f;
        float want[3] = {fabsf(s), 1.0f / fabsf(s), copysignf(s, 1.0f)};
        for (int j = 0; j < 3; j++) {
            float got = out[j * n + i];
            bool ok = bits(got) == bits(want[j]);
            bad += !ok;
            printf("flag=%d s=%-4g %-19s got %-5g (%08x)  expected %-5g (%08x)  %s\n", flag[i], s, name[j],
                   got, bits(got), want[j], bits(want[j]), ok ? "ok" : "WRONG");
        }
    }
    printf("%s: %d of %d wrong\n", bad ? "FAIL" : "PASS", bad, 3 * n);
    return bad ? 1 : 0;
}
