/* kd_v72.h: the Telefunken / TAB V72 tube amplifier, the `Drive` knob.  Filliformes, MIT.
 *
 * Input transformer, EF 804 S, coupling capacitor, second EF 804 S working into two coils, output transformer, all inside
 * one feedback loop, with the supply and screen voltages moving. Recipe, sources and acceptance numbers:
 * docs/circuits/v72.md (sections 6 and 7). Reference: tools/circuits/v72_sim.py.
 * Mono, float32, 44100 Hz only: the core runs at 88200 Hz between two half-band filters. No allocation, no iteration in
 * the main loop: the feedback is solved for one unknown, then the tubes' limits are applied to the answer.
 */
#ifndef KD_V72_H
#define KD_V72_H
#include <math.h>
#include <string.h>

/* space current of V1 (mA) against its drive, cathode resistor included: -3 V, step 0.25 V */
static const float KD_V72_T1[65] = {
    0.001551f, 0.001832f, 0.002195f, 0.002674f, 0.003325f, 0.004234f, 0.005551f, 0.00754f, 0.01069f, 0.01591f, 0.02494f, 0.04066f, 0.0668f, 0.1061f, 0.1588f, 0.2232f, 0.2971f,
    0.3786f, 0.4661f, 0.5584f, 0.6549f, 0.7547f, 0.8574f, 0.9625f, 1.07f, 1.179f, 1.29f, 1.403f, 1.517f, 1.632f, 1.748f, 1.866f, 1.984f, 2.103f, 2.223f, 2.344f, 2.466f, 2.588f, 2.711f,
    2.834f, 2.958f, 3.083f, 3.208f, 3.334f, 3.46f, 3.586f, 3.713f, 3.84f, 3.968f, 4.096f, 4.224f, 4.353f, 4.482f, 4.611f, 4.741f, 4.871f, 5.001f, 5.132f, 5.262f, 5.393f, 5.524f, 5.656f,
    5.787f, 5.919f, 6.051f };
/* its inverse: drive (V) for a plate current, 0, step 1/64 mA */
static const float KD_V72_E1[65] = {
    -4.999f, -0.7532f, -0.3763f, -0.1724f, -0.0273f, 0.08881f, 0.1878f, 0.2756f, 0.3555f, 0.4294f, 0.4989f, 0.5647f, 0.6275f, 0.6879f, 0.7463f, 0.8028f, 0.8579f, 0.9116f, 0.9641f, 1.016f,
    1.066f, 1.116f, 1.165f, 1.213f, 1.261f, 1.308f, 1.354f, 1.4f, 1.446f, 1.491f, 1.536f, 1.58f, 1.625f, 1.668f, 1.712f, 1.756f, 1.799f, 1.842f, 1.885f, 1.927f, 1.97f, 2.013f, 2.055f,
    2.098f, 2.14f, 2.183f, 2.225f, 2.268f, 2.311f, 2.354f, 2.397f, 2.441f, 2.485f, 2.53f, 2.575f, 2.621f, 2.668f, 2.716f, 2.766f, 2.818f, 2.872f, 2.93f, 2.993f, 3.062f, 3.139f };
/* the most V2 can give (mA) against its plate load voltage: 60 V, step 15 V */
static const float KD_V72_IM[33] = {
    5.465f, 5.871f, 6.244f, 6.581f, 6.881f, 7.145f, 7.375f, 7.576f, 7.75f, 7.903f, 8.036f, 8.154f, 8.258f, 8.351f, 8.434f, 8.509f, 8.577f, 8.639f, 8.695f, 8.747f, 8.795f, 8.84f, 8.881f,
    8.919f, 8.955f, 8.989f, 9.02f, 9.05f, 9.078f, 9.105f, 9.13f, 9.154f, 9.176f };
/* plate current of V2 (mA) for an available grid voltage: -12 V, step 0.5 V */
static const float KD_V72_FX[41] = {
    0.00178f, 0.002092f, 0.002492f, 0.00302f, 0.003731f, 0.004723f, 0.00616f, 0.008347f, 0.01188f, 0.01806f, 0.02995f, 0.05533f, 0.1127f, 0.2315f, 0.427f, 0.6875f, 0.9943f, 1.333f, 1.695f,
    2.074f, 2.465f, 2.867f, 3.276f, 3.692f, 4.114f, 4.539f, 4.967f, 5.399f, 5.832f, 6.266f, 6.702f, 7.138f, 7.572f, 7.964f, 8.198f, 8.318f, 8.393f, 8.447f, 8.49f, 8.526f, 8.557f };

typedef struct {
    float ec, jl, v32, s1, jc, e3, psi, jm, b34, b35, b38;     /* input capacitor and coil, C32, screen, choke, C33, output iron, three supply nodes */
    float ua[4][2], ub[4][2], da[4][2], db[4][2];              /* half-band allpasses, up and down: {last in, last out} */
    float gi, go, tgi, tgo;                                    /* input level and make-up, now and at the end of the block */
} kd_v72_t;

