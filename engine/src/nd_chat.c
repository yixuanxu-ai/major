#include "nd_chat.h"
#include "nd_calc.h"

#include <math.h>
#include <string.h>

#include "nd_tokenizer.h"

/* Marker/control ids (pad..</tool_result>) never get a repetition penalty:
 * penalising <|im_end|> because earlier turns used it would stop the model
 * from ever ending a reply. */
#define ND_CHAT_FIRST_TEXT_ID 14u

void nd_chat_default_params(nd_chat_params *p)
{
    p->temperature = 0.3f;   /* best by reading the 100-prompt eval (E7) */
    p->top_p       = 0.9f;
    p->top_k       = 40;
    p->rep_penalty = 1.15f;
    p->rep_window  = 64;
    p->max_new     = 96;
    p->seed        = 1234567u;
    p->calc        = 0;        /* on only for models trained with it (Major 1 Flash and Think, December 2026) */
}

uint32_t nd_xorshift32(uint32_t *s)
{
    uint32_t x = *s;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *s = x;
    return x;
}

int nd_chat_init(nd_chat *c, nd_model *m, const nd_chat_params *p)
{
    memset(c, 0, sizeof(*c));
    c->m = m;
    if (p)
        c->p = *p;
    else
        nd_chat_default_params(&c->p);
    if (c->p.top_k == 0 || c->p.top_k > ND_CHAT_MAX_K)
        c->p.top_k = ND_CHAT_MAX_K;
    if (c->p.rep_window > ND_CHAT_HIST)
        c->p.rep_window = ND_CHAT_HIST;
    c->ids_cap = 1024;
    c->ids = (uint32_t *)ND_ALLOC(sizeof(uint32_t) * c->ids_cap);
    if (!c->ids)
        return -1;
    nd_chat_reset(c);
    return 0;
}

void nd_chat_free(nd_chat *c)
{
    if (c->ids)
        ND_FREE(c->ids);
    c->ids = NULL;
}

void nd_chat_reset(nd_chat *c)
{
    nd_model_reset(c->m);
    c->rng     = c->p.seed ? c->p.seed : 1u;
    c->n_hist  = 0;
    c->started = 0;
}

static void hist_push(nd_chat *c, uint32_t id)
{
    c->hist[c->n_hist % ND_CHAT_HIST] = id;
    c->n_hist++;
}

/* Digits and maths signs repeat in any sum ("8 + 8 = 16"), so they never get
 * a repetition penalty. The piece may start with the word marker U+2581. */
static int is_maths(const nd_chat *c, uint32_t id)
{
    uint16_t len = 0, i = 0;
    int sign = 0;
    const char *s;
    if (!c->m->tok_ready)
        return 0;
    s = nd_tok_piece(&c->m->tok, id, &len);
    if (!s)
        return 0;
    if (len >= 3 && !memcmp(s, "\xe2\x96\x81", 3))
        i = 3;
    if (len - i == 1 && s[i] == 'x')
        return 1;
    for (; i < len; i++) {
        if ((s[i] >= '0' && s[i] <= '9') || s[i] == '+' || s[i] == '-' ||
            s[i] == '*' || s[i] == '/' || s[i] == '=')
            sign = 1;
        else if (s[i] != '.' && s[i] != ',')
            return 0;
    }
    return sign;
}

