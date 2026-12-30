/* kd_drummer1.h: the sound board of the Elka Drummer One (1969), part by part.  Filliformes, MIT.
 *
 * From the factory drawing (boards DR3 and DR5). Inventory, numbers and open doubts: docs/circuits/drummer1-voices.md.
 *   bass, conga, tom 1, tom 2, claves, snare tone : one-transistor phase-shift stages held just under oscillation by a trim pot
 *   snare noise, short cymbal, long cymbal        : one shared noise source through transistors gated by a charged capacitor
 *   cow bell                                      : two oscillators that never stop, gated by a transistor
 *   all of them                                   : 50k pots, mixing resistors, one output transistor that bends when the mix is loud
 * Voltages are the machine's own. KD_FULL volts at the output transistor = 1.0 in the module.
 */
#ifndef KD_DRUMMER1_H
#define KD_DRUMMER1_H
#include "kd_stage.h"

#define KD_NVOICE 16
#define KD_NLEVEL 8
#define KD_FULL   8.0f
/* the cow bell's monostable cannot fire as drawn. The one wiring that works (first transistor's emitter to ground, 0.68 uF at the
 * second: docs/circuits/drummer1-independent.md, section 9) holds node X low for about 20 ms, then lets it recover through 47k and 1 uF */
#ifndef KD_BELL_X
#define KD_BELL_X 2.5f           /* volts X falls */
#define KD_BELL_T 0.020          /* seconds */
#define KD_BELL_R 0.05f          /* what is left when the monostable lets go */
#endif
#define KD_W(st, k) (((float *)(st).w)[k])

/* ---- parts ------------------------------------------------------------------------------------------------------- */
typedef struct {
    double rs, cs;                              /* supply resistor and reservoir */
    double kc, kr, cm;                          /* strike: capacitor, resistor, monostable capacitor on the same collector (0 = the other collector) */
    double t_on;                                /* seconds the monostable holds before the strike: sets what is left in kc */
    double ca, cb, cc, ra1, ra2, rb, rb1, rb2, rc;    /* the three-section network and the bias */
    int    rheo; double cby, re;                /* trim pot as a variable resistor (bass) or bypassed through its wiper */
    double co, ro;                              /* output capacitor, load up to ground */
    double tau0;                                /* ring time at the trim of the recorded machine */
    double sing, slope, d1, dn;                 /* trim position where the stage sings by itself, its change with size; distance to it (a share) at 1 and, times n, at n times that ring */
    float  f0, tol;                             /* pitch there; its capacitors against the printed values, from its pitch */
    double load;                                /* what else hangs on the supply, at rest, as a resistor */
    double cx, rbx;                             /* a fourth section (claves only): B to B2, B2 to ground */
} kd_tone_def_t;

enum { KT_BASS, KT_CONGA, KT_TOM1, KT_TOM2, KT_CLAVES, KT_SNARE, KT_COUNT };
static const kd_tone_def_t KD_TONES[KT_COUNT] = {
    /*            rs     cs       kc       kr     cm       t_on      ca       cb       cc       ra1   ra2    rb    rb1    rb2    rc   rheo cby     re     co       ro     tau0 */
    /* bass   */ {2.2e3, 250e-6, 68e-9,   22e3,  .10e-6,  3.0e-3,  .22e-6,  .22e-6,  .22e-6,  3.3e3, 470.,  5.6e3, 100e3, 6.8e3, 3.3e3, 1, 0,      0,     .22e-6,  45e3, 0.0113, 0.88373, 0.0020, 0.25840, 0.24580, 64.7f, 1.070f, 6568., 0, 0},
    /* conga  */ {5.6e3, 250e-6, .22e-6,  0,     .10e-6,  3.2e-3,  .15e-6,  .068e-6, .10e-6,  3.3e3, 2.2e3, 5.6e3, 120e3, 15e3,  3.3e3, 0, 100e-6, 0,     .22e-6,  145e3, 0.0216, 0.85269, -0.0350, 0.09190, 0.08850, 94.9f, 1.076f, 6568., 0, 0},
    /* tom 1  */ {5.6e3, 250e-6, .010e-6, 82e3,  .010e-6, 3.0e-3,  .068e-6, .047e-6, .10e-6,  330.,  2.2e3, 5.6e3, 120e3, 15e3,  1e3,   0, 100e-6, 0,     .033e-6, 145e3, 0.0080, 0.99438, -0.0134, 0.03580, 0.03470, 208.7f, 1.209f, 6568., 0, 0},
    /* tom 2  */ {5.6e3, 250e-6, 8.2e-9,  68e3,  .010e-6, 3.0e-3,  .10e-6,  .047e-6, .027e-6, 330.,  2.2e3, 6.8e3, 120e3, 15e3,  1e3,   0, 100e-6, 0,     .22e-6,  145e3, 0.0093, 0.97155, -0.0130, 0.03759, 0.03558, 278.5f, 1.094f, 6568., 0, 0},
    /* claves */ {3.9e3, 500e-6, .010e-6, 4.7e3, .010e-6, 2.9e-3,  .010e-6, 6.8e-9,  .010e-6, 1e3,   2.2e3, 4.7e3, 56e3,  22e3,  3.9e3, 0, 10e-6,  3.9e3, 0,       120e3, 0.0018, 0.85541, -0.0143, 0.04661, 0.04467, 2141.0f, 1.103f, 4250., .010e-6, 4.7e3},
    /* snare  */ {680.,  250e-6, .010e-6, 0,     0,       2.8e-3,  .033e-6, .015e-6, .022e-6, 3.3e3, 6.8e3, 6.8e3, 120e3, 15e3,  3.3e3, 0, 100e-6, 0,     .033e-6, 72e3, 0.0113, 0.85518, -0.0130, 0.05548, 0.05530, 289.0f, 1.147f, 2189., 0, 0},
};
static const double KD_POT = 470.0, KD_TON = 0.25;       /* trim pot; a germanium junction at the strike currents */

