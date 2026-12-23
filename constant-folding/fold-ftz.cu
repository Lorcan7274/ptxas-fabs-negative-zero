// 1.4e-45 * inf with --ftz=true. The subnormal is flushed to 0 and 0 * inf is NaN.
//   nvcc -arch=sm_89 --ftz=true fold-ftz.cu -o fold-ftz && ./fold-ftz                  inf
//   nvcc -arch=sm_89 --ftz=true -Xptxas -O0 fold-ftz.cu -o fold-ftz && ./fold-ftz      nan
#include <cstdio>
#include <cmath>
#include <cuda_runtime.h>
__global__ void k(float* out) { out[0] = __uint_as_float(1u) * __uint_as_float(0x7f800000u); }
int main() {
    float* o; cudaMallocManaged(&o, 4);
    o[0] = 7; k<<<1, 1>>>(o); cudaDeviceSynchronize();
    printf("1.4e-45f * inf with --ftz=true = %g  expected nan\n%s\n", o[0], std::isnan(o[0]) ? "PASS" : "FAIL");
    return !std::isnan(o[0]);
}
