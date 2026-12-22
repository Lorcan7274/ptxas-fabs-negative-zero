// Which ways of writing a guarded float compare lose flush-to-zero, and which workarounds keep it.
// Every form is its own kernel, so one form cannot change how another is compiled.
//   nvcc --ftz=true -arch=sm_89 forms.cu -o forms && ./forms               (ptxas -O3, the default)
//   nvcc --ftz=true -arch=sm_89 -Xptxas -O0 forms.cu -o forms && ./forms   (all rows should be ok)
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <cfloat>

// On the device these are the plain compares. On the host they say what flush-to-zero must give:
// a subnormal counts as zero.
#ifdef __CUDA_ARCH__
#define Z(x) ((x) == 0.0f)
#define NZ(x) ((x) != 0.0f)
#define NOT(x) (!(x))
#define POS(x) ((x) > 0.0f)
#else
#define Z(x) (fabsf(x) < FLT_MIN)
#define NZ(x) (!(fabsf(x) < FLT_MIN))
#define NOT(x) (fabsf(x) < FLT_MIN)
#define POS(x) ((x) >= FLT_MIN)
#endif

// X(name, statements that add to n). p points at three floats, sel holds the guard bits.
#define FORMS \
    X("if (g) n += (x == 0.0f), three times", if (sel & 1) n += Z(p[0]); if (sel & 2) n += Z(p[1]); if (sel & 4) n += Z(p[2]);) \
    X("if (g) n += (x != 0.0f), three times", if (sel & 1) n += NZ(p[0]); if (sel & 2) n += NZ(p[1]); if (sel & 4) n += NZ(p[2]);) \
    X("if (g) n += !x, three times", if (sel & 1) n += NOT(p[0]); if (sel & 2) n += NOT(p[1]); if (sel & 4) n += NOT(p[2]);) \
    X("if (g) n += (x > 0.0f), three times", if (sel & 1) n += POS(p[0]); if (sel & 2) n += POS(p[1]); if (sel & 4) n += POS(p[2]);) \
    X("one guarded x == 0.0f", if (sel & 1) n += Z(p[0]) ? 1 : 0;) \
    X("if (g) { if (x == 0.0f) ... else ... }", if (sel & 1) { if (Z(p[0])) n = 5; else n = 9; }) \
    X("loop: n += (p[i] == 0.0f)", for (unsigned i = 0; i < (sel & 3); i++) n += Z(p[i]);) \
    X("loop with a guard inside", for (unsigned i = 0; i < 3; i++) if (sel & (1u << i)) n += Z(p[i]);) \
    X("if (g) n += (a == 0.0f); else n += (b == 0.0f)", if (sel & 1) n += Z(p[0]); else n += Z(p[1]);) \
    X("ternaries instead of ifs", n = (sel & 1 ? Z(p[0]) : 0) + (sel & 2 ? Z(p[1]) : 0) + (sel & 4 ? Z(p[2]) : 0);) \
    X("control: no guards", n = Z(p[0]) + Z(p[1]) + Z(p[2]);) \
    X("workaround: compare before the ifs", bool z0 = Z(p[0]); bool z1 = Z(p[1]); bool z2 = Z(p[2]); \
        if (sel & 1) n += z0; if (sel & 2) n += z1; if (sel & 4) n += z2;) \
    X("workaround: test the exponent bits", for (unsigned i = 0; i < 3; i++) { uint32_t u; memcpy(&u, &p[i], 4); \
        if (sel & (1u << i)) n += (u & 0x7f800000u) == 0; }) \
    X("workaround: fabsf(x) < FLT_MIN", if (sel & 1) n += fabsf(p[0]) < FLT_MIN; if (sel & 2) n += fabsf(p[1]) < FLT_MIN; \
        if (sel & 4) n += fabsf(p[2]) < FLT_MIN;)

#define CAT2(a, b) a##b
#define CAT(a, b) CAT2(a, b)

