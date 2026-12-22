// With --ftz=true a subnormal compares equal to zero, except when the compare sits inside an `if`
// (ptxas -O1 and above).
//   nvcc --ftz=true -arch=sm_89 repro.cu -o repro && ./repro                  -> wrong
//   nvcc --ftz=true -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro      -> correct
#include <cstdio>
#include <cmath>
#include <cfloat>

// Both count how many of f[0..2] are zero. Every `if` is taken when sel has bits 0..2 set.
__global__ void k(const float* f, const unsigned* sel, unsigned* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    const float* p = f + 3 * i;
    unsigned guarded = 0;
    if (sel[i] & 1) guarded += (p[0] == 0.0f);
    if (sel[i] & 2) guarded += (p[1] == 0.0f);
    if (sel[i] & 4) guarded += (p[2] == 0.0f);
    out[i] = guarded;
    out[n + i] = (p[0] == 0.0f) + (p[1] == 0.0f) + (p[2] == 0.0f);
}

int main() {
    const int n = 4;
    float f[3 * n] = {0.0f, 1.0f, 2.0f,   1e-40f, 1.0f, 2.0f,   1e-40f, -1e-42f, 0.0f,   1e-45f, 1e-39f, -1e-41f};
    unsigned sel[n] = {7, 7, 7, 7}, out[2 * n], *dsel, *dout; float* df;
    cudaMalloc(&df, sizeof f); cudaMalloc(&dsel, sizeof sel); cudaMalloc(&dout, sizeof out);
    cudaMemcpy(df, f, sizeof f, cudaMemcpyHostToDevice); cudaMemcpy(dsel, sel, sizeof sel, cudaMemcpyHostToDevice);
    k<<<1, 32>>>(df, dsel, dout, n);
    cudaError_t e = cudaDeviceSynchronize();
    if (e != cudaSuccess) { printf("CUDA error: %s\n", cudaGetErrorString(e)); return 2; }
    cudaMemcpy(out, dout, sizeof out, cudaMemcpyDeviceToHost);

    int bad = 0, unflushed = 0;
    for (int i = 0; i < n; i++) {
        unsigned want = 0;  // under flush-to-zero, zeros and subnormals both count
        for (int j = 0; j < 3; j++) want += fabsf(f[3 * i + j]) < FLT_MIN;
        // the two counts are of the same values, so they must agree whatever the flags are
        bool same = out[i] == out[n + i], ok = same && out[i] == want;
        bad += !same; unflushed += same && !ok;
        printf("values %-12g %-12g %-12g zeros counted inside ifs: %u  without ifs: %u  expected %u  %s\n",
               f[3 * i], f[3 * i + 1], f[3 * i + 2], out[i], out[n + i], want, ok ? "ok" : same ? "not flushed" : "WRONG");
    }
    if (!bad && unflushed) { printf("NOT TESTED: subnormals were not flushed to zero. Build with --ftz=true.\n"); return 2; }
    printf("%s: %d of %d rows wrong\n", bad ? "FAIL" : "PASS", bad, n);
    return bad ? 1 : 0;
}
