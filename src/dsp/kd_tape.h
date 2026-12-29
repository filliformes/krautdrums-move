/* kd_tape.h: a tape recorder, as record EQ, magnetisation curve and playback EQ.  Filliformes, MIT.
 *
 * The core is shared by the Studer A80 `Tape` stage (below) and by the delay machines; each machine has one constant
 * set. Recipe, sources and acceptance numbers: docs/circuits/a80.md. Reference: tools/circuits/a80_sim.py.
 * Mono, float32, 44100 Hz only (every coefficient is computed for that rate). No allocation. The only libm call is
 * one powf per block in kd_a80_set(). The host flushes denormals.
 * Delay of the core: 3 samples. Never crossfade it with the dry signal: that would comb.
 */
#ifndef KD_TAPE_H
#define KD_TAPE_H
#include <math.h>
#include <stdint.h>
#include <string.h>

#define KD_TAPE_INLINE static inline __attribute__((always_inline))

/* magnetisation curve: c (1 + A3 c^2 + A5 c^4 + A7 c^6), odd only, slope 0 at |c| = 1, top YM */
#define KD_TAPE_A3   (-0.27496374f)
#define KD_TAPE_A5   (-0.27002317f)
#define KD_TAPE_A7   (0.16785815f)
#define KD_TAPE_KA   (-0.06874093f)          /* A3/4 */
#define KD_TAPE_KB   (-0.04500386f)          /* A5/6 */
#define KD_TAPE_KC   (0.02098227f)           /* A7/8 */
#define KD_TAPE_YM   (0.62287124f)
#define KD_TAPE_X0   (7.8439f)               /* curve unit, in peaks of a 320 nWb/m sine */
#define KD_TAPE_ENV  (0.04433847f)           /* self-erasure: 0.5 ms mean square */

typedef struct {
    float x0;                    /* drive into the curve against the A80 reference: gi is multiplied, go divided */
    float e0, e1, ea;            /* record emphasis E: b0, b1, a1 */
    float d0, d1, da;            /* its inverse (and the inverse of the ADAA droop): b0, b1, a1 */
    float e1k;                   /* gain of E at 1 kHz: levels are set at 1 kHz */
    float k_e;                   /* self-erasure by strong treble, 0 = none */
    float tc;                    /* one-pole coefficient at the corner of E, used only when k_e > 0 */
    /* playback head, outside the core: resonant high-pass, then a bell (state-variable: g, g + k, 1/(1 + g(g + k))) */
    float hp_g, hp_gk, hp_a, pk_g, pk_gk, pk_a, pk_m;
} kd_tapecfg_t;

/* Studer A80, 38 cm/s, CCIR 35 us: the `Tape` stage */
static const kd_tapecfg_t KD_TAPE_A80_38 = {
    1.0f,  2.129422f, -0.964999f, 0.164423f,  0.519000f, 0.019887f, -0.461113f,  1.0165f,  0.0f, 0.0f,
    0.001823693f, 0.927749619f, 0.998310927f,  0.004502268f, 0.744204020f, 0.996660583f, 0.060236836f };
/* the same at NAB equalisation. NAB also lifts the bass (3180 us) before the tape and cuts it after: not in here */
static const kd_tapecfg_t KD_TAPE_A80_38_NAB = {
    1.0f,  1.687671f, -0.516567f, 0.171104f,  0.655241f, 0.023810f, -0.320948f,  1.0077f,  0.0f, 0.0f,
    0.001823693f, 0.927749619f, 0.998310927f,  0.004502268f, 0.744204020f, 0.996660583f, 0.060236836f };
/* Studer A80 at 76 cm/s: bump at HP 72.9 Hz Q 0.66, bell 36.3 Hz Q 0.595 +8.66 dB */
static const kd_tapecfg_t KD_TAPE_A80_76 = {
    1.0f,  1.437141f, -0.259116f, 0.178026f,  0.769944f, 0.022972f, -0.207083f,  1.0040f,  0.0f, 0.0f,
    0.005193292f, 1.520344838f, 0.992166258f,  0.002585943f, 1.023485544f, 0.997360312f, 1.745933955f };
