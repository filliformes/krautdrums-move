/* kd_plate.h: the EMT 140 reverberation plate, Reverb Mode "Plate".  Filliformes, MIT.
 *
 * Bass cut switch and amplifiers, then the plate: bending waves run faster the higher they are (40 first-order all-passes, driver to
 * the left pickup and on to the right one), the first reflections, and the network of kd_fdn.h for the field, with the losses of the
 * damping plate at each of its positions. Recipe, sources and acceptance numbers: docs/circuits/emt140.md (sections 5 and 7).
 * Reference: tools/circuits/emt140_sim.py. Proof: tools/circuits/reverb_check.py plate.
 * Mono in, stereo out, float32, 44100 Hz only. Linear and time-invariant, so the equaliser of the outputs is run once, at the input.
 */
#ifndef KD_PLATE_H
#define KD_PLATE_H
#include "kd_fdn.h"

#define KD_PLATE_LEVEL 2.08f                                   /* 6.4 dB: wet level on top of the recipe: pink noise and drums as loud as the dry signal at the default knobs */
#define KD_PLATE_DL 29                                         /* 56 samples less the 27 that the chain itself takes, see kd_plate_disperse */
#define KD_PLATE_DR 39                                         /* 56 + 22 less 39 */

static const short KD_PLATE_TAP[2][16] = {{97, 263, 402, 1187, 1459, 1723, 611, 921, 1571, 35, 794, 1310, 502, 1063, 178, 692}, {331, 1129, 65, 1502, 877, 456, 1690, 214, 997, 1385, 138, 583, 1613, 389, 1241, 747}};
static const short KD_PLATE_D[8] = {113, 241, 149, 293, 211, 159, 562, 411}, KD_PLATE_O[8] = {0, 226, 595, 872, 1293, 1632, 1919, 2609};       /* all-passes: left, right, network; where each one lives */

typedef struct {
    float decay, tone, c[4], t[4]; int moving, pos[8];         /* knobs; bass cut now and at the end of the block */
    float s[6], y[40], a[40], hl[KD_PLATE_DL], hr[KD_PLATE_DR], ap[3148];          /* state from here: input filters, dispersion, last samples of its two outputs, all-passes */
    kd_fdn_t net;
} kd_plate_t;

/* once per block. decay: hand wheel of the damping plate, 0.92 to 4.79 s at 500 Hz. tone: the bass cut switch made continuous, 0 full bass, 1 is -16 dB at 80 Hz */
static void kd_plate_set(kd_plate_t *q, float decay, float tone, int snap) {
    static const float X[5] = {0.0f, 0.2095425f, 0.4490302f, 0.7362308f, 0.9999443f};         /* the five fitted positions, on the knob */
    static const float DAMP[5][4] = {{-46.19f, -11.14f, -28.34f, -17.57f}, {-34.46f, 6.47f, -21.70f, -17.37f}, {-24.59f, 13.80f, -15.60f, -16.30f}, {-21.26f, 10.16f, 2.31f, -18.57f}, {-17.98f, 7.00f, 8.75f, -21.03f}};
    static const float CUT[4][2] = {{8.0f, 2.0f}, {109.0f, 22.4f}, {243.0f, 47.7f}, {356.0f, 102.0f}};
    decay = decay < 0.0f ? 0.0f : decay > 1.0f ? 1.0f : decay; tone = tone < 0.0f ? 0.0f : tone > 1.0f ? 1.0f : tone;
    if (decay != q->decay) {
        int i = 0; while (i < 3 && decay > X[i + 1]) i++;
        float u = (decay - X[i]) / (X[i + 1] - X[i]), g[4]; if (u > 1.0f) u = 1.0f;
        for (int k = 0; k < 4; k++) g[k] = DAMP[i][k] + u * (DAMP[i + 1][k] - DAMP[i][k]);
        kd_fdn_losses(&q->net, g[0], g[1], g[2], g[3]); q->decay = decay;
    }
    if (tone != q->tone) {
        float P = 3.0f * tone; int i = P >= 2.0f ? 2 : (int)P; P -= (float)i;
        float w = 3.14159265f / 44100.0f, f2 = CUT[i][1] * powf(CUT[i + 1][1] / CUT[i][1], P), k1 = tanf(w * CUT[i][0] * powf(CUT[i + 1][0] / CUT[i][0], P)), k2 = tanf(w * f2), k3 = tanf(w * f2 * (1.0f / 6.0f));
        q->t[0] = 1.0f / (1.0f + k1); q->t[1] = 2.0f * k1 * q->t[0]; q->t[2] = 2.0f * k2 / (1.0f + k2); q->t[3] = 1.0f - k3 / k2; q->moving = 1; q->tone = tone;
    }
    if (snap) { memcpy(q->c, q->t, sizeof q->c); q->moving = 0; kd_fdn_settle(&q->net); }
}

