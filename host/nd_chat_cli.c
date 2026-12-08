/* nd_chat - host CLI and ESP32-S3 budget harness for the `major` chat mode.
 *
 *   nd_chat model.cact                         interactive (stdin lines; /reset)
 *   nd_chat model.cact --prompts p.txt --out r.jsonl
 *        one conversation per line; turns separated by "||"
 *   options: --temp F --top-p F --top-k N --rep F --rep-window N --max-new N
 *            --seed N --calc 0|1 --ids (print prompt ids)
 *   budgets (XIAO ESP32S3 Plus defaults with --board):
 *            --flash-budget B --psram-budget B --sram-budget B --stack B
 * Exit status 3 = budget overrun, 4 = stack overflow (guard page hit).
 */
#define _GNU_SOURCE
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#include "nd_budget.h"
#include "nd_chat.h"
#include "nd_model.h"

void nd_hostpar_init(int threads);   /* nd_hostpar.c */

/* XIAO ESP32S3 Plus: 16 MB flash, model partition 0xD20000 (see
 * firmware/major_chat/partitions.csv); 8 MB octal PSRAM, of which we leave
 * 512 KB to ESP-IDF; ~320 KB of internal SRAM heap usable by the engine
 * (512 KB SRAM minus IDF, caches and task stacks). */
#define BOARD_FLASH  0xD20000u
#define BOARD_PSRAM  (8u * 1024 * 1024 - 512u * 1024)
#define BOARD_SRAM   (320u * 1024)
#define BOARD_STACK  (16u * 1024)

typedef struct {
    const char *model, *prompts, *out;
    nd_chat_params p;
    size_t flash, psram, sram, stack;
    int show_ids;
} opts;

static double now_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1e3 + ts.tv_nsec / 1e6;
}

static void *slurp(const char *path, size_t *n)
{
    FILE *f = fopen(path, "rb");
    void *b;
    if (!f)
        return NULL;
    fseek(f, 0, SEEK_END);
    *n = (size_t)ftell(f);
    fseek(f, 0, SEEK_SET);
    b = malloc(*n);   /* the flash-mapped blob: not part of the RAM budgets */
    if (b && fread(b, 1, *n, f) != *n) { free(b); b = NULL; }
    fclose(f);
    return b;
}

static void json_str(FILE *f, const char *s)
{
    fputc('"', f);
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') fprintf(f, "\\%c", c);
        else if (c == '\n') fputs("\\n", f);
        else if (c == '\r') fputs("\\r", f);
        else if (c == '\t') fputs("\\t", f);
        else if (c < 0x20) fprintf(f, "\\u%04x", c);
        else fputc(c, f);
    }
    fputc('"', f);
}

static void emit_stdout(const char *t, size_t n, void *ctx)
{
    (void)ctx;
    fwrite(t, 1, n, stdout);
    fflush(stdout);
}

static opts O;
static int  s_rc;

