/* kd_bx20.h: the AKG BX 20 torsional spring reverberator, unit A, Reverb Mode "Spring".  Filliformes, MIT.
 *
 * Two springs, each driven and heard at both ends; the output is the difference of the ends, so that only the reflections from 96 dents
 * are left. Decay is what the ends absorb: the motional feedback of the machine, worked out from its circuit with the input stage.
 * Recipe, sources and acceptance numbers: docs/circuits/bx20.md (sections 6 and 7). Reference: tools/circuits/bx20_sim.py.
 * Proof: tools/circuits/reverb_check.py bx20. Mono in, stereo out, float32, 44100 Hz only; springs and filters run at 22050 Hz.
 * Order of the recipe kept, except that what follows the clipper and never changes (output network, transducers) is run once, before
 * the springs, in place of twice after them. No solver, nothing that can run away: |rho| <= 1, the dents conserve energy.
 */
#ifndef KD_BX20_H
#define KD_BX20_H
#include "kd_fdn.h"

#define KD_BX20_LEVEL 0.926f                                   /* -0.7 dB: wet level on top of the recipe: pink noise and drums as loud as the dry signal at the default knobs */
#define KD_BX20_N     6615                                     /* one way, 0.3 s */
#define KD_BX20_DENTS 96
#define KD_BX20_SUB   32                                       /* no segment is shorter than 34 */
#define KD_BX20_LAG   15                                       /* what the dispersion chain takes, see kd_bx20_springs */
#define KD_BX20_COEF  16

typedef struct {
    float decay, tone, c[KD_BX20_COEF], e[KD_BX20_COEF], t[KD_BX20_COEF];       /* knobs; now, at the end of the block, and where the knobs want them: input stage b0-b3 a1-a3, C39 shelf (direct, residue, pole), ends D and M, C5 (direct, residue, pole), spare */
    int moving, odd, turn, K;                                  /* K: place of the ends in the rings */
    float o1[5], o3[5], oh[2], g1, g2, ge[2];                  /* fixed filters, coil and suspension, end factor of each spring */
    short pos[2][KD_BX20_DENTS]; float r[2][KD_BX20_DENTS]; signed char loss[2][KD_BX20_DENTS];      /* loss: 0, or 1 + number of the loss point */
    float xo, last[2], s[17], e1[4], e2[4], up[2][4], vl[2][10], vr[2][10], dif[172], dy[16], ds[2][16];                /* state from here */
    float ring[4][KD_BX20_N + 5];                              /* left spring: going left, going right stored backwards; right spring the same. Everything moves upwards */
} kd_bx20_t;

/* ---- step 0: the circuit, when a knob moves ---- */
static double kd_bx20_ipnp(double v) {                         /* 0.02585 ln(I/2e-14 + 1) + 475 I = v. Newton on ln I, from above: it cannot overshoot */
    double I = 2e-14 * exp(v / 0.02585); if (I > v / 475.0) I = v / 475.0;
    for (int k = 0; k < 6; k++) I *= exp((v - 0.02585 * log(I / 2e-14 + 1.0) - 475.0 * I) / (0.02585 + 475.0 * I));
    return I;
}
static void kd_bx20_cell(double v, double *r, double *K) {
    double I = kd_bx20_ipnp(v), gm = (1.979e-3 - I) / 0.02585, rp = 450.0 / gm, rs = 0.02585 / I * 0.14508; *r = rp * rs / (rp + rs); *K = 1.0 + gm * *r;
}
static double kd_bx20_vi(double R77) { return 6600.0 / (330.0 + 6200.0 + 16000.0 * R77 / (16000.0 + R77)); }
static double kd_bx20_m(double R77) { double r, K; kd_bx20_cell(kd_bx20_vi(R77), &r, &K); return 4535.0 / (4535.0 + (r + 475000.0) / K) / 0.7802; }
/* s-polynomials, lowest power first, to z: bilinear at 22050 Hz, no prewarp */
static void kd_bx20_bil3(const double *p, double *o) {
    double t = 44100.0, a = p[0], b = p[1] * t, c = p[2] * t * t, d = p[3] * t * t * t; o[0] = a + b + c + d; o[1] = 3 * a + b - c - 3 * d; o[2] = 3 * a - b - c + 3 * d; o[3] = a - b + c - d;
}
static void kd_bx20_bil2(double b0, double b1, double b2, double a0, double a1, double a2, float *o) {
    double t = 44100.0, n = 1.0 / (a0 + a1 * t + a2 * t * t); b1 *= t; b2 *= t * t; a1 *= t; a2 *= t * t;
    o[0] = (float)((b0 + b1 + b2) * n); o[1] = (float)(2 * (b0 - b2) * n); o[2] = (float)((b0 - b1 + b2) * n); o[3] = (float)(2 * (a0 - a2) * n); o[4] = (float)((a0 - a1 + a2) * n);
}
/* (n0 + n1 s) / (d0 + d1 s) as y = d x + r e, e = p e + x */
static void kd_bx20_first(double n0, double n1, double d0, double d1, double k, float *o) {
    double t = 44100.0, q = 1.0 / (d0 + d1 * t), p = (d1 * t - d0) * q, d = (n0 + n1 * t) * q; o[0] = (float)(k * d); o[1] = (float)(k * ((n0 - n1 * t) * q + p * d)); o[2] = (float)p;
}

