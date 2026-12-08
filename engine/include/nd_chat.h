/* nd_chat.h - free-text chat mode for `major` (added to the Needle 2 engine).
 *
 * The upstream engine only emits grammar-constrained tool calls. This adds an
 * unconstrained conversational mode:
 *
 *   - ChatML turns, tokenized exactly as in training:
 *       <|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n
 *     The first turn is encoded with the tokenizer's dummy prefix, later turns
 *     without it, so a multi-turn session sees the same ids as one string
 *     encoded at once (USER_DEFINED markers stop BPE merges at the seams).
 *   - Sampling: repetition penalty (CTRL style, over the last rep_window
 *     tokens), temperature, top-k, then top-p (nucleus); temperature <= 0 is
 *     greedy. RNG is xorshift32, mirrored bit-for-bit in major/sample.py.
 *   - Stops on <|im_end|>, EOS or <|im_start|>, or after max_new tokens.
 *   - The sliding-window KV cache bounds memory for any conversation length.
 */
#ifndef ND_CHAT_H
#define ND_CHAT_H

#include <stddef.h>
#include <stdint.h>

#include "nd_model.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    float    temperature;   /* <= 0: greedy */
    float    top_p;         /* nucleus mass, (0, 1] */
    uint32_t top_k;         /* candidate cap before top-p, <= ND_CHAT_MAX_K */
    float    rep_penalty;   /* 1.0 = off */
    uint32_t rep_window;    /* recent tokens the penalty looks at */
    uint32_t max_new;       /* reply length cap */
    uint32_t seed;          /* xorshift32 seed (non-zero) */
    uint32_t calc;          /* 1: results of written sums come from nd_calc.h; only for models trained with it */
} nd_chat_params;

#define ND_CHAT_MAX_K   64
#define ND_CHAT_HIST    256

/* Defaults used for the evaluation and the firmware. */
void nd_chat_default_params(nd_chat_params *p);

typedef struct {
    nd_model       *m;
    nd_chat_params  p;
    uint32_t        rng;
    uint32_t        hist[ND_CHAT_HIST];  /* recent token ids (ring) */
    uint32_t        n_hist;
    int             started;             /* first turn encoded */
    uint32_t       *ids;                 /* scratch for encoding a turn */
    uint32_t        ids_cap;
} nd_chat;

/* Called for every generated token's text as soon as it is decoded. */
typedef void (*nd_chat_emit)(const char *text, size_t len, void *ctx);

int  nd_chat_init(nd_chat *c, nd_model *m, const nd_chat_params *p);
void nd_chat_free(nd_chat *c);

/* Forget the conversation (model reset + history clear). */
void nd_chat_reset(nd_chat *c);

/* Add a user turn, generate the assistant reply into out (NUL-terminated).
 * Returns the number of generated tokens (>= 0) or a negative error. The
 * stop token is not included in `out`. */
/* Load one earlier exchange (user text + the assistant's reply text) into the
 * context without sampling, as if it had just been generated. Lets a front end
 * resume a stored conversation. Returns tokens fed, or <0 on error. */
int  nd_chat_feed(nd_chat *c, const char *user, const char *assistant);
int  nd_chat_turn(nd_chat *c, const char *user, char *out, size_t cap,
                  nd_chat_emit emit, void *ctx);

/* Pick the next token from raw logits under the sampling params; exposed for
 * tests. `logits` is modified in place. */
uint32_t nd_chat_sample(nd_chat *c, float *logits, uint32_t vocab);

/* xorshift32 step (shared with the Python mirror). */
uint32_t nd_xorshift32(uint32_t *s);

#ifdef __cplusplus
}
#endif
#endif /* ND_CHAT_H */
