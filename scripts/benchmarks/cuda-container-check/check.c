#include <cuda.h>
#include <stdint.h>
#include <stdio.h>

#define CHECK(call) do {                                                \
    CUresult status = (call);                                          \
    if (status != CUDA_SUCCESS) {                                      \
        const char *name = NULL;                                       \
        cuGetErrorName(status, &name);                                 \
        fprintf(stderr, "%s: %s (%d)\n", #call,                        \
                name ? name : "unknown", (int)status);                  \
        return 1;                                                      \
    }                                                                  \
} while (0)

enum { COUNT = 1024, THREADS = 128 };

static uint32_t input(unsigned i) {
    return (i * UINT32_C(2654435761)) ^ UINT32_C(0xa5c3f120);
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    CUdevice device;
    CUcontext context;
    CUmodule module;
    CUfunction function;
    CUdeviceptr buffer;
    uint32_t data[COUNT];
    int major, minor, version;
    for (unsigned i = 0; i < COUNT; ++i) data[i] = input(i);
    CHECK(cuInit(0));
    CHECK(cuDeviceGet(&device, 0));
    CHECK(cuDeviceGetAttribute(&major, CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR, device));
    CHECK(cuDeviceGetAttribute(&minor, CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR, device));
    CHECK(cuDriverGetVersion(&version));
    CHECK(cuDevicePrimaryCtxRetain(&context, device));
    CHECK(cuCtxSetCurrent(context));
    CHECK(cuModuleLoad(&module, argv[1]));
    CHECK(cuModuleGetFunction(&function, module, "increment"));
    CHECK(cuMemAlloc(&buffer, sizeof(data)));
    CHECK(cuMemcpyHtoD(buffer, data, sizeof(data)));
    void *args[] = { &buffer };
    CHECK(cuLaunchKernel(function, COUNT / THREADS, 1, 1, THREADS, 1, 1, 0, NULL, args, NULL));
    CHECK(cuCtxSynchronize());
    CHECK(cuMemcpyDtoH(data, buffer, sizeof(data)));
    unsigned errors = 0;
    for (unsigned i = 0; i < COUNT; ++i) errors += data[i] != input(i) + 1;
    CHECK(cuMemFree(buffer));
    CHECK(cuModuleUnload(module));
    CHECK(cuDevicePrimaryCtxRelease(device));
    printf("driver=%d sm=%d%d checked=%d errors=%u\n", version, major, minor, COUNT, errors);
    return errors ? 1 : 0;
}
