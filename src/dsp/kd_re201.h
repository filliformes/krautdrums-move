/* kd_re201.h: the Roland RE-201 Space Echo (from serial 587250), Delay Type "Space".  Filliformes, MIT.
 *
 * INTENSITY network, record amplifier whose EQ and one-sided cut-off are one stage, the tape at 88.2 kHz, three playback
 * heads, the loss of tape and heads that follows the tape speed, integrator, ECHO pot, output with Bass and Treble. The motor
 * is slow: Delay Time glides as on the machine. Recipe, sources, acceptance numbers: docs/circuits/re201.md (sections 5 to
 * 8). Reference: tools/circuits/re201_sim.py. Proof: tools/circuits/re201_check.py.
 * Inside, volts, mA in Q4, head current in units of the tape curve, tape in metres; module 1.0 = 1.10 V peak at pin 11.
 */
#ifndef KD_RE201_H
#define KD_RE201_H
#include "kd_echo.h"

#define KD_RE201_VREF   1.10f
#define KD_RE201_VMIN   0.140             /* m/s: the motor's stops */
#define KD_RE201_VMAX   0.386
#ifndef KD_RE201_LAT
#define KD_RE201_LAT    2.0               /* samples: the half-band filters (the check sets another value) */
#endif
#define KD_RE201_STOP   0.05f             /* Echo Cancel: under this part of its speed the tape stands */

static const double KD_RE201_DIST[3] = {0.0231, 0.0454, 0.0680};      /* m from the record head */
static const unsigned char KD_RE201_SEL[7] = {7, 4, 2, 1, 6, 3, 5};    /* 1+2+3, 3, 2, 1, 2+3, 1+2, 1+3 */

/* tape and head loss against speed, equal steps of ln v from VMAX to VMIN: b0 n1 n2 a1 a2 d1 */
static const float KD_RE201_LOSS[8][6] = {
    {0.11691f, 0.74412f, -1.49481f, -0.82338f, 0.11303f, -0.92178f}, {0.09452f, 0.65858f, -1.41360f, -0.96972f, 0.20262f, -0.92248f},
    {0.07486f, 0.58426f, -1.31550f, -1.11207f, 0.30114f, -0.91649f}, {0.05906f, 0.50016f, -1.18417f, -1.23595f, 0.39513f, -0.90719f},
    {0.04631f, 0.46791f, -1.09537f, -1.32507f, 0.46544f, -0.90187f}, {0.03636f, 0.39573f, -0.94045f, -1.39282f, 0.52410f, -0.89831f},
    {0.02965f, 0.25384f, -0.65843f, -1.41785f, 0.55681f, -0.89646f}, {0.02488f, 0.02241f, -0.22764f, -1.39035f, 0.55175f, -0.89955f} };
/* BASS, from the middle to 10 in ten steps: zeros Hz, Q; poles Hz, Q. The cut is the inverse. Fitted to the circuit of re201_sim.py from 40 Hz, within 0.4 dB */
static const float KD_RE201_BASS[11][4] = {
    {187.8f, 0.3685f, 187.8f, 0.3685f}, {195.9f, 0.3837f, 180.3f, 0.3535f}, {206.0f, 0.4007f, 174.5f, 0.3396f}, {218.5f, 0.4193f, 169.7f, 0.3261f}, {234.0f, 0.4400f, 166.0f, 0.3127f}, {253.9f, 0.4630f, 163.5f, 0.2989f},
    {280.6f, 0.4884f, 162.7f, 0.2840f}, {319.1f, 0.5155f, 164.4f, 0.2666f}, {381.2f, 0.5398f, 171.5f, 0.2442f}, {507.1f, 0.5393f, 194.1f, 0.2090f}, {548.2f, 0.5324f, 175.4f, 0.2371f} };
/* TREBLE: zero, pole, Hz. Within 0.7 dB */
static const float KD_RE201_TREB[11][2] = {
    {734.5f, 734.5f}, {711.2f, 758.5f}, {704.5f, 803.2f}, {707.8f, 867.1f}, {721.3f, 957.6f}, {745.6f, 1087.3f}, {782.1f, 1279.6f}, {833.3f, 1583.3f}, {903.3f, 2117.7f}, {998.0f, 3271.1f}, {1126.3f, 7385.5f} };

