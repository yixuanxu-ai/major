/* major_chat - free-text chat with the `major` model on a XIAO ESP32S3 Plus.
 *
 * The model (.cact) lives in its own flash partition ("model", subtype 0x40)
 * and is memory-mapped, never copied. KV cache and activations go to PSRAM,
 * per-token scratch to internal SRAM (see engine/include/nd_model.h).
 *
 * Serial protocol (115200 8N1, UART bridge), one line per command:
 *   <text>          chat turn; reply streams as it is generated, then
 *                   "EVT done tokens=N ms=M tok_s=X stack_free=B"
 *   /reset          new conversation
 *   /temp F /topp F /topk N /rep F /max N /seed N   sampling settings
 *   /calc 0|1       calculator for written sums, on by default: Major 1 Flash and
 *                   Major 1 Think need it, the first Major 1 needs 0
 *   /mem            heap and stack report
 *   /bench          time 8 forward steps
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_heap_caps.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#include "nd_chat.h"
#include "nd_model.h"
#include "nd_quant.h"

#define LINE_MAX_  512
#define CHAT_STACK (16 * 1024)

static nd_model s_model;
static nd_chat  s_chat;
static char     s_reply[2048];

/* -------- second-core GEMV worker (from the reference port) -------------- */
static SemaphoreHandle_t s_go, s_done;
static nd_row_fn         s_fn;
static void             *s_ctx;
static uint32_t          s_r0, s_r1;

static void worker_task(void *arg)
{
    for (;;) {
        xSemaphoreTake(s_go, portMAX_DELAY);
        s_fn(s_ctx, s_r0, s_r1);
        xSemaphoreGive(s_done);
    }
}

static void rows_dual_core(nd_row_fn fn, void *ctx, uint32_t nrows)
{
    uint32_t half = nrows / 2;
    if (half < 2 || !s_go) {
        fn(ctx, 0, nrows);
        return;
    }
    s_fn = fn; s_ctx = ctx; s_r0 = half; s_r1 = nrows;
    xSemaphoreGive(s_go);
    fn(ctx, 0, half);
    xSemaphoreTake(s_done, portMAX_DELAY);
}

/* -------- memory report --------------------------------------------------- */
static TaskHandle_t s_chat_task;

static void mem_report(const char *tag)
{
    printf("EVT mem %s psram_free=%u psram_min_free=%u internal_free=%u "
           "internal_min_free=%u chat_stack_free_min=%u main_stack_free_min=%u\n",
           tag,
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
           (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL),
           s_chat_task ? (unsigned)uxTaskGetStackHighWaterMark(s_chat_task) : 0u,
           (unsigned)uxTaskGetStackHighWaterMark(NULL));
    fflush(stdout);
}

/* -------- chat task --------------------------------------------------------- */
static QueueHandle_t s_lines;

static void emit(const char *t, size_t n, void *ctx)
{
    (void)ctx;
    fwrite(t, 1, n, stdout);
    fflush(stdout);
}

static void bench(void)
{
    const int N = 8;
    int64_t   t = esp_timer_get_time();
    nd_chat_reset(&s_chat);
    for (int i = 0; i < N; i++)
        nd_model_step(&s_model, (uint32_t)(100 + i));
    double ms = (esp_timer_get_time() - t) / 1000.0;
    printf("EVT bench tokens=%d ms=%.0f ms_per_tok=%.0f\n", N, ms, ms / N);
    nd_chat_reset(&s_chat);
}

