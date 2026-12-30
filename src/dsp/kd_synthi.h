/* kd_synthi.h: the EMS Synthi A / VCS3 diode ladder, the `Cutoff` and `Reso` knobs.  Filliformes, MIT.
 *
 * Input pair, four capacitors between two strings of diodes that carry 40 and 60 % of the current, the amplifier with its
 * two unequal limits, and the feedback through the 100 uF capacitor and the JFET. Recipe, sources and acceptance numbers:
 * docs/circuits/synthi.md (sections 5 and 6). Reference: tools/circuits/synthi_sim.py. Proof: tools/circuits/synthi_check.py.
 * Mono, float32, 44100 Hz only: the core runs at 88200 Hz between two half-band filters. No allocation, no unit delay in the
 * loop: one or two Newton steps, closed form. All its determinants are sums of positive terms, 1 or more: never singular.
 */
#ifndef KD_SYNTHI_H
#define KD_SYNTHI_H
#include <math.h>
#include <string.h>
#include <stddef.h>
#include <stdint.h>

typedef float   kd_synthi_v4 __attribute__((vector_size(16)));
typedef int32_t kd_synthi_i4 __attribute__((vector_size(16)));
#ifdef __clang__
#define KD_SYNTHI_MIX(a, b, i, j, k, l) __builtin_shufflevector(a, b, i, j, k, l)
#else
#define KD_SYNTHI_MIX(a, b, i, j, k, l) __builtin_shuffle(a, b, (kd_synthi_i4){i, j, k, l})
#endif

#define KD_SYNTHI_GO    0.994f          /* output gain of the page: today's bass level, -4.92 dB at the default knobs */
#define KD_SYNTHI_UNITY 1.7613f         /* on top of it: 0 dB at 1 kHz with Cutoff 15000, Reso 0.20 */
#define KD_SYNTHI_HISS  7.3e-6f         /* white noise at the input pair, peak: -110 dBFS rms at the output at the default knobs. The tone starts from it */

typedef struct {
    float y[4], w, gl, dc;                                     /* C36 C35 C34 C33 as the distance from rest, C37, C38, C39 */
    float ua[3][2], ub[3][2], da[3][2], db[3][2];              /* half-band allpasses, up and down: {last in, last out} */
    float c[8], t[8];                                          /* now, and at the end of the block: g, k, sc, output gain, k cg, k (cx - cg), wc kd, wc */
    float in, in_t;                                            /* gain before the input pair, now and at the end of the block */
    uint32_t seed;
} kd_synthi_t;

/* ring frequency F in Hz (up to 40000), share r of the oscillation threshold, output gain */
static void kd_synthi_raw(kd_synthi_t *a, float F, float r, float go, int snap) {
    float k = 9.8218f * r, b = k * (1.0f / 107.0f), Rf = 18033.0f * b / (1.0f - b), x = 3.14159265f / 88200.0f * F, g = tanf(x), *t = a->t; if (g > 1.105f * x) g = 1.105f * x;
    float Rq = Rf < 337.0f ? 337.0f : Rf > 2600.0f ? 2600.0f : Rf, q = 6.75f * 18033.0f / 1011.0f * Rq / (18033.0f + Rq), cg = 0.0258f * q, cx = 0.41f * Rq / (Rq + 18033.0f) * q;
    t[0] = g * (1.0f / 0.9337f); t[1] = k; t[2] = 1.0f / (1.0f + 2.26e-9f * F * (1630.0f + 18033.0f * Rf / (18033.0f + Rf))); t[3] = go;
    t[4] = k * cg; t[5] = k * (cx - cg); t[7] = 1.0f / (4.41f * (18033.0f + Rf)); t[6] = t[7] * (107.0f - k);
    a->in_t = 1.0f; if (snap) { memcpy(a->c, t, sizeof a->c); a->in = 1.0f; }
}

/* once per block. Cutoff is the frequency at which the filter sings; above 8000 it opens faster, 15000 = 40 kHz.
 * Reso: up to 0.80 the share of the page (0.20 = Response at 0, below that only the level moves). Then it bends up, reaches the
 * threshold at 0.953 for any Cutoff up to 8000 and ends 8 to 12 % beyond. The threshold itself, 1 + 7.7e-6 F - 1.25 / F, was measured:
 * the base current of the input pair raises it in the treble, C37 lowers it in the bass. Over 8 kHz the bend relaxes, so that
 * the tone stops near 14 kHz (Cutoff 10400): an ultrasonic one would only eat the headroom of the drums. */