typedef struct {
    double mono;                                /* seconds the monostable empties the reservoir */
    double r1, r2, ce;                          /* reservoir: discharge through r1 and a diode, recharge through 8.2k + r1 + r2 */
    double rin, cin, cbe, rbu, rbd, bf;         /* noise input (snare: 330 ohms after the 3.5k of the noise trimmer), bias */
    double c2;                                  /* second output capacitor (0 = none) */
    double leak;                                /* what keeps the reservoir from charging fully, to ground (0 = none) */
} kd_gate_def_t;
enum { KG_SNARE, KG_SHORT, KG_LONG, KG_COUNT };
/* resistors and small capacitors as drawn. Monostable, reservoir and gain follow the fades of the recorded machine; the drawing gives 2.8, 12.8, 32 ms and
 * 5, 10, 25 uF. leak: found by the fit, not on the drawing. docs/circuits/drummer1-recordings.md */
static const kd_gate_def_t KD_GATES[KG_COUNT] = {
    /* snare */ {8.8e-3,  470., 10e3, 5.2e-6, 3.8e3, .033e-6, 0,    100e3, 33e3, 290., 0,      0},
    /* short */ {5.8e-3,  1e3,  180., 10e-6,  82e3, 1e-9,    1e-9, 330e3, 33e3, 107., 33e-12, 25e3},
    /* long  */ {10.3e-3, 470., 82e3, 30e-6,  82e3, 1e-9,    1e-9, 330e3, 33e3, 114., 33e-12, 0},
};

/* the sixteen drums: nine from the machine, seven made by changing capacitors (size > 1 = larger parts, lower and longer) */
typedef struct { int8_t tone, gate, bell, level; float size, gsize; } kd_voice_def_t;
#define KD_BELL_TOL 1.106f        /* the recorded machine: 1065 and 265 Hz, 1178 and 293 as drawn */
static const kd_voice_def_t KD_VOICES[KD_NVOICE] = {
    {KT_BASS, -1, 0, 0, 1.0f, 1.0f},   {KT_CONGA, -1, 0, 1, 1.0f, 1.0f},  {KT_TOM1, -1, 0, 2, 1.0f, 1.0f},  {KT_TOM2, -1, 0, 3, 1.0f, 1.0f},
    {KT_CLAVES, -1, 0, 4, 1.0f, 1.0f}, {KT_SNARE, KG_SNARE, 0, 5, 1.0f, 1.0f}, {-1, KG_SHORT, 0, 7, 1.0f, 1.0f}, {-1, KG_LONG, 0, 7, 1.0f, 1.0f},
    {-1, -1, 1, 6, KD_BELL_TOL, 1.0f},
    {KT_BASS, -1, 0, 0, 1.19f, 1.0f},  {KT_TOM2, -1, 0, 3, 0.484f, 1.0f}, {KT_CONGA, -1, 0, 1, 0.685f, 1.0f}, {KT_CLAVES, -1, 0, 4, 0.789f, 1.0f},
    {KT_SNARE, KG_SNARE, 0, 5, 0.877f, 0.8f}, {-1, KG_LONG, 0, 7, 1.0f, 0.42f}, {-1, -1, 1, 6, 0.838f * KD_BELL_TOL, 1.0f},
};
/* mixing resistors. Claves: the drawing reads 8 M, 3 M is as likely and puts them level with the toms */
static const double KD_RMIX[KD_NVOICE] = {82e3, 470e3, 220e3, 220e3, 3e6, 150e3, 68e3, 150e3, 220e3, 82e3, 220e3, 470e3, 3e6, 150e3, 150e3, 220e3};

