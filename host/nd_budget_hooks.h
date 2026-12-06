/* Force-included (-include) into the budget build of the engine: routes the
 * engine's allocation macros to the ESP32-S3 budget tracker. */
#ifndef ND_BUDGET_HOOKS_H
#define ND_BUDGET_HOOKS_H
#include "nd_budget.h"
#define ND_ALLOC(n)      nd_budget_alloc((n), ND_POOL_PSRAM)
#define ND_ALLOC_FAST(n) nd_budget_alloc((n), ND_POOL_SRAM)
#define ND_FREE(p)       nd_budget_free(p)
#endif