static void kd_synthi_set(kd_synthi_t *a, float cutoff_hz, float reso, int snap) {
    float fc = cutoff_hz < 100.0f ? 100.0f : cutoff_hz > 15000.0f ? 15000.0f : cutoff_hz, R = reso < 0.0f ? 0.0f : reso > 1.0f ? 1.0f : reso;
    float F = fc <= 8000.0f ? fc : 8000.0f * powf(5.0f, (fc - 8000.0f) * (1.0f / 7000.0f)), r = 0.9875f * R, go = KD_SYNTHI_GO * KD_SYNTHI_UNITY;
    if (R < 0.2f) go *= (1.0f + 17.8f * R) * (1.0f / 4.56f);        /* under the machine's own minimum (0.20) the resonance goes on falling, at the same loudness */
    if (R > 0.8f) { float d = R - 0.8f, Fl = F < 8000.0f ? F : 8000.0f, th = 1.0f + 7.7e-6f * Fl - 1.25f / F; r += (th - 0.9875f * 0.953f) * (d * d) * (1.0f / (0.153f * 0.153f)) * (Fl / F); }
    kd_synthi_raw(a, F, r, go, snap);
    /* The machine loses everything under the cutoff as the resonance comes up, 1 / (1 + 25.8 r): 13 dB over the knob. Here the input rises by as much, so
     * bass and loudness stay where they are at 0.20 [choice]. Before the input pair, not after the filter: the ladder then holds the peak by itself */
    if (R > 0.2f) { a->in_t = (1.0f + 25.8f * r) * (1.0f / (1.0f + 25.8f * 0.1975f)); if (snap) a->in = a->in_t; }
}

static void kd_synthi_init(kd_synthi_t *a, float fs) { (void)fs; memset(a, 0, sizeof *a); a->seed = 1969u; kd_synthi_set(a, 15000.0f, 0.2f, 1); }

static inline __attribute__((always_inline)) float kd_synthi_ap(float c0, float c1, float c2, float z[3][2], float x) {
    float y;
    y = c0 * (x - z[0][1]) + z[0][0]; z[0][0] = x; z[0][1] = y; x = y;
    y = c1 * (x - z[1][1]) + z[1][0]; z[1][0] = x; z[1][1] = y; x = y;
    y = c2 * (x - z[2][1]) + z[2][0]; z[2][0] = x; z[2][1] = y; return y;
}

/* Q31 stops at -0.73, Q30 and Q31 saturate at +1.27, with quadratic knees; d = slope */
static inline __attribute__((always_inline)) float kd_synthi_clip(float v, float *d) {
    if (v > -0.63f && v < 1.21f) { *d = 1.0f; return v; }
    int n = v < 0.0f; float l = n ? 0.63f : 1.21f, w = n ? 0.2f : 0.12f, q = n ? 5.0f : 1.0f / 0.12f, e = (n ? -v : v) - l; if (e > w) e = w;
    float o = l + e - 0.5f * e * e * q; *d = 1.0f - e * q; return n ? -o : o;
}

/* one step of 1/88200 s by the midpoint rule: X = input less C37, returns the output of Q31 at mid-step */
static inline __attribute__((always_inline)) float kd_synthi_core(kd_synthi_v4 *y, float X, float g, float K, float Kc, float sc) {
    const float EB = -0.205f;                                  /* the 40 / 60 imbalance */
    const kd_synthi_v4 eb = {EB, EB, EB, EB}, hi = {3.0f, 3.0f, 3.0f, 3.0f}, lo = -hi, w4 = {1.0f, 1.0f, 1.0f, 1.0f / 3.0f}, zero = {0.0f, 0.0f, 0.0f, 0.0f}, G = {g, g, g, g}, y0 = *y;
    kd_synthi_v4 m = y0; float v, dv;
    for (int pass = 0; ; pass++) {
        /* input pair, tanh and slope from one division */
        v = kd_synthi_clip(m[3], &dv);
        float z = EB + sc * (X - v * (K + Kc * v)); z = z < -3.0f ? -3.0f : z > 3.0f ? 3.0f : z;
        float z2 = z * z, zq = 1.0f / (3.0f + z2), t0 = z * (27.0f + z2) * zq * (1.0f / 9.0f), d0 = (9.0f - z2) * zq * (1.0f / 3.0f);
        /* the three rungs and the load (three diodes in series), the same tanh in one vector */
        kd_synthi_v4 x = eb + m * w4 - KD_SYNTHI_MIX(m, zero, 1, 2, 3, 4); kd_synthi_i4 up = x > hi, dn = x < lo;
        x = (kd_synthi_v4)((up & (kd_synthi_i4)hi) | (dn & (kd_synthi_i4)lo) | (~(up | dn) & (kd_synthi_i4)x));
        kd_synthi_v4 x2 = x * x, q = 1.0f / (3.0f + x2), t = x * (27.0f + x2) * q * (1.0f / 9.0f), d = (9.0f - x2) * q * (1.0f / 3.0f), tin = {t0, t0, t0, t0};
        kd_synthi_v4 r = y0 - m + G * (KD_SYNTHI_MIX(tin, t, 3, 4, 5, 6) - t), a = d * d * G * w4;
        /* tridiagonal system with the feedback af in the corner: determinants from both ends, two divisions side by side */
        float a1 = a[0], a2 = a[1], a3 = a[2], E = 1.0f + a[3], af = g * d0 * d0 * sc * dv * (K + 2.0f * Kc * v), r1 = r[0], r2 = r[1], r3 = r[2], r4 = r[3];
        float U4 = a3 + E, h3 = U4 + a3 * E, U3 = h3 + a2 * U4, h2 = U3 + a2 * h3, U2 = h2 + a1 * U3, a12 = a1 * a2, a123 = a12 * a3, U1 = U2 + a1 * h2;
        float L1 = 1.0f + a1, l2 = L1 + a1, L2 = l2 + a2 * L1, L3 = L2 + a2 * l2 + a3 * L2;
        float S2 = r2 * L1 + a1 * r1, S3 = r3 * L2 + a2 * S2, S4 = r4 * L3 + a3 * S3, R3 = r3 * U4 + a3 * r4, R2 = r2 * U3 + a2 * R3;
        float iU = 1.0f / U1, e4 = S4 / (U1 + af * a123), f = af * e4;
        float e1 = ((r1 - f) * U2 + a1 * R2) * iU, e2 = ((S2 - f * a1) * U3 + a2 * L1 * R3) * iU, e3 = ((S3 - f * a12) * U4 + a3 * L2 * r4) * iU;
        m += (kd_synthi_v4){e1, e2, e3, e4};
        if (pass || fabsf(e1) + fabsf(e4) < 0.02f) break;
    }
    *y = 2.0f * m - y0; return kd_synthi_clip(m[3], &dv);
}

