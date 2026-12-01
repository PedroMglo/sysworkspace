// Three continuous six-second SGEMM windows following one second of warmup.
// Use the thermal supervisor in run-cuda-baseline.py.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <vector>
#include <cuda_runtime.h>
#include <cublas_v2.h>

static void check(cudaError_t status) {
    if (status != cudaSuccess) {
        std::fprintf(stderr, "CUDA: %s\n", cudaGetErrorString(status));
        std::exit(1);
    }
}

static void check(cublasStatus_t status) {
    if (status != CUBLAS_STATUS_SUCCESS) {
        std::fprintf(stderr, "cuBLAS: %d\n", static_cast<int>(status));
        std::exit(1);
    }
}

static double monotonic_seconds() {
    timespec now{};
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) std::exit(1);
    return now.tv_sec + 1e-9 * now.tv_nsec;
}

int main(int argc, char **argv) {
    if (argc > 2 || (argc == 2 && std::strcmp(argv[1], "--blocking-sync") != 0)) {
        std::fprintf(stderr, "usage: %s [--blocking-sync]\n", argv[0]);
        return 2;
    }
    // Select before context creation. Keep the default as an explicit control.
    // Blocking waits release the host thread; they may cost launch latency.
    if (argc == 2) check(cudaSetDeviceFlags(cudaDeviceScheduleBlockingSync));
    constexpr int n = 2048;
    constexpr size_t elements = n * n;
    constexpr size_t bytes = elements * sizeof(float);
    constexpr int batch = 8;
    size_t free_bytes, total_bytes;
    check(cudaMemGetInfo(&free_bytes, &total_bytes));
    if (free_bytes < (1ULL << 30)) return 1;
    std::vector<float> ones(elements, 1.f);
    float *a, *b, *c;
    check(cudaMalloc(&a, bytes));
    check(cudaMalloc(&b, bytes));
    check(cudaMalloc(&c, bytes));
    check(cudaMemcpy(a, ones.data(), bytes, cudaMemcpyHostToDevice));
    check(cudaMemcpy(b, ones.data(), bytes, cudaMemcpyHostToDevice));
    cublasHandle_t handle;
    check(cublasCreate(&handle));
    check(cublasSetMathMode(handle, CUBLAS_PEDANTIC_MATH));
    const float alpha = 1, beta = 0;
    std::puts("window,mono_start_s,mono_end_s,products,tflops_wall");
    for (int window = 0; window <= 3; ++window) {
        int products = 0;
        double start = monotonic_seconds(), end;
        do {
            for (int i = 0; i < batch; ++i) {
                check(cublasSgemm(handle, CUBLAS_OP_N, CUBLAS_OP_N, n, n, n,
                                  &alpha, a, n, b, n, &beta, c, n));
            }
            check(cudaDeviceSynchronize());
            products += batch;
            end = monotonic_seconds();
        } while (end - start < (window ? 6.0 : 1.0));
        std::printf("%d,%.6f,%.6f,%d,%.6f\n", window, start, end, products,
                    2.0 * n * n * n * products / (end - start) / 1e12);
        std::fflush(stdout);
    }
    float last;
    check(cudaMemcpy(&last, c+elements-1, sizeof(last), cudaMemcpyDeviceToHost));
    check(cublasDestroy(handle));
    check(cudaFree(c));
    check(cudaFree(b));
    check(cudaFree(a));
    return last == n ? 0 : 2;
}
