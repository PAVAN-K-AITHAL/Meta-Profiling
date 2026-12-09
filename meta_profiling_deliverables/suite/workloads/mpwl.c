/*
 * mpwl.c - constant-work, stationary workloads for meta-profiling.
 *
 * Each mode executes a FIXED amount of work (so "profiled vs. unprofiled"
 * compares identical work) and prints one JSON line with its own timing:
 *
 *   mpwl ptrchase  <steps>  [mb=256]   memory-bound random pointer chase (> LLC)
 *   mpwl compute   <iters>             CPU-bound, L1-resident, unpredictable branches
 *   mpwl syscall   <iters>             kernel-heavy: getppid() + read(/dev/zero)
 *   mpwl pagefault <rounds> [mb=64]    page-fault heavy: mmap, touch, munmap
 *
 * Unlike lat_mem_rd, no mode sweeps through phases, so windows are
 * comparable. Build with frame pointers so `perf record -g` (fp) unwinds:
 *   gcc -O2 -g -fno-omit-frame-pointer -o mpwl mpwl.c
 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

static volatile uint64_t sink;

static uint64_t now_ns(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec;
}

static uint64_t rng = 0x9E3779B97F4A7C15ull;
static inline uint64_t xorshift64(void)
{
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return rng;
}

typedef struct node {
    struct node *next;
    char pad[56]; /* one node per 64-byte cache line */
} node_t;

static uint64_t run_ptrchase(uint64_t steps, size_t mb, uint64_t *setup_ns)
{
    uint64_t t0 = now_ns();
    size_t n = (mb * 1024u * 1024u) / sizeof(node_t);
    node_t *a = aligned_alloc(64, n * sizeof(node_t));
    size_t *order = malloc(n * sizeof(size_t));
    if (!a || !order) {
        fprintf(stderr, "allocation failed\n");
        exit(1);
    }
    for (size_t i = 0; i < n; i++)
        order[i] = i;
    for (size_t i = n - 1; i > 0; i--) { /* Fisher-Yates */
        size_t j = (size_t)(xorshift64() % (i + 1));
        size_t tmp = order[i];
        order[i] = order[j];
        order[j] = tmp;
    }
    for (size_t k = 0; k < n; k++) /* one cycle through every node */
        a[order[k]].next = &a[order[(k + 1) % n]];
    free(order);
    *setup_ns = now_ns() - t0;

    node_t *p = &a[0];
    for (uint64_t s = 0; s < steps; s++)
        p = p->next;
    uint64_t chk = (uint64_t)(uintptr_t)p;
    free(a);
    return chk;
}

static uint64_t run_compute(uint64_t iters)
{
    uint32_t table[1024];
    for (int i = 0; i < 1024; i++)
        table[i] = (uint32_t)xorshift64();
    uint64_t x = 12345, acc = 0;
    for (uint64_t i = 0; i < iters; i++) {
        x = x * 6364136223846793005ull + 1442695040888963407ull;
        uint32_t v = table[(x >> 33) & 1023];
        if (v & 1) /* ~50% taken, data dependent */
            acc += (uint64_t)v * 3;
        else
            acc ^= (uint64_t)v << 1;
        table[(x >> 43) & 1023] += (uint32_t)acc;
    }
    return acc;
}

static uint64_t run_syscall(uint64_t iters)
{
    int fd = open("/dev/zero", O_RDONLY);
    if (fd < 0) {
        perror("open /dev/zero");
        exit(1);
    }
    char buf[256];
    uint64_t acc = 0;
    for (uint64_t i = 0; i < iters; i++) {
        if (i & 1)
            acc += (uint64_t)syscall(SYS_getppid);
        else
            acc += (uint64_t)read(fd, buf, sizeof buf);
    }
    close(fd);
    return acc;
}

static uint64_t run_pagefault(uint64_t rounds, size_t mb)
{
    size_t len = mb * 1024u * 1024u;
    long page = sysconf(_SC_PAGESIZE);
    uint64_t acc = 0;
    for (uint64_t r = 0; r < rounds; r++) {
        char *m = mmap(NULL, len, PROT_READ | PROT_WRITE,
                       MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (m == MAP_FAILED) {
            perror("mmap");
            exit(1);
        }
        for (size_t off = 0; off < len; off += (size_t)page)
            m[off] = (char)(off >> 12);
        acc += (uint64_t)(unsigned char)m[len / 2];
        munmap(m, len);
    }
    return acc;
}

static void usage(void)
{
    fprintf(stderr,
            "usage: mpwl ptrchase <steps> [mb]\n"
            "       mpwl compute <iters>\n"
            "       mpwl syscall <iters>\n"
            "       mpwl pagefault <rounds> [mb]\n");
    exit(2);
}

int main(int argc, char **argv)
{
    if (argc < 3)
        usage();
    const char *mode = argv[1];
    uint64_t work = strtoull(argv[2], NULL, 10);
    size_t mb = 0;
    uint64_t setup_ns = 0, chk;

    uint64_t t_start = now_ns();
    if (strcmp(mode, "ptrchase") == 0) {
        mb = argc > 3 ? (size_t)strtoull(argv[3], NULL, 10) : 256;
        chk = run_ptrchase(work, mb, &setup_ns);
    } else if (strcmp(mode, "compute") == 0) {
        chk = run_compute(work);
    } else if (strcmp(mode, "syscall") == 0) {
        chk = run_syscall(work);
    } else if (strcmp(mode, "pagefault") == 0) {
        mb = argc > 3 ? (size_t)strtoull(argv[3], NULL, 10) : 64;
        chk = run_pagefault(work, mb);
    } else {
        usage();
        return 2;
    }
    uint64_t total = now_ns() - t_start;
    sink = chk;

    printf("{\"mode\":\"%s\",\"work\":%llu,\"mb\":%zu,\"setup_ns\":%llu,"
           "\"elapsed_ns\":%llu,\"total_ns\":%llu,\"checksum\":%llu}\n",
           mode, (unsigned long long)work, mb,
           (unsigned long long)setup_ns,
           (unsigned long long)(total - setup_ns),
           (unsigned long long)total, (unsigned long long)chk);
    return 0;
}