typedef struct {
    float c[6], dc[6], f1, f2, y1, z1, z2; int moving;      /* loss filter: b0 n1 n2 a1 a2 d1, per sample while the speed changes */
    kd_hp2_t hp; float nr, ng, ne, n18;                     /* playback amplifier; C58 */
    kd_op_t c63; float s1;                                  /* echo volume, output coupling */
    kd_bq_t bs; kd_op_t tr; float trh; int tone;            /* Bass, Treble */
    float ga, gf, dga, dgf, c2, lp;                         /* INTENSITY */
    float ua[3], ub[3], da[3], db[3], ve, h;                /* half-band filters; C35, C36 */
    float hiss, lev, dlev;                                  /* tape noise; playback level (Echo Cancel) */
    float w[KD_ECHO_HEADS], dw[KD_ECHO_HEADS];
} kd_re201_dsp_t;

typedef struct {
    kd_deck_t d;
    kd_re201_dsp_t s;
    double T, v, stretch, loss, ph[2];                      /* asked time; tape speed, m/s; head distances; speed as the loss filter sees it; roller, capstan */
    float tx, x, tbass, bass, ttreb, treb, thiss, wob, drift, run;      /* run: 1 = the pinch roller holds the tape, 0 = it let go */
    float last_x, last_bass, last_treb, last_loss;
    int sel, last, cancel, still, quick, land, fresh;
    float k_up, k_down, k_quick, k_knob, k_loss, k_drift;
    float err;                                              /* speed error of the last step */
} kd_re201_t;

/* the struct only; the ring may hold anything: nothing recorded before init is heard */
static inline void kd_re201_init(kd_re201_t *e, float *ring, int ring_len, float fs) {
    (void)fs; memset(e, 0, sizeof *e); kd_deck_init(&e->d, ring, ring_len);
    kd_hp2_put(&e->s.hp, 38.61, 0.534); e->s.c63.g = kd_opg(5400.0);
    e->k_up = kd_tau(1.74); e->k_down = kd_tau(1.23); e->k_quick = kd_tau(0.050); e->k_knob = kd_tau(0.020); e->k_loss = kd_tau(0.010); e->k_drift = kd_tau(0.5/KD_ECHO_PI);
    e->T = 0.243; e->sel = 7; e->last = 2; e->tbass = e->ttreb = 0.5f; e->thiss = e->wob = e->run = 1.0f; e->ph[0] = 1.0; e->ph[1] = 2.6; e->land = e->fresh = 1;
}
static inline int kd_re201_clear(kd_re201_t *e, int pos) { return kd_deck_clear(&e->d, pos); }

/* once per block. The first call after init lands every control at once.
 *   seconds   time of the LAST active head, 0.010 to 4.09 (the machine with head 3: 0.176 to 0.487; beyond, the tape keeps
 *             the speed of the motor's stop and the head distances stretch)
 *   feedback  0..1, the INTENSITY pot. Runs away from about 0.76
 *   heads     0..6: 1+2+3, 3, 2, 1, 2+3, 1+2, 1+3. Default 0
 *   bass, treble  0..1, the panel's knobs, on the echo only. Default 0.5 = flat
 *   cancel    1 = Echo Cancel, the pinch roller lets the tape go. Default 0
 *   hiss      1 = tape noise, 60 dB(A) under 0 VU; 0 = none. Default 1
 *   wobble    1 = roller, capstan, loose loop, 6.7 cents rms heard; 0 = none. Default 1
 *   glide     1 = the motor, 1.74 s to speed up and 1.23 s to slow down; 0 = 50 ms. Default 1
 *   snap      1 = a new time lands at once (29 ms crossfade); under 1 ms of change it slides */
static inline void kd_re201_set(kd_re201_t *e, float seconds, float feedback, int heads, float bass, float treble, int cancel, float hiss, float wobble, int glide, int snap) {
    e->sel = KD_RE201_SEL[heads < 0 ? 0 : (heads > 6 ? 6 : heads)]; e->last = e->sel & 4 ? 2 : (e->sel & 2 ? 1 : 0);
    e->T = kd_deck_time(&e->d, seconds); e->tx = kd_clip(feedback, 0.0f, 1.0f); e->tbass = kd_clip(bass, 0.0f, 1.0f); e->ttreb = kd_clip(treble, 0.0f, 1.0f);
    e->cancel = cancel != 0; e->thiss = kd_clip(hiss, 0.0f, 4.0f); e->wob = kd_clip(wobble, 0.0f, 4.0f); e->quick = snap || !glide; if (snap) e->land = 1;
}

