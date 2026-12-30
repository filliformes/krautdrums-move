/* kd_phase90.h: the MXR Phase 90 (1974 "script" version, "block" version as an option), the `Phaser` knob.  Filliformes, MIT.
 *
 * Two pedals, left and right, fed by one mono signal. Each has four all-pass stages: a 47 nF capacitor against a JFET whose
 * gate voltage moves the notches in a straight line in hertz, and whose curve bends with the signal. Recipe, sources and
 * acceptance numbers: docs/circuits/phase90.md (sections 5 and 6). Reference: tools/circuits/phase90_sim.py.
 * float32, 44100 Hz only. No allocation, no iteration, one exp2f per block and no libm per sample. The host flushes denormals.
 *
 * Per sample: only what carries the signal. The conductance of the JFETs cannot be held: for 2 samples the error is already
 * 28 dB under the sound. The gate voltages could at 0.6 Hz (8 samples: 82 dB) but not at 10 Hz (65 dB); their ramp is one addition.
 * Cost for the pair, x86: 14 ns per sample (block version 22), 0.1 with the knob at 0.
 */
#ifndef KD_PHASE90_H
#define KD_PHASE90_H
#include <math.h>
#include <stdint.h>
#include <string.h>

/* test hooks of tools/circuits/phase90_check.py: leave them alone elsewhere */
#ifndef KD_PH_WET
#define KD_PH_WET 0.485f                                       /* not 0.5: 5 % resistors, notches 36 dB deep */
#endif
#ifndef KD_PH_HI
#define KD_PH_HI  0.0047302f                                   /* C1 with 480k, 33.2 Hz */
#define KD_PH_HO  0.0032200f                                   /* C9 with R29, 22.6 Hz */
#endif
#define KD_PH_KF  0.45454545f                                  /* block version: R15 22k against 10k */
#define KD_PH_INLINE static inline __attribute__((always_inline))

typedef float   kd_ph_v4 __attribute__((vector_size(16)));     /* {left, right} of one stage, {left, right} of the next */
typedef int32_t kd_ph_i4 __attribute__((vector_size(16)));
#ifdef __clang__                                               /* Macs: clang has no __builtin_shuffle */
#define KD_PH_MIX(a, b, i, j, k, l) __builtin_shufflevector(a, b, i, j, k, l)
#else
#define KD_PH_MIX(a, b, i, j, k, l) __builtin_shuffle(a, b, (kd_ph_i4){i, j, k, l})
#endif

typedef struct {
    kd_ph_v4 x[2], z[2], ho;                                   /* JFET voltages, capacitors, output high-pass: volts */
    kd_ph_v4 vo, tvo;                                          /* gate above pinch-off, now and at the end of the block */
    float hi;                                                  /* input high-pass: the same signal for both pedals */
    float w, tw, kf, tkf;                                      /* mix and feedback, now and wanted */
    float rate, pl, pr, gl, gr; int apart;                     /* LFOs: hertz, phases, C10; 1 = two speeds */
    int   wake;                                                /* samples run since the knob left 0 */
} kd_phase90_t;

#define KD_PH_WAKE 1323                                        /* 30 ms: the two high-passes settle unheard before the mix opens */

/* charge on C7 over one period, 0 to 1: up along one exponential arc, down along another, 51 % and 49 % of the time */
KD_PH_INLINE float kd_ph_wave(float p) {
    int up = p < 0.51f; float q = up ? p * (1.0f / 0.51f) : (p - 0.51f) * (1.0f / 0.49f), y = q * (1.252f - 0.252f * q); return up ? y : 1.0f - y;
}
KD_PH_INLINE float kd_ph_wrap(float p) { return p - (float)(int)p; }
KD_PH_INLINE kd_ph_v4 kd_ph_pair(float l, float r) { return (kd_ph_v4){l, r, l, r}; }
KD_PH_INLINE kd_ph_v4 kd_ph_lo(kd_ph_v4 a) { return KD_PH_MIX(a, a, 0, 1, 0, 1); }
KD_PH_INLINE kd_ph_v4 kd_ph_hi(kd_ph_v4 a) { return KD_PH_MIX(a, a, 2, 3, 2, 3); }
KD_PH_INLINE kd_ph_v4 kd_ph_join(kd_ph_v4 a, kd_ph_v4 b) { return KD_PH_MIX(a, b, 0, 1, 4, 5); }
KD_PH_INLINE kd_ph_v4 kd_ph_min(kd_ph_v4 a, kd_ph_v4 b) { kd_ph_i4 m = a < b; return (kd_ph_v4)(((kd_ph_i4)a & m) | ((kd_ph_i4)b & ~m)); }

