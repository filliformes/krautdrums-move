/* kd_echorec.h: the Binson Echorec 2, T7E, seven tubes, Delay Type "Magnetic".  Filliformes, MIT.
 *
 * Input tubes and record amplifier, the steel band of the drum at 88.2 kHz, head loss and resonance, a grid-leak tube per
 * playback head, playback EQ, Length of Swell, tone and output tube. Delay Time is the motor (option A of the document): the
 * last selected head lands on the asked time, what is on the drum slides in pitch, slow speeds are dark; beyond 1/3 and
 * twice the normal speed the head distances stretch instead. Recipe, sources, acceptance numbers: docs/circuits/echorec.md
 * (sections 4 to 7). Reference: tools/circuits/echorec_sim.py. Proof: tools/circuits/echorec_check.py.
 * Inside, volts and head current in units of the band's curve; module 1.0 = 16 mV peak at the input jack.
 */
#ifndef KD_ECHOREC_H
#define KD_ECHOREC_H
#include "kd_echo.h"

#define KD_ECHOREC_VFS   0.016f
#define KD_ECHOREC_GIN   (141.4f/3.928f)     /* input jack volts in units of the swell tube's grid volts */
#define KD_ECHOREC_WET   (0.0218f/0.016f)
#define KD_ECHOREC_C2    0.42f               /* square law of the grid-leak tubes */
#define KD_ECHOREC_HEAD  0.0744              /* seconds from head to head at 71 rpm */
#define KD_ECHOREC_LAT   3.0                 /* samples: the half-band filters */

/* the head switch: 1, 2, 3, 4, 1+2, 2+3, 3+4, 1+3, 2+4, 1+2+3, 2+3+4, all */
static const unsigned char KD_ECHOREC_SEL[12] = {1, 2, 4, 8, 3, 6, 12, 5, 10, 7, 14, 15};

typedef struct { kd_op_t h; kd_bq_t b; float g; } kd_echorec_out_t;      /* tone, output tube */

typedef struct {
    kd_bq_t r1, r2;                      /* record amplifier */
    kd_mag_t mag;
    kd_bq_t h1, h2, h3;                  /* band loss, head resonance, grid capacitor */
    kd_op_t l1, l2; float dl;            /* extra loss of a slow drum; both coefficients, per sample. 1 = none */
    kd_bq_t e1, e2;                      /* playback tube, T5 */
    kd_op_t wl; float gs, dgs;           /* Length of Swell: 470 pF, gain */
    kd_echorec_out_t out, old; int fade; /* the tone set in use, the one before it, samples of crossfade left */
    float w[KD_ECHO_HEADS], dw[KD_ECHO_HEADS];
} kd_echorec_dsp_t;

typedef struct {
    kd_deck_t d;
    kd_echorec_dsp_t s;
    double T, speed, stretch;            /* asked time; drum speed (1 = 71 rpm); head distances */
    float tsw, sw, trep, rep, wob, last_sw, last_rep, last_speed, loss;
    int sel, last, tone, set, quick, land, fresh;
    double ph[3]; float line[4];         /* drum, idler, motor; depths in cents: drum, twice drum, idler, motor */
    kd_echorec_out_t tones[3];
    float k_motor, k_quick, k_knob, k_loss;
    float err;                           /* speed error of the last step */
} kd_echorec_t;

static const kd_magcfg_t KD_ECHOREC_MAG = { 0.02f, 22.5f, -6.0f, 6.0f, -0.999987712f, 0.999987712f };

