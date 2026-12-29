/* kd_fdn.h: the network that the plate and the chamber share, and the vector helpers of the three reverbs.  Filliformes, MIT.
 *
 * Sixteen lines, 54,736 samples, fed back through a Hadamard matrix; each line loses what the machine loses in that time: two low
 * shelves (100 and 600 Hz) and one pole. Recipe: docs/circuits/emt140.md and chamber.md. Reference: tools/circuits/emt140_sim.py.
 * Float32, 44100 Hz only, blocks of 128 at most. The shortest line has 1051 samples, so a whole block is read, filtered, mixed and
 * written at once. Every ring repeats its first samples after its end: any run of a block is one piece of memory.
 * The three reverbs expect the processor to flush denormals to zero.
 */
#ifndef KD_FDN_H
#define KD_FDN_H
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef float   kd_fdn_v4 __attribute__((vector_size(16)));
typedef int32_t kd_fdn_i4 __attribute__((vector_size(16)));
#ifdef __clang__
#define KD_FDN_MIX(a, b, i, j, k, l) __builtin_shufflevector(a, b, i, j, k, l)
#else
#define KD_FDN_MIX(a, b, i, j, k, l) __builtin_shuffle(a, b, (kd_fdn_i4){i, j, k, l})
#endif
#define KD_FDN_IN static inline __attribute__((always_inline))
#define KD_FDN_BLOCK 128

KD_FDN_IN kd_fdn_v4 kd_fdn_ld(const float *p) { kd_fdn_v4 v; memcpy(&v, p, 16); return v; }
KD_FDN_IN void kd_fdn_st(float *p, kd_fdn_v4 v) { memcpy(p, &v, 16); }
KD_FDN_IN kd_fdn_v4 kd_fdn_all(float x) { return (kd_fdn_v4){x, x, x, x}; }
/* four rows become four columns */
#define KD_FDN_T4(a, b, c, d) do { kd_fdn_v4 t0_ = KD_FDN_MIX(a, b, 0, 4, 1, 5), t1_ = KD_FDN_MIX(a, b, 2, 6, 3, 7), t2_ = KD_FDN_MIX(c, d, 0, 4, 1, 5), t3_ = KD_FDN_MIX(c, d, 2, 6, 3, 7); \
    a = KD_FDN_MIX(t0_, t2_, 0, 1, 4, 5); b = KD_FDN_MIX(t0_, t2_, 2, 3, 6, 7); c = KD_FDN_MIX(t1_, t3_, 0, 1, 4, 5); d = KD_FDN_MIX(t1_, t3_, 2, 3, 6, 7); } while (0)
/* 2^x, |x| below 100, within 2e-7 */
KD_FDN_IN kd_fdn_v4 kd_fdn_exp2(kd_fdn_v4 x) {
    kd_fdn_i4 n = __builtin_convertvector(x + 127.5f, kd_fdn_i4); kd_fdn_v4 f = x - __builtin_convertvector(n - 127, kd_fdn_v4);
    return (((((1.540353e-4f * f + 1.3333558e-3f) * f + 9.6181291e-3f) * f + 5.5504109e-2f) * f + 0.24022651f) * f + 0.69314718f) * f * (kd_fdn_v4)(n << 23) + (kd_fdn_v4)(n << 23);
}

/* after writing n samples at p into a ring of L samples followed by a copy of its first G: keep the copy true, return the next p */
KD_FDN_IN int kd_fdn_turn(float *b, int L, int G, int p, int n) {
    int e = p + n; if (e > L) memcpy(b, b + L, (size_t)(e - L) * sizeof *b);
    if (p < G) memcpy(b + L + p, b + p, (size_t)((e < G ? e : G) - p) * sizeof *b);
    return e >= L ? e - L : e;
}

/* Schroeder all-pass: y = -g x + b, b = x + g y. b holds d + min(d, 128) floats; y may be x */
static void kd_fdn_diffuse(float *b, int d, int *pos, float g, const float *x, float *y, int n) {
    int G = d < KD_FDN_BLOCK ? d : KD_FDN_BLOCK;
    while (n > 0) {
        int m = n < d ? n : d, i = 0; float *s = b + *pos;
        for (; i + 4 <= m; i += 4) { kd_fdn_v4 v = kd_fdn_ld(x + i), o = kd_fdn_ld(s + i) - g * v; kd_fdn_st(s + i, v + g * o); kd_fdn_st(y + i, o); }
        for (; i < m; i++) { float v = x[i], o = s[i] - g * v; s[i] = v + g * o; y[i] = o; }
        *pos = kd_fdn_turn(b, d, G, *pos, m); x += m; y += m; n -= m;
    }
}