static inline void kd_re201_tone(kd_re201_t *e) {
    kd_re201_dsp_t *s = &e->s; const float *p, *q; double u = 20.0*fabs(e->bass - 0.5), a[4], z; int i = (int)u; if (i > 9) i = 9;
    u -= i; p = KD_RE201_BASS[i]; q = KD_RE201_BASS[i + 1]; for (int k = 0; k < 4; k++) a[k] = p[k] + u*(q[k] - p[k]);
    kd_bq_put(&s->bs, e->bass >= 0.5f ? kd_sec_pz(a[0], a[1], a[2], a[3]) : kd_sec_pz(a[2], a[3], a[0], a[1]), 1.0);
    u = 20.0*fabs(e->treb - 0.5); i = (int)u; if (i > 9) i = 9;
    u -= i; p = KD_RE201_TREB[i]; q = KD_RE201_TREB[i + 1]; for (int k = 0; k < 2; k++) a[k] = p[k] + u*(q[k] - p[k]);
    if (e->treb < 0.5f) { z = a[0]; a[0] = a[1]; a[1] = z; }
    s->tr.g = kd_opg(a[1]); s->trh = (float)(kd_tn(a[1])/kd_tn(a[0]));
    s->tone = e->bass != 0.5f || e->treb != 0.5f || e->tbass != 0.5f || e->ttreb != 0.5f;
    if (!s->tone) { s->bs.z1 = s->bs.z2 = 0.0f; }
}

static inline void kd_re201_tick(kd_re201_t *e) {
    kd_re201_dsp_t *s = &e->s; const float k = e->fresh ? 1.0f : e->k_knob, st = 1.0f/KD_ECHO_STEP;
    const double dt = KD_ECHO_STEP/KD_ECHO_FS, dist = KD_RE201_DIST[e->last];
    double vt = dist/e->T, mt; vt = vt < KD_RE201_VMIN ? KD_RE201_VMIN : (vt > KD_RE201_VMAX ? KD_RE201_VMAX : vt); mt = e->T*vt/dist;
    /* Echo Cancel: 50 ms to stop, 50 ms to start, the level goes with the speed */
    float run = e->run + kd_clip((e->cancel ? 0.0f : 1.0f) - e->run, -(float)(dt/0.05), (float)(dt/0.05)), lev;
    if (e->fresh) run = e->cancel ? 0.0f : 1.0f;
    e->run = run; e->still = run <= KD_RE201_STOP; lev = e->still ? 0.0f : (run - KD_RE201_STOP)*(1.0f/(1.0f - KD_RE201_STOP));
    if (e->fresh) s->lev = lev;
    s->dlev = (lev - s->lev)*st;
    /* motor and tape */
    if (e->land && !e->d.fade) {
        if (e->fresh || fabs(e->stretch*dist/e->v - e->T) > 0.001 || fabs(e->v - vt) > 0.01*vt) {
            e->v = vt; e->stretch = mt; if (e->fresh) e->loss = vt;
            kd_deck_land(&e->d, vt*dt, 0.0);
            for (int h = 0; h < 3; h++) kd_deck_put(&e->d, h, KD_RE201_DIST[h]*mt - KD_RE201_LAT*vt/KD_ECHO_FS, vt*dt, 0.0);
        }
        e->land = 0;
    }
    e->v += (vt - e->v)*(e->quick ? e->k_quick : (vt > e->v ? e->k_up : e->k_down));
    e->ph[0] += 2.0*dt*e->v/0.0335; e->ph[1] += 2.0*dt*e->v/0.007;          /* pinch roller, capstan: 2 pi v/(pi diameter) */
    for (int i = 0; i < 2; i++) if (e->ph[i] > 2.0*KD_ECHO_PI) e->ph[i] -= 2.0*KD_ECHO_PI;
    e->drift += e->k_drift*(kd_rnd(&e->d.rng) - e->drift);
    e->err = (float)KD_ECHO_CENT*e->wob*(102.6f*e->drift + 3.0f*sinf((float)e->ph[0]) + 4.0f*sinf((float)e->ph[1]) + 1.5f*sinf(2.0f*(float)e->ph[1] + 1.0f));
    int n = 0; for (int h = 0; h < 3; h++) n += (e->sel >> h) & 1;
    if (!e->still) {
        const double adv = e->v*run*dt;
        e->stretch = kd_deck_stretch(e->stretch, mt, adv, dist, e->quick ? 0.05 : 0.3);
        kd_deck_push(&e->d, adv*(1.0 + e->err), 0.0);
        for (int h = 0; h < 3; h++) kd_deck_aim(&e->d, h, KD_RE201_DIST[h]*e->stretch - KD_RE201_LAT*e->v/KD_ECHO_FS);
    }
    for (int h = 0; h < 3; h++) {
        float t = (e->sel >> h) & 1 ? 1.0f/(float)n : 0.0f;                /* heads in parallel: their mean */
        if (e->fresh) s->w[h] = t;
        s->dw[h] = kd_clip(t - s->w[h], -0.125f, 0.125f)*st;
    }
    /* loss at this speed */
    e->loss += (e->v - e->loss)*(e->fresh ? 1.0 : e->k_loss);
    if (e->fresh || (float)e->loss != e->last_loss) {
        float t = 7.0f*logf((float)(KD_RE201_VMAX/e->loss))*(1.0f/1.0141949f), c[6]; t = kd_clip(t, 0.0f, 7.0f); int i = (int)t; if (i > 6) i = 6; t -= (float)i;
        for (int q = 0; q < 6; q++) {                                      /* any mix of two stable rows is stable */
            c[q] = KD_RE201_LOSS[i][q] + t*(KD_RE201_LOSS[i + 1][q] - KD_RE201_LOSS[i][q]);
            if (e->fresh) s->c[q] = c[q];
            s->dc[q] = (c[q] - s->c[q])*st;
        }
        s->moving = !e->fresh; e->last_loss = (float)e->loss;
    } else s->moving = 0;
    /* INTENSITY: the pot in its resistor network */
    e->x += k*(e->tx - e->x); if (fabsf(e->x - e->tx) < 1e-5f) e->x = e->tx;
    s->dga = s->dgf = 0.0f;
    if (e->fresh || e->x != e->last_x) {
        const double ra = 20e3*(1.0 - e->x) + 1.0, rb = 20e3*e->x + 1.0, rs = 20.35e3, rq = 1.0/(1.0/27e3 + 1.0/68e3), a = 6.955*0.2738;
        double ga = a/27e3/(1.0/rq + 1.0/(ra + rb*rs/(rb + rs))), p = 1.0/(1.0/rb + 1.0/(ra + rq)), gf = a*p/(p + rs)*rq/(ra + rq);
        double f1 = 1.0/(2.0*KD_ECHO_PI*0.1e-6*(20e3*(rs + p)/(20e3 + rs + p))), r1 = exp(-2.0*KD_ECHO_PI*f1/KD_ECHO_FS);
        s->nr = (float)r1; s->ng = (float)(0.5*(1.0 + r1)); s->c2 = 1.0f - (float)exp(-2.0*KD_ECHO_PI*16900.0/(1.0 + 1.2*e->x)/KD_ECHO_FS);
        if (e->fresh) { s->ga = (float)ga; s->gf = (float)gf; }
        s->dga = ((float)ga - s->ga)*st; s->dgf = ((float)gf - s->gf)*st; e->last_x = e->x;
    }
    e->bass += k*(e->tbass - e->bass); if (fabsf(e->bass - e->tbass) < 1e-4f) e->bass = e->tbass;
    e->treb += k*(e->ttreb - e->treb); if (fabsf(e->treb - e->ttreb) < 1e-4f) e->treb = e->ttreb;
    if (e->fresh || e->bass != e->last_bass || e->treb != e->last_treb) { kd_re201_tone(e); e->last_bass = e->bass; e->last_treb = e->treb; }
    s->hiss += k*(1.73e-3f*e->thiss - s->hiss);
    e->fresh = 0;
}