/* once per block. decay: the remote control, 1.91 to 4.43 s at 500 Hz. tone: 0 is C31 at 1.5 uF (bass lift), 0.5 as delivered, 1 is C5 at 270 pF (treble lift) */
static void kd_bx20_set(kd_bx20_t *q, float decay, float tone, int snap) {
    static const float T[10] = {1.91f, 2.00f, 2.11f, 2.24f, 2.45f, 2.74f, 3.05f, 3.63f, 4.13f, 4.43f}, Y[10][4] = {{25000, 0, 5, 5}, {12500, 0, 10.6f, 6.2f}, {11000, -.8f, 16, 8.1f}, {10000, -1.6f, 20.4f, 9.3f}, {9000, -2.4f, 25.6f, 10.3f},
        {8000, -2.9f, 31.3f, 11.2f}, {7000, -3.1f, 37.5f, 11.9f}, {5000, -2.6f, 49.9f, 12.5f}, {2500, -1.3f, 60.7f, 11.8f}, {0, 0, 53.1f, 8.2f}};
    decay = decay < 0.0f ? 0.0f : decay > 1.0f ? 1.0f : decay; tone = tone < 0.0f ? 0.0f : tone > 1.0f ? 1.0f : tone;
    if (decay != q->decay || tone != q->tone) {
        float a = 1.91f + 2.52f * decay, w[4]; int i = 0; while (i < 8 && a > T[i + 1]) i++;
        a = (a - T[i]) / (T[i + 1] - T[i]); for (int k = 0; k < 4; k++) w[k] = Y[i][k] + a * (Y[i + 1][k] - Y[i][k]);
        /* input stage T6 T7 T14 between C31 and node G. Of the fourth power of s nothing is left on paper: it is not computed */
        double r, K, vi = kd_bx20_vi(w[0]), C31 = 0.15e-6 * (tone < 0.5f ? pow(10.0, 1.0 - 2.0 * tone) : 1.0), C5 = 470e-12 * (tone > 0.5f ? pow(270.0 / 470.0, 2.0 * tone - 1.0) : 1.0); kd_bx20_cell(vi + (20.0 - vi) * 3900.0 / 1003900.0, &r, &K);
        double Gs = 1.0 / (15000.0 + r), GL = 1.0 / 4535.0, G9 = 1.0 / 6800.0, Gb = 2e-4, C16 = 3.3e-9, KG = K * Gs, u = C16 / KG, a31 = 2200.0 * C31, a26 = 1.089e-4, S0 = G9 + Gs, S1 = S0 * a26 + 33e-9, e0 = 1.0 + GL / KG, f = C16 + G9 * u;
        double p0 = G9, p1 = G9 * a26 + u * S0, p2 = u * S1, q0 = e0 * S0 - Gs, q1 = e0 * S1 + u * S0 - Gs * a26, q2 = u * S1, M0 = Gb + G9, M1 = f + M0 * a31 + C31, M2 = f * a31, Q0 = G9 * e0, Q1 = f + Q0 * a31, Q2 = f * a31;
        double N[4] = {0.0, C31 * p0, C31 * p1, C31 * p2}, D[4] = {q0 * M0 - p0 * Q0, q0 * M1 + q1 * M0 - p0 * Q1 - p1 * Q0, q0 * M2 + q1 * M1 + q2 * M0 - p0 * Q2 - p1 * Q1 - p2 * Q0, q1 * M2 + q2 * M1 - p1 * Q2 - p2 * Q1}, b[4], c[4];
        kd_bx20_bil3(N, b); kd_bx20_bil3(D, c); for (int k = 0; k < 4; k++) { q->t[k] = (float)(b[k] / c[0]); if (k) q->t[3 + k] = (float)(c[k] / c[0]); }
        kd_bx20_first(6.283185307 * w[2], 1.0, 6.283185307 * w[3], 1.0, 1.0, q->t + 7);                 /* C39 */
        double m = kd_bx20_m(w[0]), G1 = 0.5 * q->g1, d = 1.0 / (1.0 + m * G1 + 0.5 * q->g2); q->t[10] = (float)d; q->t[11] = (float)(m * (1.0 - G1) * d);
        kd_bx20_first(1.0, 1e4 * C5, 1.0, 1.9e5 * C5, pow(10.0, w[1] / 20.0), q->t + 12);               /* C5, and the level that the machine holds within 2 dB */
        q->decay = decay; q->tone = tone; q->moving = 1;
    }
    if (snap) { memcpy(q->c, q->t, sizeof q->c); q->moving = 0; }
}