/* ---- running state ----------------------------------------------------------------------------------------------- */
typedef struct {
    kd_stage_t st, st2;                         /* tone stage; second transistor of the claves */
    float vc1, vkc, soft, vth, rth, cm, kc, kr, sgain; int strike; float acc_g;  /* strike network */
    kd_stage_t g_on, g_off; int mono, gate_run; float ggain, gfade, hz1;          /* gated noise */
    kd_stage_t osc, bell; float x, e_ph, sq, osc_out, bfade; int bell_mono, bell_run;      /* cow bell */
    int run; float size_now, decay_now, vel;
    float peak;                                                            /* loudest sample of the last block, volts at the pot */
} kd_dvoice_t;

typedef struct {
    double fs;
    kd_dvoice_t v[KD_NVOICE];
    kd_stage_t  out;                            /* output transistor (DR5) */
    float nz, nh1, nh2, nx1, nx2, nk1, nk2; uint32_t seed;                 /* the noise transistor and its two amplifiers */
    float mix[KD_NVOICE], mix_t[KD_NVOICE], noise_level;
    float dh_x, dh_y;
} kd_drums_t;

/* ---- netlists ---------------------------------------------------------------------------------------------------- */
static void kd_r(kd_net_t *n, int a, int b, double v) { kd_el_t *e = &n->r[n->nr++]; e->a = (int8_t)a; e->b = (int8_t)b; e->v = v; }
static void kd_c(kd_net_t *n, int a, int b, double v) { kd_el_t *e = &n->c[n->nc++]; e->a = (int8_t)a; e->b = (int8_t)b; e->v = v; }
static void kd_u(kd_net_t *n, int a, double v)        { kd_el_t *e = &n->u[n->nu++]; e->a = (int8_t)a; e->b = KD_GND; e->v = v; }
static void kd_bc108(kd_net_t *n, int c, int b, int e, double bf) { n->qc = (int8_t)c; n->qb = (int8_t)b; n->qe = (int8_t)e; n->is = 2e-14; n->bf = bf; n->br = 4.0; }

/* trim position that rings `times` as long as on the recorded machine. The ring doubles when the distance to the singing point halves; that point moves a
 * little with the size of the capacitors, because the coupling and bypass capacitors stay the same. Checked in tools/circuits/drummer1_check.py ring */
static double kd_trim_for(const kd_tone_def_t *d, double size, double times) {
    times = times < 1.0 ? 1.0 : times > 128.0 ? 128.0 : times;
    return (d->sing + d->slope * (size - 1.0)) * (1.0 - 1.0 / (times / d->dn + 1.0 / d->d1 - 1.0 / d->dn));
}

static int kd_build_tone(kd_stage_t *st, const kd_tone_def_t *d, double fs, double size, float times, int keep, int bias) {
    enum { RAIL, C, A, K, B, b, e, w, g, o, B2 }; kd_net_t n; memset(&n, 0, sizeof n); n.vcc = 24.0; n.nn = d->cx > 0 ? 11 : 10;
    double x = kd_trim_for(d, size, times), wd = M_PI * d->f0 / size / fs, s = size * d->tol * wd / tan(wd);          /* s: also undoes the 5 cent pitch error of the trapezoidal rule */
    kd_r(&n, KD_SUP, RAIL, d->rs); kd_r(&n, RAIL, KD_GND, d->load);                                   /* 6568 = 8.2k and 33k of the resting monostable; the snare shares with two more, the claves with their second transistor */
    kd_r(&n, A, K, d->ra1); kd_r(&n, K, KD_GND, d->ra2); kd_r(&n, B, KD_GND, d->rb); kd_r(&n, RAIL, b, d->rb1); kd_r(&n, b, KD_GND, d->rb2); kd_r(&n, RAIL, C, d->rc);
    kd_c(&n, C, A, d->ca * s); kd_c(&n, A, B, d->cb * s); kd_c(&n, d->cx > 0 ? B2 : B, b, d->cc * s); kd_c(&n, RAIL, KD_GND, d->cs);
    if (d->cx > 0) { kd_c(&n, B, B2, d->cx * s); kd_r(&n, B2, KD_GND, d->rbx); }
    if (d->rheo) { kd_r(&n, e, KD_GND, KD_POT * (1 - x)); kd_r(&n, w, KD_GND, 1e3); kd_r(&n, g, KD_GND, 1e3); }
    else { kd_r(&n, e, w, KD_POT * (1 - x) + .5); kd_r(&n, w, g, KD_POT * x + .5); kd_r(&n, g, KD_GND, d->re > 0 ? d->re : 1.0); kd_c(&n, w, KD_GND, d->cby); }
    if (d->co > 0) { kd_c(&n, C, o, d->co); kd_r(&n, o, KD_GND, d->ro); } else kd_r(&n, C, o, 1.0), kd_r(&n, o, KD_GND, 1e9);
    kd_u(&n, K, 1.0); n.ma = K; n.oa = o; n.ob = KD_GND; kd_bc108(&n, C, b, e, 300.0);
    return kd_stage_build(st, &n, fs, keep, bias);
}

