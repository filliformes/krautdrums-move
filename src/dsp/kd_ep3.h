/* kd_ep3.h: the Maestro Echoplex EP-3 (serials 12961 to 28591), Delay Type "Tape".  Filliformes, MIT.
 *
 * Input stage and record amplifier, the tape at 88.2 kHz, playback amplifier with its ceiling, echo line, output mixer,
 * and the way back through Echo Sustain and through the mixer. The slider moves the RECORD head: what it bends is heard
 * one delay later. Recipe, sources, acceptance numbers: docs/circuits/ep3.md (sections 5 to 7). Reference:
 * tools/circuits/ep3_sim.py. Proof: tools/circuits/ep3_check.py.
 * Inside, volts at the jacks and head current in units of the tape curve; module 1.0 = 0.22 V peak at the input jack.
 */
#ifndef KD_EP3_H
#define KD_EP3_H
#include "kd_echo.h"

#define KD_EP3_VFS   0.22f               /* volts at the jack for 1.0 */
#define KD_EP3_WET   (0.094f/0.22f)      /* a 1 kHz echo is as loud as the dry at -12 dBFS */
#define KD_EP3_LEAK  0.018f              /* echo that returns through the three 100k of the output mixer */
#define KD_EP3_LAT   3.0                 /* samples: the half-band filters */

typedef struct {
    kd_op_t ha, sa; float hz, ah, al;    /* record amplifier: bass corner and its zero (the servo's), shelf (gain above it, gain under it minus that) */
    kd_op_t wh, wl;                      /* Echo Sustain: 1.5 nF, 100 pF */
    kd_bq_t b1, b2;                      /* echo line to record head */
    kd_hp2_t p0; kd_bq_t p1, p2; float pg;     /* playback */
    kd_op_t li; float lg;                /* echo line */
    kd_bq_t we, dr;                      /* output jack; dry path */
    kd_mag_t mag;
    float c1, e1;                        /* ceiling of Q2 */
    float gs, dgs, leak, pre, dpre;      /* return, now and per sample; dry path, crossfade */
} kd_ep3_dsp_t;

typedef struct {
    kd_deck_t d;
    kd_ep3_dsp_t s;
    double tx, hx, x;                    /* record head distance in samples: asked, hand on the slider, head */
    float tsus, sus, tbody, body, tleak, wob, fb, last_sus, last_body;
    int tpre, quick, land, fresh;
    double ph[3]; float drift;           /* roller, capstan, motor; slow drift */
    float k_hand, k_quick, k_knob, k_drift;
    float speed;                         /* speed error of the last step */
} kd_ep3_t;

static const kd_magcfg_t KD_EP3_MAG = { 0.009f, 50.0f, -2.17f, 2.98f, -0.974262472f, 0.994853454f };

/* record trimmer ("Echo Body"): against its maximum, gain under the shelf, above it, pole, high-pass corner. Fitted to
 * the circuit of ep3_sim.py, 45 Hz to 15 kHz, within 0.2 dB at each of these positions */
static const float KD_EP3_BODY[9][5] = {
    {0.00f, 0.0263f, 0.9065f, 0.7449f, 1.1019f}, {0.10f, 0.0551f, 0.9347f, 0.7532f, 0.2896f}, {0.20f, 0.0911f, 0.9425f, 0.7551f, 0.3912f},
    {0.40f, 0.1452f, 0.9498f, 0.7630f, 0.4522f}, {0.60f, 0.2187f, 0.9555f, 0.7781f, 0.5087f}, {0.80f, 0.3714f, 0.9647f, 0.8149f, 0.6023f},
    {0.90f, 0.5466f, 0.9749f, 0.8619f, 0.7073f}, {0.95f, 0.7087f, 0.9844f, 0.9090f, 0.8087f}, {1.00f, 1.0f, 1.0f, 1.0f, 1.0f} };