/* ---- step 1, once: the dents ---- */
static double kd_bx20_u(uint32_t *x) { *x = *x * 1664525u + 1013904223u; return (double)(*x >> 8) * (1.0 / 16777216.0); }
static void kd_bx20_place(uint32_t *x, int n, int L, int *o) {
    double w[34], s = 0.0, acc = 0.0; int last = 0; for (int i = 0; i < n; i++) s += w[i] = 0.35 + 1.3 * kd_bx20_u(x);
    for (int i = 0; i < n; i++) { acc += w[i] / s * (double)(L - 32 * n); int e = (int)(acc + 0.5); o[i] = 32 + e - last; last = e; }
}
static void kd_bx20_dents(kd_bx20_t *q, int s, uint32_t x) {
    int seg[KD_BX20_DENTS + 1], rev[34], p = 0; double r[KD_BX20_DENTS], sum = 0.0, g = 1.0;
    kd_bx20_place(&x, 34, 1300, seg); kd_bx20_place(&x, 34, 1300, rev); kd_bx20_place(&x, 29, 4015, seg + 34); for (int i = 0; i < 34; i++) seg[96 - i] = rev[i];
    for (int i = 0; i < KD_BX20_DENTS; i++) { p += seg[i]; q->pos[s][i] = (short)p; r[i] = 0.65 + 0.7 * kd_bx20_u(&x); }
    for (int i = 0; i < KD_BX20_DENTS; i++) { double m = 0.5 * (double)(seg[i] + seg[i + 1]); sum += r[i] * r[i] * m; r[i] *= sqrt(m); if (!(kd_bx20_u(&x) < 0.5)) r[i] = -r[i]; }
    for (int i = 0; i < KD_BX20_DENTS; i++) { r[i] *= sqrt(2.3 / sum); g *= (1.0 + r[i]) / (1.0 - r[i]); q->r[s][i] = (float)r[i]; }
    q->ge[s] = (float)sqrt(g);
    for (int j = 1; j <= 10; j++) { int b = 0; for (int i = 1; i < KD_BX20_DENTS; i++) if (fabs(q->pos[s][i] - j * KD_BX20_N / 11.0) < fabs(q->pos[s][b] - j * KD_BX20_N / 11.0)) b = i; q->loss[s][b] = (signed char)j; }
}

static int kd_bx20_clear(kd_bx20_t *q, int pos, int bytes) { return kd_fdn_wipe(&q->xo, (int)(sizeof *q - offsetof(kd_bx20_t, xo)), pos, bytes); }

static void kd_bx20_init(kd_bx20_t *q, float fs) {
    (void)fs; memset(q, 0, sizeof *q); q->decay = q->tone = -1.0f;
    double k = tan(3.14159265358979 * 1300.0 / 22050.0); q->g1 = (float)(2.0 * k / (1.0 + k)); q->g2 = (float)(2.0 * tan(3.14159265358979 * 80.0 / 22050.0));
    kd_bx20_bil2(0.0, 9.9e-3, 1.98e-6, 1.0, 5.17e-3, 5.94e-7, q->o1);                                   /* IC 3: C47 over R68 */
    static const float O3[5] = {1.266566f, 1.313822f, 0.434967f, 1.423694f, 0.587753f}; memcpy(q->o3, O3, sizeof O3);          /* transducers */
    double p = 1.0 / (1.0 + 2.2e-5 * 44100.0); q->oh[0] = (float)(p * 3.236 * KD_BX20_LEVEL); q->oh[1] = (float)((1.0 - 2.2e-5 * 44100.0) * p);      /* pickup amplifiers R10 C6, gain */
    kd_bx20_dents(q, 0, 43u); kd_bx20_dents(q, 1, 37u); kd_bx20_set(q, 0.55f, 0.5f, 1);
}

