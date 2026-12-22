// guard.cu: a division guard that fails under flush-to-zero (nvcc --ftz=true or --use_fast_math, ptxas -O1 and above).
//   nvcc --use_fast_math -arch=sm_89 guard.cu -o guard && ./guard                  -> NaN where 0 is expected
//   nvcc --use_fast_math -arch=sm_89 -Xptxas -O0 guard.cu -o guard0 && ./guard0    -> correct
// Weighted mean of a[] over the selected entries. The division is guarded by a count of the non-zero weights.
// With flush-to-zero a subnormal weight is zero: it must not be counted, and it adds nothing to the weight sum.
#include <cstdio>
#include <cmath>

__global__ void masked_mean(const float* w, const float* a, const int* mask, float* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    int cnt = 0; float ws = 0.0f, s = 0.0f;
    for (int j = 0; j < 4; j++)
        if (mask[i] & (1 << j)) {
            float v = w[4 * i + j];
            cnt += (v != 0.0f);                // the compare that loses flush-to-zero
            ws += v; s += v * a[4 * i + j];    // flush-to-zero arithmetic: a subnormal v adds 0
        }
    out[i] = cnt > 0 ? s / ws : 0.0f;          // guard: divide only when some weight is non-zero
}

int main() {
    enum { N = 4 };
    float w[4 * N] = {1.0f, 2.0f, 3.0f, 4.0f,   0.0f, 0.0f, 0.0f, 0.0f,   1e-40f, 1e-40f, 1e-40f, 1e-40f,   0.0f, 1e-39f, -1e-42f, 0.0f};
    float a[4 * N] = {1.0f, 1.0f, 1.0f, 1.0f,   5.0f, 5.0f, 5.0f, 5.0f,   5.0f, 5.0f, 5.0f, 5.0f,           5.0f, 5.0f, 5.0f, 5.0f};
    int mask[N] = {15, 15, 15, 15}; float expect[N] = {1.0f, 0.0f, 0.0f, 0.0f}, out[N], *dw, *da, *dout; int* dm;
    cudaMalloc(&dw, sizeof w); cudaMalloc(&da, sizeof a); cudaMalloc(&dm, sizeof mask); cudaMalloc(&dout, sizeof out);
    cudaMemcpy(dw, w, sizeof w, cudaMemcpyHostToDevice); cudaMemcpy(da, a, sizeof a, cudaMemcpyHostToDevice); cudaMemcpy(dm, mask, sizeof mask, cudaMemcpyHostToDevice);
    masked_mean<<<1, 32>>>(dw, da, dm, dout, N);
    if (cudaDeviceSynchronize() != cudaSuccess) { printf("CUDA error\n"); return 2; }
    cudaMemcpy(out, dout, sizeof out, cudaMemcpyDeviceToHost);
    int bad = 0;
    for (int i = 0; i < N; i++) {
        bool ok = out[i] == expect[i]; bad += !ok;
        printf("weights %-12g %-12g %-12g %-12g mean %-6g expected %-4g %s\n", w[4 * i], w[4 * i + 1], w[4 * i + 2], w[4 * i + 3], out[i], expect[i], ok ? "ok" : "WRONG");
    }
    printf("%s: %d of %d rows wrong\n", bad ? "FAIL" : "PASS", bad, (int)N);
    return bad ? 1 : 0;
}