/* s, t: sums of magnitudes over a block. 1 if they are broken (NaN or over 1e6), looked for in the bits: -ffast-math does not know NaN */
KD_FDN_IN int kd_fdn_broken(kd_fdn_v4 s, float t) {
    float sum = s[0] + s[1] + s[2] + s[3] + t; uint32_t bits; memcpy(&bits, &sum, 4); return (bits & 0x7fffffffu) > 0x49742400u;
}
KD_FDN_IN kd_fdn_v4 kd_fdn_abs(kd_fdn_v4 v) { return (kd_fdn_v4)((kd_fdn_i4)v & 0x7fffffff); }

/* empties `size` bytes a piece at a time: next position, -1 when done */
static int kd_fdn_wipe(void *mem, int size, int pos, int bytes) {
    if (pos < 0 || pos >= size) return -1;
    if (bytes < 64) bytes = 64;
    if (bytes > size - pos) bytes = size - pos;
    memset((char *)mem + pos, 0, (size_t)bytes); pos += bytes; return pos < size ? pos : -1;
}

/* ---- the network ---- */
static const int KD_FDN_LEN[16] = {1051, 1279, 1531, 1811, 2081, 2371, 2689, 3023, 3391, 3767, 4159, 4583, 5021, 5501, 5987, 6491};
static const int KD_FDN_OFF[16] = {0, 1179, 2586, 4245, 6184, 8393, 10892, 13709, 16860, 20379, 24274, 28561, 33272, 38421, 44050, 50165};       /* each length + 128 */
/* the taps of a side: first the eight lines that are added, then the eight that are subtracted */
static const unsigned char KD_FDN_ORD[2][16] = {{0, 2, 3, 5, 8, 9, 11, 14, 1, 4, 6, 7, 10, 12, 13, 15}, {0, 1, 3, 4, 7, 9, 10, 13, 2, 5, 6, 8, 11, 12, 14, 15}};

typedef struct {
    float e1[16], e2[16], z[16], mem[56784];                   /* state: memory of the two shelves and of the pole, the lines */
    float c[4][16], t[4][16];                                  /* direct part, the two residues, pole: now and at the end of the block */
    int pos[16], moving;
} kd_fdn_t;                                                    /* the state comes first, so that the owner can empty it with its own */

/* what the lines lose, in dB per second: g0 everywhere, G1 more below 100 Hz, G2 more below 600 Hz, GH at 10 kHz by the pole.
 * The product of the two shelves is split in partial fractions: their poles never move, a knob only changes three output gains.
 * The 1/4 of the matrix is in here too */
static void kd_fdn_losses(kd_fdn_t *f, float g0, float G1, float G2, float GH) {
    const float U = 0.16609640f / 44100.0f, K1 = 7.0735222e-3f, K2 = 4.1014658e-2f, R1 = 1.4046975e-2f, R2 = 7.8664911e-2f, IP = 14.731387f;       /* log2(10)/20 per sample; k/(1+k), 2k/(1+k)^2, 1/(p1-p2) */
    for (int g = 0; g < 16; g += 4) {
        kd_fdn_v4 q = {(float)KD_FDN_LEN[g], (float)KD_FDN_LEN[g + 1], (float)KD_FDN_LEN[g + 2], (float)KD_FDN_LEN[g + 3]}; q *= U;
        kd_fdn_v4 w = 0.5f * 1.7090f / (kd_fdn_exp2(q * (-2.0f * GH)) - 1.0f), s = w * w + 2.0f * w; for (int k = 0; k < 4; k++) s[k] = sqrtf(s[k]);
        kd_fdn_v4 p = 1.0f / (1.0f + w + s), a = kd_fdn_exp2(q * g0) * (1.0f - p) * 0.25f, A1 = kd_fdn_exp2(q * G1) - 1.0f, A2 = kd_fdn_exp2(q * G2) - 1.0f;
        kd_fdn_v4 d1 = 1.0f + A1 * K1, d2 = 1.0f + A2 * K2, r1 = A1 * R1, r2 = A2 * R2, x = r1 * r2 * IP;
        kd_fdn_st(f->t[0] + g, a * d1 * d2); kd_fdn_st(f->t[1] + g, a * (d2 * r1 + x)); kd_fdn_st(f->t[2] + g, a * (d1 * r2 - x)); kd_fdn_st(f->t[3] + g, p);
    }
    f->moving = 1;
}
static inline void kd_fdn_settle(kd_fdn_t *f) { memcpy(f->c, f->t, sizeof f->c); f->moving = 0; }