/* ---- the block ---- */
/* the control lines of the machine take 10 to 39 ms: every coefficient goes a quarter of its way in a block of 128. Near the 2 s stop the
 * loop gain halves within 4 % of the knob: without this a fast hand is heard as a click */
static void kd_bx20_glide(kd_bx20_t *q, int h) {
    if (!q->moving) return;
    float k = (float)h / (float)(h + 192), far = 0.0f; for (int i = 0; i < KD_BX20_COEF; i++) { float d = q->t[i] - q->c[i]; far += fabsf(d); q->e[i] = q->c[i] + k * d; }
    if (far < 1e-5f) { memcpy(q->c, q->t, sizeof q->c); q->moving = 0; }
}
/* steps 1 to 3: in[0] is the odd sample before in[1]; h samples at half rate out, at node G after the driver's clip */
static void kd_bx20_front(kd_bx20_t *q, const float *in, float *v, int h) {
    float *z = q->s, a0 = z[0], a1 = z[1], b0 = z[2], b1 = z[3], s1 = z[4], s2 = z[5], s3 = z[6], sh = z[7], c[KD_BX20_COEF];
    for (int i = 0; i < h;) {
        int e = q->moving && i + 8 < h ? i + 8 : h; float f = q->moving ? (float)e / (float)h : 0.0f; for (int k = 0; k < 10; k++) c[k] = q->c[k] + f * (q->e[k] - q->c[k]);
        for (; i < e; i++) {
            float x = in[2 * i + 1], y = 0.0840f * x + a0; a0 = x - 0.0840f * y; x = 0.5596f * y + a1; a1 = y - 0.5596f * x;
            float w = in[2 * i], u = 0.2956f * w + b0; b0 = w - 0.2956f * u; w = 0.8418f * u + b1; b1 = u - 0.8418f * w;
            x = 0.5f * (x + w); y = c[0] * x + s1; s1 = c[1] * x - c[4] * y + s2; s2 = c[2] * x - c[5] * y + s3; s3 = c[3] * x - c[6] * y;
            x = c[7] * y + c[8] * sh; sh = c[9] * sh + y;
            /* half of IC I and II with their followers: straight to 0.8 of 0.468, a quadratic knee, flat from 1.2 */
            float t = fabsf(x); t = t < 0.5616f ? t : 0.5616f; float d = t - 0.3744f; d = d > 0.0f ? d : 0.0f; v[i] = copysignf(t - d * d * (1.0f / 0.3744f), x);
        }
    }
    z[0] = a0; z[1] = a1; z[2] = b0; z[3] = b1; z[4] = s1; z[5] = s2; z[6] = s3; z[7] = sh;
}

/* step 4 (into the spring: x less the drop of loop and suspension), and of step 8 what never changes */
static void kd_bx20_couple(kd_bx20_t *q, float *v, int h) {
    float *z = q->s + 8, p1 = z[0], p2 = z[1], a1 = z[2], a2 = z[3], b1 = z[4], b2 = z[5], e = z[6]; const float *o = q->o1, *w = q->o3; float g1 = q->g1, g2 = q->g2, D = q->c[10], M = q->c[11], dD = 0.0f, dM = 0.0f, k0 = q->oh[0], k1 = q->oh[1];
    if (q->moving) { dD = (q->e[10] - D) / (float)h; dM = (q->e[11] - M) / (float)h; }
    for (int i = 0; i < h; i++) {
        D += dD; M += dM; float p = D * (v[i] - p2) - M * p1; p1 += g1 * (p - p1); p2 += g2 * p;
        float y = o[0] * p + a1; a1 = o[1] * p - o[3] * y + a2; a2 = o[2] * p - o[4] * y;
        float t = w[0] * y + b1; b1 = w[1] * y - w[3] * t + b2; b2 = w[2] * y - w[4] * t;
        t *= k0; y = t + e; e = t - k1 * y; v[i] = y;
    }
    z[0] = p1; z[1] = p2; z[2] = a1; z[3] = a2; z[4] = b1; z[5] = b2; z[6] = e;
}

/* steps 5 and 6: the fine structure of the etched wire, four all-passes; then sixteen (0.6 + z^-2)/(1 + 0.6 z^-2), all at once: each
 * works on what its neighbour finished one sample ago, so that the result is 15 samples late */