static inline void kd_ep3_body(kd_ep3_dsp_t *s, float r) {
    const float (*t)[5] = KD_EP3_BODY; int i = 0; while (i < 7 && r > t[i + 1][0]) i++;
    double u = (r - t[i][0])/(t[i + 1][0] - t[i][0]), v[5];
    for (int k = 1; k < 5; k++) v[k] = t[i][k] + u*(t[i + 1][k] - t[i][k]);
    const double g = 11.17/(kd_sec_1k(kd_sec_hp(63.3))*kd_sec_1k(kd_sec_sh(1473.0, 9181.0)));
    s->ha.g = kd_opg(63.3*v[4]); s->hz = (float)(1.0 - kd_tn(KD_ECHO_SERVO_HZ)/kd_tn(63.3*v[4])); s->sa.g = kd_opg(9181.0*v[3]);
    s->ah = (float)(g*v[2]/v[3]*kd_tn(9181.0*v[3])/kd_tn(1473.0)); s->al = (float)(g*v[1]) - s->ah;
}
static inline void kd_ep3_sustain(kd_ep3_dsp_t *s, float a) {              /* the wiper's own resistance moves both corners */
    double rw = 500e3*a*(1.0 - a), k; if (rw < 1.0) rw = 1.0;
    s->wh.g = kd_opg(235.6*470e3/(470e3 + rw));
    k = (rw + 470e3)/(2.0*KD_ECHO_PI*100e-12*rw*470e3); k = 8.63e-5*(k < 60e3 ? k : 60e3); s->wl.g = (float)(k/(1.0 + k));
    s->dgs = ((float)(a*470e3/(470e3 + rw)) - s->gs)*(1.0f/KD_ECHO_STEP);
}

/* the struct only; the ring may hold anything: nothing recorded before init is heard */
static inline void kd_ep3_init(kd_ep3_t *e, float *ring, int ring_len, float fs) {
    (void)fs; kd_ep3_dsp_t *s = &e->s;
    memset(e, 0, sizeof *e); kd_mag_table(); kd_deck_init(&e->d, ring, ring_len);
    kd_sec_t a = kd_sec_mul(kd_sec_hp(45.8), kd_sec_sh(3433.0, 18935.0)), b = kd_sec_mul(kd_sec_sh(13278.0, 6543.0), kd_sec_lp(18935.0));
    kd_bq_put(&s->b1, kd_sec_mul(kd_sec_bass(45.8), kd_sec_sh(3433.0, 18935.0)), 0.3157/(kd_sec_1k(a)*kd_sec_1k(b))); kd_bq_put(&s->b2, b, 1.0);
    kd_hp2_put(&s->p0, 30.16, 1.679);                                      /* tape loss, head, playback EQ, droop of the 2x curve */
    double n = kd_tn(1000.0), m = kd_tn(30.16)/n, h = 1.0 - m*m, g0 = 1.0/sqrt(h*h + m*m/(1.679*1.679));
    a = kd_sec_mul(kd_sec_hp(38.8), kd_sec_sh(1069.0, 731.0)); b = kd_sec_pz(9891.5, 0.366, 6637.2, 0.374);
    kd_bq_put(&s->p1, a, 1.0); kd_bq_put(&s->p2, b, 1.0); s->pg = (float)(8.707/(g0*kd_sec_1k(a)*kd_sec_1k(b)));
    s->li.g = kd_opg(84.1); s->lg = (float)(0.9957/kd_sec_1k(kd_sec_hp(84.1)));
    a = kd_sec_sh(14989.0, 5570.0); kd_bq_put(&s->we, a, 0.1199/kd_sec_1k(a));
    a = kd_sec_mul(kd_sec_hp(26.6), kd_sec_sh(18287.0, 3665.0)); kd_bq_put(&s->dr, a, 0.9643/kd_sec_1k(a));
    e->k_hand = kd_tau(0.060); e->k_quick = kd_tau(0.050); e->k_knob = kd_tau(0.020); e->k_drift = 1.0f - (float)exp(-2.0*KD_ECHO_PI*0.5*KD_ECHO_STEP/KD_ECHO_FS);
    e->ph[0] = 1.0; e->ph[1] = 2.6; e->ph[2] = 4.4;
    e->tx = 0.3*KD_ECHO_FS; e->tbody = 1.0f; e->tleak = 1.0f; e->wob = 1.0f; e->land = e->fresh = 1;
}
static inline int kd_ep3_clear(kd_ep3_t *e, int pos) { return kd_deck_clear(&e->d, pos); }