static int kd_build_claves2(kd_stage_t *st, double fs) {                   /* the claves' second transistor: biased by 330k and 22k, hit through 120k: it clips */
    enum { RAIL, i, b, C, o }; kd_net_t n; memset(&n, 0, sizeof n); n.vcc = 11.1; n.nn = 5;
    kd_r(&n, KD_SUP, RAIL, 1.0); kd_r(&n, i, KD_GND, 120e3); kd_u(&n, i, 1.0 / 120e3); kd_c(&n, i, b, .033e-6);
    kd_r(&n, RAIL, b, 330e3); kd_r(&n, b, KD_GND, 22e3); kd_r(&n, RAIL, C, 3.9e3); kd_c(&n, C, o, .047e-6); kd_r(&n, o, KD_GND, 145e3);
    n.oa = o; n.ob = KD_GND; n.ma = KD_GND; kd_bc108(&n, C, b, KD_GND, 300.0); return kd_stage_build(st, &n, fs, 0, 1);
}

static int kd_build_gate(kd_stage_t *st, const kd_gate_def_t *d, double fs, double size, int on, int keep) {
    enum { nin, B, E, C, p, o }; kd_net_t n; memset(&n, 0, sizeof n); n.vcc = 17.0; n.nn = 6;
    kd_r(&n, nin, KD_GND, d->rin); kd_u(&n, nin, 1.0 / d->rin); kd_c(&n, nin, B, d->cin);
    kd_r(&n, KD_SUP, B, d->rbu); kd_r(&n, B, E, d->rbd); if (d->cbe > 0) kd_c(&n, B, E, d->cbe);
    kd_r(&n, KD_SUP, C, 8.2e3); kd_c(&n, C, p, 1e-9);
    if (d->c2 > 0) { kd_r(&n, p, KD_GND, 47e3); kd_c(&n, p, o, d->c2); kd_r(&n, o, KD_GND, 47e3); } else { kd_r(&n, p, KD_GND, 72.5e3); kd_r(&n, p, o, 1.0); kd_r(&n, o, KD_GND, 1e9); }
    /* reservoir: the diode and the saturated transistor give 0.35 V behind r1 + 40 ohms while the monostable is on */
    if (on) { kd_r(&n, E, KD_GND, d->r1 + 40.0); kd_c(&n, E, KD_GND, d->ce); } else { kd_r(&n, KD_SUP, E, 8.2e3 + d->r1 + d->r2); kd_c(&n, E, KD_GND, d->ce * size); }
    if (d->leak > 0) kd_r(&n, E, KD_GND, d->leak);
    n.oa = o; n.ob = KD_GND; n.ma = E; kd_bc108(&n, C, B, E, d->bf); return kd_stage_build(st, &n, fs, keep, 1);
}

static int kd_build_bell_osc(kd_stage_t *st, double fs, double size) {     /* 1178 Hz phase-shift oscillator, never at rest */
    enum { RAIL, C, A, B, b, e, m }; kd_net_t n; memset(&n, 0, sizeof n); n.vcc = 24.0; n.nn = 7; double wd = M_PI * 1178.3 / size / fs, s = size * wd / tan(wd);
    kd_r(&n, KD_SUP, RAIL, 1e3); kd_c(&n, RAIL, KD_GND, 250e-6); kd_c(&n, C, A, 3.9e-9 * s); kd_c(&n, A, B, 3.9e-9 * s); kd_c(&n, B, b, .10e-6 * s);
    kd_r(&n, A, KD_GND, 10e3); kd_r(&n, B, KD_GND, 10e3); kd_r(&n, RAIL, b, 27e3); kd_r(&n, b, KD_GND, 4.7e3); kd_r(&n, RAIL, C, 10e3); kd_r(&n, e, KD_GND, 2.2e3); kd_c(&n, e, KD_GND, 1e-6 * s); kd_c(&n, C, m, 10e-6); kd_r(&n, m, KD_GND, 185e3);      /* the mixing network loads it: 1178 Hz, 1149 without */
    n.oa = C; n.ob = KD_GND; n.ma = KD_GND; kd_bc108(&n, C, b, e, 300.0); return kd_stage_build(st, &n, fs, 0, 1);
}