/* 19 cm/s NAB, tape 468: X0 2.9 dB lower, self-erasure (corner 3895 Hz, half the 38 cm/s zero). Bump: the machine's own */
static const kd_tapecfg_t KD_TAPE_19_NAB = {
    1.40f,  2.641139f, -1.480791f, 0.160348f,  0.418302f, 0.016066f, -0.565633f,  1.0303f,  0.024f, 0.42589523f,
    0.0f, 0.0f, 0.0f,  0.0f, 0.0f, 0.0f, 0.0f };

typedef struct {
    const kd_tapecfg_t *cfg;
    float ex, ey;                              /* record EQ memory */
    float za[4], zb[4], ya[4], yb[4];          /* half-band allpasses: up to 88.2 kHz, and back down */
    float w1;                                  /* last sample on the tape */
    float dx, dy;                              /* playback EQ memory */
    float env, lp;                             /* self-erasure: treble power, low band */
    float ix0;                                 /* 1 / cfg->x0 */
} kd_tapecore_t;

static inline void kd_tapecore_init(kd_tapecore_t *c, const kd_tapecfg_t *cfg) {
    memset(c, 0, sizeof *c);
    c->cfg = cfg;
    c->ix0 = 1.0f / cfg->x0;
}

/* half of a half-band filter: three first-order allpasses in a row */
KD_TAPE_INLINE float kd_tape_ap3(float c0, float c1, float c2, float z[4], float v) {
    float y0 = c0 * (v  - z[1]) + z[0]; z[0] = v;
    float y1 = c1 * (y0 - z[2]) + z[1]; z[1] = y0;
    float y2 = c2 * (y1 - z[3]) + z[2]; z[2] = y1;
    z[3] = y2;
    return y2;
}

/* the tape itself: mean of the curve on the way from u to v (first-order antiderivative anti-aliasing).
 * The only division is taken when the tape is driven beyond saturation. */
KD_TAPE_INLINE float kd_tape_dd(float u, float v) {
    float cu = u > 1.0f ? 1.0f : (u < -1.0f ? -1.0f : u);
    float cv = v > 1.0f ? 1.0f : (v < -1.0f ? -1.0f : v);
    float s = cu + cv, p = cu * cu, q = cv * cv, r = p + q, t = p * q, r2 = r * r;
    float y = s * (0.5f + KD_TAPE_KA * r + KD_TAPE_KB * (r2 - t) + KD_TAPE_KC * r * (r2 - 2.0f * t));
    if (cu == u && cv == v) return y;
    float d = v - u;
    if (fabsf(d) < 1e-3f) {
        float m = 0.5f * (u + v);
        m = m > 1.0f ? 1.0f : (m < -1.0f ? -1.0f : m);
        float m2 = m * m;
        return m * (1.0f + m2 * (KD_TAPE_A3 + m2 * (KD_TAPE_A5 + m2 * KD_TAPE_A7)));
    }
    return ((cv - cu) * y + KD_TAPE_YM * ((fabsf(v) - fabsf(cv)) - (fabsf(u) - fabsf(cu)))) / d;
}

/* 1/sqrt(t) for t >= 1 without a call or a division, relative error 5e-6 */
KD_TAPE_INLINE float kd_tape_rsqrt(float t) {
    union { float f; uint32_t i; } u; u.f = t; u.i = 0x5f375a86u - (u.i >> 1);
    float h = 0.5f * t;
    u.f *= 1.5f - h * u.f * u.f;
    u.f *= 1.5f - h * u.f * u.f;
    return u.f;
}

