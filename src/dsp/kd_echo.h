/* kd_echo.h: what the three tape echoes share (kd_ep3.h, kd_echorec.h, kd_re201.h).  Filliformes, MIT.
 *
 * - the deck: tape memory, and a ring of tape positions. The tape position is noted every 64 samples; a head finds the
 *   moment its mark was recorded by looking its own position up. Wobble, a moving record head, a motor that changes speed
 *   and the comb that the distance between two heads makes all come out of that one lookup. Recording erases: nothing
 *   older than the ring, and nothing from before init, can be heard, so the memory need not be cleared first;
 * - the magnetisation curve at 88.2 kHz, tanh with antiderivative anti-aliasing (EP-3, Echorec);
 * - filter sections, designed from the corner frequencies of the documents at init.
 * Recipes: docs/circuits/ep3.md section 5, echorec.md section 4, re201.md section 6.
 * Mono, float32 (double for positions and the integral of the curve), 44100 Hz only. No allocation. libm at most once per
 * 64 samples. The host flushes denormals.
 */
#ifndef KD_ECHO_H
#define KD_ECHO_H
#include "kd_tape.h"                     /* kd_tape_ap3, kd_tape_rsqrt, KD_TAPE_INLINE */

#define KD_ECHO_FS     44100.0
#define KD_ECHO_PI     3.14159265358979323846
#define KD_ECHO_STEP   64                /* samples between two notes of the tape position */
#define KD_ECHO_QN     4096              /* notes kept: 262144 samples, more than any ring */
#define KD_ECHO_HEADS  4
#define KD_ECHO_FADE   (20*KD_ECHO_STEP) /* 29 ms: two readers crossfade when a new time lands at once */
#define KD_ECHO_PIECE  8192              /* floats cleared by one call of kd_deck_clear */
#define KD_ECHO_TMIN   0.010f
#define KD_ECHO_TMAX   4.09f
#define KD_ECHO_CENT   5.7762e-4         /* one cent, as a change of speed */

/* ---------------- filter sections; design in double, not for the sample loop ---------------- */

typedef struct { double b0, b1, b2, a1, a2; } kd_sec_t;

static inline double kd_tn(double f) { double m = 0.499*KD_ECHO_FS; return tan(KD_ECHO_PI*(f < m ? f : m)/KD_ECHO_FS); }
static inline kd_sec_t kd_sec_hp(double f) { double k = kd_tn(f), n = 1.0/(1.0 + k); kd_sec_t s = {n, -n, 0.0, (k - 1.0)*n, 0.0}; return s; }
static inline kd_sec_t kd_sec_lp(double f) { double k = kd_tn(f), n = 1.0/(1.0 + k); kd_sec_t s = {k*n, k*n, 0.0, (k - 1.0)*n, 0.0}; return s; }
/* one zero, one pole, gain 1 at 0 Hz */
static inline kd_sec_t kd_sec_sh(double z, double p) {
    double a = kd_tn(z), b = kd_tn(p), g = b/a, n = 1.0/(1.0 + b);
    kd_sec_t s = {g*(1.0 + a)*n, g*(a - 1.0)*n, 0.0, (b - 1.0)*n, 0.0}; return s;
}
/* pair of zeros over pair of poles */
static inline kd_sec_t kd_sec_pz(double zf, double zq, double pf, double pq) {
    double n = kd_tn(zf), m = kd_tn(pf), d = 1.0/(1.0 + m/pq + m*m);
    kd_sec_t s = {(1.0 + n/zq + n*n)*d, 2.0*(n*n - 1.0)*d, (1.0 - n/zq + n*n)*d, 2.0*(m*m - 1.0)*d, (1.0 - m/pq + m*m)*d}; return s;
}
/* two first-order sections in one */
static inline kd_sec_t kd_sec_mul(kd_sec_t p, kd_sec_t q) {
    kd_sec_t s = {p.b0*q.b0, p.b0*q.b1 + p.b1*q.b0, p.b1*q.b1, p.a1 + q.a1, p.a1*q.a1}; return s;
}
static inline double kd_sec_1k(kd_sec_t s) {                   /* gain at 1 kHz */
    double w = 2.0*KD_ECHO_PI*1000.0/KD_ECHO_FS, c = cos(w), d = sin(w), c2 = cos(2.0*w), d2 = sin(2.0*w);
    double nr = s.b0 + s.b1*c + s.b2*c2, ni = s.b1*d + s.b2*d2, dr = 1.0 + s.a1*c + s.a2*c2, di = s.a1*d + s.a2*d2;
    return sqrt((nr*nr + ni*ni)/(dr*dr + di*di));
}
static inline float kd_opg(double f) { double k = kd_tn(f); return (float)(k/(1.0 + k)); }      /* coefficient of kd_op_lp */