static int kd_build_bell_gate(kd_stage_t *st, double fs) {                 /* S = base, e = emitter with its 1 uF, M = half supply */
    enum { RAIL, in, S, e, M, C, o, X }; kd_net_t n; memset(&n, 0, sizeof n); n.vcc = 24.0; n.nn = 8;
    kd_r(&n, KD_SUP, RAIL, 1e3); kd_r(&n, RAIL, M, 4.7e3); kd_r(&n, M, KD_GND, 4.7e3); kd_r(&n, RAIL, S, 33e3); kd_r(&n, S, M, 22e3);
    kd_r(&n, in, KD_GND, 71.7e3); kd_c(&n, in, S, 10e-6); kd_r(&n, S, KD_GND, 200e3);                /* the two 100k networks of the oscillators, joined at S */
    kd_r(&n, KD_SUP, X, 47e3); kd_r(&n, X, e, 33e3); kd_r(&n, e, M, 22e3); kd_c(&n, e, M, 1e-6); kd_r(&n, RAIL, C, 47e3); kd_c(&n, C, o, 180e-12); kd_r(&n, o, KD_GND, 13.6e3);
    kd_u(&n, in, 1.0); kd_u(&n, X, 1.0 / 25.3e3); n.oa = o; n.ob = KD_GND; n.ma = e; kd_bc108(&n, C, S, e, 300.0); return kd_stage_build(st, &n, fs, 0, 1);
}

static int kd_build_out(kd_stage_t *st, double fs) {                       /* DR5: the follower as a 100 ohm source, then 3.3k over 27 ohms */
    enum { RAIL, E, b, C, e, o }; kd_net_t n; memset(&n, 0, sizeof n); n.vcc = 24.0; n.nn = 6;
    kd_r(&n, KD_SUP, RAIL, 1e3); kd_r(&n, RAIL, KD_GND, 9.3e3); kd_c(&n, RAIL, KD_GND, 250e-6); kd_r(&n, E, KD_GND, 100.0); kd_u(&n, E, 1.0 / 100.0); kd_c(&n, E, b, 10e-6);
    kd_r(&n, RAIL, b, 120e3); kd_r(&n, b, KD_GND, 4.7e3); kd_r(&n, RAIL, C, 3.3e3); kd_r(&n, e, KD_GND, 27.0); kd_c(&n, C, o, .22e-6); kd_r(&n, o, KD_GND, 47e3);
    n.oa = o; n.ob = KD_GND; n.ma = KD_GND; kd_bc108(&n, C, b, e, 300.0); return kd_stage_build(st, &n, fs, 0, 1);
}

/* ---- control ----------------------------------------------------------------------------------------------------- */
static void kd_drums_init(kd_drums_t *d, double fs) {
    memset(d, 0, sizeof *d); d->fs = fs; d->seed = 0x1969D1u; d->noise_level = 0.44f;
    for (int i = 0; i < KD_NVOICE; i++) {
        const kd_voice_def_t *q = &KD_VOICES[i]; kd_dvoice_t *v = &d->v[i]; v->size_now = q->size; v->decay_now = 1.0f; v->sgain = 1.0f;
        if (q->tone >= 0) kd_build_tone(&v->st, &KD_TONES[q->tone], fs, q->size, 1.0f, 0, 1);
        if (q->tone == KT_CLAVES) kd_build_claves2(&v->st2, fs);
        if (q->gate >= 0) { kd_build_gate(&v->g_on, &KD_GATES[q->gate], fs, q->gsize, 1, 0); kd_build_gate(&v->g_off, &KD_GATES[q->gate], fs, q->gsize, 0, 0); }
        if (q->bell) { kd_build_bell_osc(&v->osc, fs, q->size); kd_build_bell_gate(&v->bell, fs); KD_W(v->osc, 0) = 1.0f; }
    }
    kd_build_out(&d->out, fs);
}

static void kd_drums_silence(kd_drums_t *d) {
    for (int i = 0; i < KD_NVOICE; i++) {
        kd_dvoice_t *v = &d->v[i]; kd_stage_t *all[4] = {&v->st, &v->st2, &v->g_off, &v->bell}; v->run = v->strike = v->mono = v->gate_run = v->bell_run = v->bell_mono = 0; v->x = 0.0f;
        for (int k = 0; k < 4; k++) { memset(all[k]->w, 0, sizeof all[k]->w); all[k]->be = all[k]->bc = all[k]->d1 = all[k]->d2 = all[k]->vm = 0.0f; }
    }
}

/* Levels against the bass drum so that, with the module's knobs where they stand by default, the kit has the balance of the recorded machine with its
 * nine pots at full. Snare and cymbals need little; the toms strike 7 to 9 dB harder in the machine than here, which is not explained. Voices 9 to 15 follow their parents */
static const float KD_BALANCE[KD_NVOICE] = {1.00f, 1.63f, 2.85f, 3.50f, 4.34f, 0.78f, 0.30f, 0.53f, 5.12f, 1.25f, 4.87f, 1.95f, 5.34f, 0.78f, 0.53f, 4.50f};
#define KD_SNARE_HISS 0.20f        /* the snare's noise against its tone */
static double kd_pot(const float lv[KD_NLEVEL], int i) { return lv[KD_VOICES[i].level]; }

