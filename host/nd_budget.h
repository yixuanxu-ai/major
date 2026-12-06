/* nd_budget.h - host-side memory budget enforcement for the ESP32-S3 target.
 *
 * Every engine allocation goes through ND_ALLOC (PSRAM on the board) or
 * ND_ALLOC_FAST (internal SRAM on the board). On the host these are routed
 * here, which tracks current/peak bytes per pool and aborts the process with
 * "BUDGET OVERRUN" the moment a budget would be exceeded.
 */
#ifndef ND_BUDGET_H
#define ND_BUDGET_H
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
enum { ND_POOL_PSRAM = 0, ND_POOL_SRAM = 1 };
void  *nd_budget_alloc(size_t n, int pool);
void   nd_budget_free(void *p);
void   nd_budget_set(size_t psram_bytes, size_t sram_bytes);
size_t nd_budget_peak(int pool);
size_t nd_budget_current(int pool);
#ifdef __cplusplus
}
#endif
#endif