static inline kd_echorec_out_t kd_echorec_tone(double hp, kd_sec_t b, double gain) {
    kd_echorec_out_t o; memset(&o, 0, sizeof o); o.h.g = kd_opg(hp); kd_bq_put(&o.b, b, 1.0); o.g = (float)(gain/(kd_sec_1k(kd_sec_hp(hp))*kd_sec_1k(b))); return o;
}
/* the struct only; the ring may hold anything: nothing recorded before init is heard */
static inline void kd_echorec_init(kd_echorec_t *e, float *ring, int ring_len, float fs) {
    (void)fs; kd_echorec_dsp_t *s = &e->s;
    memset(e, 0, sizeof *e); kd_mag_table(); kd_deck_init(&e->d, ring, ring_len);
    kd_sec_t a = kd_sec_mul(kd_sec_hp(79.4), kd_sec_sh(183.4, 79.38)), b = kd_sec_pz(6073.0, 0.3544, 9274.0, 0.6164), c;
    kd_bq_put(&s->r1, kd_sec_mul(kd_sec_bass(79.4), kd_sec_sh(183.4, 79.38)), 3.928/(kd_sec_1k(a)*kd_sec_1k(b))); kd_bq_put(&s->r2, b, 1.0);
    a = kd_sec_mul(kd_sec_hp(27.3), kd_sec_hp(1029.0)); b = kd_sec_pz(15830.0, 0.4799, 10530.0, 1.66); c = kd_sec_pz(24660.0, 0.008826, 4672.0, 0.6656);
    kd_bq_put(&s->h1, a, 0.2837/(kd_sec_1k(a)*kd_sec_1k(b)*kd_sec_1k(c))); kd_bq_put(&s->h2, b, 1.0); kd_bq_put(&s->h3, c, 1.0);
    a = kd_sec_mul(kd_sec_hp(30.66), kd_sec_sh(1446.0, 243.6)); b = kd_sec_lp(19030.0);
    kd_bq_put(&s->e1, a, 1.265/(kd_sec_1k(a)*kd_sec_1k(b))); kd_bq_put(&s->e2, b, 1.0);
    e->tones[0] = kd_echorec_tone(32.63, kd_sec_mul(kd_sec_sh(13730.0, 10050.0), kd_sec_sh(4547.0, 2045.0)), 1.049);
    e->tones[1] = kd_echorec_tone(37.28, kd_sec_mul(kd_sec_sh(2448.0, 1113.0), kd_sec_sh(2448.0, 6834.0)), 0.977);
    e->tones[2] = kd_echorec_tone(97.45, kd_sec_mul(kd_sec_sh(3942.0, 11940.0), kd_sec_sh(18820.0, 11940.0)), 0.736);
    e->line[0] = 1.45f; e->line[1] = 0.5f; e->line[2] = 1.0f; e->line[3] = 0.35f; e->ph[1] = 2.1; e->ph[2] = 3.7;
    e->k_motor = kd_tau(0.25); e->k_quick = kd_tau(0.050); e->k_knob = kd_tau(0.020); e->k_loss = kd_tau(0.010);
    e->T = 4.0*KD_ECHOREC_HEAD; e->sel = 8; e->last = 4; e->tone = 1; e->wob = 1.0f; e->speed = e->stretch = 1.0; e->land = e->fresh = 1;
}
static inline int kd_echorec_clear(kd_echorec_t *e, int pos) { return kd_deck_clear(&e->d, pos); }

/* once per block. The first call after init lands every control at once.
 *   seconds   time of the LAST selected head, 0.010 to 4.09 (the drum alone: a third to twice its speed, 0.15 to 0.9 with head 4)
 *   feedback  0 = Echo position, one echo; above, Repeat with Length of Swell = feedback. Runs away from 0.83 (one head)
 *   heads     0..11, the head switch: 1, 2, 3, 4, 1+2, 2+3, 3+4, 1+3, 2+4, 1+2+3, 2+3+4, all. Default 3 (head 4)
 *   tone      0 bassi, 1 middle, 2 acuti. Default 1
 *   wobble    1 = the drum, idler and motor lines, 0.076 % rms; 0 = none. Default 1
 *   glide     1 = drum inertia, 0.25 s; 0 = 50 ms. Default 1
 *   snap      1 = a new time lands at once (29 ms crossfade); under 1 ms of change it slides */
static inline void kd_echorec_set(kd_echorec_t *e, float seconds, float feedback, int heads, int tone, float wobble, int glide, int snap) {
    float fb = kd_clip(feedback, 0.0f, 1.0f);
    e->sel = KD_ECHOREC_SEL[heads < 0 ? 0 : (heads > 11 ? 11 : heads)]; e->last = e->sel & 8 ? 4 : (e->sel & 4 ? 3 : (e->sel & 2 ? 2 : 1));
    e->T = kd_deck_time(&e->d, seconds); e->tsw = fb; e->trep = fb > 0.0f ? 1.0f : 0.0f; e->tone = tone < 0 ? 0 : (tone > 2 ? 2 : tone);
    e->wob = kd_clip(wobble, 0.0f, 4.0f); e->quick = snap || !glide; if (snap) e->land = 1;
}