/* the eight level knobs, 0..1, as the 50k pots: every pot loads the others a little through the mixing resistors */
static void kd_drums_levels(kd_drums_t *d, const float lv[KD_NLEVEL], int snap) {
    double g[KD_NVOICE], sum = 1.0 / 430e3;                                /* input of the follower */
    for (int i = 0; i < KD_NVOICE; i++) { double k = kd_pot(lv, i); g[i] = 1.0 / (KD_RMIX[i] + k * (1 - k) * 50e3); if (i < 9) sum += g[i]; }
    for (int i = 0; i < KD_NVOICE; i++) { int l = KD_VOICES[i].level; float wide = l == 4 || l == 6 ? lv[l] * sqrtf(lv[l]) : 1.0f;      /* claves and cow bell: quiet as in the machine at the default knob, 13 and 11 dB more at the top [choice] */
        d->mix_t[i] = (float)(kd_pot(lv, i) * g[i] / sum) * KD_BALANCE[i] * wide; if (snap) d->mix[i] = d->mix_t[i]; }
}

/* pitch = drift of the capacitors, 1.0 = none. times = All Decay, 1 to 128 */
static void kd_drums_tune(kd_drums_t *d, int i, float pitch, float times) {
    const kd_voice_def_t *q = &KD_VOICES[i]; kd_dvoice_t *v = &d->v[i]; float size = q->size / pitch;
    if (fabsf(size - v->size_now) < 2e-5f * size && fabsf(times - v->decay_now) < 2e-3f * times) return;
    /* the trim pot moves the bias only in the bass drum, where it is not bypassed; drift never does */
    if (q->tone >= 0) {
        /* near its singing point a full hit keeps the snare's tone going for ever, in the circuit too (docs, recordings): it stops at 4 times its ring. Its noise goes on */
        float ring = q->tone == KT_SNARE ? times / (1.0f + (times - 1.0f) * (1.0f / 4.0f)) : times; int moved = KD_TONES[q->tone].rheo && times != v->decay_now;
        kd_build_tone(&v->st, &KD_TONES[q->tone], d->fs, size, ring, 2, moved ? 1 : 2);                                /* the new rest point is taken at once: no thump */
    }
    if (q->gate >= 0 && times != v->decay_now) kd_build_gate(&v->g_off, &KD_GATES[q->gate], d->fs, q->gsize * powf(times, 0.44f), 0, 1);
    if (q->bell && size != v->size_now) { kd_stage_t s = v->osc; kd_build_bell_osc(&v->osc, d->fs, size); for (int k = 0; k < s.nc; k++) KD_W(v->osc, k) = KD_W(s, k); v->osc.be = s.be; v->osc.bc = s.bc; }
    v->size_now = size; v->decay_now = times;
}

/* velocity 0..1. The machine has one loudness; the module scales the strike over 10 dB as before */
static void kd_drums_trigger(kd_drums_t *d, int i, float vel) {
    const kd_voice_def_t *q = &KD_VOICES[i]; kd_dvoice_t *v = &d->v[i]; float s = 0.3f + 0.7f * vel; v->run = 1; v->vel = vel;
    if (q->tone >= 0) {
        const kd_tone_def_t *t = &KD_TONES[q->tone]; float rail = (float)v->st.cop[3];          /* the voice's own supply, from its operating point */
        /* the 3 ms wait of the monostable is left out on purpose (latency); what it leaves in the capacitor is kept */
        v->sgain = s; v->strike = (int)(0.012 * d->fs); v->kc = (float)t->kc; v->kr = (float)t->kr + 60.0f; v->cm = (float)t->cm; v->vc1 = 0.1f; v->soft = 0.0f;
        if (t->cm > 0) { v->vth = rail; v->rth = 8.2e3f; v->vkc = 0.1f + (float)KD_TON + (rail - 0.35f) * expf((float)(-t->t_on / ((t->kr + 60.0) * t->kc))); }
        else { v->vth = 0.65f + (rail - 0.65f) * (33.0f / 41.2f); v->rth = 6.57e3f; v->vkc = 0.1f + (float)KD_TON; }
    }
    if (q->gate >= 0) {
        if (!v->mono) { if (v->gate_run) for (int k = 0; k < v->g_on.nc; k++) KD_W(v->g_on, k) = KD_W(v->g_off, k) + (float)(v->g_off.cop[k] - v->g_on.cop[k]);
                        else for (int k = 0; k < v->g_on.nc; k++) KD_W(v->g_on, k) = (float)(v->g_off.cop[k] - v->g_on.cop[k]); }
        v->g_on.be = v->g_on.bc = v->g_on.d1 = v->g_on.d2 = 0.0f; v->mono = (int)(KD_GATES[q->gate].mono * d->fs); v->gate_run = 1; v->gfade = 1.0f; v->ggain = s;
    }
    if (q->bell) { v->bell_mono = (int)(KD_BELL_T * d->fs); v->bell_run = 1; v->ggain = s; }
}