/* in place, n up to 128 */
static void kd_synthi_process(kd_synthi_t *s, float *x, int n) {
    if (n <= 0) return;
    const float iR = 1.0f / 2147483648.0f; kd_synthi_t a = *s; kd_synthi_v4 y, c0, c1, t0, t1, d0, d1; float per = 1.0f / (float)n;
    memcpy(&y, a.y, 16); memcpy(&c0, a.c, 16); memcpy(&c1, a.c + 4, 16); memcpy(&t0, a.t, 16); memcpy(&t1, a.t + 4, 16); d0 = (t0 - c0) * per; d1 = (t1 - c1) * per;
    float g = a.c[0], gq = a.t[0] == g ? 1.0f : powf(a.t[0] / g, per);            /* Cutoff moves by equal intervals, the rest in straight lines */
    float in = a.in, din = (a.in_t - in) * per;
    for (int i = 0; i < n; i++) {
        in += din; c0 += d0; c1 += d1; g *= gq; float K = c0[1] + c1[0] * a.gl, Kc = c1[1], sc = c0[2];
        a.seed = a.seed * 1664525u + 1013904223u;
        float u = x[i] * in * 1.330948f + (float)(int32_t)a.seed * (KD_SYNTHI_HISS * iR);       /* 0.35 V * 0.1966 / 51.7 mV */
        float ua = kd_synthi_ap(0.0628249251f, 0.4243985502f, 0.7818857566f, a.ua, u), ub = kd_synthi_ap(0.2238163974f, 0.6165594354f, 0.9274844554f, a.ub, u);
        float v1 = kd_synthi_core(&y, ua - a.w, g, K, Kc, sc), v2 = kd_synthi_core(&y, ub - a.w, g, K, Kc, sc);
        float o = 0.5f * (kd_synthi_ap(0.2238163974f, 0.6165594354f, 0.9274844554f, a.db, v1) + kd_synthi_ap(0.0628249251f, 0.4243985502f, 0.7818857566f, a.da, v2));
        a.w += c1[2] * v2 - c1[3] * a.w; a.gl += 0.004388f * (v2 - a.gl); a.dc += 2.835e-4f * (o - a.dc); x[i] = c0[3] * (o - a.dc);
    }
    memcpy(a.y, &y, 16); memcpy(a.c, a.t, sizeof a.c); a.in = a.in_t;
    /* every limit in the loop is hard, so only a broken input can get here: looked for in the bits, -ffast-math does not know NaN */
    float sum = fabsf(a.w) + fabsf(a.dc) + fabsf(a.gl); uint32_t bits; for (int i = 0; i < 4; i++) sum += fabsf(a.y[i]);
    for (int i = 0; i < 3; i++) sum += fabsf(a.ua[i][1]) + fabsf(a.ub[i][1]) + fabsf(a.da[i][1]) + fabsf(a.db[i][1]);
    memcpy(&bits, &sum, 4);
    if ((bits & 0x7fffffffu) > 0x49742400u) { memset(x, 0, (size_t)n * sizeof *x); memset(&a, 0, offsetof(kd_synthi_t, c)); }       /* over 1e6 */
    *s = a;
}
#endif