static void kd_phase90_init(kd_phase90_t *a, float fs) {
    (void)fs; memset(a, 0, sizeof *a); a->rate = 0.05f; a->pr = 0.25f; a->gl = kd_ph_wave(a->pl); a->gr = kd_ph_wave(a->pr);
    a->vo = a->tvo = kd_ph_pair(0.030f + 0.306f * a->gl, 0.030f + 0.306f * a->gr);
}

/* once per block. knob 0..1 = the mix (0 = bypass, 1 = the pedal) and, when speed_hz <= 0, the speed, 0.05 to 0.6 Hz.
 * block_logo: with the feedback resistor. stereo_free: the right pedal runs 5 % faster, with its own phase.
 * snap: mix and version jump to their place. Else they take up to 20 ms, after 30 ms of settling when the knob leaves 0 */
static void kd_phase90_set(kd_phase90_t *a, float knob, float speed_hz, int block_logo, int stereo_free, int snap) {
    float k = knob > 0.0f ? (knob < 1.0f ? knob : 1.0f) : 0.0f;
    a->tw = k; a->tkf = block_logo ? KD_PH_KF : 0.0f; a->apart = stereo_free != 0;
    a->rate = speed_hz > 0.0f ? (speed_hz < 10.0f ? speed_hz : 10.0f) : 0.05f * exp2f(3.5849625f * k);
    if (snap) { a->w = a->tw; a->kf = a->tkf; a->wake = KD_PH_WAKE; }
}

/* the two LFOs, n samples further: where the gates must be at the end of the block. Runs with the knob at 0 too (a few ns per block) */
static void kd_phase90_lfo(kd_phase90_t *a, int n) {
    float d = a->rate * (float)n * (1.0f / 44100.0f), t = (float)n * (1.0f / (44100.0f * 0.0374f)), c = t * (1.0f - t * (0.5f - t * (1.0f / 6.0f)));      /* 1 - e^-t */
    a->pl = kd_ph_wrap(a->pl + d); a->pr = kd_ph_wrap(a->apart ? a->pr + 1.05f * d : a->pl + 0.25f);
    a->gl += c * (kd_ph_wave(a->pl) - a->gl); a->gr += c * (kd_ph_wave(a->pr) - a->gr);
    a->tvo = kd_ph_pair(0.030f + 0.306f * a->gl, 0.030f + 0.306f * a->gr);
}

/* the four stages, both pedals. Each is out = p in + q, with one Newton step from its last sample inside p and q: all eight
 * divisions side by side, then the signal walks through. kf = feedback from stage 4 to stage 2, solved without delay */
KD_PH_INLINE kd_ph_v4 kd_ph_stages(kd_ph_v4 *x, kd_ph_v4 *z, float u, kd_ph_v4 vo, float kf, int block) {
    const float KN = 0.260530f, G = 1.0100514f;                /* JFET 1.08 mA/V^2 and 24k against 47 nF */
    kd_ph_v4 m0 = kd_ph_min(x[0], vo), m1 = kd_ph_min(x[1], vo), d0 = vo - m0, d1 = vo - m1;
    kd_ph_v4 a0 = 1.0f / (G + KN * d0), a1 = 1.0f / (G + KN * d1);
    kd_ph_v4 b0 = x[0] + a0 * (z[0] - G * x[0] - 0.5f * KN * m0 * (vo + d0)), b1 = x[1] + a1 * (z[1] - G * x[1] - 0.5f * KN * m1 * (vo + d1));
    kd_ph_v4 p0 = 2.0f * a0 - 1.0f, p1 = 2.0f * a1 - 1.0f, q0 = 2.0f * b0, q1 = 2.0f * b1;
    kd_ph_v4 in = {u, u, u, u}, i1 = kd_ph_lo(p0 * in + q0), i2, i3, i4;
    if (block) {
        kd_ph_v4 p2 = kd_ph_lo(p1), p3 = kd_ph_hi(p1), g = {kf, kf, kf, kf}, e = 2.0f + g;
        i2 = (kd_ph_hi((e * a0 - 1.0f) * i1 + e * b0) - g * (p3 * kd_ph_lo(q1) + kd_ph_hi(q1))) / (1.0f + g * p2 * p3);
    } else i2 = kd_ph_hi(p0 * i1 + q0);
    i3 = kd_ph_lo(p1 * i2 + q1); i4 = kd_ph_hi(p1 * i3 + q1);
    in = kd_ph_join(in, i1); x[0] = a0 * in + b0; z[0] = 2.0f * (x[0] - in) - z[0];
    in = kd_ph_join(i2, i3); x[1] = a1 * in + b1; z[1] = 2.0f * (x[1] - in) - z[1];
    return i4;
}