/* once per block. The first call after init lands every control at once.
 *   seconds   time of the echo, 0.010 to 4.09 (the machine: 0.060 to 0.600; beyond, the same tape with a longer rail)
 *   feedback  0..1, Echo Sustain: 0.39 of its turn up to 0.9, the rest in the last tenth. Runs away from 0.9
 *   body      0..1, record trimmer; lower thins the first echo only. Default 1
 *   preamp    1 = the machine's own dry path in `dry` (it takes 11 dB at 10 kHz). The module always sets 1
 *   leak      1 = the output mixer sends the echo back 14 dB down, also at feedback 0, as the machine does; 0 = feedback 0 is one echo. Default 1
 *   wobble    1 = the machine's speed error, 0.11 % rms; 0 = none. Default 1
 *   glide     1 = a hand on the slider, 60 ms; 0 = 50 ms. Default 1
 *   snap      1 = a new time lands at once (29 ms crossfade); under 1 ms of change it slides */
static inline void kd_ep3_set(kd_ep3_t *e, float seconds, float feedback, float body, int preamp, int leak, float wobble, int glide, int snap) {
    float fb = kd_clip(feedback, 0.0f, 1.0f);
    e->tx = kd_deck_time(&e->d, seconds)*KD_ECHO_FS - KD_EP3_LAT;
    e->tsus = fb <= 0.9f ? 0.39f*fb : 0.351f + 6.49f*(fb - 0.9f);
    e->tbody = kd_clip(body, 0.0f, 1.0f); e->tpre = preamp != 0;
    e->tleak = leak ? 1.0f : (fb < 0.05f ? 20.0f*fb : 1.0f);
    e->wob = kd_clip(wobble, 0.0f, 4.0f); e->quick = snap || !glide; if (snap) e->land = 1;
}

static inline void kd_ep3_tick(kd_ep3_t *e) {
    kd_ep3_dsp_t *s = &e->s; const float k = e->fresh ? 1.0f : e->k_knob;
    /* transport */
    if (e->land && !e->d.fade) {
        if (e->fresh || fabs(e->tx - e->x) > 0.001*KD_ECHO_FS) { e->x = e->hx = e->tx; kd_deck_land(&e->d, KD_ECHO_STEP, e->x); kd_deck_put(&e->d, 0, 0.0, KD_ECHO_STEP, e->x); }
        e->land = 0;
    }
    e->hx += (e->tx - e->hx)*(e->quick ? e->k_quick : e->k_hand);
    double dx = e->hx - e->x; e->x += dx > 3.0*KD_ECHO_STEP ? 3.0*KD_ECHO_STEP : (dx < -0.75*KD_ECHO_STEP ? -0.75*KD_ECHO_STEP : dx);      /* pitch stays between 1/4 and 4 */
    const double w = 2.0*KD_ECHO_PI*KD_ECHO_STEP/KD_ECHO_FS; static const double f[3] = {2.5, 10.2, 28.7};
    for (int i = 0; i < 3; i++) { e->ph[i] += w*f[i]; if (e->ph[i] > 2.0*KD_ECHO_PI) e->ph[i] -= 2.0*KD_ECHO_PI; }
    e->drift += e->k_drift*(kd_rnd(&e->d.rng) - e->drift);
    float cents = 36.3f*e->drift                                           /* 1 cent rms under 0.5 Hz */
        + 1.4f*sinf((float)e->ph[0]) + 0.5f*sinf(2.0f*(float)e->ph[0] + 1.0f) + 1.6f*sinf((float)e->ph[1]) + 0.5f*sinf(2.0f*(float)e->ph[1] + 1.0f) + 0.8f*sinf((float)e->ph[2]);
    e->speed = (float)KD_ECHO_CENT*e->wob*cents;
    kd_deck_push(&e->d, KD_ECHO_STEP*(1.0 + e->speed), e->x); kd_deck_aim(&e->d, 0, 0.0);
    /* knobs */
    e->sus += k*(e->tsus - e->sus); if (fabsf(e->sus - e->tsus) < 1e-5f) e->sus = e->tsus;
    e->body += k*(e->tbody - e->body); if (fabsf(e->body - e->tbody) < 1e-4f) e->body = e->tbody;
    if (e->fresh || e->body != e->last_body) { kd_ep3_body(s, e->body); e->last_body = e->body; }
    if (e->fresh) { kd_ep3_sustain(s, e->sus); s->gs += s->dgs*KD_ECHO_STEP; s->dgs = 0.0f; s->pre = (float)e->tpre; }
    else if (e->sus != e->last_sus) kd_ep3_sustain(s, e->sus); else s->dgs = 0.0f;
    e->last_sus = e->sus;
    s->leak += k*(KD_EP3_LEAK*e->tleak - s->leak);
    s->dpre = kd_clip((float)e->tpre - s->pre, -0.125f, 0.125f)*(1.0f/KD_ECHO_STEP);
    e->fresh = 0;
}

