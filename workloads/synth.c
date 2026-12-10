/* synth.c - synthetic workload whose stack depth, stack layout, working set
 * and instruction mix are set independently.
 *
 *   synth MODE DEPTH KB PAD [STEPS]
 *
 *   MODE   chase    dependent loads over KB of memory (L1 ... DRAM)
 *          alu      integer arithmetic, no memory
 *          branchy  streaming loads with an unpredictable branch
 *          syscall  getppid() in a loop: samples land in the kernel
 *   DEPTH  user stack frames below main when the loop runs (1..120;
 *          kernel.perf_event_max_stack defaults to 127)
 *   PAD    extra bytes per frame. 0 packs frames into few cache lines; large
 *          values spread them, so unwinding touches a new line per frame.
 *   STEPS  fixed work: run STEPS steps and print "SECONDS <s>". Without it,
 *          run forever.
 *
 * Prints "READY" once set-up is complete, so set-up is never measured.
 * Timing uses CLOCK_MONOTONIC_RAW: no PMU counter, and immune to NTP slewing.
 */
#define _GNU_SOURCE
#include <alloca.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

enum mode { CHASE, ALU, BRANCHY, SYSCALL };

static enum mode mode;
static size_t pad, n;
static size_t *next_idx;
static uint32_t *data;
static long steps = -1; /* < 0: forever */
static volatile uint64_t sink;

static uint64_t rng = 0x9E3779B97F4A7C15ull;
static inline uint64_t xorshift(void)
{
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return rng;
}

static double now(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

static void __attribute__((noinline)) loop(void)
{
    uint64_t acc = 1;
    size_t p = 0;

    puts("READY");
    fflush(stdout);
    double t0 = now();
    for (long s = 0; steps < 0 || s < steps; s++) {
        switch (mode) {
        case CHASE:
            for (int i = 0; i < 1024; i++)
                p = next_idx[p];
            acc = p;
            break;
        case ALU:
            for (int i = 0; i < 4096; i++)
                acc = (acc ^ (acc >> 29)) * 0xBF58476D1CE4E5B9ull + i;
            break;
        case BRANCHY:
            for (int i = 0; i < 1024; i++) {
                p += 1 + (xorshift() & 7);
                if (p >= n)
                    p -= n;
                if (data[p] & 1)
                    acc += data[p];
                else
                    acc ^= data[p] * 31;
                __asm__ volatile("" : "+r"(acc)); /* keep it a real branch */
            }
            break;
        case SYSCALL:
            for (int i = 0; i < 256; i++)
                acc += syscall(SYS_getppid);
            break;
        }
        sink = acc;
    }
    printf("SECONDS %.9f\n", now() - t0);
    fflush(stdout);
}

/* Work after the recursive call stops the compiler collapsing the frames. */
static int __attribute__((noinline)) descend(int depth)
{
    if (pad) {
        volatile char *a = alloca(pad);
        a[0] = (char)depth;
        a[pad - 1] = (char)depth;
    }
    if (depth <= 1) {
        loop();
        return 1;
    }
    int r = descend(depth - 1);
    sink += (uint64_t)r;
    return r + 1;
}

int main(int argc, char **argv)
{
    static const char *names[] = {"chase", "alu", "branchy", "syscall"};
    int m = -1, depth = argc > 2 ? atoi(argv[2]) : 0;

    for (int i = 0; argc > 1 && i < 4; i++)
        if (!strcmp(argv[1], names[i]))
            m = i;
    if (argc < 5 || m < 0 || depth < 1 || depth > 120 || atol(argv[3]) < 1) {
        fprintf(stderr, "usage: synth chase|alu|branchy|syscall DEPTH(1..120) KB PAD [STEPS]\n");
        return 2;
    }
    mode = (enum mode)m;
    size_t bytes = (size_t)atol(argv[3]) * 1024;
    pad = (size_t)atol(argv[4]);
    if (argc > 5)
        steps = atol(argv[5]);

    if (mode == CHASE) {
        n = bytes / sizeof(size_t);
        next_idx = malloc(bytes);
        size_t *order = malloc(bytes);
        if (!next_idx || !order)
            return 1;
        for (size_t i = 0; i < n; i++)
            order[i] = i;
        for (size_t i = n - 1; i > 0; i--) { /* random order of visits */
            size_t j = xorshift() % (i + 1), t = order[i];
            order[i] = order[j];
            order[j] = t;
        }
        for (size_t i = 0; i < n; i++) /* ... linked into one cycle */
            next_idx[order[i]] = order[(i + 1) % n];
        free(order);
    } else if (mode == BRANCHY) {
        n = bytes / sizeof(uint32_t);
        data = malloc(bytes);
        if (!data)
            return 1;
        for (size_t i = 0; i < n; i++)
            data[i] = (uint32_t)(xorshift() >> 32);
    }
    descend(depth);
    return 0;
}