static void kd_bx20_wire(kd_bx20_t *q, float *v, int h) {
    static const int D[4] = {13, 29, 47, 83}; float *z = q->dif, b[83 + KD_FDN_BLOCK / 2 + 4]; for (int i = h; i & 3; i++) v[i] = 0.0f;
    for (int k = 0; k < 4; k++) {
        int d = D[k]; memcpy(b, z, (size_t)d * sizeof *b);
        for (int i = 0; i < h; i += 4) { kd_fdn_v4 x = kd_fdn_ld(v + i), y = kd_fdn_ld(b + i) - 0.6f * x; kd_fdn_st(b + d + i, x + 0.6f * y); kd_fdn_st(v + i, y); }
        memcpy(z, b + h, (size_t)d * sizeof *b); z += d;
    }
    float *sa = q->ds[q->turn], *sb = q->ds[q->turn ^ 1]; int i = 0;
    kd_fdn_v4 y0 = kd_fdn_ld(q->dy), y1 = kd_fdn_ld(q->dy + 4), y2 = kd_fdn_ld(q->dy + 8), y3 = kd_fdn_ld(q->dy + 12), a0 = kd_fdn_ld(sa), a1 = kd_fdn_ld(sa + 4), a2 = kd_fdn_ld(sa + 8), a3 = kd_fdn_ld(sa + 12), b0 = kd_fdn_ld(sb), b1 = kd_fdn_ld(sb + 4), b2 = kd_fdn_ld(sb + 8), b3 = kd_fdn_ld(sb + 12);
#define KD_BX20_AP(p, y, s) { kd_fdn_v4 x = KD_FDN_MIX(p, y, 3, 4, 5, 6); y = 0.6f * x + s; s = x - 0.6f * y; }
#define KD_BX20_STEP(i, s) { kd_fdn_v4 in = kd_fdn_all(v[i]); KD_BX20_AP(y2, y3, s##3) KD_BX20_AP(y1, y2, s##2) KD_BX20_AP(y0, y1, s##1) KD_BX20_AP(in, y0, s##0) v[i] = y3[3]; }
    for (; i + 2 <= h; i += 2) { KD_BX20_STEP(i, a) KD_BX20_STEP(i + 1, b) }
    if (i < h) { KD_BX20_STEP(i, a) q->turn ^= 1; }
#undef KD_BX20_STEP
#undef KD_BX20_AP
    kd_fdn_st(q->dy, y0); kd_fdn_st(q->dy + 4, y1); kd_fdn_st(q->dy + 8, y2); kd_fdn_st(q->dy + 12, y3); kd_fdn_st(sa, a0); kd_fdn_st(sa + 4, a1); kd_fdn_st(sa + 8, a2); kd_fdn_st(sa + 12, a3); kd_fdn_st(sb, b0); kd_fdn_st(sb + 4, b1); kd_fdn_st(sb + 8, b2); kd_fdn_st(sb + 12, b3);
}

