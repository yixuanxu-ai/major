#include "nd_budget.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static size_t s_cur[2], s_peak[2], s_cap[2] = {(size_t)-1, (size_t)-1};
static const char *POOL[2] = {"PSRAM", "SRAM"};

typedef struct { size_t n; int pool; int pad; } hdr;   /* 16-byte aligned header */

void nd_budget_set(size_t psram, size_t sram)
{
    s_cap[0] = psram ? psram : (size_t)-1;
    s_cap[1] = sram ? sram : (size_t)-1;
}

void *nd_budget_alloc(size_t n, int pool)
{
    hdr *h;
    if (s_cur[pool] + n > s_cap[pool]) {
        fprintf(stderr, "BUDGET OVERRUN %s: need %zu more bytes, in use %zu, budget %zu\n",
                POOL[pool], n, s_cur[pool], s_cap[pool]);
        exit(3);
    }
    h = (hdr *)malloc(sizeof(hdr) + n);
    if (!h)
        return NULL;
    h->n = n;
    h->pool = pool;
    s_cur[pool] += n;
    if (s_cur[pool] > s_peak[pool])
        s_peak[pool] = s_cur[pool];
    return h + 1;
}

void nd_budget_free(void *p)
{
    hdr *h;
    if (!p)
        return;
    h = (hdr *)p - 1;
    s_cur[h->pool] -= h->n;
    free(h);
}

size_t nd_budget_peak(int pool) { return s_peak[pool]; }
size_t nd_budget_current(int pool) { return s_cur[pool]; }