static inline void kd_echorec_tick(kd_echorec_t *e) {
    kd_echorec_dsp_t *s = &e->s; const float k = e->fresh ? 1.0f : e->k_knob;
    static const float loadn[5] = {1.0f, 1.0f, 1.097f, 1.135f, 1.154f};
    const double dist = e->last*KD_ECHOREC_HEAD;
    double ts = dist/e->T, tm; ts = ts < 0.33 ? 0.33 : (ts > 2.0 ? 2.0 : ts); tm = e->T*ts/dist;
    /* transport. Positions in samples at 71 rpm */
    if (e->land && !e->d.fade) {
        if (e->fresh || fabs(e->stretch*dist/e->speed - e->T) > 0.001 || fabs(e->speed - ts) > 0.01*ts) {
            e->speed = ts; e->stretch = tm;
            kd_deck_land(&e->d, KD_ECHO_STEP*ts, 0.0);
            for (int h = 0; h < 4; h++) kd_deck_put(&e->d, h, (h + 1)*KD_ECHOREC_HEAD*tm*KD_ECHO_FS - KD_ECHOREC_LAT*ts, KD_ECHO_STEP*ts, 0.0);
        }
        e->land = 0;
    }
    e->speed += (ts - e->speed)*(e->quick ? e->k_quick : e->k_motor);
    const double v = e->speed, w = 2.0*KD_ECHO_PI*KD_ECHO_STEP/KD_ECHO_FS*v; static const double f[3] = {1.183, 2.61, 47.5};
    for (int i = 0; i < 3; i++) { e->ph[i] += w*f[i]; if (e->ph[i] > 2.0*KD_ECHO_PI) e->ph[i] -= 2.0*KD_ECHO_PI; }
    e->err = (float)KD_ECHO_CENT*e->wob*(e->line[0]*sinf((float)e->ph[0]) + e->line[1]*sinf(2.0f*(float)e->ph[0] + 1.0f) + e->line[2]*sinf((float)e->ph[1]) + e->line[3]*sinf((float)e->ph[2]));
    e->stretch = kd_deck_stretch(e->stretch, tm, KD_ECHO_STEP*v/KD_ECHO_FS, dist, e->quick ? 0.05 : 0.3);
    kd_deck_push(&e->d, KD_ECHO_STEP*v*(1.0 + e->err), 0.0);
    int n = 0; for (int h = 0; h < 4; h++) n += (e->sel >> h) & 1;
    for (int h = 0; h < 4; h++) {
        kd_deck_aim(&e->d, h, (h + 1)*KD_ECHOREC_HEAD*e->stretch*KD_ECHO_FS - KD_ECHOREC_LAT*v);
        float t = (e->sel >> h) & 1 ? loadn[n]/(float)n : 0.0f;            /* heads in parallel: their mean */
        if (e->fresh) s->w[h] = t;
        s->dw[h] = kd_clip(t - s->w[h], -0.125f, 0.125f)*(1.0f/KD_ECHO_STEP);
    }
    /* a slow drum loses treble: 1800 s/(1 - s) Hz, twice; none from there up */
    if (e->fresh || (float)v != e->last_speed) { e->loss = v < 0.95 ? kd_opg(1800.0*v/(1.0 - v)) : 1.0f; e->last_speed = (float)v; }
    float l = e->fresh ? e->loss : s->l1.g + e->k_loss*(e->loss - s->l1.g); if (fabsf(l - e->loss) < 1e-4f) l = e->loss;
    if (e->fresh) s->l1.g = l;
    s->dl = (l - s->l1.g)*(1.0f/KD_ECHO_STEP); if (s->dl == 0.0f) s->l1.g = l;
    /* knobs */
    e->sw += k*(e->tsw - e->sw); if (fabsf(e->sw - e->tsw) < 1e-5f) e->sw = e->tsw;
    e->rep += k*(e->trep - e->rep); if (fabsf(e->rep - e->trep) < 1e-5f) e->rep = e->trep;
    s->dgs = 0.0f;
    if (e->fresh || e->sw != e->last_sw || e->rep != e->last_rep) {
        double a = 250e3*(1.0 - 0.9)*0.9, b = 250e3*e->sw + 47e3, rw = 1.0/(1.0/(a + 250e3*(1.0 - e->sw) + 1.0) + 1.0/b), c = 1.0/(2.0*KD_ECHO_PI*rw*508e-12);
        c = 8.63e-5*(c < 60e3 ? c : 60e3); s->wl.g = (float)(c/(1.0 + c));
        float t = e->rep*(float)(0.9*b/(297e3 + a));
        if (e->fresh) s->gs = t;
        s->dgs = (t - s->gs)*(1.0f/KD_ECHO_STEP); e->last_sw = e->sw; e->last_rep = e->rep;
    }
    if (e->fresh || (e->tone != e->set && !s->fade)) { s->old = s->out; s->out = e->tones[e->tone]; s->out.h.s = s->old.h.s; e->set = e->tone; s->fade = e->fresh ? 0 : KD_ECHO_FADE; }
    e->fresh = 0;
}