/* table lookups give amperes (tables are in mA) or volts */
static inline __attribute__((always_inline)) float kd_v72_lut(const float *t, int last, float u, float *slope) {
    u = u < 0.0f ? 0.0f : u > (float)last ? (float)last : u;
    int i = (int)u; if (i > last - 1) i = last - 1;
    float d = t[i + 1] - t[i]; *slope = d; return t[i] + d * (u - (float)i);
}
static inline __attribute__((always_inline)) float kd_v72_knee(float d, float w, float q) { return d <= -w ? 0.0f : d >= w ? d : (d + w) * (d + w) * q; }      /* q = 1 / (4 w) */

static inline void kd_v72_rest(kd_v72_t *a) {                  /* rest point: never start a tube amplifier at zero */
    a->ec = a->jl = a->jc = a->e3 = a->psi = a->jm = a->b35 = a->b38 = 0.0f; a->v32 = 177.7547f; a->s1 = 93.92484f; a->b34 = 224.2776f;
}

static void kd_v72_init(kd_v72_t *a, float fs) { (void)fs; memset(a, 0, sizeof *a); kd_v72_rest(a); a->gi = a->tgi = 0.0834994f; a->go = a->tgo = 0.229516f; }

/* once per block. knob 0..1 = 0 to +30 dB of input level; the make-up keeps the loudness of a drum loop within 0.5 dB */
static void kd_v72_set(kd_v72_t *a, float knob, int snap) {
    float k = knob < 0.0f ? 0.0f : knob > 1.0f ? 1.0f : knob, D = 30.0f * k, r = D * (1.0f / 24.0f);
    a->tgi = 0.0834994f * powf(10.0f, D * 0.05f); a->tgo = 0.229516f * powf(10.0f, -D * 0.05f * powf(1.0f + r * r * r, -1.0f / 3.0f));
    if (snap) { a->gi = a->tgi; a->go = a->tgo; }
}