/* the four ends side by side for n samples from place K: what arrives (a), what the pickup hears (p = a + rho a), what goes back (p - a) */
static void kd_bx20_ends(kd_bx20_t *q, int K, int n, float D, float M, float dD, float dM, float *o1, float *o2) {
    float *l1 = q->ring[0] + K, *r1 = q->ring[1] + K, *l2 = q->ring[2] + K, *r2 = q->ring[3] + K, g1 = q->ge[0], g2 = q->ge[1], i1 = 1.0f / g1, i2 = 1.0f / g2; kd_fdn_v4 s = kd_fdn_ld(q->e1), t = kd_fdn_ld(q->e2);
    const float c1 = q->g1, c2 = q->g2;
    for (int i = 0; i < n; i += 4) {
        kd_fdn_v4 a = kd_fdn_ld(l1 + i), b = kd_fdn_ld(r1 + i), c = kd_fdn_ld(l2 + i), d = kd_fdn_ld(r2 + i), x0 = a, x1 = i1 * b, x2 = c, x3 = i2 * d, D2 = kd_fdn_all(2.0f * D), D1 = kd_fdn_all(D), M1 = kd_fdn_all(M); int m = n - i;
        KD_FDN_T4(x0, x1, x2, x3);
#define KD_BX20_END(x) { x = D2 * x - D1 * t - M1 * s; s += c1 * (x - s); t += c2 * x; }
        KD_BX20_END(x0) if (m > 3) { KD_BX20_END(x1) KD_BX20_END(x2) KD_BX20_END(x3) } else { if (m > 1) KD_BX20_END(x1) if (m > 2) KD_BX20_END(x2) }
#undef KD_BX20_END
        KD_FDN_T4(x0, x1, x2, x3);
        kd_fdn_v4 h1 = x0 - x1, h2 = x2 - x3; a = x0 - a; b = g1 * x1 - b; c = x2 - c; d = g2 * x3 - d;                                            /* swapped: the left end feeds what goes right */
        if (m > 3) { kd_fdn_st(o1 + i, h1); kd_fdn_st(o2 + i, h2); kd_fdn_st(r1 + i, a); kd_fdn_st(l1 + i, b); kd_fdn_st(r2 + i, c); kd_fdn_st(l2 + i, d); }
        else { size_t z = (size_t)m * sizeof(float); memcpy(o1 + i, &h1, z); memcpy(o2 + i, &h2, z); memcpy(r1 + i, &a, z); memcpy(l1 + i, &b, z); memcpy(r2 + i, &c, z); memcpy(l2 + i, &d, z); }
        D += 4.0f * dD; M += 4.0f * dM;
    }
    kd_fdn_st(q->e1, s); kd_fdn_st(q->e2, t);
}
static void kd_bx20_drive(kd_bx20_t *q, int K, int n, const float *v) {                                  /* the driver, into the same places */
    float *l1 = q->ring[0] + K, *r1 = q->ring[1] + K, *l2 = q->ring[2] + K, *r2 = q->ring[3] + K, g1 = q->ge[0], g2 = q->ge[1]; int i = 0;
    for (; i + 4 <= n; i += 4) { kd_fdn_v4 x = kd_fdn_ld(v + i); kd_fdn_st(r1 + i, kd_fdn_ld(r1 + i) + x); kd_fdn_st(l1 + i, kd_fdn_ld(l1 + i) + g1 * x); kd_fdn_st(r2 + i, kd_fdn_ld(r2 + i) + x); kd_fdn_st(l2 + i, kd_fdn_ld(l2 + i) + g2 * x); }
    for (; i < n; i++) { r1[i] += v[i]; l1[i] += g1 * v[i]; r2[i] += v[i]; l2[i] += g2 * v[i]; }
}

/* one dent for n samples, n a multiple of 4: u goes right, w goes left. type 1 and 2: a loss point just right of it (foam at a joint, the
 * wire itself), a first-order filter on each wave; its recursion is unrolled over four samples: V = x + a x1 + a^2 x2 + a^3 x3 + a^4 V4 */