static void *run(void *arg)
{
    static nd_model m;
    static nd_chat  c;
    size_t   size;
    void    *blob;
    char    *reply = (char *)malloc(8192);
    (void)arg;

    blob = slurp(O.model, &size);
    if (!blob) { fprintf(stderr, "cannot read %s\n", O.model); s_rc = 1; return NULL; }
    if (O.flash && size > O.flash) {
        fprintf(stderr, "BUDGET OVERRUN FLASH: model %zu bytes > partition %zu\n", size, O.flash);
        s_rc = 3;
        return NULL;
    }
    if (nd_model_open(&m, blob, size) != 0 || nd_chat_init(&c, &m, &O.p) != 0) {
        fprintf(stderr, "model open failed\n");
        s_rc = 1;
        return NULL;
    }

    if (O.prompts) {
        FILE *in = fopen(O.prompts, "r"), *out = O.out ? fopen(O.out, "w") : stdout;
        char line[4096];
        int  idx = 0;
        while (in && fgets(line, sizeof line, in)) {
            char *s = line, *sep;
            size_t L = strlen(line);
            double t0;
            int    total = 0;
            while (L && (line[L - 1] == '\n' || line[L - 1] == '\r')) line[--L] = 0;
            if (!L || line[0] == '#') continue;
            nd_chat_reset(&c);
            fprintf(out, "{\"i\":%d,\"prompt\":", idx++);
            json_str(out, line);
            fputs(",\"turns\":[", out);
            t0 = now_ms();
            for (int turn = 0;; turn++) {
                int n;
                sep = strstr(s, "||");
                if (sep) *sep = 0;
                n = nd_chat_turn(&c, s, reply, 8192, NULL, NULL);
                if (n < 0) { fprintf(stderr, "turn failed %d\n", n); s_rc = 1; return NULL; }
                total += n;
                fprintf(out, "%s{\"user\":", turn ? "," : "");
                json_str(out, s);
                fputs(",\"reply\":", out);
                json_str(out, reply);
                fprintf(out, ",\"tokens\":%d}", n);
                if (!sep) break;
                s = sep + 2;
            }
            fprintf(out, "],\"gen_tokens\":%d,\"host_ms\":%.1f}\n", total, now_ms() - t0);
            fflush(out);
        }
        if (out != stdout) fclose(out);
    } else {
        char line[4096];
        printf("major chat (host). /reset clears the conversation.\n> ");
        fflush(stdout);
        while (fgets(line, sizeof line, stdin)) {
            size_t L = strlen(line);
            while (L && (line[L - 1] == '\n' || line[L - 1] == '\r')) line[--L] = 0;
            if (!strcmp(line, "/reset")) { nd_chat_reset(&c); printf("> "); fflush(stdout); continue; }
            if (!strncmp(line, "/feed ", 6)) {        /* "/feed <user>\t<assistant>": load an old exchange */
                char *tab = strchr(line + 6, '\t');
                if (tab) { *tab = 0; nd_chat_feed(&c, line + 6, tab + 1); }
                printf("> "); fflush(stdout); continue;
            }
            if (L) {
                double t0 = now_ms();
                int n = nd_chat_turn(&c, line, reply, 8192, emit_stdout, NULL);
                printf("\n[%d tokens, %.0f ms host]\n", n, now_ms() - t0);
            }
            printf("> ");
            fflush(stdout);
        }
    }
    nd_chat_free(&c);
    nd_model_close(&m);
    free(blob);
    free(reply);
    return NULL;
}

static uint8_t *s_stack;
static size_t   s_stack_sz;

static void on_segv(int sig, siginfo_t *si, void *uc)
{
    (void)sig; (void)uc;
    if ((uint8_t *)si->si_addr >= s_stack && (uint8_t *)si->si_addr < s_stack + 4096) {
        static const char msg[] = "STACK OVERFLOW: guard page hit\n";
        if (write(2, msg, sizeof msg - 1) < 0) {}
        _exit(4);
    }
    signal(SIGSEGV, SIG_DFL);
    raise(SIGSEGV);
}

