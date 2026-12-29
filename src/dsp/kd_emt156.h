/* kd_emt156.h: the EMT 156 stereo compressor and limiter, the `Bus Comp` knob.  Filliformes, MIT.
 *
 * The gain cell is a 200 kHz switch and nearly clean. The sound is the control path: an averaging compressor and a peak
 * limiter listen to the OUTPUT and charge one shared capacitor (C73, v25 here), and the release depends on what was
 * played. Recipe, sources, acceptance numbers: docs/circuits/emt156.md (sections 5 to 7). Reference: tools/circuits/emt156_sim.py.
 * One control path for left and right. float32, 44100 Hz only. No iteration: the loop closes through the machine's own
 * delay (1.22 samples). Voltages are the circuit's volts.
 */
#ifndef KD_EMT156_H
#define KD_EMT156_H
#include <math.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    float x1[2], u1[2], f1[2];                        /* line input: high-pass, two treble poles */
    float v25, v25o;                                  /* gain capacitor C73: 6 dB per volt, and one sample ago */
    float v23, v70, v66, va, vb, v71, v79;            /* limiter memory, density, detector average, the four release capacitors */
    int   count, on;
    float vfloor, A, irot, iath;                      /* panel: make-up gain, ratio, rotation point, limiter threshold */
    float tvfloor, mix, tmix, man;                    /* targets of this block; bypass fade; manual release in ohms, 0 = automatic */
    int   lim, comp;
} kd_emt156_t;

static inline __attribute__((always_inline)) float kd_emt_exp2(float x) {           /* relative error 4e-6 */
    x = x < -60.0f ? -60.0f : x > 60.0f ? 60.0f : x; int i = (int)(x + 64.0f) - 64; float f = x - (float)i; union { float f; int32_t i; } u; u.i = (i + 127) << 23;
    return u.f * (1.0f + f * (0.69315308f + f * (0.24015361f + f * (0.05582631f + f * (0.00898934f + f * 0.00187757f)))));
}
static inline __attribute__((always_inline)) float kd_emt_ln(float x) {             /* x > 0, error 2e-6 */
    union { float f; int32_t i; } u; u.f = x; int e = ((u.i - 0x3f3504f3) >> 23); u.i -= (int32_t)((uint32_t)e << 23); float t = (u.f - 1.0f) / (u.f + 1.0f), t2 = t * t;
    return 0.6931472f * (float)e + 2.0f * t * (1.0f + t2 * (0.33333333f + t2 * (0.2f + t2 * 0.1470f)));
}
static inline __attribute__((always_inline)) float kd_emt_clamp(float x, float a, float b) { return x < a ? a : x > b ? b : x; }

/* a 1N4154 charges a capacitor from the 273 ohm source: exact for one step without the resistor. eL = T Is / (n C) */
static inline __attribute__((always_inline)) float kd_emt_diode(float c, float v, float L, float eL) {
    const float n = 0.04927f, in = 1.0f / 0.04927f; float d = v - c; if (d < 0.15f) return c;
    float h = d > 1.5f ? d + n * L : d + n * kd_emt_ln(kd_emt_exp2(-d * in * 1.4426950f) + eL);
    if (h > 0.0066f) h = 0.0066f + (h - 0.0066f) * 0.118f;                             /* above 0.18 mA the resistor rules */
    return h > 0.0f ? c + h : c;
}

static void kd_emt156_wake(kd_emt156_t *a) {
    memset(a->x1, 0, sizeof a->x1); memset(a->u1, 0, sizeof a->u1); memset(a->f1, 0, sizeof a->f1);
    a->vfloor = a->tvfloor; a->v25 = a->v25o = a->v79 = a->vfloor; a->v23 = -9.16f; a->v70 = -0.4f; a->v66 = a->va = a->vb = a->v71 = 0.0f; a->count = 0;
}

/* once per block. knob 0..1: 0 is the BYPASS button, the middle the manual's setting for popular music, 1 everything the unit has.
 * release 0 = automatic, 0+..1 = manual from fast to slow. mode 0 = compressor and limiter, 1 = limiter alone, 2 = compressor alone */
static void kd_emt156_set(kd_emt156_t *a, float knob, float release, int mode) {
    float k = kd_emt_clamp(knob, 0.0f, 1.0f), G = 18.0f * k, K = 2.0f + 3.0f * k, rot = -6.0f + 4.5f * k, thr = k < 0.5f ? 7.5f - 15.0f * k : -4.0f * (k - 0.5f); if (K > 4.0f) K = 4.0f;
    a->comp = mode != 1; a->lim = mode != 2; a->man = release > 0.0f ? 2.2e6f + 10e6f * kd_emt_clamp(release, 0.0f, 1.0f) : 0.0f;
    a->tvfloor = a->comp ? 3.6f - G / 6.0f : 3.6f; a->A = (K - 1.0f) / 0.0866f;
    a->irot = 1.0f / ((1.30755f * powf(10.0f, rot * 0.05f) - 0.085f) * 468.0f / 5168.0f); a->iath = 1.0f / (1.556f * powf(10.0f, thr * 0.05f) - 0.1f);
    a->tmix = k < 0.001f ? 0.0f : k < 0.02f ? (k - 0.001f) / 0.019f : 1.0f;
    if (!a->on && a->tmix > 0.0f) { kd_emt156_wake(a); a->mix = 0.0f; a->on = 1; }
}
static void kd_emt156_init(kd_emt156_t *a, float fs) { (void)fs; memset(a, 0, sizeof *a); kd_emt156_set(a, 0.0f, 0.0f, 0); }