/* the oldest n samples of eight lines through their losses into u: four lines at a time, side by side */
KD_FDN_IN void kd_fdn_lines(kd_fdn_t *f, float (*u)[KD_FDN_BLOCK], int g, int n, const int shelves) {
    const float P1 = 0.98585296f, P2 = 0.91797068f; const float *l[8]; float *o = u[g]; int mv = f->moving; float per = 4.0f / (float)n;
    for (int k = 0; k < 8; k++) l[k] = f->mem + KD_FDN_OFF[g + k] + f->pos[g + k];
#define KD_FDN_GET(k) kd_fdn_v4 d##k = kd_fdn_ld(f->c[0] + g + 4 * k), q##k = kd_fdn_ld(f->c[1] + g + 4 * k), r##k = kd_fdn_ld(f->c[2] + g + 4 * k), p##k = kd_fdn_ld(f->c[3] + g + 4 * k), \
        e##k = kd_fdn_ld(f->e1 + g + 4 * k), h##k = kd_fdn_ld(f->e2 + g + 4 * k), z##k = kd_fdn_ld(f->z + g + 4 * k);
#define KD_FDN_RISE(v, j, k) v += per * (kd_fdn_ld(f->t[j] + g + 4 * k) - kd_fdn_ld(f->c[j] + g + 4 * k));
#define KD_FDN_MOVE(k) { KD_FDN_RISE(d##k, 0, k) KD_FDN_RISE(p##k, 3, k) if (shelves) { KD_FDN_RISE(q##k, 1, k) KD_FDN_RISE(r##k, 2, k) } }
#define KD_FDN_TICK(x, k) { if (shelves) { kd_fdn_v4 y = d##k * x + q##k * e##k + r##k * h##k; e##k = P1 * e##k + x; h##k = P2 * h##k + x; x = z##k = y + p##k * z##k; } else x = z##k = d##k * x + p##k * z##k; }
#define KD_FDN_PUT(k) kd_fdn_st(f->e1 + g + 4 * k, e##k); kd_fdn_st(f->e2 + g + 4 * k, h##k); kd_fdn_st(f->z + g + 4 * k, z##k);
    KD_FDN_GET(0) KD_FDN_GET(1)
    for (int i = 0; i < n; i += 4) {
        kd_fdn_v4 a0 = kd_fdn_ld(l[0] + i), a1 = kd_fdn_ld(l[1] + i), a2 = kd_fdn_ld(l[2] + i), a3 = kd_fdn_ld(l[3] + i), b0 = kd_fdn_ld(l[4] + i), b1 = kd_fdn_ld(l[5] + i), b2 = kd_fdn_ld(l[6] + i), b3 = kd_fdn_ld(l[7] + i);
        if (mv) { KD_FDN_MOVE(0) KD_FDN_MOVE(1) }
        KD_FDN_T4(a0, a1, a2, a3); KD_FDN_T4(b0, b1, b2, b3);
        KD_FDN_TICK(a0, 0) KD_FDN_TICK(b0, 1)
        if (n - i >= 4) { KD_FDN_TICK(a1, 0) KD_FDN_TICK(b1, 1) KD_FDN_TICK(a2, 0) KD_FDN_TICK(b2, 1) KD_FDN_TICK(a3, 0) KD_FDN_TICK(b3, 1) }
        else { if (n - i > 1) { KD_FDN_TICK(a1, 0) KD_FDN_TICK(b1, 1) } if (n - i > 2) { KD_FDN_TICK(a2, 0) KD_FDN_TICK(b2, 1) } }
        KD_FDN_T4(a0, a1, a2, a3); KD_FDN_T4(b0, b1, b2, b3);
        kd_fdn_st(o + i, a0); kd_fdn_st(o + 128 + i, a1); kd_fdn_st(o + 256 + i, a2); kd_fdn_st(o + 384 + i, a3); kd_fdn_st(o + 512 + i, b0); kd_fdn_st(o + 640 + i, b1); kd_fdn_st(o + 768 + i, b2); kd_fdn_st(o + 896 + i, b3);
    }
    KD_FDN_PUT(0) KD_FDN_PUT(1)
#undef KD_FDN_GET
#undef KD_FDN_RISE
#undef KD_FDN_MOVE
#undef KD_FDN_TICK
#undef KD_FDN_PUT
}