// One device function and one kernel per form. The host calls the same function for the expected value.
enum { N0 = __COUNTER__ };
#define X(NAME, ...) \
    static __device__ __host__ unsigned CAT(form, __COUNTER__)(const float* p, unsigned sel) { unsigned n = 0; __VA_ARGS__ return n; }
FORMS
#undef X
enum { NFORMS = __COUNTER__ - N0 - 1 };

template <int K> __device__ __host__ unsigned call(const float* p, unsigned sel);
#define SPEC(K) template <> __device__ __host__ unsigned call<K>(const float* p, unsigned sel) { return CAT(form, K)(p, sel); }
SPEC(1) SPEC(2) SPEC(3) SPEC(4) SPEC(5) SPEC(6) SPEC(7) SPEC(8) SPEC(9) SPEC(10) SPEC(11) SPEC(12) SPEC(13) SPEC(14)

template <int K> __global__ void kern(const float* f, const unsigned* sel, unsigned* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    out[i] = call<K>(f + 3 * i, sel[i]);
}

enum { ROWS = 6 };
template <int K> static int run(const char* name, const float* df, const unsigned* dsel, unsigned* dout, const float* f, const unsigned* sel) {
    unsigned out[ROWS]; for (int i = 0; i < ROWS; i++) out[i] = 0xA5A5A5A5u;
    cudaMemcpy(dout, out, sizeof out, cudaMemcpyHostToDevice);
    kern<K><<<1, 32>>>(df, dsel, dout, ROWS);
    if (cudaDeviceSynchronize() != cudaSuccess) { printf("CUDA error\n"); return 1; }
    cudaMemcpy(out, dout, sizeof out, cudaMemcpyDeviceToHost);
    char got[64] = "", want[64] = ""; bool ok = true;
    for (int i = 0; i < ROWS; i++) {
        unsigned w = call<K>(f + 3 * i, sel[i]); ok &= out[i] == w;
        sprintf(got + strlen(got), "%u ", out[i]); sprintf(want + strlen(want), "%u ", w);
    }
    printf("%-48s got %-13s expected %-13s %s\n", name, got, want, ok ? "ok" : "WRONG");
    return !ok;
}

int main() {
    // three sets of values, first with every guard taken (sel == 7), then with some guards not taken
    float f[3 * ROWS] = {1e-40f, -1e-42f, 0.0f,   1e-45f, 1e-39f, -1e-41f,   0.0f, 1.0f, -2.0f,
                         1e-40f, -1e-42f, 0.0f,   1e-45f, 1e-39f, -1e-41f,   0.0f, 1.0f, -2.0f};
    unsigned sel[ROWS] = {7, 7, 7, 5, 3, 6}, *dsel, *dout; float* df;
    cudaMalloc(&df, sizeof f); cudaMalloc(&dsel, sizeof sel); cudaMalloc(&dout, ROWS * sizeof(unsigned));
    cudaMemcpy(df, f, sizeof f, cudaMemcpyHostToDevice); cudaMemcpy(dsel, sel, sizeof sel, cudaMemcpyHostToDevice);
    static const char* names[] = {
#define X(NAME, ...) NAME,
        FORMS
#undef X
    };
    int bad = 0;
#define R(K) bad += run<K>(names[K - 1], df, dsel, dout, f, sel);
    R(1) R(2) R(3) R(4) R(5) R(6) R(7) R(8) R(9) R(10) int ctl = run<11>(names[10], df, dsel, dout, f, sel); bad += ctl; R(12) R(13) R(14)
    // the control has no guards: if it is wrong, the build does not flush subnormals at all
    if (ctl) { printf("NOT TESTED: subnormals were not flushed to zero. Build with --ftz=true.\n"); return 2; }
    printf("%d of %d forms wrong\n", bad, (int)NFORMS);
    return bad ? 1 : 0;
}