static void command(char *line)
{
    nd_chat_params *p = &s_chat.p;
    char *arg = strchr(line, ' ');
    if (arg) *arg++ = 0;
    if (!strcmp(line, "/reset"))      { nd_chat_reset(&s_chat); printf("EVT reset\n"); }
    else if (!strcmp(line, "/temp") && arg) p->temperature = strtof(arg, NULL);
    else if (!strcmp(line, "/topp") && arg) p->top_p = strtof(arg, NULL);
    else if (!strcmp(line, "/topk") && arg) p->top_k = (uint32_t)atoi(arg);
    else if (!strcmp(line, "/rep") && arg)  p->rep_penalty = strtof(arg, NULL);
    else if (!strcmp(line, "/max") && arg)  p->max_new = (uint32_t)atoi(arg);
    else if (!strcmp(line, "/calc") && arg) p->calc = (uint32_t)atoi(arg);
    else if (!strcmp(line, "/seed") && arg) { p->seed = (uint32_t)strtoul(arg, NULL, 10); nd_chat_reset(&s_chat); }
    else if (!strcmp(line, "/mem"))   mem_report("now");
    else if (!strcmp(line, "/bench")) bench();
    else printf("EVT unknown command\n");
    printf("EVT params temp=%.2f topp=%.2f topk=%u rep=%.2f max=%u seed=%u\n",
           p->temperature, p->top_p, (unsigned)p->top_k, p->rep_penalty,
           (unsigned)p->max_new, (unsigned)p->seed);
    fflush(stdout);
}

static void chat_task(void *arg)
{
    char *line;
    (void)arg;
    for (;;) {
        xQueueReceive(s_lines, &line, portMAX_DELAY);
        if (line[0] == '/') {
            command(line);
        } else {
            int64_t t0 = esp_timer_get_time();
            int n = nd_chat_turn(&s_chat, line, s_reply, sizeof s_reply, emit, NULL);
            double ms = (esp_timer_get_time() - t0) / 1000.0;
            printf("\nEVT done tokens=%d ms=%.0f tok_s=%.3f stack_free_min=%u\n", n, ms,
                   n > 0 ? n / (ms / 1000.0) : 0.0,
                   (unsigned)uxTaskGetStackHighWaterMark(NULL));
            fflush(stdout);
        }
        free(line);
    }
}

void app_main(void)
{
    const esp_partition_t      *part;
    esp_partition_mmap_handle_t handle;
    const void                 *blob = NULL;
    nd_chat_params              p;

    vTaskDelay(pdMS_TO_TICKS(300));
    s_go = xSemaphoreCreateBinary();
    s_done = xSemaphoreCreateBinary();
    xTaskCreatePinnedToCore(worker_task, "nd_worker", 4096, NULL, configMAX_PRIORITIES - 2,
                            NULL, 1);
    nd_parallel_rows = rows_dual_core;
    mem_report("boot");

    part = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, 0x40, "model");
    if (!part) { printf("ERR no_model_partition\n"); return; }
    if (esp_partition_mmap(part, 0, part->size, ESP_PARTITION_MMAP_DATA, &blob, &handle) != ESP_OK) {
        printf("ERR mmap_failed size=%u\n", (unsigned)part->size);
        return;
    }
    if (nd_model_open(&s_model, blob, part->size) != 0) { printf("ERR model_open\n"); return; }
    nd_chat_default_params(&p);
    p.calc = 1;
    if (nd_chat_init(&s_chat, &s_model, &p) != 0 || !s_model.tok_ready) {
        printf("ERR chat_init\n");
        return;
    }
    printf("EVT ready model=major layers=%u d_model=%u vocab=%u window=%u\n",
           (unsigned)s_model.n_layers, (unsigned)s_model.d_model,
           (unsigned)s_model.vocab, (unsigned)s_model.window);
    mem_report("loaded");

    s_lines = xQueueCreate(4, sizeof(char *));
    xTaskCreatePinnedToCore(chat_task, "chat", CHAT_STACK, NULL, 5, &s_chat_task, 0);
    printf("EVT READY - type a message and press enter (/reset, /mem, /bench)\n");
    fflush(stdout);

    for (;;) {
        char buf[LINE_MAX_];
        int  len = 0;
        for (;;) {
            int c = getchar();
            if (c == EOF) { vTaskDelay(pdMS_TO_TICKS(20)); continue; }
            if (c == '\r') continue;
            if (c == '\n') break;
            if (len < LINE_MAX_ - 1) buf[len++] = (char)c;
        }
        buf[len] = 0;
        if (!len) continue;
        char *line = strdup(buf);
        if (line) xQueueSend(s_lines, &line, portMAX_DELAY);
    }
}