static int kd_plate_clear(kd_plate_t *q, int pos, int bytes) { return kd_fdn_wipe(q->s, (int)(offsetof(kd_plate_t, net) + offsetof(kd_fdn_t, c) - offsetof(kd_plate_t, s)), pos, bytes); }

static void kd_plate_init(kd_plate_t *q, float fs) { (void)fs; memset(q, 0, sizeof *q); q->decay = q->tone = -1.0f; kd_plate_set(q, 0.55f, 0.5f, 1); }

/* bass cut (two sections), then the equaliser that stands for amplifiers and transducers: two high-passes and two real poles. Every high-pass
 * is the input less a low-pass, whose state depends on nothing but itself: short loops, and no precision lost at 2 Hz */
static void kd_plate_front(kd_plate_t *q, const float *x, float *o, int n) {
    const float KO = 0.08550f * KD_PLATE_LEVEL, PA = 0.99413162f, PB = 0.98348778f, C = 0.51635403f, D = 0.16599677f, RC = 0.53825357f, RD = 0.19740283f;
    float s0 = q->s[0], s1 = q->s[1], s2 = q->s[2], s3 = q->s[3], s4 = q->s[4], s5 = q->s[5], c0 = q->c[0], c1 = q->c[1], c2 = q->c[2], c3 = q->c[3], per = q->moving ? 8.0f / (float)n : 0.0f;
    for (int i = 0; i < n;) {
        int e = q->moving && i + 8 < n ? i + 8 : n;
        c0 += per * (q->t[0] - q->c[0]); c1 += per * (q->t[1] - q->c[1]); c2 += per * (q->t[2] - q->c[2]); c3 += per * (q->t[3] - q->c[3]);
        float p0 = 1.0f - c1, p1 = 1.0f - c2, d1 = 1.0f - 0.5f * c2 * c3, r1 = c3 * (1.0f - 0.5f * c2);
        for (; i < e; i++) {
            float a = c0 * (x[i] - s0), b = d1 * a - r1 * s1, d = b - s2, f = d - s3; s0 = p0 * s0 + c1 * x[i]; s1 = p1 * s1 + c2 * a; s2 = PA * s2 + (1.0f - PA) * b; s3 = PB * s3 + (1.0f - PB) * d;
            o[i] = KO * (f + RC * s4 + RD * s5); s4 = C * s4 + f; s5 = D * s5 + f;
        }
    }
    q->s[0] = s0; q->s[1] = s1; q->s[2] = s2; q->s[3] = s3; q->s[4] = s4; q->s[5] = s5;
    if (q->moving) { memcpy(q->c, q->t, sizeof q->c); q->moving = 0; }
}

/* highs first. 28 all-passes to the left pickup, 12 more to the right one, all 40 at once: each one works on the sample that its
 * neighbour finished one step ago. That makes the outputs 27 and 39 samples late, taken off the plain delays that follow.
 * l and r need room for n + 29 and n + 39 floats; the block is in the first n */