/* one sample at 88.2 kHz: v = volts of the source, returns volts at the 300 ohm load. Steps numbered as in the recipe */
static inline __attribute__((always_inline)) float kd_v72_core(kd_v72_t *q, float v) {
    const float Hc = 566.8934f, Ga = 3.359437e-5f, Gl = 2.576788e-9f, Kj = 27428.74f, Ka = 0.9214511f, Rg2 = 4300.0f, Gg2 = 2.5e-6f, Zg = 31391.28f, Mu = 0.02805734f, H = 0.7609f, Tot = 1.17691f,
        Rk = 1202.263f, Kf = 1235.995f, iKf = 1.0f / 1235.995f, Gf = 1.176471e-5f, G19 = 2e-5f, R16 = 200000.0f, G16 = 5e-6f, G21 = 3.333333e-7f, F21 = 0.9375f, Gch = 1.889225e-8f, Rl = 5.290824e7f,
        Ho = 2.834467f, Lo = 334.0f, iLo = 1.0f / 334.0f, Ht = 5.668934e-6f, Zq = 38860.75f, Go = 2.518664e-5f, Zp = 27176.59f, Psi = 1.428571f, P20 = 174.0948f, I20 = 3.934363e-3f, K20 = 2.845202f,
        Kk = 596.1404f, Bi = 2.465318e-5f, Den = 3.053905f, J0 = 5.517847e-5f, Xc0 = 4.106588f, Xc1 = 346.4906f, Wu = 0.8e-3f, Wl = 0.5e-3f, Vg0 = -0.5513f, Gk = 1.647572e-3f,
        T31 = 226.7574f, T32 = 453.5147f, T34 = 1.417234f, T35 = 1.417234f, Gs = 1.25e-6f, G2s = 2.5e-6f, G34 = 2.125e-5f, J34 = 4.998512e-3f, G13 = 2e-5f, B340 = 224.2776f, Out = 0.08640553f;
    float sl, sx;
    /* 1 input transformer and its capacitor, grid of V1 open */
    float a = 10.0f * v - q->ec, vg = Ka * a - Kj * q->jl;
    /* 2 output network: what V2 would see at its rest current. The core's own bend is left to very strong bass */
    float w = q->psi * Psi, w2 = w * w, ix = 0.0f;
    if (w2 > 0.1f) { float w4 = w2 * w2; ix = q->psi * iLo * w4 * w4 * w4; }
    float jq = q->jm + ix, E = P20 + Zp * (q->jc + Gch * q->b35 + (q->e3 - Zq * jq) * Go);
    /* 3 the plate current the feedback asks for */
    float av = q->b34 - q->v32, y = vg + Mu * q->s1 + H;
    float I = I20 + (E * Gf + J0 - (y - kd_v72_lut(KD_V72_E1, 64, 64000.0f * av * G16, &sx)) * iKf) * Den;
    /* 4 what V2 can really give */
    float im1 = 1e-3f * kd_v72_lut(KD_V72_IM, 32, (E - 60.0f) * (1.0f / 15.0f), &sx) + Bi * q->b35, im2 = 1e-3f * kd_v72_lut(KD_V72_FX, 40, 2.0f * (av * F21 + 0.0232f * q->b35 + 12.0f), &sx), im = im1 < im2 ? im1 : im2;
    I = kd_v72_knee(im - kd_v72_knee(im - I, Wu, 0.25f / 0.8e-3f), Wl, 0.25f / 0.5e-3f);
    float dI = I - I20, dp = E - P20 - Zp * dI, k2 = K20 + Kk * dI;
    /* 5 V1 with that plate voltage */
    float J = (P20 + dp) * Gf + k2 * G19, ev = y - Kf * J, i1 = 1e-3f * kd_v72_lut(KD_V72_T1, 64, 4.0f * (ev + 3.0f), &sl), k1 = Rk * (Tot * i1 + J), ig = 0.0f; sl *= 1e-3f;
    if (vg - k1 > Vg0)                                         /* its grid conducts: two passes */
        for (int k = 0; k < 2; k++) {
            float z = Zg + Rk - 4.0f * Rk * Tot * sl * (Zg + Kf), ov = vg - k1 - Vg0 + (z - Zg) * ig;
            float r = ov > 0.0f ? 2.0f * ov / (1.0f + sqrtf(1.0f + ov * z * Gk)) : 0.0f, gn = r < 1.025f ? r * r * Gk * 0.25f : (ov - 0.5125f) / (1184.3f + z);
            ev -= (Zg + Kf) * (gn - ig); ig = gn; i1 = 1e-3f * kd_v72_lut(KD_V72_T1, 64, 4.0f * (ev + 3.0f), &sl); sl *= 1e-3f; k1 = Rk * (Tot * i1 + J + ig);
        }
    float r = q->b34 - k1 - 2.8f - R16 * i1, p1 = k1 + 0.5f * (r + sqrtf(r * r + 11.2f * (q->b34 - k1)));
    /* 6 coupling capacitor and grid current of V2: the blocking */
    float xg = (p1 - q->v32) * F21, xc = Xc0 + Xc1 * dI, i32 = xg <= xc ? xg * G21 : xc * G21 + (xg - xc) * G16; q->v32 += T32 * i32;
    /* 7 screen of V1 and its supply */
    float ia1 = (q->b34 - p1) * G16, is1 = Tot * i1 - ia1; if (is1 < 0.0f) is1 = 0.0f;
    q->s1 += T31 * (q->b34 * Gs - q->s1 * G2s - is1) / (1.0f + T31 * (G2s + 1.5f * Mu * is1));
    float b34 = q->b34; q->b34 += T34 * (J34 + q->b35 * G13 - b34 * G34 - ia1 - i32);
    /* 8 output coils and capacitor, supply of V2 */
    float io = (dp - q->e3 + Zq * jq) * Go, vq = Zq * (io - jq); q->e3 += 2.0f * Ho * io;
    float vl = q->b35 - dp, il = vl * Gch + q->jc; q->jc = (vl + Rl * il) * Gch;
    q->psi = q->jm * Lo + Ht * vq; q->jm = (q->psi + Ht * vq) * iLo;
    float ir = (q->b38 - q->b35) * (1.0f / 2000.0f);
    q->b35 += T35 * (ir - il - q->b35 * G13 + (q->b34 - B340) * G13 - 0.17f * dI); q->b38 += 0.5f * T35 * (-ir - q->b38 * (1.0f / 6000.0f));
    /* 9 input coil and capacitor */
    float vs = vg - Zg * ig, vp = vs + Rg2 * (vs * Gg2 + ig); q->ec += 2.0f * Hc * Ga * (a - vp); q->jl += 2.0f * Gl * vp;
    return Out * vq;
}

static inline __attribute__((always_inline)) float kd_v72_ap(const float c[4], float z[4][2], float x) {
    for (int k = 0; k < 4; k++) { float y = c[k] * (x - z[k][1]) + z[k][0]; z[k][0] = x; z[k][1] = y; x = y; }
    return x;
}

/* in place, n up to 128 */
static void kd_v72_process(kd_v72_t *a, float *x, int n) {
    static const float A[4] = {0.0373651167f, 0.2813460114f, 0.5844611708f, 0.8345820435f}, B[4] = {0.1393618248f, 0.4362618268f, 0.7170654297f, 0.9443040689f};
    if (n <= 0) return;
    kd_v72_t q = *a; float gi = q.gi, go = q.go, di = (q.tgi - gi) / (float)n, dg = (q.tgo - go) / (float)n, worst = 0.0f;
    for (int i = 0; i < n; i++) {
        gi += di; go += dg;
        float v = x[i] * gi, w0 = kd_v72_core(&q, kd_v72_ap(A, q.ua, v)), w1 = kd_v72_core(&q, kd_v72_ap(B, q.ub, v));
        float o = 0.5f * (kd_v72_ap(A, q.da, w1) + kd_v72_ap(B, q.db, w0)); x[i] = o * go; worst = fabsf(o) > worst ? fabsf(o) : worst;
    }
    q.gi = q.tgi; q.go = q.tgo; *a = q;
    if (!(worst < 100.0f)) { memset(x, 0, (size_t)n * sizeof *x); kd_v72_init(a, 44100.0f); a->gi = a->tgi = q.tgi; a->go = a->tgo = q.tgo; }      /* the output cannot pass 17 V: anything else is a fault */
}
#endif
