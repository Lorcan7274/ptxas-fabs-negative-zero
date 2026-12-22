// Which ways of writing the pattern in C++ hit the bug, and which workarounds avoid it.
// Every form is its own kernel, so one form cannot change how another is compiled.
//   nvcc -arch=sm_89 forms.cu -o forms && ./forms               (ptxas -O3, the default)
//   nvcc -arch=sm_89 -Xptxas -O0 forms.cu -o forms && ./forms   (all rows should be ok)
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cmath>

#define DH static __forceinline__ __device__ __host__
DH float pick(bool c) { return c ? 2.0f : -0.0f; }
DH float pick_if(bool c) { float s; if (c) s = 2.0f; else s = -0.0f; return s; }
DH float clear_sign(float s) { uint32_t u; memcpy(&u, &s, 4); u &= 0x7fffffffu; memcpy(&s, &u, 4); return s; }
static __noinline__ __device__ __host__ float abs_call(float s) { return fabsf(s); }
DH float from_table(bool c) { const float table[2] = {-0.0f, 2.0f}; return table[c]; }

// X(name, expression in c, x and y). c is false for the printed row, x is 3.0, y is +5.0.
#define FORMS \
    X("fabsf(c ? 2.0f : -0.0f)",                  fabsf(c ? 2.0f : -0.0f)) \
    X("if/else assignment, then fabsf",           fabsf(pick_if(c))) \
    X("fabsf(inlined helper returning constants)", fabsf(pick(c))) \
    X("1.0f / fabsf(c ? 2.0f : -0.0f)",           1.0f / fabsf(c ? 2.0f : -0.0f)) \
    X("-fabsf(c ? -2.0f : 0.0f)",                 -fabsf(c ? -2.0f : 0.0f)) \
    X("copysignf(c ? 2.0f : -0.0f, 1.0f)",        copysignf(c ? 2.0f : -0.0f, 1.0f)) \
    X("copysignf(c ? 2.0f : -0.0f, y)",           copysignf(c ? 2.0f : -0.0f, y)) \
    X("fabsf(c ? 2.0f : -0.0f) * 1.0f",           fabsf(c ? 2.0f : -0.0f) * 1.0f) \
    X("fabsf(table[c])",                          fabsf(from_table(c))) \
    X("fabsf inside a noinline function",         abs_call(c ? 2.0f : -0.0f)) \
    X("fabsf(c ? x : -0.0f)",                     fabsf(c ? x : -0.0f)) \
    X("fabsf(c ? 2.0f : -3.0f)",                  fabsf(c ? 2.0f : -3.0f)) \
    X("(float)fabs(c ? 2.0 : -0.0), double",      (float)fabs(c ? 2.0 : -0.0)) \
    X("workaround: fabsf(c ? 2.0f : -0.0f) + 0.0f", fabsf(c ? 2.0f : -0.0f) + 0.0f) \
    X("workaround: clear the sign bit",           clear_sign(c ? 2.0f : -0.0f)) \
    X("no fabsf: c ? 2.0f : -0.0f",               (c ? 2.0f : -0.0f)) \
    X("no fabsf: c ? -1.0f : -0.0f",              (c ? -1.0f : -0.0f)) \
    X("no fabsf: c ? 1.0f : -0.0f",               (c ? 1.0f : -0.0f))

#define CAT2(a, b) a##b
#define CAT(a, b) CAT2(a, b)

// One device function and one kernel per form. The host calls the same function for the expected value.
enum { N0 = __COUNTER__ };
#define X(NAME, EXPR) \
    static __device__ __host__ float CAT(form, __COUNTER__)(bool c, float x, float y) { return EXPR; }
FORMS
#undef X
enum { NFORMS = __COUNTER__ - N0 - 1 };

template <int K> __device__ __host__ float call(bool c, float x, float y);
#define SPEC(K) template <> __device__ __host__ float call<K>(bool c, float x, float y) { return CAT(form, K)(c, x, y); }
SPEC(1) SPEC(2) SPEC(3) SPEC(4) SPEC(5) SPEC(6) SPEC(7) SPEC(8) SPEC(9) SPEC(10) SPEC(11) SPEC(12) SPEC(13) SPEC(14) SPEC(15) SPEC(16) SPEC(17) SPEC(18)

template <int K> __global__ void kern(const int* flag, const float* xy, float* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    out[i] = call<K>(flag[i] != 0, xy[0], xy[1]);
}

static uint32_t b(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }

template <int K> static int run(const char* name, int* dflag, float* dxy, float* dout, const int* flag, const float* xy, int n) {
    float out[8]; for (int i = 0; i < n; i++) out[i] = 7.0f;
    cudaMemcpy(dout, out, n * sizeof(float), cudaMemcpyHostToDevice);
    kern<K><<<1, 32>>>(dflag, dxy, dout, n);
    if (cudaDeviceSynchronize() != cudaSuccess) { printf("CUDA error\n"); return 1; }
    cudaMemcpy(out, dout, n * sizeof(float), cudaMemcpyDeviceToHost);
    int bad = 0;
    for (int i = 0; i < n; i++) {
        float want = call<K>(flag[i] != 0, xy[0], xy[1]); bool ok = b(out[i]) == b(want); bad += !ok;
        if (i == 0 || !ok) printf("flag=%d %-44s got %08x  expected %08x  %s\n", flag[i], name, b(out[i]), b(want), ok ? "ok" : "WRONG");
    }
    return bad;
}

int main() {
    const int n = 2; int flag[n] = {0, 1}; float xy[2] = {3.0f, 5.0f}, *dxy, *dout; int* dflag;
    cudaMalloc(&dflag, sizeof flag); cudaMalloc(&dxy, sizeof xy); cudaMalloc(&dout, 8 * sizeof(float));
    cudaMemcpy(dflag, flag, sizeof flag, cudaMemcpyHostToDevice); cudaMemcpy(dxy, xy, sizeof xy, cudaMemcpyHostToDevice);
    static const char* names[] = {
#define X(NAME, EXPR) NAME,
        FORMS
#undef X
    };
    int bad = 0;
#define R(K) bad += run<K>(names[K - 1], dflag, dxy, dout, flag, xy, n);
    R(1) R(2) R(3) R(4) R(5) R(6) R(7) R(8) R(9) R(10) R(11) R(12) R(13) R(14) R(15) R(16) R(17) R(18)
    printf("%d wrong values in %d forms\n", bad, (int)NFORMS);
    return bad ? 1 : 0;
}