/* in place, n up to 128. At knob 0 the samples are not touched */
static void kd_emt156_process(kd_emt156_t *st, float *l, float *r, int n) {
    if (!st->on || n <= 0) return;
    const float T = 1.0f / 44100.0f, T8 = 8.0f / 44100.0f, K2 = 5.0e-4f; kd_emt156_t a = *st;
    const float dw = (a.tmix - a.mix) / (float)n, df = (a.tvfloor - a.vfloor) / (float)n; float *ch[2] = {l, r};
    for (int i = 0; i < n; i++) {
        a.mix += dw; a.vfloor += df;
        /* gain cell, with the loop's own delay; -22 dB is the shortest pulse */
        float vc = a.v25 + 0.22f * (a.v25o - a.v25); a.v25o = a.v25; if (vc > 7.27f) vc = 7.27f;
        float g = kd_emt_exp2((3.6f - vc) * 0.9965784f), top = 0.0f;
        for (int c = 0; c < 2; c++) {
            float x = ch[c][i], u = x - a.x1[c] + 0.999074f * a.u1[c] + 1e-20f, f = 0.91296f * u + 0.19437f * a.u1[c] - 0.10733f * a.f1[c]; a.x1[c] = x; a.u1[c] = u; a.f1[c] = f;
            float y = g * f - K2 * f * f, m = fabsf(y); if (m > top) top = m;
            ch[c][i] = x + a.mix * (y - x);
        }
        float e2 = 3.112f * top, i62 = 0.0f;                              /* volts on a half primary: the louder channel decides */
        /* limiter: transistor pair and driver, straight into the gain capacitor */
        if (a.lim) {
            float q = (e2 - 0.1f) * a.iath;
            if (q > 0.995f) { float s1 = 1.6e-3f * (q - 0.995f), s2 = 3.6e-3f * (q - 1.013f), s3 = 4.7e-3f * (q - 1.034f); i62 = s1 > s2 ? s1 : s2; if (s3 > i62) i62 = s3; if (i62 > 5.62e-3f) i62 = 5.62e-3f; }
            float w1 = -10.0f + 61.1f * (q - 0.392f), w2 = -1.05f + 2.72f * q, v22 = w1 < w2 ? w1 : w2; if (v22 > 4.6f) v22 = 4.6f;
            if (v22 - 1.05f > a.v23) a.v23 += (v22 - 1.05f - a.v23) * (T / (5600.0f * 3.3e-6f));
        }
        /* compressor: average of the rectified output, logarithm, ratio, then diodes into three capacitors */
        float v20 = -10.0f;
        if (a.comp) {
            float w = 1.32f * e2 - 0.085f; if (w < 0.0f) w = 0.0f;
            a.v66 += T / 4.7e-6f * ((w - a.v66) * (1.0f / 4700.0f) - a.v66 * (1.0f / 468.0f)) + 1e-20f;
            float lam = kd_emt_ln(a.v66 * a.irot + 0.006f), z = lam * (0.2067f + 0.0048f * lam); v20 = 0.58f * kd_emt_clamp(a.A * z, -9.8f, 9.0f) + 4.2f;
            a.va = kd_emt_diode(a.va, v20, -12.37f, 4.244e-6f); a.vb = kd_emt_diode(a.vb, v20, -11.22f, 1.3403e-5f);
            float e = a.vb - 0.52f - a.v25; if (e > 0.104f) a.v25 += e - 0.10f; else if (e > 0.0f) a.v25 += 0.04f * e;
        }
        a.v25 += i62 * (T / 0.47e-6f); if (a.v25 > 9.9f) a.v25 = 9.9f;      /* the driver's supply */
        /* releases: slow currents, every eighth sample */
        if ((++a.count & 7) == 0) {
            float i58 = -4.6f - a.v23; i58 = i58 > 0.0f ? i58 * (1.0f / 1.2e6f) : 0.0f;
            a.v23 += T8 / 3.3e-6f * (i58 - (a.v23 + 10.0f) * (1.0f / 220e3f));
            if (a.vb - a.va > 0.2f) { float m = a.va - 0.09854f * kd_emt_ln(kd_emt_exp2(-(a.vb - a.va) * (1.4426950f / 0.09854f)) + 5.34e-5f); if (m < a.vb) { a.va += (a.vb - m) * 0.31915f; a.vb = m; } }
            float ia = (a.va - a.v71) * (1.0f / 220e3f), i146, src = v20 > -0.5f ? v20 : -0.5f;
            if (a.man > 0.0f) { i146 = (a.v71 + 10.0f) / a.man; a.v70 += T8 / 10e-6f * (src - a.v70) * (1.0f / 37e3f); a.v79 -= T8 / 1e-6f * (a.v79 + 10.0f) / a.man; i58 = 0.0f; }
            else { i146 = a.v71 - a.v70 - 0.28f; i146 = i146 > 0.0f ? i146 * 1e-6f : 0.0f; a.v70 += T8 / 10e-6f * ((src - a.v70) * (1.0f / 37e3f) + i146); }
            a.va -= T8 / 0.47e-6f * ia; a.v71 += T8 / 3.3e-6f * (ia - i146);
            float i9 = (a.v25 - a.v79) * (1.0f / 220e3f); a.v79 += T8 / 1e-6f * i9; a.v25 -= T8 / 0.47e-6f * (i9 + i58 + 45e-9f);
            if (a.v25 < a.vfloor) a.v25 = a.vfloor;
        }
    }
    a.mix = a.tmix; a.vfloor = a.tvfloor; if (a.mix <= 0.0f) a.on = 0;
    *st = a;
}
#endif
