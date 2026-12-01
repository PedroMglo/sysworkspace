// Hold deterministic VRAM contents across a controlled system suspend.
// Blocks SIGUSR1 before CUDA init; the controller signals only this owned PID.
#include <cuda_runtime.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <csignal>
#include <unistd.h>

#define CUDA_OK(call) do { cudaError_t e = (call); if (e != cudaSuccess) { \
    std::fprintf(stderr, "%s: %s\n", #call, cudaGetErrorString(e)); return 2; } } while (0)

__device__ uint32_t pattern(uint64_t i) {
    return uint32_t(i) * 2654435761u ^ uint32_t(i >> 32) ^ 0xa53c91e7u;
}

__global__ void fill(uint32_t *p, uint64_t n) {
    for (uint64_t i = uint64_t(blockIdx.x) * blockDim.x + threadIdx.x;
         i < n; i += uint64_t(gridDim.x) * blockDim.x)
        p[i] = pattern(i);
}

__global__ void verify(const uint32_t *p, uint64_t n, unsigned long long *bad) {
    for (uint64_t i = uint64_t(blockIdx.x) * blockDim.x + threadIdx.x;
         i < n; i += uint64_t(gridDim.x) * blockDim.x)
        if (p[i] != pattern(i)) atomicAdd(bad, 1ULL);
}

int main(int argc, char **argv) {
    if (argc != 1) {
        std::fprintf(stderr, "usage: %s (holds 6 GiB; SIGUSR1 resumes verification)\n", argv[0]);
        return 2;
    }
    sigset_t signals;
    sigemptyset(&signals);
    sigaddset(&signals, SIGUSR1);
    if (sigprocmask(SIG_BLOCK, &signals, nullptr)) return 2;
    CUDA_OK(cudaSetDeviceFlags(cudaDeviceScheduleBlockingSync));
    constexpr uint64_t bytes = 6ULL << 30;
    constexpr uint64_t words = bytes / sizeof(uint32_t);
    size_t available, total;
    CUDA_OK(cudaMemGetInfo(&available, &total));
    if (available < bytes + (512ULL << 20)) {
        std::fprintf(stderr, "insufficient free VRAM: %zu\n", available);
        return 2;
    }
    uint32_t *buffer;
    unsigned long long *errors;
    CUDA_OK(cudaMalloc(&buffer, bytes));
    CUDA_OK(cudaMalloc(&errors, sizeof(*errors)));
    fill<<<65535, 256>>>(buffer, words);
    CUDA_OK(cudaGetLastError());
    CUDA_OK(cudaDeviceSynchronize());
    std::printf("READY pid=%d bytes=%llu words=%llu\n", getpid(),
                static_cast<unsigned long long>(bytes), static_cast<unsigned long long>(words));
    std::fflush(stdout);
    timespec timeout{240, 0};
    if (sigtimedwait(&signals, nullptr, &timeout) != SIGUSR1) {
        std::fprintf(stderr, "owned verification signal timed out\n");
        return 2;
    }
    CUDA_OK(cudaMemset(errors, 0, sizeof(*errors)));
    verify<<<65535, 256>>>(buffer, words, errors);
    CUDA_OK(cudaGetLastError());
    CUDA_OK(cudaDeviceSynchronize());
    unsigned long long count;
    CUDA_OK(cudaMemcpy(&count, errors, sizeof(count), cudaMemcpyDeviceToHost));
    CUDA_OK(cudaFree(errors));
    CUDA_OK(cudaFree(buffer));
    std::printf("VERIFIED mismatched_words=%llu bytes=%llu\n", count,
                static_cast<unsigned long long>(bytes));
    return count == 0 ? 0 : 1;
}