/* ---- audio ------------------------------------------------------------------------------------------------------- */
static inline float kd_hp(float *y, float *x, float k, float in) { *y = k * (*y + in - *x); *x = in; return *y; }
static inline float kd_noise(kd_drums_t *d) {                              /* breakdown noise through two amplifiers */
    float n = 0.0f; for (int k = 0; k < 3; k++) { d->seed = d->seed * 1664525u + 1013904223u; n += (float)(int32_t)d->seed * 4.6566e-10f; }
    /* two recorded machines have plain noise (kurtosis 0) that falls steeply under 3 kHz: neither amplifier clips. 1.0 = 1 V rms before the high-passes */
    return kd_hp(&d->nh2, &d->nx2, d->nk2, kd_hp(&d->nh1, &d->nx1, d->nk1, n)) * d->nz;
}

#ifndef KD_SOFT
#define KD_SOFT 5500.0f           /* 1/s: the second transistor lets go of its collector over 0.2 ms, as its trigger pulse fades. Heard in the claves only */
#endif
static inline float kd_strike(kd_dvoice_t *v, float h) {                   /* current into the strike node, mean over the sample, from four substeps */
    float i, sum = 0.0f, vk = v->st.vm0 + kd_stage_node(&v->st), hs = h * 0.25f;
    for (int k = 0; k < 4; k++) {
        if (v->cm > 0.0f) {                                                 /* the collector charges its monostable capacitor through 8.2k */
            float gc = hs / v->cm, den = 1.0f / (1.0f + gc / v->rth), open; v->soft += (1.0f - v->soft) * hs * KD_SOFT; open = (v->vc1 + gc * v->vth * v->soft / v->rth) * den;
            i = (open - v->vkc - (float)KD_TON - vk) / (v->kr + v->st.Rm + hs / v->kc + gc * den); if (i < 0.0f) i = 0.0f;
            v->vc1 = open - gc * den * i;
        } else { i = (v->vth - v->vkc - (float)KD_TON - vk) / (v->rth + v->kr + v->st.Rm + hs / v->kc); if (i < 0.0f) i = 0.0f; }
        v->vkc += i * hs / v->kc; sum += i;
    }
    return sum * 0.25f * v->sgain;
}

static void kd_gate_release(kd_dvoice_t *v) {                              /* the monostable lets go: same capacitor voltages, other resistors */
    for (int c = 0; c < v->g_on.nc; c++) KD_W(v->g_off, c) = KD_W(v->g_on, c) + (float)(v->g_on.cop[c] - v->g_off.cop[c]);
    v->g_off.be = v->g_on.be + (float)(v->g_on.vbe0 - v->g_off.vbe0); v->g_off.bc = v->g_on.bc + v->g_on.vbc0 - v->g_off.vbc0;
}

static inline float kd_clamp(float vo, float r) {                          /* two germanium junctions in series from ground: i = Is (e^(-v / 2nVT) - 1), v = vo + r i */
    const float Is = 1.0e-6f, a = 15.47f; float v = vo > -0.35f ? vo : -0.35f, i = 0.0f;
    for (int k = 0; k < 4; k++) { float e = Is * kd_expf(-v * a); i = e - Is; float f = v - vo - r * i; v -= f / (1.0f + r * a * e); }
    return i > 0.0f ? i : 0.0f;
}

/* 33 pF into the pot is a differentiator: the trapezoidal rule makes it too bright near Nyquist (+4.6 dB at 15 kHz). This brings it back within 1 dB to 18 kHz */
static inline float kd_untilt(kd_dvoice_t *v, float x) { float y = 0.625f * x + 0.375f * v->hz1; v->hz1 = x; return y; }

static inline float kd_bell_tick(kd_dvoice_t *v, float h) {
    /* envelope node X: held low, back up through 47k and 1 uF (25 ms). The drawing is not consistent here: docs, doubt 1 */
    float xt = 0.0f, xk = 0.0009f; if (v->bell_mono > 0) { xt = -KD_BELL_X; xk = 0.3f; if (--v->bell_mono == 0) v->x *= KD_BELL_R; }
    v->x += (xt - v->x) * xk;
    v->e_ph += 293.4f * h / v->size_now; if (v->e_ph >= 1.0f) v->e_ph -= 1.0f;
    v->sq += v->e_ph < 0.79f ? (10.8f - v->sq) * 0.197f : (0.0f - v->sq) * 0.9f;                       /* 2.2k and 47 nF round the rise */
    float u[2]; v->osc_out = kd_stage_tick(&v->osc, NULL); u[0] = v->osc_out * 1.82e-6f + (v->sq - 8.0f) * 3.33e-6f; u[1] = v->x;
    /* at rest the drawn bias lets the oscillators through, 21 dB under the hit. We let that leak die, from the moment the monostable lets go: a drum module is silent between hits */
    if (v->bell_mono > 0) v->bfade = 1.0f; else v->bfade *= 0.9997f;
    return kd_stage_tick(&v->bell, u) * v->bfade;
}