typedef struct { float b0, b1, b2, a1, a2, z1, z2; } kd_bq_t;
static inline void kd_bq_put(kd_bq_t *q, kd_sec_t s, double g) {      /* coefficients only: the state stays */
    q->b0 = (float)(g*s.b0); q->b1 = (float)(g*s.b1); q->b2 = (float)(g*s.b2); q->a1 = (float)s.a1; q->a2 = (float)s.a2;
}
KD_TAPE_INLINE float kd_bq(kd_bq_t *q, float x) {
    float y = q->b0*x + q->z1; q->z1 = q->b1*x - q->a1*y + q->z2; q->z2 = q->b2*x - q->a2*y; return y;
}
KD_TAPE_INLINE float kd_bq1(kd_bq_t *q, float x) { float y = q->b0*x + q->z1; q->z1 = q->b1*x - q->a1*y; return y; }      /* first order */

/* one-pole low-pass, trapezoidal: its corner may move. The high-pass is the input minus this */
typedef struct { float g, s; } kd_op_t;
KD_TAPE_INLINE float kd_op_lp(kd_op_t *o, float x) { float v = o->g*(x - o->s), y = v + o->s; o->s = y + v; return y; }
KD_TAPE_INLINE float kd_op_hp(kd_op_t *o, float x) { return x - kd_op_lp(o, x); }

/* resonant high-pass near 30 Hz, state-variable: a direct form is noisy there in float32 */
typedef struct { float g, gk, a, s1, s2; } kd_hp2_t;
static inline void kd_hp2_put(kd_hp2_t *h, double f, double q) { double g = kd_tn(f); h->g = (float)g; h->gk = (float)(g + 1.0/q); h->a = (float)(1.0/(1.0 + g*(g + 1.0/q))); }
KD_TAPE_INLINE float kd_hp2(kd_hp2_t *h, float x) {
    float y = (x - h->gk*h->s1 - h->s2)*h->a, v = h->g*y, b = v + h->s1;
    h->s1 = b + v; h->s2 += 2.0f*h->g*b; return y;
}