uint32_t nd_chat_sample(nd_chat *c, float *logits, uint32_t vocab)
{
    const nd_chat_params *p = &c->p;
    float    topv[ND_CHAT_MAX_K];
    uint32_t topi[ND_CHAT_MAX_K];
    float    prob[ND_CHAT_MAX_K];
    uint32_t k = p->top_k, n = 0, i, j;

    /* 1. repetition penalty over the distinct recent text tokens. */
    if (p->rep_penalty != 1.0f && c->n_hist) {
        uint32_t w = c->n_hist < p->rep_window ? c->n_hist : p->rep_window;
        for (i = 0; i < w; i++) {
            uint32_t id = c->hist[(c->n_hist - 1 - i) % ND_CHAT_HIST];
            int dup = 0;
            if (id < ND_CHAT_FIRST_TEXT_ID || id >= vocab)
                continue;
            for (j = 0; j < i; j++)
                if (c->hist[(c->n_hist - 1 - j) % ND_CHAT_HIST] == id) { dup = 1; break; }
            if (dup || is_maths(c, id))
                continue;
            logits[id] = logits[id] > 0.0f ? logits[id] / p->rep_penalty
                                           : logits[id] * p->rep_penalty;
        }
    }

    /* 2. greedy, ties to the lowest id: always at temperature 0, and whenever
     * the best token is a digit or maths sign (variety only breaks sums). */
    {
        uint32_t best = 0;
        for (i = 1; i < vocab; i++)
            if (logits[i] > logits[best])
                best = i;
        if (p->temperature <= 0.0f || is_maths(c, best))
            return best;
    }

    /* 3. top-k by insertion: descending value, ties keep the lower id first
     * (the same order as a stable descending sort). */
    for (i = 0; i < vocab; i++) {
        float v = logits[i];
        if (n == k && !(v > topv[n - 1]))
            continue;
        j = (n < k) ? n++ : n - 1;
        while (j > 0 && v > topv[j - 1]) {
            topv[j] = topv[j - 1];
            topi[j] = topi[j - 1];
            j--;
        }
        topv[j] = v;
        topi[j] = i;
    }

    /* 4. temperature softmax over the candidates, then nucleus cut. */
    {
        float inv_t = 1.0f / p->temperature;
        float sum = 0.0f, keep_sum = 0.0f, r, acc = 0.0f;
        uint32_t keep = n;
        for (i = 0; i < n; i++) {
            prob[i] = expf((topv[i] - topv[0]) * inv_t);
            sum += prob[i];
        }
        for (i = 0; i < n; i++) {
            keep_sum += prob[i];
            if (keep_sum >= p->top_p * sum) {
                keep = i + 1;
                break;
            }
        }
        keep_sum = 0.0f;
        for (i = 0; i < keep; i++)
            keep_sum += prob[i];
        r = (float)(nd_xorshift32(&c->rng) >> 8) * (1.0f / 16777216.0f) * keep_sum;
        for (i = 0; i < keep; i++) {
            acc += prob[i];
            if (r < acc)
                return topi[i];
        }
        return topi[keep - 1];
    }
}

/* Rule out pieces that would add a digit to the number just written. */
static void no_digit(const nd_model *m, float *logits)
{
    uint32_t i;
    for (i = ND_CHAT_FIRST_TEXT_ID; i < m->vocab; i++) {
        uint16_t    len = 0;
        const char *s = nd_tok_piece(&m->tok, i, &len);
        if (s && len && s[0] >= '0' && s[0] <= '9')
            logits[i] = -1e30f;
    }
}

static int is_stop(uint32_t id)
{
    return id == ND_IM_END_ID || id == ND_EOS_ID || id == ND_IM_START_ID;
}