KD_TAPE_INLINE float kd_re201_ap(float c0, float c1, float z[3], float x) {
    float y = c0*(x - z[1]) + z[0], v; z[0] = x; v = c1*(y - z[2]) + z[1]; z[1] = y; z[2] = v; return v;
}
/* Q4 and the tape, one sample at 88.2 kHz: p volts at the emitter follower. The transistor cannot give less than nothing */
KD_TAPE_INLINE float kd_re201_rec(kd_re201_dsp_t *s, float p, float *dc) {
    const float G = 5.5114880f;                                            /* R47 and C35, 68 us */
    float i = p + G*(p - s->ve), q = i + 1.43f, u;
    i = 0.5f*(q + sqrtf(q*q + 0.25f)) - 1.4724464f; i = i < 3.0f ? i : 3.0f;
    s->ve = (i + G*s->ve)*(1.0f/(1.0f + 5.5114880f));                      /* the capacitor keeps what the transistor could not take away */
    i *= 1.1096409f; *dc += 0.5f*i; u = i - s->h;
    return u*kd_tape_rsqrt(1.0f + u*u);
}

static inline void kd_re201_run(kd_re201_t *e, const float *in, float *wet, float *dry, int m) {
    kd_re201_dsp_t s = e->s;                                               /* local copy: the state lives in registers */
    float *const ring = e->d.ring, rec[KD_ECHO_STEP]; const int len = e->d.len, still = e->still;
    kd_read_t rn[KD_ECHO_HEADS], ro[KD_ECHO_HEADS]; int id[KD_ECHO_HEADS], nh = 0;
    if (!still) for (int h = 0; h < 3; h++) if (s.w[h] != 0.0f || s.dw[h] != 0.0f) { rn[nh] = kd_read_new(&e->d, h); ro[nh] = kd_read_old(&e->d, h); id[nh++] = h; }
    int w = (int)(e->d.count % len), fade = e->d.fade; uint32_t rng = e->d.rng;
    for (int i = 0; i < m; i++) {
        const float x = in[i]; float f = s.hiss*kd_rnd(&rng);
        for (int q = 0; q < nh; q++) {
            float g = kd_read(&rn[q]);
            if (fade > 0) { float o = kd_read(&ro[q]); g += (o - g)*((float)fade*(1.0f/KD_ECHO_FADE)); }
            s.w[id[q]] += s.dw[id[q]]; f += s.w[id[q]]*g;
        }
        if (fade > 0) fade--;
        s.lev += s.dlev; f *= s.lev;
        /* tape and head loss */
        if (s.moving) for (int q = 0; q < 6; q++) s.c[q] += s.dc[q];
        float y = s.c[0]*(f + s.c[1]*s.f1 + s.c[2]*s.f2) - s.c[5]*s.y1; s.f2 = s.f1; s.f1 = f; s.y1 = y;
        y = y - s.c[3]*s.z1 - s.c[4]*s.z2; s.z2 = s.z1; s.z1 = y;
        /* playback amplifier, C58: volts at the ECHO pot */
        y = 1.7294583f*kd_hp2(&s.hp, y); s.n18 = s.nr*s.n18 + s.ng*(y - s.ne); s.ne = y;
        /* output */
        y = kd_op_lp(&s.c63, s.n18); s.s1 += 0.0015944571f*(y - s.s1); y = 0.659f*(y - s.s1);
        if (s.tone) { y = kd_bq(&s.bs, y); float l = kd_op_lp(&s.tr, y); y = l + s.trh*(y - l); }
        /* mixing node */
        s.ga += s.dga; s.gf += s.dgf;
        s.lp += s.c2*(kd_clip(s.ga*KD_RE201_VREF*x + s.gf*s.n18, -100.0f, 100.0f) - s.lp);
        if (kd_bad(s.lp)) s.lp = 0.0f;                                     /* only the input can bring that in: the tape is bounded */
        rec[i] = s.lp;
        wet[i] = y; dry[i] = x;                                            /* the machine's dry path loses 0.9 dB at 10 kHz: less than the crossfade hides */
    }
    for (int i = 0; i < m; i++) {                                          /* record amplifier and tape. The nearest head stands 3.4 ms away: a loop of its own is safe, and faster */
        float a = kd_re201_ap(0.0645765455f, 0.4897492113f, s.ua, rec[i]), b = kd_re201_ap(0.2396621102f, 0.8043504933f, s.ub, rec[i]), dc = 0.0f;
        a = kd_re201_rec(&s, a, &dc); b = kd_re201_rec(&s, b, &dc);
        s.h += 0.0019642352f*(dc - s.h);                                   /* C36, 13.8 Hz */
        a = 0.5f*(kd_re201_ap(0.0645765455f, 0.4897492113f, s.da, b) + kd_re201_ap(0.2396621102f, 0.8043504933f, s.db, a));
        if (!still) w = kd_write(ring, len, w, a);
    }
    for (int h = 0; h < 3; h++) if (fabsf(s.w[h]) < 1e-6f) s.w[h] = 0.0f;
    e->s = s; e->d.rng = rng;
    if (!still) kd_deck_done(&e->d, m); else e->d.phase = (e->d.phase + m) & (KD_ECHO_STEP - 1);      /* a tape that stands waits where it is */
}

/* mono, any n. wet = the echo alone at the output; dry = a copy of the input. wet or dry may be the same memory as in */
static inline void kd_re201_process(kd_re201_t *e, const float *in, float *wet, float *dry, int n) {
    while (n > 0) {
        if (!e->d.phase) kd_re201_tick(e);
        int m = KD_ECHO_STEP - e->d.phase; if (m > n) m = n;
        kd_re201_run(e, in, wet, dry, m); in += m; wet += m; dry += m; n -= m;
    }
}
#endif
