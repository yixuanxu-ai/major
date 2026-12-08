/* nd_calc.h - the calculator behind Major's sums.
 *
 * When the model has just written "<number> <sign> <number> =", nd_calc works
 * out the result and the chat loop writes it in place of the model's guess.
 * The model still decides what to work out. Signs: + - x * /. Numbers: up to 9
 * digits and 2 decimals; results are rounded to 2 decimals. No floating point,
 * no printf, no allocation. Mirrored by calc() in major/sample.py.
 */
#ifndef ND_CALC_H
#define ND_CALC_H

#include <stddef.h>
#include <stdint.h>

/* Parse the number that ends at s[*end]; value in hundredths. */
static int nd_calc_num(const char *s, int *end, int64_t *v)
{
    int b = *end, i, whole = 0, frac = -1;
    int64_t x = 0;
    while (b > 0 && ((s[b - 1] >= '0' && s[b - 1] <= '9') || s[b - 1] == '.'))
        b--;
    for (i = b; i < *end; i++) {
        if (s[i] == '.') {
            if (frac >= 0 || !whole)
                return 0;
            frac = 0;
        } else {
            x = x * 10 + (s[i] - '0');
            if (frac >= 0) { if (++frac > 2) return 0; }
            else if (++whole > 9) return 0;
        }
    }
    if (!whole || frac == 0)
        return 0;
    for (i = frac < 0 ? 0 : frac; i < 2; i++)
        x *= 10;
    if (b > 0 && s[b - 1] == '-' && (b == 1 || s[b - 2] == ' ' || s[b - 2] == '\n')) {
        x = -x;
        b--;
    }
    *v = x;
    *end = b;
    return 1;
}

static int64_t nd_calc_div(int64_t a, int64_t b)      /* rounded, halves away from zero */
{
    int neg = (a < 0) != (b < 0);
    a = a < 0 ? -a : a;
    b = b < 0 ? -b : b;
    a = (a + b / 2) / b;
    return neg ? -a : a;
}

/* s[0..n) is the reply so far. Writes " result" to res (NUL-terminated) and
 * returns its length, or 0 when there is nothing to work out. */
static int nd_calc(const char *s, size_t n, char *res, size_t cap)
{
    int     i = (int)n, k = 0, o = 0, whole = 0, neg;
    int64_t a, b, r;
    char    op, d[24];
    if (cap < 28 || i < 4 || s[i - 1] != '=')
        return 0;
    i--;
    while (i > 0 && s[i - 1] == ' ') i--;
    if (!nd_calc_num(s, &i, &b))
        return 0;
    while (i > 0 && s[i - 1] == ' ') i--;
    if (i < 1)
        return 0;
    op = s[--i];
    if (op != '+' && op != '-' && op != 'x' && op != '*' && op != '/')
        return 0;
    while (i > 0 && s[i - 1] == ' ') i--;
    if (!nd_calc_num(s, &i, &a))
        return 0;
    while (i > 0 && s[i - 1] == ' ') i--;
    if (i > 0) {                                /* part of a longer sum: leave it alone */
        char p = s[i - 1];
        if ((p >= '0' && p <= '9') || p == '+' || p == '-' || p == 'x' || p == '*' ||
            p == '/' || p == '=' || p == '.' || p == ',')
            return 0;
    }
    if (op == '+')
        r = a + b;
    else if (op == '-')
        r = a - b;
    else if (op == '/') {
        if (b == 0) {
            static const char U[] = " undefined";
            for (k = 0; U[k]; k++) res[k] = U[k];
            res[k] = '\0';
            return k;
        }
        r = nd_calc_div(a * 100, b);
    } else if (a % 100 == 0 && b % 100 == 0) {
        r = (a / 100) * (b / 100);
        whole = 1;
    } else {
        const int64_t lim = 3000000000LL;
        if (a > lim || a < -lim || b > lim || b < -lim)
            return 0;
        r = nd_calc_div(a * b, 100);
    }
    neg = r < 0;
    if (neg) r = -r;
    if (!whole) {
        int c = (int)(r % 100);
        r /= 100;
        if (c % 10) d[k++] = (char)('0' + c % 10);
        if (c)    { d[k++] = (char)('0' + c / 10); d[k++] = '.'; }
    }
    do { d[k++] = (char)('0' + r % 10); r /= 10; } while (r);
    res[o++] = ' ';
    if (neg) res[o++] = '-';
    while (k) res[o++] = d[--k];
    res[o] = '\0';
    return o;
}

/* "1,250" -> "1250" in place, so the model copies one number, not two.
 * Returns the new length. */
static size_t nd_calc_uncomma(char *s, size_t n)
{
    size_t i, o = 0;
#define ND_DIG(k) ((k) < n && s[k] >= '0' && s[k] <= '9')
    for (i = 0; i < n; i++) {
        if (s[i] == ',' && o && s[o - 1] >= '0' && s[o - 1] <= '9' &&
            ND_DIG(i + 1) && ND_DIG(i + 2) && ND_DIG(i + 3) && !ND_DIG(i + 4))
            continue;
        s[o++] = s[i];
    }
#undef ND_DIG
    return o;
}

/* 1 when the answer has just repeated the calculator's last result (res) and
 * another digit would spoil it ("5 plus 6 is 11" -> "110"). s[0..n) is the
 * reply so far. A longer number in the working that starts with the same
 * digits may still be copied. Mirrored by said() in major/sample.py. */
static int nd_calc_said(const char *s, size_t n, const char *res)
{
    static const char A[] = "Answer:";
    size_t i, k, l = 0, after = 0;
    while (*res == ' ' || *res == '-') res++;
    while (res[l] >= '0' && res[l] <= '9') l++;
    if (!l || res[l] || n <= l)
        return 0;
#define ND_AT(p) ((p) == 0 || !((s[(p) - 1] >= '0' && s[(p) - 1] <= '9') || s[(p) - 1] == '.'))
    for (i = 0; i + l <= n; i++) {
        for (k = 0; k < sizeof(A) - 1 && i + k < n && s[i + k] == A[k]; k++) { }
        if (k == sizeof(A) - 1)
            after = 1;
        for (k = 0; k < l && s[i + k] == res[k]; k++) { }
        if (k < l || !ND_AT(i))
            continue;
        if (i + l == n)
            return (int)after;
        if (s[i + l] >= '0' && s[i + l] <= '9')
            return 0;
    }
#undef ND_AT
    return 0;
}
#endif /* ND_CALC_H */