static void kd_plate_disperse(kd_plate_t *q, const float *x, float *l, float *r, int n) {
    const kd_fdn_v4 pa = {0.9766f, 0.9766f, 0.9766f, 0.9766f}, pb = {0.9766f, 0.9766f, 0.875f, 0.875f}, pc = {0.875f, 0.875f, 0.875f, 0.875f}, pd = {0.6971f, 0.6971f, 0.6971f, 0.6971f}, pe = {0.9753f, 0.9849f, 0.9293f, 0.9293f}, pf = {0.6976f, 0.6976f, 0.6976f, 0.6976f};
#define KD_PLATE_GET(k) kd_fdn_v4 y##k = kd_fdn_ld(q->y + 4 * k), a##k = kd_fdn_ld(q->a + 4 * k);
#define KD_PLATE_PUT(k) kd_fdn_st(q->y + 4 * k, y##k); kd_fdn_st(q->a + 4 * k, a##k);
#define KD_PLATE_AP(j, k, p) { kd_fdn_v4 v = KD_FDN_MIX(y##j, y##k, 3, 4, 5, 6); y##k = a##k - p * v; a##k = v + p * y##k; }
#define KD_PLATE_ALL(X) X(0) X(1) X(2) X(3) X(4) X(5) X(6) X(7) X(8) X(9)
    KD_PLATE_ALL(KD_PLATE_GET)
    memcpy(l, q->hl, sizeof q->hl); memcpy(r, q->hr, sizeof q->hr);
    for (int i = 0; i < n; i++) {
        kd_fdn_v4 yy = kd_fdn_all(x[i]);
        KD_PLATE_AP(8, 9, pf) KD_PLATE_AP(7, 8, pf) KD_PLATE_AP(6, 7, pe) KD_PLATE_AP(5, 6, pd) KD_PLATE_AP(4, 5, pd) KD_PLATE_AP(3, 4, pd) KD_PLATE_AP(2, 3, pd) KD_PLATE_AP(1, 2, pc) KD_PLATE_AP(0, 1, pb) KD_PLATE_AP(y, 0, pa)
        l[KD_PLATE_DL + i] = y6[3]; r[KD_PLATE_DR + i] = y9[3];
    }
    memcpy(q->hl, l + n, sizeof q->hl); memcpy(q->hr, r + n, sizeof q->hr);
    KD_PLATE_ALL(KD_PLATE_PUT)
#undef KD_PLATE_GET
#undef KD_PLATE_PUT
#undef KD_PLATE_AP
#undef KD_PLATE_ALL
}

/* the sheet of steel: force of the driver in, the two pickups out */
static void kd_plate_sheet(kd_plate_t *q, const float *x, float *l, float *r, int n) {
    float bl[KD_FDN_BLOCK + KD_PLATE_DL + 4], br[KD_FDN_BLOCK + KD_PLATE_DR + 4], el[KD_FDN_BLOCK + 4], er[KD_FDN_BLOCK + 4], d[KD_FDN_BLOCK + 4], wl[KD_FDN_BLOCK], wr[KD_FDN_BLOCK];
    kd_plate_disperse(q, x, bl, br, n);
#define KD_PLATE_S(k, g, in, out) kd_fdn_diffuse(q->ap + KD_PLATE_O[k], KD_PLATE_D[k], q->pos + k, g, in, out, n);
    KD_PLATE_S(0, 0.6f, bl, el) KD_PLATE_S(1, 0.6f, el, el) KD_PLATE_S(2, 0.6f, br, er) KD_PLATE_S(3, 0.6f, er, er)
    KD_PLATE_S(4, 0.7f, bl, d) KD_PLATE_S(5, 0.7f, d, d) KD_PLATE_S(6, 0.6f, d, d) KD_PLATE_S(7, 0.6f, d, d)
#undef KD_PLATE_S
    for (int i = n; i & 3; i++) d[i] = 0.0f;
    kd_fdn_run(&q->net, d, KD_PLATE_TAP, wl, wr, n, 1);
    int i = 0; kd_fdn_v4 s = {0.0f, 0.0f, 0.0f, 0.0f}; float t = 0.0f;
    for (; i + 4 <= n; i += 4) {
        kd_fdn_v4 u = 0.5f * kd_fdn_ld(wl + i) + 0.30f * kd_fdn_ld(bl + i) + 0.90f * kd_fdn_ld(el + i), v = 0.5f * kd_fdn_ld(wr + i) + 0.30f * kd_fdn_ld(br + i) + 0.90f * kd_fdn_ld(er + i);
        kd_fdn_st(l + i, u); kd_fdn_st(r + i, v); s += kd_fdn_abs(u) + kd_fdn_abs(v);
    }
    for (; i < n; i++) { l[i] = 0.5f * wl[i] + 0.30f * bl[i] + 0.90f * el[i]; r[i] = 0.5f * wr[i] + 0.30f * br[i] + 0.90f * er[i]; t += fabsf(l[i]) + fabsf(r[i]); }
    /* every line loses at every frequency: only a broken input can get here */
    if (kd_fdn_broken(s, t)) { memset(l, 0, (size_t)n * sizeof *l); memset(r, 0, (size_t)n * sizeof *r); kd_plate_clear(q, 0, (int)sizeof *q); }
}

/* mono in, wet stereo out, n up to 128 */
static void kd_plate_process(kd_plate_t *q, const float *x, float *l, float *r, int n) {
    if (n <= 0) return;
    float a[KD_FDN_BLOCK]; kd_plate_front(q, x, a, n); kd_plate_sheet(q, a, l, r, n);
}
#endif