static inline void kd_ep3_run(kd_ep3_t *e, const float *in, float *wet, float *dry, int m) {
    kd_ep3_dsp_t s = e->s;                                                 /* local copy: the state lives in registers */
    float rec[KD_ECHO_STEP]; const int dp = s.pre > 0.0f || s.dpre > 0.0f;
    kd_read_t rn = kd_read_new(&e->d, 0), ro = kd_read_old(&e->d, 0);
    int fade = e->d.fade, broken = 0;
    for (int i = 0; i < m; i++) {
        const float x = in[i]; float y = kd_read(&rn);
        if (fade > 0) { float o = kd_read(&ro); y += (o - y)*((float)fade*(1.0f/KD_ECHO_FADE)); fade--; }
        /* playback head and amplifier, volts at Q2 */
        y = kd_bq(&s.p2, kd_bq(&s.p1, kd_hp2(&s.p0, y*s.pg)));
        /* ceiling of Q2, +7.55 / -10.5 V; only the part cut off is antialiased */
        float c = y > 7.55f ? y - 7.55f : (y < -10.5f ? y + 10.5f : 0.0f), d = y - s.c1;
        s.c1 = y;
        if (c != 0.0f || s.e1 != 0.0f) { float r = 0.5f*(c + s.e1); if (fabsf(d) > 1e-3f) r *= (c - s.e1)/d; s.e1 = c; y -= r; }
        /* echo line, output jack */
        const float line = kd_op_hp(&s.li, y)*s.lg, v = kd_bq1(&s.we, line);
        /* back to the record amplifier */
        s.gs += s.dgs;
        float z = kd_bq(&s.b2, kd_bq(&s.b1, kd_op_lp(&s.wl, kd_op_hp(&s.wh, line*s.gs))));
        float a = x*KD_EP3_VFS + s.leak*v; a -= s.hz*kd_op_lp(&s.ha, a);
        a = s.ah*a + s.al*kd_op_lp(&s.sa, a);
        z += a;
        if (kd_bad(z)) { z = 0.0f; s.ha.s = s.sa.s = 0.0f; broken = 1; }   /* only the input can bring that in: the tape is bounded */
        rec[i] = z;
        wet[i] = v*KD_EP3_WET;
        if (dp) { s.pre += s.dpre; dry[i] = x + s.pre*(kd_bq(&s.dr, x) - x); } else dry[i] = x;
    }
    if (!dp || broken) s.dr.z1 = s.dr.z2 = 0.0f;
    kd_deck_record(&e->d, &s.mag, &KD_EP3_MAG, rec, m);                    /* the shortest delay is longer than one step: a loop of its own is safe, and faster */
    e->s = s; kd_deck_done(&e->d, m);
}

/* mono, any n. wet = the echo alone at the output jack; dry = the direct path (a copy of the input unless preamp is on).
 * wet or dry may be the same memory as in */
static inline void kd_ep3_process(kd_ep3_t *e, const float *in, float *wet, float *dry, int n) {
    while (n > 0) {
        if (!e->d.phase) kd_ep3_tick(e);
        int m = KD_ECHO_STEP - e->d.phase; if (m > n) m = n;
        kd_ep3_run(e, in, wet, dry, m); in += m; wet += m; dry += m; n -= m;
    }
}
#endif