KD_FDN_IN void kd_bx20_hit(float *u, float *w, float r, int n, const int type, float *su, float *sw, int last) {
    const float a = type == 1 ? 0.0954125f : 0.9243676f, a2 = a * a, a4 = a2 * a2, bv = type == 1 ? 0.8609955f : 0.00522939f, bx = 0.93085781f;
    kd_fdn_v4 zero = {0.0f, 0.0f, 0.0f, 0.0f}, Tu = zero, Tw = zero, Vu = zero, Vw = zero, Xu = zero, Xw = zero; if (type) { Vu[3] = *su; Vw[3] = *sw; Tu = Xu = Vu; Tw = Xw = Vw; }
#define KD_BX20_LOSS(x, X, T, V) { kd_fdn_v4 p = x + a * KD_FDN_MIX(X, x, 3, 4, 5, 6); X = x; V = p + a2 * KD_FDN_MIX(T, p, 2, 3, 4, 5) + a4 * V; T = p; x = type == 1 ? bv * V : bv * V + bx * x; }
#define KD_BX20_HIT(i) { kd_fdn_v4 x = kd_fdn_ld(u + i), y = kd_fdn_ld(w + i); if (type) KD_BX20_LOSS(y, Xw, Tw, Vw) kd_fdn_v4 d = x - y; x += r * d; y += r * d; if (type) KD_BX20_LOSS(x, Xu, Tu, Vu) kd_fdn_st(u + i, x); kd_fdn_st(w + i, y); }
    int i = 0; for (; i + 16 <= n; i += 16) { KD_BX20_HIT(i) KD_BX20_HIT(i + 4) KD_BX20_HIT(i + 8) KD_BX20_HIT(i + 12) }
    for (; i < n; i += 4) KD_BX20_HIT(i)
#undef KD_BX20_HIT
#undef KD_BX20_LOSS
    if (type) { float o[4]; kd_fdn_st(o, Vu); *su = o[last]; kd_fdn_st(o, Vw); *sw = o[last]; }
}
static __attribute__((noinline)) void kd_bx20_dent(kd_bx20_t *q, int s, int k, int K, int n) {
    const int N = KD_BX20_N; float *R = q->ring[2 * s + 1], *L = q->ring[2 * s], tu[KD_BX20_SUB + 4], tw[KD_BX20_SUB + 4], *u, *w; int p = q->pos[s][k], a = K + 1 - p, b = K + 1 + p, c = q->loss[s][k]; if (a < 0) a += N; if (b >= N) b -= N;
    int cut = (n & 3) || a + n > N || b + n > N, ka = N - a < n ? N - a : n, kb = N - b < n ? N - b : n; u = R + a; w = L + b;
    if (cut) { memset(tu, 0, sizeof tu); memset(tw, 0, sizeof tw); memcpy(tu, u, (size_t)ka * 4); memcpy(tu + ka, R, (size_t)(n - ka) * 4); memcpy(tw, w, (size_t)kb * 4); memcpy(tw + kb, L, (size_t)(n - kb) * 4); u = tu; w = tw; }
    int m = (n + 3) & ~3; float r = q->r[s][k];
    if (!c) kd_bx20_hit(u, w, r, m, 0, 0, 0, 0);
    else if (c % 3) kd_bx20_hit(u, w, r, m, 1, &q->vr[s][c - 1], &q->vl[s][c - 1], (n - 1) & 3);         /* A A B A A B A A B A */
    else kd_bx20_hit(u, w, r, m, 2, &q->vr[s][c - 1], &q->vl[s][c - 1], (n - 1) & 3);
    if (cut) { memcpy(R + a, tu, (size_t)ka * 4); memcpy(R, tu + ka, (size_t)(n - ka) * 4); memcpy(L + b, tw, (size_t)kb * 4); memcpy(L, tw + kb, (size_t)(n - kb) * 4); }
}
/* nearly all of them: 32 samples in one piece, no loss point */
KD_FDN_IN void kd_bx20_pass(kd_bx20_t *q, int s, int k, int K, int n) {
    const int N = KD_BX20_N; int p = q->pos[s][k], a = K + 1 - p, b = K + 1 + p; a += a < 0 ? N : 0; b -= b >= N ? N : 0;
    if (n == KD_BX20_SUB && a <= N - KD_BX20_SUB && b <= N - KD_BX20_SUB && !q->loss[s][k]) kd_bx20_hit(q->ring[2 * s + 1] + a, q->ring[2 * s] + b, q->r[s][k], KD_BX20_SUB, 0, 0, 0, 0);
    else kd_bx20_dent(q, s, k, K, n);
}
static inline int kd_bx20_wrap(int K) { return K < 0 ? K + KD_BX20_N : K >= KD_BX20_N ? K - KD_BX20_N : K; }

/* step 7 for i0 <= i < i0 + n: ends, then the driver. Its signal comes 15 samples late from the wire: it is put 15 places further in, where
 * it would be by now (the first dent is 35 places away or more) */
static void kd_bx20_turn(kd_bx20_t *q, int i0, int n, int h, const float *v, float *o1, float *o2) {
    float D = q->c[10], M = q->c[11], dD = 0.0f, dM = 0.0f; if (q->moving) { dD = (q->e[10] - D) / (float)h; dM = (q->e[11] - M) / (float)h; }
    for (int i = i0, e = i0 + n; i < e;) { int K = kd_bx20_wrap(q->K + i), m = e - i < KD_BX20_N - K ? e - i : KD_BX20_N - K; kd_bx20_ends(q, K, m, D + dD * (float)i, M + dM * (float)i, dD, dM, o1 + i, o2 + i); i += m; }
    for (int i = i0, e = i0 + n; i < e;) { int K = kd_bx20_wrap(q->K + i - KD_BX20_LAG), m = e - i < KD_BX20_N - K ? e - i : KD_BX20_N - K; kd_bx20_drive(q, K, m, v + i); i += m; }
}
/* h up to 64: two rounds of 32. The second round of a dent follows as soon as both neighbours have done their first, while its samples are still near */
static void kd_bx20_springs(kd_bx20_t *q, const float *v, float *o1, float *o2, int h) {
    int n = h < KD_BX20_SUB ? h : KD_BX20_SUB, m = h - n, K = q->K, J = kd_bx20_wrap(K + n), E = KD_BX20_DENTS - 1;
    kd_bx20_turn(q, 0, n, h, v, o1, o2);
    for (int s = 0; s < 2; s++) { kd_bx20_dent(q, s, 0, K, n); kd_bx20_dent(q, s, E, K, n); }
    if (m) kd_bx20_turn(q, n, m, h, v, o1, o2);
    for (int s = 0; s < 2; s++) {
        for (int k = 1; k < E; k++) { kd_bx20_pass(q, s, k, K, n); if (m) kd_bx20_pass(q, s, k - 1, J, m); }
        if (m) { kd_bx20_dent(q, s, E - 1, J, m); kd_bx20_dent(q, s, E, J, m); }
    }
    q->K = kd_bx20_wrap(K + h);
}