/* one sample: record amplifier gi, record EQ, tape at 88.2 kHz, playback EQ, playback amplifier go */
KD_TAPE_INLINE float kd_tapecore_tick(kd_tapecore_t *c, float x, float gi, float go) {
    const kd_tapecfg_t *m = c->cfg;
    x *= gi * m->x0;
    float e = m->e0 * x + m->e1 * c->ex - m->ea * c->ey;
    c->ex = x; c->ey = e;

    float a = kd_tape_ap3(0.0628249251f, 0.4243985502f, 0.7818857566f, c->za, e);     /* two samples, a first */
    float b = kd_tape_ap3(0.2238163974f, 0.6165594354f, 0.9274844554f, c->zb, e);
    float m0 = kd_tape_dd(c->w1, a);
    float m1 = kd_tape_dd(a, b);
    c->w1 = b;
    float y = 0.5f * (kd_tape_ap3(0.0628249251f, 0.4243985502f, 0.7818857566f, c->ya, m1)      /* even branch takes the second */
                    + kd_tape_ap3(0.2238163974f, 0.6165594354f, 0.9274844554f, c->yb, m0));

    float o = m->d0 * y + m->d1 * c->dx - m->da * c->dy;
    c->dx = y; c->dy = o;

    if (m->k_e > 0.0f) {                       /* slow tape: loud treble acts as extra bias and erases itself */
        float h = (e - x) * KD_TAPE_X0;        /* the treble E added */
        c->env += KD_TAPE_ENV * (h * h - c->env);
        c->lp += m->tc * (o - c->lp);
        o = c->lp + (o - c->lp) * kd_tape_rsqrt(1.0f + 2.0f * m->k_e * c->env);
    }
    return o * (go * c->ix0);
}

/* ---------------- Studer A80 VU Mk II: the `Tape` stage ---------------- */

typedef struct {
    kd_tapecore_t core;
    float gi, go;                /* record level pot and playback level pot, now */
    float tgi, tgo;              /* where they are at the end of the next block */
    float s1, s2, p1, p2;        /* head bump: high-pass and bell */
} kd_a80_t;

/* once per block. knob 0..1 = 0..24 dB more level on tape, taken off again at the output. snap: no ramp */
static inline void kd_a80_set(kd_a80_t *a, float knob, int snap) {
    float k = knob < 0.0f ? 0.0f : (knob > 1.0f ? 1.0f : knob);
    a->tgi = 0.127487f / a->core.cfg->e1k * powf(10.0f, 1.2f * k);        /* 1 / (X0 * gain of E at 1 kHz) */
    a->tgo = 1.0f / a->tgi;
    if (snap) { a->gi = a->tgi; a->go = a->tgo; }
}

/* 0 = 38 cm/s, 1 = 76 cm/s: another equalisation and another head bump. The tape itself does not change */
static inline void kd_a80_speed(kd_a80_t *a, int fast) { a->core.cfg = fast ? &KD_TAPE_A80_76 : &KD_TAPE_A80_38; }

/* fs is not used: the stage works at 44100 Hz only */
static inline void kd_a80_init(kd_a80_t *a, float fs) {
    (void)fs;
    memset(a, 0, sizeof *a);
    kd_tapecore_init(&a->core, &KD_TAPE_A80_38);
    kd_a80_set(a, 0.0f, 1);
}

/* in place, n up to 128 */
static inline void kd_a80_process(kd_a80_t *a, float *x, int n) {
    if (n <= 0) return;
    const float step = 1.0f / (float)n;
    const float dgi = (a->tgi - a->gi) * step, dgo = (a->tgo - a->go) * step;
    const kd_tapecfg_t *m = a->core.cfg;
    const float hg = m->hp_g, hgk = m->hp_gk, ha = m->hp_a, pg = m->pk_g, pgk = m->pk_gk, pa = m->pk_a, pm = m->pk_m;
    kd_tapecore_t c = a->core;   /* local copy: the state lives in registers, x cannot alias it */
    float gi = a->gi, go = a->go, s1 = a->s1, s2 = a->s2, p1 = a->p1, p2 = a->p2;

    for (int i = 0; i < n; i++) {
        gi += dgi; go += dgo;
        float o = kd_tapecore_tick(&c, x[i], gi, go);
        /* playback head contour: the bass bump of the pole faces, resonant high-pass ... */
        float h = (o - hgk * s1 - s2) * ha, v = hg * h, bp = v + s1;
        s1 = v + bp; v = hg * bp;
        float lp = v + s2; s2 = v + lp; o = h;
        /* ... then a wide bell */
        h = (o - pgk * p1 - p2) * pa; v = pg * h; bp = v + p1;
        p1 = v + bp; o += pm * bp; v = pg * bp;
        lp = v + p2; p2 = v + lp;
        x[i] = o;
    }
    a->core = c; a->gi = a->tgi; a->go = a->tgo; a->s1 = s1; a->s2 = s2; a->p1 = p1; a->p2 = p2;
}

#endif