/* true for NaN and infinity, also under -ffast-math */
KD_TAPE_INLINE int kd_bad(float x) { union { float f; uint32_t i; } u; u.f = x; return (u.i & 0x7f800000u) == 0x7f800000u; }
KD_TAPE_INLINE float kd_clip(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
KD_TAPE_INLINE float kd_rnd(uint32_t *s) { *s = *s*1664525u + 1013904223u; return (float)(int32_t)*s*4.656612873e-10f; }      /* white, -1 to 1 */

/* ---------------- magnetisation: tanh, 2x, first-order antiderivative anti-aliasing ---------------- */

typedef struct { float b, xm, lo, hi, tlo, thi; } kd_magcfg_t;   /* second-order bend; input limit before the bend folds back; ends of the curve, and tanh there */
typedef struct {
    float ua[4], ub[4], da[4], db[4], h;                         /* half-band filters, up and down */
    float s, u1; double F1;                                      /* 30 Hz bias servo (the coupling capacitors), last point and its integral */
} kd_mag_t;

/* ln cosh from 0 to 8, step 1/32, as cubics. Every init writes the same numbers */
static double kd_mag_tab[257][4];
static inline void kd_mag_table(void) {
    const double h = 1.0/32.0;
    if (kd_mag_tab[256][1] != 0.0) return;
    for (int i = 0; i <= 256; i++) {
        double x = i*h, f0 = log(cosh(x)), f1 = log(cosh(x + h)), t0 = tanh(x)*h, t1 = tanh(x + h)*h;
        kd_mag_tab[i][0] = f0; kd_mag_tab[i][2] = 3.0*(f1 - f0) - 2.0*t0 - t1; kd_mag_tab[i][3] = 2.0*(f0 - f1) + t0 + t1; kd_mag_tab[i][1] = t0;
    }
}
/* The servo keeps the curve centred when it clips one side more than the other. For small signals it is one more high-pass
 * at 30 Hz, which the documents' filter tables do not count (their own numpy models lose 1.3 dB at 50 Hz against the circuit by
 * it). So each machine divides it out of the bass corner f of its record amplifier: (s + 30)/(s + f) instead of s/(s + f) */
#define KD_ECHO_SERVO 0.002134856f                               /* 1 - exp(-2 pi 30/88200) */
#define KD_ECHO_SERVO_HZ 30.0
static inline kd_sec_t kd_sec_bass(double f) { kd_sec_t s = kd_sec_sh(KD_ECHO_SERVO_HZ, f); double g = kd_tn(KD_ECHO_SERVO_HZ)/kd_tn(f); s.b0 *= g; s.b1 *= g; return s; }

KD_TAPE_INLINE float kd_mag_curve(kd_mag_t *q, const kd_magcfg_t *m, float x) {
    x = kd_clip(x, -m->xm, m->xm);
    float u = x + m->b*x*x - q->s, c = kd_clip(u, m->lo, m->hi), y;
    q->s += KD_ECHO_SERVO*c;
    float a = fabsf(c)*32.0f; int i = (int)a; double t = (double)a - i, over = (double)u - c; const double *p = kd_mag_tab[i];
    double F = p[0] + t*(p[1] + t*(p[2] + t*p[3])) + over*(over > 0.0 ? m->thi : m->tlo), d = (double)u - q->u1;
    if (d > 1e-2 || d < -1e-2) y = (float)((F - q->F1)/d);
    else {
        c = kd_clip(0.5f*(u + q->u1), m->lo, m->hi); a = fabsf(c)*32.0f; i = (int)a; p = kd_mag_tab[i]; t = (double)a - i;
        y = (float)(32.0*(p[1] + t*(2.0*p[2] + 3.0*t*p[3]))); if (c < 0.0f) y = -y;
    }
    q->u1 = u; q->F1 = F; return y;
}
/* head current / I0 -> magnetisation, never beyond +-1. Latency 3 samples */
KD_TAPE_INLINE float kd_mag(kd_mag_t *q, const kd_magcfg_t *m, float x) {
    float a = kd_tape_ap3(0.0628249251f, 0.4243985502f, 0.7818857566f, q->ua, x);
    float b = kd_tape_ap3(0.2238163974f, 0.6165594354f, 0.9274844554f, q->ub, x);
    a = kd_mag_curve(q, m, a); b = kd_mag_curve(q, m, b);
    float y = 0.5f*(kd_tape_ap3(0.0628249251f, 0.4243985502f, 0.7818857566f, q->da, a) + q->h);
    q->h = kd_tape_ap3(0.2238163974f, 0.6165594354f, 0.9274844554f, q->db, b);
    return y;
}

/* ---------------- the deck ---------------- */

typedef struct { int64_t j; double r, r1; double old; } kd_head_t;     /* note under the head; moment read at the start and end of this step; reader that fades out */
typedef struct {
    float *ring; int len;                /* caller's memory; the last 3 floats repeat the first 3 */
    int64_t count, k;                    /* samples recorded since init; notes since init, count/64 */
    int phase, fade;                     /* place inside the step; samples of crossfade left */
    double pos;                          /* tape run so far, in the machine's own unit */
    double q[KD_ECHO_QN];                /* q[k]: tape position at which the mark of note k passes the head */
    kd_head_t h[KD_ECHO_HEADS];
    uint32_t rng;
} kd_deck_t;

/* clears its own struct only, never the ring. ring_len: 180400 + 2048 floats for the full 4.09 s, 32768 at the least */
static inline void kd_deck_init(kd_deck_t *d, float *ring, int ring_len) {
    memset(d, 0, sizeof *d);
    d->ring = ring; d->len = (ring_len < KD_ECHO_QN*KD_ECHO_STEP - 1024 ? ring_len : KD_ECHO_QN*KD_ECHO_STEP - 1024) - 3; d->rng = 0x6b647265u;
}
/* longest delay in seconds the memory holds, with a margin for wobble */
static inline float kd_deck_tmax(const kd_deck_t *d) { float t = (float)((d->len - 2048)/KD_ECHO_FS); return t < KD_ECHO_TMAX ? t : KD_ECHO_TMAX; }
static inline float kd_deck_time(const kd_deck_t *d, float s) { return kd_clip(s, KD_ECHO_TMIN, kd_deck_tmax(d)); }
/* optional: wipes the ring, KD_ECHO_PIECE floats per call. position in, next position out, -1 when done */
static inline int kd_deck_clear(kd_deck_t *d, int pos) {
    int end = d->len + 3, n = end - pos;
    if (pos < 0 || n <= 0) return -1;
    if (n > KD_ECHO_PIECE) n = KD_ECHO_PIECE;
    memset(d->ring + pos, 0, (size_t)n*sizeof(float));
    return pos + n < end ? pos + n : -1;
}

/* the moment (in samples since init) at which the mark at tape position x was recorded */
static inline double kd_deck_find(const kd_deck_t *d, int64_t *jj, double x) {
    const int M = KD_ECHO_QN - 1; int64_t j = *jj, lo = d->k - KD_ECHO_QN + 2, hi = d->k - 1;
    if (j < lo) j = lo;
    if (j > hi) j = hi;
    while (j < hi && d->q[(j + 1) & M] <= x) j++;
    while (j > lo && d->q[j & M] > x) j--;
    *jj = j;
    double a = d->q[j & M], b = d->q[(j + 1) & M];
    return ((double)j + (x - a)/(b - a))*KD_ECHO_STEP;
}
/* a new time at once: as if the machine had always run with this advance per step and this record head lead. Call
 * kd_deck_put for each head after it. What was playing fades out at its old delay */
static inline void kd_deck_land(kd_deck_t *d, double adv, double lead) {
    for (int i = 0; i < KD_ECHO_HEADS; i++) d->h[i].old = d->h[i].r1;
    d->fade = d->count > 0 ? KD_ECHO_FADE : 0;
    for (int i = 0; i < KD_ECHO_QN; i++) d->q[(d->k - i) & (KD_ECHO_QN - 1)] = d->pos + lead - adv*i;
}
static inline void kd_deck_put(kd_deck_t *d, int h, double back, double adv, double lead) {
    double r = ((double)d->k - (back + lead)/adv)*KD_ECHO_STEP;
    d->h[h].r1 = r; d->h[h].j = (int64_t)floor(r/KD_ECHO_STEP);
}
/* one step of the transport: the tape runs on by adv, the record head stands `lead` before the first position */
static inline void kd_deck_push(kd_deck_t *d, double adv, double lead) { d->pos += adv; d->k++; d->q[d->k & (KD_ECHO_QN - 1)] = d->pos + lead; }
/* where head h will be at the end of this step. It may wait, never run backwards: that could only happen to a far head that
 * was just switched off while the distances stretch for a nearer one */
static inline void kd_deck_aim(kd_deck_t *d, int h, double back) {
    kd_head_t *q = &d->h[h]; double r = kd_deck_find(d, &q->j, d->pos - back); q->r = q->r1;
    if (r < q->r) r = q->r;
    if (r > q->r + 64.0*KD_ECHO_STEP) q->r = r - 64.0*KD_ECHO_STEP;
    q->r1 = r;
}

/* stretched head distances, for times beyond the motor's stops (re201.md section 6): the read speed stays positive */
static inline double kd_deck_stretch(double m, double mt, double adv, double dist, double tau) {
    double lim = 0.5*adv/dist, x = (mt - m)*(KD_ECHO_STEP/KD_ECHO_FS)/tau;
    return m + (x > lim ? lim : (x < -lim ? -lim : x));
}

/* a head, reading: cubic Hermite, four points */
typedef struct { const float *ring; int len, base; double p, step, pmin; } kd_read_t;
static inline kd_read_t kd_read_open(const kd_deck_t *d, double r, double step) {
    int64_t f = (int64_t)floor(r), b = (f - 1) % d->len;
    kd_read_t q; q.ring = d->ring; q.len = d->len; q.base = (int)(b < 0 ? b + d->len : b);
    q.p = r - (double)f; q.step = step; q.pmin = 1.0 - (double)f;         /* before pmin the tape is blank */
    return q;
}
static inline kd_read_t kd_read_new(const kd_deck_t *d, int h) { double s = (d->h[h].r1 - d->h[h].r)*(1.0/KD_ECHO_STEP); return kd_read_open(d, d->h[h].r + s*d->phase, s); }
static inline kd_read_t kd_read_old(const kd_deck_t *d, int h) { return kd_read_open(d, d->h[h].old + (KD_ECHO_FADE - d->fade), 1.0); }
KD_TAPE_INLINE float kd_read(kd_read_t *q) {
    int i = (int)q->p, x = q->base + i; float t = (float)(q->p - i);
    int blank = q->p < q->pmin; q->p += q->step;
    if (blank) return 0.0f;
    if (x >= q->len) x -= q->len;
    const float *y = q->ring + x; float a = y[0], b = y[1], c = y[2], e = y[3];
    return b + 0.5f*t*(c - a + t*(2.0f*a - 5.0f*b + 4.0f*c - e + t*(3.0f*(b - c) + e - a)));
}
KD_TAPE_INLINE int kd_write(float *ring, int len, int w, float y) {       /* returns the next place */
    ring[w] = y; if (w < 3) ring[len + w] = y;
    return ++w == len ? 0 : w;
}
/* the curve and the tape, for one step: head current in, magnetisation on the ring. Works because every head stands more than
 * KD_ECHO_STEP + 3 samples away (2.5 ms at the very least) */
KD_TAPE_INLINE void kd_deck_record(kd_deck_t *d, kd_mag_t *mag, const kd_magcfg_t *cfg, const float *x, int m) {
    kd_mag_t q = *mag; float *const ring = d->ring; const int len = d->len; int w = (int)(d->count % len);
    for (int i = 0; i < m; i++) w = kd_write(ring, len, w, kd_mag(&q, cfg, x[i]));
    *mag = q;
}
/* after m samples */
static inline void kd_deck_done(kd_deck_t *d, int m) { d->count += m; d->phase = (d->phase + m) & (KD_ECHO_STEP - 1); d->fade = d->fade > m ? d->fade - m : 0; }

/* per-step smoothing coefficient for a time constant */
static inline float kd_tau(double s) { return (float)(1.0 - exp(-KD_ECHO_STEP/(s*KD_ECHO_FS))); }

#endif
