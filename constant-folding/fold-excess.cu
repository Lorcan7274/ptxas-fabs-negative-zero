// (16777218 + 1) - 1 with round-to-nearest on both steps. 16777219 is not a float and rounds to 16777220;
// 16777220 - 1 rounds to 16777220 again (4b800002).
//   nvcc -arch=sm_89 fold-excess.cu -o fold-excess && ./fold-excess                  4b800001
//   nvcc -arch=sm_89 -Xptxas -O0 fold-excess.cu -o fold-excess && ./fold-excess      4b800002
#include <cstdio>
#include <cuda_runtime.h>
__global__ void k(unsigned* out) { out[0] = __float_as_uint(__fsub_rn(__fadd_rn(16777218.0f, 1.0f), 1.0f)); }
int main() {
    unsigned* o; cudaMallocManaged(&o, 4);
    o[0] = 7; k<<<1, 1>>>(o); cudaDeviceSynchronize();
    printf("__fsub_rn(__fadd_rn(16777218.0f, 1.0f), 1.0f) = %08x  expected 4b800002\n%s\n", o[0], o[0] == 0x4b800002u ? "PASS" : "FAIL");
    return o[0] != 0x4b800002u;
}