KD_PH_INLINE void kd_ph_run(kd_phase90_t *a, const float *in, float *l, float *r, int n, float dw, float dkf, int block) {
    kd_ph_v4 x[2] = {a->x[0], a->x[1]}, z[2] = {a->z[0], a->z[1]}, ho = a->ho, vo = a->vo, dvo = (a->tvo - vo) * (1.0f / (float)n);
    float hi = a->hi, w = a->w, kf = a->kf;
    for (int i = 0; i < n; i++) {
        float s = in[i], u = 0.10f * s;                        /* 1.0 = 0.1 V, a guitar */
        hi += KD_PH_HI * (u - hi); u -= hi; vo += dvo; w += dw; kf += dkf;
        kd_ph_v4 y = 0.5f * u + KD_PH_WET * kd_ph_stages(x, z, u, vo, kf, block);
        ho += KD_PH_HO * (y - ho); y = s + w * (10.0f * (y - ho) - s);
        l[i] = y[0]; r[i] = y[1];
    }
    a->x[0] = x[0]; a->x[1] = x[1]; a->z[0] = z[0]; a->z[1] = z[1]; a->ho = ho; a->hi = hi;
}

KD_PH_INLINE void kd_ph_empty(kd_phase90_t *a) { memset(a->x, 0, sizeof a->x); memset(a->z, 0, sizeof a->z); memset(&a->ho, 0, sizeof a->ho); a->hi = 0.0f; }

/* the sound, n samples, from the gate voltages of now to those wanted. l or r may be the input itself */
static void kd_phase90_audio(kd_phase90_t *a, const float *x, float *l, float *r, int n) {
    if (a->w == 0.0f && a->tw == 0.0f) {                       /* bypass: a copy, and the capacitors are empty */
        if (l != x) memcpy(l, x, (size_t)n * sizeof *x);
        if (r != x) memcpy(r, x, (size_t)n * sizeof *x);
        a->vo = a->tvo; a->kf = a->tkf; a->wake = 0; kd_ph_empty(a); return;
    }
    float m = (float)n * (1.0f / 882.0f), dw = a->tw - a->w, dk = a->tkf - a->kf;      /* 0 to 1 in 20 ms at the fastest */
    dw = dw > m ? m : dw < -m ? -m : dw; dk = dk > m ? m : dk < -m ? -m : dk;
    if (a->wake < KD_PH_WAKE) { a->wake += n; dw = 0.0f; }
    if (a->kf == 0.0f && dk == 0.0f) kd_ph_run(a, x, l, r, n, dw / (float)n, 0.0f, 0); else kd_ph_run(a, x, l, r, n, dw / (float)n, dk / (float)n, 1);
    a->vo = a->tvo; a->w = dw == a->tw - a->w ? a->tw : a->w + dw; a->kf = dk == a->tkf - a->kf ? a->tkf : a->kf + dk;
    /* a fault at the input (not a number, or beyond 1000 V) would stay in the capacitors for ever. Compared as integers: -ffast-math removes the other test */
    const kd_ph_i4 abs = {0x7fffffff, 0x7fffffff, 0x7fffffff, 0x7fffffff}, top = {0x447a0000, 0x447a0000, 0x447a0000, 0x447a0000};
    kd_ph_v4 h = {a->hi, a->hi, a->hi, a->hi}; kd_ph_i4 bad = (((kd_ph_i4)a->z[0] & abs) > top) | (((kd_ph_i4)a->z[1] & abs) > top) | (((kd_ph_i4)a->ho & abs) > top) | (((kd_ph_i4)h & abs) > top);
    if (bad[0] | bad[1] | bad[2] | bad[3]) { memset(l, 0, (size_t)n * sizeof *l); memset(r, 0, (size_t)n * sizeof *r); kd_ph_empty(a); }
}

/* n up to 128 */
static void kd_phase90_process(kd_phase90_t *a, const float *x, float *l, float *r, int n) {
    if (n <= 0) return;
    kd_phase90_lfo(a, n); kd_phase90_audio(a, x, l, r, n);
}
#endif