/* rest of step 8 (C5, level) and step 9: pairs of samples out */
static void kd_bx20_back(kd_bx20_t *q, const float *o1, const float *o2, float *l, float *r, int h) {
    const kd_fdn_v4 A = {0.0840f, 0.0840f, 0.2956f, 0.2956f}, B = {0.5596f, 0.5596f, 0.8418f, 0.8418f}; float e1 = q->s[15], e2 = q->s[16], d = q->c[12], g = q->c[13], p = q->c[14], dd = 0.0f, dg = 0.0f, dp = 0.0f; kd_fdn_v4 a = kd_fdn_ld(q->up[0]), b = kd_fdn_ld(q->up[1]);
    if (q->moving) { float per = 1.0f / (float)h; dd = per * (q->e[12] - d); dg = per * (q->e[13] - g); dp = per * (q->e[14] - p); }
    for (int i = 0; i < h; i++) {
        d += dd; g += dg; p += dp; float x = d * o1[i] + g * e1, y = d * o2[i] + g * e2; e1 = p * e1 + o1[i]; e2 = p * e2 + o2[i];
        kd_fdn_v4 v = {x, y, x, y}, w = A * v + a; a = v - A * w; v = B * w + b; b = w - B * v; l[2 * i] = v[0]; r[2 * i] = v[1]; l[2 * i + 1] = v[2]; r[2 * i + 1] = v[3];
    }
    q->s[15] = e1; q->s[16] = e2; kd_fdn_st(q->up[0], a); kd_fdn_st(q->up[1], b);
}

/* mono in, wet stereo out, n up to 128 */
static void kd_bx20_process(kd_bx20_t *q, const float *x, float *l, float *r, int n) {
    if (n <= 0) return;
    float in[KD_FDN_BLOCK + 2], v[KD_FDN_BLOCK / 2 + 4], o1[KD_FDN_BLOCK / 2 + 4], o2[KD_FDN_BLOCK / 2 + 4], yl[KD_FDN_BLOCK + 4], yr[KD_FDN_BLOCK + 4]; int i = 0;
    if (q->odd) { l[0] = q->last[0]; r[0] = q->last[1]; q->xo = x[0]; i = 1; }                           /* half of a pair left from last time */
    int m = n - i, h = (m + 1) >> 1;
    if (h) {
        kd_bx20_glide(q, h); in[0] = q->xo; memcpy(in + 1, x + i, (size_t)m * sizeof *x);
        kd_bx20_front(q, in, v, h); kd_bx20_couple(q, v, h); kd_bx20_wire(q, v, h); kd_bx20_springs(q, v, o1, o2, h); kd_bx20_back(q, o1, o2, yl, yr, h);
        memcpy(l + i, yl, (size_t)m * sizeof *l); memcpy(r + i, yr, (size_t)m * sizeof *r); q->last[0] = yl[2 * h - 1]; q->last[1] = yr[2 * h - 1]; if (!(m & 1)) q->xo = in[m];
        if (q->moving) memcpy(q->c, q->e, sizeof q->c);
    }
    q->odd = m & 1;
    /* nothing here can grow: only a broken input can get here. The clipper hides it from the output, so the input filters are looked at too */
    kd_fdn_v4 s = {0.0f, 0.0f, 0.0f, 0.0f}; float t = 0.0f; for (i = 0; i < 8; i++) t += fabsf(q->s[i]);
    for (i = 0; i + 4 <= n; i += 4) s += kd_fdn_abs(kd_fdn_ld(l + i)) + kd_fdn_abs(kd_fdn_ld(r + i));
    for (; i < n; i++) t += fabsf(l[i]) + fabsf(r[i]);
    if (kd_fdn_broken(s, t)) { memset(l, 0, (size_t)n * sizeof *l); memset(r, 0, (size_t)n * sizeof *r); kd_bx20_clear(q, 0, (int)sizeof *q); }
}
#endif
