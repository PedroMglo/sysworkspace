/* One dependent load per 64-byte line, or a bounded glibc memcpy stream.
 * Compile with -O2 -Wall -Wextra -fno-builtin-memcpy. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

struct line {
    uint32_t next;
    char padding[60];
};
_Static_assert(sizeof(struct line) == 64, "64-byte cache lines");

static double seconds(void)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return now.tv_sec + now.tv_nsec * 1e-9;
}

static int chase(void)
{
    const uint32_t count = 1u << 20;
    const uint32_t steps = count * 4;
    struct line *lines = aligned_alloc(64, count * sizeof(*lines));
    if (!lines)
        return 1;
    for (uint32_t i = 0; i < count; i++)
        lines[i].next = i;

    /* Sattolo shuffle produces one cycle visiting every cache line. */
    uint32_t state = 20261121;
    for (uint32_t i = count - 1; i > 0; i--) {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        uint32_t j = state % i;
        uint32_t tmp = lines[i].next;
        lines[i].next = lines[j].next;
        lines[j].next = tmp;
    }
    uint32_t pos = 0;
    for (uint32_t i = 0; i < count; i++)
        pos = lines[pos].next;
    double start = seconds();
    for (uint32_t i = 0; i < steps; i++)
        pos = lines[pos].next;
    double ns = (seconds() - start) * 1e9 / steps;
    printf("%.3f ns/load (last index %u)\n", ns, pos);
    free(lines);
    return pos == 0 ? 0 : 1;
}

static int stream_copy(void)
{
    const size_t bytes = 64 * 1024 * 1024;
    unsigned char *src = malloc(bytes);
    unsigned char *dst = malloc(bytes);
    if (!src || !dst) {
        free(src);
        free(dst);
        return 1;
    }
    memset(src, 0x6d, bytes);
    memcpy(dst, src, bytes);
    double start = seconds();
    for (unsigned i = 0; i < 32; i++)
        memcpy(dst, src, bytes);
    double rate = bytes * 32.0 / (seconds() - start) / 1e9;
    printf("%.3f GB/s payload (check %u)\n", rate, dst[bytes - 1]);
    free(src);
    free(dst);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "chase") == 0)
        return chase();
    if (argc == 2 && strcmp(argv[1], "copy") == 0)
        return stream_copy();
    fprintf(stderr, "usage: memory-baseline copy|chase\n");
    return 2;
}