int nd_chat_turn(nd_chat *c, const char *user, char *out, size_t cap,
                 nd_chat_emit emit, void *ctx)
{
    nd_model       *m   = c->m;
    nd_tokenizer   *tok = &m->tok;
    static const char HEAD[] = "<|im_start|>user\n";
    static const char TAIL[] = "<|im_end|>\n<|im_start|>assistant\n";
    size_t   ulen = strlen(user), tlen, olen = 0;
    char    *text;
    int      n, i, gen = 0, qi = 0, qn = 0;
    char     tail[64];                             /* the last bytes written, for nd_calc */
    size_t   nt = 0;
    char     last[32] = "";                        /* the calculator's last result in this reply */
    const float *lg = NULL;

    if (!m->tok_ready)
        return -2;
    if (cap)
        out[0] = '\0';

    /* Close the previous assistant turn exactly as training saw it:
     * "...reply<|im_end|>\n<|im_start|>user\n...". The reply's <|im_end|> was
     * sampled but not yet fed. */
    tlen = (c->started ? 1 : 0) + sizeof(HEAD) - 1 + ulen + sizeof(TAIL) - 1;
    text = (char *)ND_ALLOC(tlen + 1);
    if (!text)
        return -3;
    {
        size_t o = 0;
        if (c->started)
            text[o++] = '\n';
        memcpy(text + o, HEAD, sizeof(HEAD) - 1); o += sizeof(HEAD) - 1;
        memcpy(text + o, user, ulen);
        o += c->p.calc ? nd_calc_uncomma(text + o, ulen) : ulen;
        memcpy(text + o, TAIL, sizeof(TAIL) - 1); o += sizeof(TAIL) - 1;
        text[o] = '\0';
        tlen = o;
    }
    n = nd_tok_encode_ex(tok, text, tlen, c->ids, c->ids_cap, !c->started);
    ND_FREE(text);
    if (n < 0)
        return -4;

    if (c->started) {
        nd_model_step_hidden(m, ND_IM_END_ID);
        hist_push(c, ND_IM_END_ID);
    }
    c->started = 1;

    /* Prefill: only the last prompt token needs logits. */
    for (i = 0; i < n; i++) {
        hist_push(c, c->ids[i]);
        if (i + 1 < n)
            nd_model_step_hidden(m, c->ids[i]);
        else
            lg = nd_model_step(m, c->ids[i]);
    }

    for (gen = 0; gen < (int)c->p.max_new; gen++) {
        int      given = qi < qn;                  /* a digit the calculator wrote */
        uint32_t id;
        if (!given && qn) {                        /* its result is complete: no more digits */
            no_digit(m, (float *)lg);
            qi = qn = 0;
        } else if (!given && last[0] && nd_calc_said(out, olen, last))
            no_digit(m, (float *)lg);
        id = given ? c->ids[qi++] : nd_chat_sample(c, (float *)lg, m->vocab);
        char     piece[64];
        int      pl;
        if (!given && is_stop(id))
            return gen;
        pl = nd_tok_decode_ex(tok, &id, 1, piece, sizeof(piece), 0);
        if (pl > 0) {
            size_t keep = (size_t)pl < sizeof(tail) ? sizeof(tail) - (size_t)pl : 0;
            if (nt < keep) keep = nt;
            memmove(tail, tail + nt - keep, keep);
            memcpy(tail + keep, piece, (size_t)pl);
            nt = keep + (size_t)pl;
            if (c->p.calc && !given && tail[nt - 1] == '=') {
                char res[32];
                int  rl = nd_calc(tail, nt, res, sizeof(res));
                qi = 0;
                if (rl) memcpy(last, res, (size_t)rl + 1);
                qn = rl ? nd_tok_encode_ex(tok, res, (size_t)rl, c->ids, c->ids_cap, 0) : 0;
            }
            if (emit)
                emit(piece, (size_t)pl, ctx);
            if (olen + (size_t)pl + 1 < cap) {
                memcpy(out + olen, piece, (size_t)pl);
                olen += (size_t)pl;
                out[olen] = '\0';
            }
        }
        hist_push(c, id);
        if (gen + 1 < (int)c->p.max_new)
            lg = nd_model_step(m, id);
        else
            nd_model_step_hidden(m, id);   /* keep the KV consistent */
    }
    return gen;
}

int nd_chat_feed(nd_chat *c, const char *user, const char *assistant)
{
    nd_model       *m   = c->m;
    nd_tokenizer   *tok = &m->tok;
    static const char HEAD[] = "<|im_start|>user\n";
    static const char TAIL[] = "<|im_end|>\n<|im_start|>assistant\n";
    size_t ulen = strlen(user), alen = strlen(assistant), tlen, o = 0;
    char  *text;
    int    n, i;

    if (!m->tok_ready)
        return -2;
    tlen = (c->started ? 1 : 0) + sizeof(HEAD) - 1 + ulen + sizeof(TAIL) - 1 + alen;
    text = (char *)ND_ALLOC(tlen + 1);
    if (!text)
        return -3;
    if (c->started)
        text[o++] = '\n';
    memcpy(text + o, HEAD, sizeof(HEAD) - 1);   o += sizeof(HEAD) - 1;
    memcpy(text + o, user, ulen);
    o += c->p.calc ? nd_calc_uncomma(text + o, ulen) : ulen;
    memcpy(text + o, TAIL, sizeof(TAIL) - 1);   o += sizeof(TAIL) - 1;
    memcpy(text + o, assistant, alen);          o += alen;
    text[o] = '\0';
    tlen = o;
    n = nd_tok_encode_ex(tok, text, tlen, c->ids, c->ids_cap, !c->started);
    ND_FREE(text);
    if (n < 0)
        return -4;
    if (c->started) {                       /* the previous reply's <|im_end|> */
        nd_model_step_hidden(m, ND_IM_END_ID);
        hist_push(c, ND_IM_END_ID);
    }
    c->started = 1;
    for (i = 0; i < n; i++) {
        hist_push(c, c->ids[i]);
        nd_model_step_hidden(m, c->ids[i]);
    }
    return n;
}
