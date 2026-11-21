// Bounded CUDA baseline. Use the build and telemetry commands in report 04.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cuda_runtime.h>
#include <cublas_v2.h>

static void check(cudaError_t status, const char* operation) {
    if (status != cudaSuccess) {
        std::fprintf(stderr, "%s: %s\n", operation, cudaGetErrorString(status));
        std::exit(1);
    }
}
#define CUDA(op) check((op), #op)

static void blas(cublasStatus_t status) {
    if (status != CUBLAS_STATUS_SUCCESS) {
        std::fprintf(stderr, "cuBLAS error %d\n", static_cast<int>(status));
        std::exit(1);
    }
}

__global__ void scale_values(float* dst, const float* src, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) dst[i] = 1.5f * src[i];
}
__global__ void empty_kernel() {}

using Clock = std::chrono::steady_clock;

template <typename Fn>
static void measure(const char* name, int count, Fn operation) {
    cudaEvent_t start, stop;
    CUDA(cudaEventCreate(&start));
    CUDA(cudaEventCreate(&stop));
    for (int rep = -1; rep < 5; ++rep) {
        CUDA(cudaEventRecord(start));
        auto begin = Clock::now();
        for (int i = 0; i < count; ++i) operation();
        CUDA(cudaGetLastError());
        CUDA(cudaEventRecord(stop));
        CUDA(cudaEventSynchronize(stop));
        double host = std::chrono::duration<double, std::micro>(Clock::now() - begin).count();
        float ms;
        CUDA(cudaEventElapsedTime(&ms, start, stop));
        if (rep >= 0) std::printf("%s,%d,%.5f,%.5f\n", name, rep, ms*1000/count, host/count);
    }
    CUDA(cudaEventDestroy(start));
    CUDA(cudaEventDestroy(stop));
}

static void validate(const float* dev, float expected) {
    float actual;
    CUDA(cudaMemcpy(&actual, dev, sizeof(actual), cudaMemcpyDeviceToHost));
    if (actual != expected) {
        std::fprintf(stderr, "invalid sentinel %.8g, expected %.8g\n", actual, expected);
        std::exit(1);
    }
}

int main() {
    constexpr int n = 1 << 24, side = 2048;
    constexpr size_t bytes = n * sizeof(float);
    cudaDeviceProp prop{};
    CUDA(cudaGetDeviceProperties(&prop, 0));
    int version, driver, bus, clock;
    CUDA(cudaRuntimeGetVersion(&version));
    CUDA(cudaDriverGetVersion(&driver));
    CUDA(cudaDeviceGetAttribute(&bus, cudaDevAttrGlobalMemoryBusWidth, 0));
    CUDA(cudaDeviceGetAttribute(&clock, cudaDevAttrMemoryClockRate, 0));
    std::printf("# sm%d%d, SM=%d, L2=%d, bus_bits=%d, memory_kHz=%d, runtime=%d, driver=%d\n",
               prop.major, prop.minor, prop.multiProcessorCount, prop.l2CacheSize,
               bus, clock, version, driver);
    size_t free_bytes, total_bytes;
    CUDA(cudaMemGetInfo(&free_bytes, &total_bytes));
    if (free_bytes < 1024ULL*1024*1024) {
        std::fprintf(stderr, "requires 1 GiB of free device memory\n");
        return 1;
    }
    float *a, *b, *c, *host;
    CUDA(cudaMalloc(&a, bytes));
    CUDA(cudaMalloc(&b, bytes));
    CUDA(cudaMalloc(&c, bytes));
    CUDA(cudaMallocHost(&host, bytes));
    std::fill(host, host+n, 1.f);
    CUDA(cudaMemcpy(a, host, bytes, cudaMemcpyHostToDevice));
    CUDA(cudaMemcpy(b, host, bytes, cudaMemcpyHostToDevice));
    std::puts("test,rep,event_us_per_op,wall_us_per_op");
    measure("h2d", 16, [&]{ CUDA(cudaMemcpyAsync(a, host, bytes, cudaMemcpyHostToDevice)); });
    measure("d2h", 16, [&]{ CUDA(cudaMemcpyAsync(host, a, bytes, cudaMemcpyDeviceToHost)); });
    measure("scale", 128, [&]{ scale_values<<<(n+255)/256, 256>>>(c,a,n); });
    validate(c+n-1, 1.5f);
    cublasHandle_t handle;
    blas(cublasCreate(&handle));
    blas(cublasSetMathMode(handle, CUBLAS_PEDANTIC_MATH));
    const float alpha=1, beta=0;
    measure("sgemm", 32, [&]{
        blas(cublasSgemm(handle, CUBLAS_OP_N, CUBLAS_OP_N, side, side, side,
                         &alpha, a, side, b, side, &beta, c, side));
    });
    validate(c+side*side-1, side);
    measure("empty_batch", 1024, []{ empty_kernel<<<1,1>>>(); });
    measure("empty_sync", 512, []{ empty_kernel<<<1,1>>>(); CUDA(cudaDeviceSynchronize()); });
    blas(cublasDestroy(handle));
    CUDA(cudaFreeHost(host));
    CUDA(cudaFree(c));
    CUDA(cudaFree(b));
    CUDA(cudaFree(a));
}