/* one block: d = input of the lines, tap = delays of the 16 lines for each side, wl wr = the signed sums (the caller halves them) */
KD_FDN_IN void kd_fdn_run(kd_fdn_t *f, const float *d, const short tap[2][16], float *wl, float *wr, int n, const int shelves) {
    float u[16][KD_FDN_BLOCK] __attribute__((aligned(16))), *w[16]; int was[16];
    kd_fdn_lines(f, u, 0, n, shelves); kd_fdn_lines(f, u, 8, n, shelves);
    if (f->moving) kd_fdn_settle(f);
    for (int j = 0; j < 16; j++) { was[j] = f->pos[j]; w[j] = f->mem + KD_FDN_OFF[j] + was[j]; }
#define KD_FDN_EACH(X) X(0) X(1) X(2) X(3) X(4) X(5) X(6) X(7) X(8) X(9) X(10) X(11) X(12) X(13) X(14) X(15)
#define KD_FDN_READ(j) kd_fdn_v4 v##j = kd_fdn_ld(u[j] + i);
#define KD_FDN_KEEP(j) kd_fdn_st(w[j] + i, v##j);
#define KD_FDN_REST(j) memcpy(w[j] + i, &v##j, (size_t)(n - i) * sizeof(float));
#define KD_FDN_BF(a, b) { kd_fdn_v4 q = v##a - v##b; v##a += v##b; v##b = q; }
    for (int i = 0; i < n; i += 4) {
        KD_FDN_EACH(KD_FDN_READ)
        KD_FDN_BF(0, 8) KD_FDN_BF(1, 9) KD_FDN_BF(2, 10) KD_FDN_BF(3, 11) KD_FDN_BF(4, 12) KD_FDN_BF(5, 13) KD_FDN_BF(6, 14) KD_FDN_BF(7, 15)
        KD_FDN_BF(0, 4) KD_FDN_BF(1, 5) KD_FDN_BF(2, 6) KD_FDN_BF(3, 7) KD_FDN_BF(8, 12) KD_FDN_BF(9, 13) KD_FDN_BF(10, 14) KD_FDN_BF(11, 15)
        KD_FDN_BF(0, 2) KD_FDN_BF(1, 3) KD_FDN_BF(4, 6) KD_FDN_BF(5, 7) KD_FDN_BF(8, 10) KD_FDN_BF(9, 11) KD_FDN_BF(12, 14) KD_FDN_BF(13, 15)
        /* the input, signs + + - + - - + + + - + - - + - -: put in before the last stage, one addition serves two lines */
        kd_fdn_v4 x = kd_fdn_ld(d + i); v0 += x; v3 -= x; v4 -= x; v6 += x; v9 += x; v11 += x; v13 -= x; v14 -= x;
        KD_FDN_BF(0, 1) KD_FDN_BF(2, 3) KD_FDN_BF(4, 5) KD_FDN_BF(6, 7) KD_FDN_BF(8, 9) KD_FDN_BF(10, 11) KD_FDN_BF(12, 13) KD_FDN_BF(14, 15)
        if (n - i >= 4) { KD_FDN_EACH(KD_FDN_KEEP) } else { KD_FDN_EACH(KD_FDN_REST) }
    }
#undef KD_FDN_READ
#undef KD_FDN_KEEP
#undef KD_FDN_REST
#undef KD_FDN_BF
#undef KD_FDN_EACH
    for (int j = 0; j < 16; j++) f->pos[j] = kd_fdn_turn(f->mem + KD_FDN_OFF[j], KD_FDN_LEN[j], KD_FDN_BLOCK, was[j], n);
    for (int s = 0; s < 2; s++) {
        float *o = s ? wr : wl; const float *a[16];
        for (int j = 0; j < 16; j++) { int k = KD_FDN_ORD[s][j], q = was[k] - tap[s][k]; if (q < 0) q += KD_FDN_LEN[k]; a[j] = f->mem + KD_FDN_OFF[k] + q; }
        for (int k = 0; k < 8; k += 4) {
            const float *p0 = a[k], *p1 = a[k + 1], *p2 = a[k + 2], *p3 = a[k + 3], *m0 = a[k + 8], *m1 = a[k + 9], *m2 = a[k + 10], *m3 = a[k + 11];
            for (int i = 0; i < n; i += 4) {
                kd_fdn_v4 v = (kd_fdn_ld(p0 + i) + kd_fdn_ld(p1 + i) + kd_fdn_ld(p2 + i) + kd_fdn_ld(p3 + i)) - (kd_fdn_ld(m0 + i) + kd_fdn_ld(m1 + i) + kd_fdn_ld(m2 + i) + kd_fdn_ld(m3 + i));
                kd_fdn_st(o + i, k ? v + kd_fdn_ld(o + i) : v);
            }
        }
    }
}
#endif
