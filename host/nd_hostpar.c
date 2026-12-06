/* Host-only row-parallel GEMV for serving: installs nd_parallel_rows backed by a
 * small spinning-then-sleeping thread pool. The engine stays single-threaded
 * and portable by default; nd_chat --threads N turns this on. */
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <unistd.h>

#include "nd_quant.h"

static struct {
    pthread_t   th[15];
    int         n;                      /* worker threads (caller also works) */
    nd_row_fn   fn;
    void       *ctx;
    uint32_t    nrows, chunk;
    atomic_uint next, done, gen;
} P;

static void work(void)
{
    for (;;) {
        uint32_t r0 = atomic_fetch_add(&P.next, P.chunk), r1;
        if (r0 >= P.nrows)
            break;
        r1 = r0 + P.chunk;
        if (r1 > P.nrows)
            r1 = P.nrows;
        P.fn(P.ctx, r0, r1);
    }
}

static void *worker(void *arg)
{
    unsigned seen = 0;
    (void)arg;
    for (;;) {
        unsigned spins = 0;
        while (atomic_load(&P.gen) == seen) {
            if (++spins < 4000000)          /* ~ several ms of spinning between GEMVs */
                continue;
            usleep(200);                    /* idle: stop burning the CPU */
        }
        seen = atomic_load(&P.gen);
        work();
        atomic_fetch_add(&P.done, 1);
    }
    return NULL;
}

static void par_rows(nd_row_fn fn, void *ctx, uint32_t nrows)
{
    uint32_t chunk;
    if (nrows < 64) {
        fn(ctx, 0, nrows);
        return;
    }
    chunk = nrows / (uint32_t)(4 * (P.n + 1));
    if (chunk < 8)
        chunk = 8;
    P.fn = fn; P.ctx = ctx; P.nrows = nrows; P.chunk = chunk;
    atomic_store(&P.next, 0);
    atomic_store(&P.done, 0);
    atomic_fetch_add(&P.gen, 1);
    work();
    while (atomic_load(&P.done) < (unsigned)P.n)
        sched_yield();
}

void nd_hostpar_init(int threads)
{
    int i;
    if (threads <= 1)
        return;
    P.n = threads - 1 > 15 ? 15 : threads - 1;
    for (i = 0; i < P.n; i++)
        pthread_create(&P.th[i], NULL, worker, NULL);
    nd_parallel_rows = par_rows;
}
