// A/B test of blocking cudaMemcpy using identical cached or page-locked buffers.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cuda_runtime.h>

using Clock = std::chrono::steady_clock;
static constexpr size_t bytes = 64ULL << 20;

static void check(cudaError_t error) {
    if (error != cudaSuccess) {
        std::fprintf(stderr, "%s\n", cudaGetErrorString(error));
        std::exit(1);
    }
}

int main() {
    size_t free_device, total;
    check(cudaMemGetInfo(&free_device, &total));
    if (free_device < 1024ULL*1024*1024) return 1;
    unsigned char* device;
    check(cudaMalloc(&device, bytes));

    auto start = Clock::now();
    auto* pageable = static_cast<unsigned char*>(std::malloc(bytes));
    auto after_pageable = Clock::now();
    if (!pageable) return 1;
    unsigned char* pinned;
    check(cudaMallocHost(&pinned, bytes));
    auto after_pinned = Clock::now();
    std::printf("# alloc_us (before first touch): pageable=%.3f pinned=%.3f\n",
        std::chrono::duration<double, std::micro>(after_pageable-start).count(),
        std::chrono::duration<double, std::micro>(after_pinned-after_pageable).count());
    std::fill(pageable, pageable+bytes, 0x35);
    std::fill(pinned, pinned+bytes, 0x35);
    std::puts("direction,memory,rep,wall_us_per_copy");
    for (int direction = 0; direction < 2; ++direction) {
        const auto kind = direction ? cudaMemcpyDeviceToHost : cudaMemcpyHostToDevice;
        for (int rep = -1; rep < 6; ++rep) {
            for (int turn = 0; turn < 2; ++turn) {
                bool use_pinned = ((rep + 1 + turn) % 2) == 1;
                auto* host = use_pinned ? pinned : pageable;
                void* dst = direction ? host : device;
                const void* src = direction ? device : host;
                // A changing sentinel catches stale and skipped copies.
                unsigned char value = static_cast<unsigned char>(rep + 2 + 8*turn);
                if (direction) {
                    check(cudaMemcpy(device+bytes-1, &value, 1, cudaMemcpyHostToDevice));
                } else {
                    host[bytes-1] = value;
                }
                check(cudaDeviceSynchronize());
                start = Clock::now();
                for (int copy = 0; copy < 8; ++copy)
                    check(cudaMemcpy(dst, src, bytes, kind));
                check(cudaDeviceSynchronize());
                double us = std::chrono::duration<double, std::micro>(Clock::now()-start).count()/8;
                if (rep >= 0) std::printf("%s,%s,%d,%.3f\n", direction?"d2h":"h2d",
                                        use_pinned?"pinned":"pageable", rep, us);
                unsigned char actual = host[bytes-1];
                if (!direction)
                    check(cudaMemcpy(&actual,device+bytes-1,1,cudaMemcpyDeviceToHost));
                if (actual != value) return 2;
            }
        }
    }
    check(cudaFreeHost(pinned));
    std::free(pageable);
    check(cudaFree(device));
}