/* adds n samples of every sounding drum to the summing point, then runs the output transistor. out: 1.0 = KD_FULL volts */
static void kd_drums_render(kd_drums_t *d, float *out, int n) {
    float h = (float)(1.0 / d->fs), nz[128], bus[128], line[128]; int need = 0;
    if (n > 128) n = 128;
    if (d->nk1 == 0.0f) { d->nk1 = expf(-6.2831853f * 2400.0f * h); d->nk2 = expf(-6.2831853f * 2300.0f * h); d->nz = 1.0f; }
    for (int i = 0; i < KD_NVOICE; i++) need |= d->v[i].gate_run;
    if (need) { float g = d->noise_level; for (int k = 0; k < n; k++) nz[k] = kd_noise(d) * g; }
    memset(bus, 0, sizeof bus); for (int k = 0; k < n; k++) line[k] = 1.0f;
    for (int i = 0; i < KD_NVOICE; i++) {
        kd_dvoice_t *v = &d->v[i]; const kd_voice_def_t *q = &KD_VOICES[i]; float m = d->mix[i], dm = (d->mix_t[i] - m) / (float)n; d->mix[i] = d->mix_t[i];
        if (!v->run) continue;
        float pk = 0.0f;
        for (int k = 0; k < n; k++) {
            float y = 0.0f; m += dm;
            if (q->tone >= 0) {
                float is = 0.0f; if (v->strike > 0) { v->strike--; is = kd_strike(v, h); }
                /* the two strike diodes conduct when the node swings under ground: the snare and long rings reach them */
                if (v->st.vm < -0.1f) is += kd_clamp(v->st.vm0 + kd_stage_node(&v->st), v->st.Rm);
                y = kd_stage_tick(&v->st, &is);
                if (q->tone == KT_CLAVES) y = kd_stage_tick(&v->st2, &y);
                y *= q->tone == KT_BASS ? 1.0f : q->tone == KT_SNARE ? 0.28f : 0.333f;                /* series resistor into the pot */
            }
            if (v->gate_run) {
                float z, nn = nz[k];
                /* one noise line for all: while the snare's gate conducts it takes a quarter of it from the cymbals */
                if (q->gate == KG_SNARE) { float e = v->mono > 0 ? 6.0f : v->g_off.vm0 + v->g_off.vm, c = (15.0f - e) * 0.2f; line[k] = 1.0f - 0.25f * (c < 0.0f ? 0.0f : c > 1.0f ? 1.0f : c); } else nn *= line[k];
                if (v->mono > 0) { z = kd_stage_tick(&v->g_on, &nn);
                    if (--v->mono == 0) kd_gate_release(v); }
                else z = kd_stage_tick(&v->g_off, &nn);
                /* a gate at rest still leaks a little hiss, 65 dB down. A drum module is silent between hits: once closed, it fades */
                if (v->mono <= 0 && v->g_off.be < 0.01f) v->gfade *= 0.9995f;
                z *= v->ggain * v->gfade;
                if (q->gate == KG_SNARE) y += z * 0.117f * KD_SNARE_HISS;                               /* 47k into the snare's joint, then its pot */
                else y = kd_untilt(v, z);
            }
            if (v->bell_run) {
                y = kd_untilt(v, kd_bell_tick(v, h)) * 0.333f * v->ggain;
            }
            float a = fabsf(y); if (a > pk) pk = a;
            bus[k] += y * m;
        }
        v->peak = pk;
        if (v->bell_run && v->bell_mono <= 0 && v->bfade < 3e-4f) { v->bell_run = 0; pk = 0.0f; }          /* the oscillators stay where they are */
        if (pk < 2e-5f && v->strike <= 0 && v->mono <= 0 && v->bell_mono <= 0) {                       /* 100 dB under a hit: asleep */
            int busy = v->gate_run && v->gfade > 1e-3f; if (!busy && !v->bell_run) {
                v->run = v->gate_run = v->bell_run = 0; memset(v->st.w, 0, sizeof v->st.w); v->st.be = v->st.bc = v->st.d1 = v->st.d2 = 0.0f; }
        }
    }
    for (int k = 0; k < n; k++) out[k] = kd_stage_tick(&d->out, &bus[k]) * (1.0f / KD_FULL);           /* polarity as recorded */
}
#endif