int main(int argc, char **argv)
{
    pthread_t      th;
    pthread_attr_t at;
    int            board = 0;
    size_t         used = 0, page = 4096;

    memset(&O, 0, sizeof O);
    nd_chat_default_params(&O.p);
    if (argc < 2) {
        fprintf(stderr, "usage: %s model.cact [--prompts f --out f] [--board] ...\n", argv[0]);
        return 2;
    }
    O.model = argv[1];
    O.stack = 256 * 1024;
    for (int i = 2; i < argc; i++) {
        const char *a = argv[i], *v = (i + 1 < argc) ? argv[i + 1] : "0";
        if (!strcmp(a, "--prompts")) { O.prompts = v; i++; }
        else if (!strcmp(a, "--out")) { O.out = v; i++; }
        else if (!strcmp(a, "--temp")) { O.p.temperature = (float)atof(v); i++; }
        else if (!strcmp(a, "--top-p")) { O.p.top_p = (float)atof(v); i++; }
        else if (!strcmp(a, "--top-k")) { O.p.top_k = (uint32_t)atoi(v); i++; }
        else if (!strcmp(a, "--rep")) { O.p.rep_penalty = (float)atof(v); i++; }
        else if (!strcmp(a, "--rep-window")) { O.p.rep_window = (uint32_t)atoi(v); i++; }
        else if (!strcmp(a, "--max-new")) { O.p.max_new = (uint32_t)atoi(v); i++; }
        else if (!strcmp(a, "--calc")) { O.p.calc = (uint32_t)atoi(v); i++; }
        else if (!strcmp(a, "--seed")) { O.p.seed = (uint32_t)strtoul(v, NULL, 10); i++; }
        else if (!strcmp(a, "--flash-budget")) { O.flash = strtoull(v, NULL, 0); i++; }
        else if (!strcmp(a, "--psram-budget")) { O.psram = strtoull(v, NULL, 0); i++; }
        else if (!strcmp(a, "--sram-budget")) { O.sram = strtoull(v, NULL, 0); i++; }
        else if (!strcmp(a, "--stack")) { O.stack = strtoull(v, NULL, 0); i++; }
        else if (!strcmp(a, "--board")) board = 1;
        else if (!strcmp(a, "--threads")) { nd_hostpar_init(atoi(v)); i++; }
        else { fprintf(stderr, "unknown option %s\n", a); return 2; }
    }
    if (board) {
        if (!O.flash) O.flash = BOARD_FLASH;
        if (!O.psram) O.psram = BOARD_PSRAM;
        if (!O.sram) O.sram = BOARD_SRAM;
        O.stack = BOARD_STACK;
    }
    nd_budget_set(O.psram, O.sram);

    /* Run on a painted stack of exactly O.stack bytes with a guard page below
     * it, so the high-water mark is measurable and an overflow is fatal. */
    s_stack_sz = O.stack + page;
    s_stack = (uint8_t *)mmap(NULL, s_stack_sz, PROT_READ | PROT_WRITE,
                              MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (s_stack == MAP_FAILED) return 1;
    memset(s_stack, 0xA5, s_stack_sz);
    mprotect(s_stack, page, PROT_NONE);
    {
        struct sigaction sa;
        stack_t ss;
        ss.ss_sp = malloc(SIGSTKSZ);
        ss.ss_size = SIGSTKSZ;
        ss.ss_flags = 0;
        sigaltstack(&ss, NULL);
        memset(&sa, 0, sizeof sa);
        sa.sa_sigaction = on_segv;
        sa.sa_flags = SA_SIGINFO | SA_ONSTACK;
        sigaction(SIGSEGV, &sa, NULL);
    }
    pthread_attr_init(&at);
    if (pthread_attr_setstack(&at, s_stack + page, O.stack) != 0) {
        fprintf(stderr, "stack budget %zu below this host's minimum (%ld); the real "
                "Xtensa stack is measured in firmware (uxTaskGetStackHighWaterMark)\n",
                O.stack, (long)PTHREAD_STACK_MIN);
        return 2;
    }
    if (pthread_create(&th, &at, run, NULL) != 0) { perror("pthread_create"); return 1; }
    pthread_join(th, NULL);
    for (size_t i = page; i < s_stack_sz; i++)
        if (s_stack[i] != 0xA5) { used = s_stack_sz - i; break; }

    fprintf(stderr,
            "MEMORY flash_model=%s psram_peak=%zu (budget %zu) sram_peak=%zu (budget %zu) "
            "stack_peak=%zu (budget %zu, host x86-64 frames)\n",
            O.model, nd_budget_peak(ND_POOL_PSRAM), O.psram, nd_budget_peak(ND_POOL_SRAM),
            O.sram, used, O.stack);
    return s_rc;
}