static inline void kd_echorec_run(kd_echorec_t *e, const float *in, float *wet, float *dry, int m) {
    kd_echorec_dsp_t s = e->s;                                             /* local copy: the state lives in registers */
    float *const ring = e->d.ring, rec[KD_ECHO_STEP]; const int len = e->d.len, slow = s.l1.g < 1.0f || s.dl != 0.0f;
    kd_read_t rn[KD_ECHO_HEADS], ro[KD_ECHO_HEADS]; int id[KD_ECHO_HEADS], nh = 0;
    for (int h = 0; h < 4; h++) if (s.w[h] != 0.0f || s.dw[h] != 0.0f) { rn[nh] = kd_read_new(&e->d, h); ro[nh] = kd_read_old(&e->d, h); id[nh++] = h; }
    int w = (int)(e->d.count % len), fade = e->d.fade;
    for (int i = 0; i < m; i++) {
        const float x = in[i]; float a = 0.0f;
        for (int q = 0; q < nh; q++) {
            float g = kd_read(&rn[q]);
            if (fade > 0) { float o = kd_read(&ro[q]); g += (o - g)*((float)fade*(1.0f/KD_ECHO_FADE)); }
            s.w[id[q]] += s.dw[id[q]];
            a += s.w[id[q]]*(g + KD_ECHOREC_C2*g*g);                       /* the playback tube, biased by its own grid current */
        }
        if (fade > 0) fade--;
        a = kd_bq1(&s.e2, kd_bq(&s.e1, a));                                /* volts at the head switch */
        s.gs += s.dgs;
        float z = kd_bq(&s.r2, kd_bq(&s.r1, x*(KD_ECHOREC_VFS*KD_ECHOREC_GIN) + kd_op_lp(&s.wl, a*s.gs)));
        if (kd_bad(z)) { z = 0.0f; s.r1.z1 = s.r1.z2 = s.r2.z1 = s.r2.z2 = 0.0f; }      /* only the input can bring that in: the band is bounded */
        rec[i] = z;
        float o = kd_bq(&s.out.b, kd_op_hp(&s.out.h, a*s.out.g));
        if (s.fade > 0) { o += (kd_bq(&s.old.b, kd_op_hp(&s.old.h, a*s.old.g)) - o)*((float)s.fade*(1.0f/KD_ECHO_FADE)); s.fade--; }
        wet[i] = o*KD_ECHOREC_WET;
        dry[i] = x;                                                        /* 4A is flat and clean */
    }
    for (int i = 0; i < m; i++) {                                          /* the band, and grid volts, once for all heads. The nearest head stands 2.5 ms away: a loop of its own is safe, and faster */
        float z = kd_mag(&s.mag, &KD_ECHOREC_MAG, rec[i]);
        z = kd_bq(&s.h3, kd_bq(&s.h2, kd_bq(&s.h1, z)));
        if (slow) { s.l1.g += s.dl; s.l2.g = s.l1.g; z = kd_op_lp(&s.l2, kd_op_lp(&s.l1, z)); } else s.l1.s = s.l2.s = z;
        w = kd_write(ring, len, w, z);
    }
    for (int h = 0; h < 4; h++) if (fabsf(s.w[h]) < 1e-6f) s.w[h] = 0.0f;
    e->s = s; kd_deck_done(&e->d, m);
}

/* mono, any n. wet = the echo alone at the output jack; dry = a copy of the input. wet or dry may be the same memory as in */
static inline void kd_echorec_process(kd_echorec_t *e, const float *in, float *wet, float *dry, int n) {
    while (n > 0) {
        if (!e->d.phase) kd_echorec_tick(e);
        int m = KD_ECHO_STEP - e->d.phase; if (m > n) m = n;
        kd_echorec_run(e, in, wet, dry, m); in += m; wet += m; dry += m; n -= m;
    }
}
#endif
