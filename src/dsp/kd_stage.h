/* kd_stage.h: a one-transistor circuit, solved in real time from its netlist.  Filliformes, MIT.
 *
 * Every sound circuit of the 1969 Drummer One is one transistor with resistors and capacitors around it. This file takes
 * the parts list of such a stage and builds the matrices of the nodal DK method (Yeh 2010): trapezoidal capacitors, and
 * an implicit solution of the transistor (Ebers-Moll, both junctions, so that cut-off and saturation are the real ones).
 * No unit delay anywhere in the loop: a stage held just under oscillation rings at the pitch and length the parts give.
 *
 * kd_stage_build() may run on the audio thread: no allocation, about 5 us on the Move. It keeps the running state.
 * States are deviations from the operating point, in volts, so float is enough next to 10 V of bias.
 */
#ifndef KD_STAGE_H
#define KD_STAGE_H
#include <math.h>
#include <string.h>
#include <stdint.h>

#define KD_VT   0.02585
#define KD_NN   12            /* nodes at most */
#define KD_NC   7             /* capacitors at most */
#define KD_NU   2             /* moving inputs at most */
#define KD_NE   20            /* elements at most */
#define KD_GND  (-1)
#define KD_SUP  (-2)          /* the supply of the netlist (kd_net_t.vcc) */

typedef struct { int8_t a, b; double v; } kd_el_t;
typedef struct {
    double  vcc;                       /* volts at KD_SUP */
    int     nn, nr, nc, nu;
    kd_el_t r[KD_NE];                  /* resistors: a or b may be KD_GND or KD_SUP */
    kd_el_t c[KD_NC];                  /* capacitors: a or b may be KD_GND */
    kd_el_t u[KD_NU];                  /* inputs: current v * u flows into node a (a source behind R: v = 1/R, and R to ground in r[]) */
    int8_t  qc, qb, qe;                /* transistor */
    double  is, bf, br;
    int8_t  oa, ob;                    /* output = V(oa) - V(ob) */
    int8_t  ma;                        /* monitored node (strike, clamp), or KD_GND */
} kd_net_t;

typedef float kd_v4 __attribute__((vector_size(16)));
typedef struct {
    /* one stacked matrix, by columns, 12 rows: 0-6 new capacitor states, 8-9 junction voltages, 10 output, 11 monitored node */
    kd_v4 cw[KD_NC][3], cu[KD_NU][3], ci[2][3], w[2];
    int   nc, nu;
    float K11, K12, K22, kf;                                   /* junction voltages = P w + Pu u - K di; kf = forward-region factor */
    float i0, b0, ir0, is, vbc0, af, ar;                       /* bias current and its logarithm, collector junction current at rest, saturation, 1 + 1/bf, 1 + 1/br */
    float Rm, vm0, vout0, vm;                                  /* monitored node: resistance, rest voltage; output at rest; node now (deviation) */
    float be, bc, d1, d2;
    double cop[KD_NC], vbe0;                                   /* capacitor voltages and base voltage at rest */
} kd_stage_t;

static inline float kd_expf(float x) {                         /* relative error 3e-6 over the range used here */
    if (x < -80.0f) return 0.0f;
    if (x > 60.0f) x = 60.0f;
    float t = x * 1.44269504f, fl = floorf(t), f = t - fl;
    float p = 1.0f + f * (0.693147180f + f * (0.240226507f + f * (0.0555041087f + f * (0.00961812911f + f * (0.00133335581f + f * 0.000154035304f)))));
    union { float f; int32_t i; } u; u.f = p; u.i += (int32_t)((uint32_t)(int32_t)fl << 23); return u.f;
}

/* invert the n x n matrix a in place; returns 0 when singular */
static int kd_invert(double a[KD_NN][KD_NN], int n) {
    int pr[KD_NN];
    for (int k = 0; k < n; k++) {
        int p = k; double m = fabs(a[k][k]);
        for (int i = k + 1; i < n; i++) if (fabs(a[i][k]) > m) { m = fabs(a[i][k]); p = i; }
        if (!(m > 1e-15)) return 0;
        pr[k] = p;
        if (p != k) for (int j = 0; j < n; j++) { double t = a[k][j]; a[k][j] = a[p][j]; a[p][j] = t; }
        double d = 1.0 / a[k][k]; a[k][k] = 1.0;
        for (int j = 0; j < n; j++) a[k][j] *= d;
        for (int i = 0; i < n; i++) if (i != k) { double f = a[i][k]; a[i][k] = 0.0; for (int j = 0; j < n; j++) a[i][j] -= f * a[k][j]; }
    }
    for (int k = n - 1; k >= 0; k--) if (pr[k] != k) for (int i = 0; i < n; i++) { double t = a[i][k]; a[i][k] = a[i][pr[k]]; a[i][pr[k]] = t; }
    return 1;
}

static void kd_stamp(double g[KD_NN][KD_NN], int a, int b, double y) {
    if (a >= 0) g[a][a] += y;
    if (b >= 0) g[b][b] += y;
    if (a >= 0 && b >= 0) { g[a][b] -= y; g[b][a] -= y; }
}

/* build the matrices. fs = sample rate. keep = 1: the capacitors keep their voltages; 2: their distance from the rest point, wherever that
 * has moved (a knob moves while the drum rings: no thump).
 * bias = 1: find the operating point; 2: only capacitors changed, the operating point of the last build still holds (saves most of the time). Returns 0 on failure. */
static int kd_stage_build(kd_stage_t *s, const kd_net_t *n, double fs, int keep, int bias) {
    double gr[KD_NN][KD_NN], S[KD_NN][KD_NN], js[KD_NN], v[KD_NN]; int N = n->nn;
    double old[KD_NC]; for (int i = 0; i < KD_NC; i++) old[i] = keep ? s->cop[i] : 0.0;
    memset(gr, 0, sizeof gr); memset(js, 0, sizeof js); memset(v, 0, sizeof v);
    for (int i = 0; i < n->nr; i++) {
        double y = 1.0 / n->r[i].v; kd_stamp(gr, n->r[i].a, n->r[i].b, y);
        if (n->r[i].a == KD_SUP && n->r[i].b >= 0) js[n->r[i].b] += y * n->vcc;
        if (n->r[i].b == KD_SUP && n->r[i].a >= 0) js[n->r[i].a] += y * n->vcc;
    }
    for (int i = 0; i < N; i++) gr[i][i] += 1e-12;
#define KD_V(x, k) ((k) >= 0 ? (x)[k] : 0.0)
    double vbe = s->vbe0, vbc = s->vbc0;
    if (bias == 1) {                                                /* operating point: capacitors open */
        double T[KD_NN][KD_NN]; memcpy(T, gr, sizeof T); if (!kd_invert(T, N)) return 0;
        /* reduce to the two junctions: v = v_open - K i */
        double vo[KD_NN]; for (int i = 0; i < N; i++) { vo[i] = 0; for (int j = 0; j < N; j++) vo[i] += T[i][j] * js[j]; }
#define KD_T(a, b) ((a) >= 0 && (b) >= 0 ? T[a][b] : 0.0)
        int B = n->qb, E = n->qe, C = n->qc;
        double p1 = KD_V(vo, B) - KD_V(vo, E), p2 = KD_V(vo, B) - KD_V(vo, C);
        double k11 = KD_T(B, B) - KD_T(B, E) - KD_T(E, B) + KD_T(E, E), k12 = KD_T(B, B) - KD_T(B, C) - KD_T(E, B) + KD_T(E, C), k22 = KD_T(B, B) - KD_T(B, C) - KD_T(C, B) + KD_T(C, C);
        double x = p1 < 0.62 ? p1 : 0.62, y = p2 < 0.0 ? p2 : 0.0;
        for (int it = 0; it < 200; it++) {
            double IF = n->is * exp((x < 1.0 ? x : 1.0) / KD_VT), IR = n->is * exp((y < 1.0 ? y : 1.0) / KD_VT), af = 1 + 1 / n->bf, ar = 1 + 1 / n->br;
            double i1 = af * IF - IR, i2 = ar * IR - IF, r1 = x - p1 + k11 * i1 + k12 * i2, r2 = y - p2 + k12 * i1 + k22 * i2, gf = IF / KD_VT, gR = IR / KD_VT;
            double a = 1 + (k11 * af - k12) * gf, b = (k12 * ar - k11) * gR, c = (k12 * af - k22) * gf, d = 1 + (k22 * ar - k12) * gR, D = a * d - b * c;
            double dx = (d * r1 - b * r2) / D, dy = (a * r2 - c * r1) / D, m = 0.05;
            if (dx < -m) dx = -m;                              /* upward steps of a junction are limited, downward ones are safe */
            if (dy < -m && y - dy > 0.3) dy = y < 0.3 ? y - 0.35 : -m;      /* both junctions: small steps once they conduct */
            if (dx > 0.3) dx = 0.3;
            if (dy > 0.3 && y > 0.0) dy = 0.3;
            x -= dx; y -= dy; if (fabs(dx) + fabs(dy) < 1e-12) break;
        }
        vbe = x; vbc = y;
        double IF = n->is * exp(x / KD_VT), IR = n->is * exp(y / KD_VT), i1 = (1 + 1 / n->bf) * IF - IR, i2 = (1 + 1 / n->br) * IR - IF;
        double j[KD_NN]; memcpy(j, js, sizeof j); j[B] -= i1 + i2; if (E >= 0) j[E] += i1; if (C >= 0) j[C] += i2;
        for (int i = 0; i < N; i++) { v[i] = 0; for (int k = 0; k < N; k++) v[i] += T[i][k] * j[k]; }
        s->i0 = (float)IF;
    }
    s->vbe0 = vbe; s->vbc0 = (float)vbc; s->is = (float)n->is; s->af = (float)(1 + 1 / n->bf); s->ar = (float)(1 + 1 / n->br);
    s->nc = n->nc; s->nu = n->nu;
    memcpy(S, gr, sizeof S);
    for (int i = 0; i < n->nc; i++) kd_stamp(S, n->c[i].a, n->c[i].b, 2.0 * n->c[i].v * fs);
    if (!kd_invert(S, N)) return 0;
#define KD_S(a, b) ((a) >= 0 && (b) >= 0 ? S[a][b] : 0.0)
#define KD_PP(a, b, c, d) (KD_S(a, c) - KD_S(a, d) - KD_S(b, c) + KD_S(b, d))      /* voltage a-b per ampere through c-d */
    int B = n->qb, E = n->qe, C = n->qc, ta[12], tb[12]; double old_w[8];
    for (int i = 0; i < 8; i++) old_w[i] = keep ? ((float *)s->w)[i] : 0.0;
    memset(s->cw, 0, sizeof s->cw); memset(s->cu, 0, sizeof s->cu); memset(s->ci, 0, sizeof s->ci); memset(s->w, 0, sizeof s->w);
    for (int r = 0; r < 12; r++) { ta[r] = tb[r] = KD_GND; if (r < n->nc) { ta[r] = n->c[r].a; tb[r] = n->c[r].b; } }
    ta[8] = B; tb[8] = E; ta[9] = B; tb[9] = C; ta[10] = n->oa; tb[10] = n->ob; ta[11] = n->ma;
    for (int r = 0; r < 12; r++) {                             /* row r = voltage between ta and tb; a capacitor state is 2 v - w */
        double f = r < 7 ? 2.0 : 1.0; if (r == 7 || (r < 7 && r >= n->nc)) continue;
        for (int j = 0; j < n->nc; j++) ((float *)s->cw[j])[r] = (float)(f * KD_PP(ta[r], tb[r], n->c[j].a, n->c[j].b) * 2.0 * n->c[j].v * fs - (r == j));
        for (int k = 0; k < n->nu; k++) ((float *)s->cu[k])[r] = (float)(f * n->u[k].v * KD_PP(ta[r], tb[r], n->u[k].a, KD_GND));
        ((float *)s->ci[0])[r] = (float)(-f * KD_PP(ta[r], tb[r], B, E)); ((float *)s->ci[1])[r] = (float)(-f * KD_PP(ta[r], tb[r], B, C));
    }
    for (int k = 0; k < 2; k++) ((float *)s->ci[k])[8] = ((float *)s->ci[k])[9] = 0.0f;      /* the junctions feel themselves through K, in kd_solve */
    for (int i = 0; i < n->nc; i++) { if (bias == 1) s->cop[i] = KD_V(v, n->c[i].a) - KD_V(v, n->c[i].b); ((float *)s->w)[i] = (float)(keep == 2 ? old_w[i] : keep ? old_w[i] + old[i] - s->cop[i] : 0.0); }
    s->K11 = (float)KD_PP(B, E, B, E); s->K12 = (float)KD_PP(B, E, B, C); s->K22 = (float)KD_PP(B, C, B, C); s->kf = s->K11 * s->af - s->K12; s->b0 = (float)(log(n->is) + vbe / KD_VT); s->ir0 = vbc > 0.2 ? (float)(n->is * exp(vbc / KD_VT)) : 0.0f;
    s->Rm = (float)KD_S(n->ma, n->ma);
    if (bias == 1) { s->vout0 = (float)(KD_V(v, n->oa) - KD_V(v, n->ob)); s->vm0 = (float)KD_V(v, n->ma); }
    if (!keep) { s->be = s->bc = s->d1 = s->d2 = s->vm = 0.0f; }
    return 1;
}

/* the transistor: find the junction deviations that satisfy the network. p1, p2 = open-circuit junction voltages */
static inline void kd_solve(kd_stage_t *s, float p1, float p2) {
    const float iv = (float)(1.0 / KD_VT); float x = s->be, e = 0.0f, d = 0.0f;       /* forward region: x + kf (I(x) - i0) = p1, one equation; I = e^(x / VT + b0) */
    const float p0 = p1; p1 -= (s->K11 - s->K12 * s->ar) * s->ir0;
    if (x > p1 && p1 > 0.0f) x = p1;
    for (int it = 0; it < 10; it++) {
        e = kd_expf(x * iv + s->b0); d = (x - p1 + s->kf * (e - s->i0)) / (1.0f + s->kf * e * iv);
        if (d < -0.05f && p1 > 0.0f) { x = (float)KD_VT * (logf(p1 / s->kf + s->i0 + 1e-30f) - s->b0); if (x > p1) x = p1; continue; }     /* a jump: restart from the upper bound, Newton then falls onto the root */
        x -= d; if (d < 1.5e-4f && d > -1.5e-4f) break;
    }
    d *= iv; float dIF = e * (1.0f - d + 0.5f * d * d) - s->i0, i1 = s->af * dIF + s->ir0, i2 = -dIF - s->ar * s->ir0;     /* last step by series: saves an exponential */
    float y = p2 - s->K12 * i1 - s->K22 * i2;
    if (s->vbc0 + y > 0.33f) {                                             /* collector junction conducts: both equations */
        float ylim = s->vbc0 + s->bc > 0.33f ? s->bc : 0.45f - s->vbc0; y = y < ylim ? y : ylim;
        for (int it = 0; it < 24; it++) {
            float IF = kd_expf(x * iv + s->b0), IR = s->is * kd_expf((s->vbc0 + y) * iv);
            i1 = s->af * (IF - s->i0) - (IR - s->ir0); i2 = s->ar * (IR - s->ir0) - (IF - s->i0);
            float r1 = x - p0 + s->K11 * i1 + s->K12 * i2, r2 = y - p2 + s->K12 * i1 + s->K22 * i2, gf = IF * iv, gr = IR * iv;
            float a = 1.0f + (s->K11 * s->af - s->K12) * gf, b = (s->K12 * s->ar - s->K11) * gr, c = (s->K12 * s->af - s->K22) * gf, dd = 1.0f + (s->K22 * s->ar - s->K12) * gr, D = 1.0f / (a * dd - b * c);
            float dx = (dd * r1 - b * r2) * D, dy = (a * r2 - c * r1) * D;
            if (dx < -0.06f) dx = -0.06f;
            if (dy < -0.06f) dy = -0.06f;
            x -= dx; y -= dy; if (fabsf(dx) + fabsf(dy) < 2e-5f) break;
        }
        float IF = kd_expf(x * iv + s->b0), IR = s->is * kd_expf((s->vbc0 + y) * iv); i1 = s->af * (IF - s->i0) - (IR - s->ir0); i2 = s->ar * (IR - s->ir0) - (IF - s->i0);
    }
    s->be = x; s->bc = y; s->d1 = i1; s->d2 = i2;
}

/* one sample. u = the moving inputs. Returns the deviation of the output from its rest voltage */
static inline float kd_stage_tick(kd_stage_t *s, const float *u) {
    const float *w = (const float *)s->w; kd_v4 a0 = s->cw[0][0] * w[0], a1 = s->cw[0][1] * w[0], a2 = s->cw[0][2] * w[0];
    for (int j = 1; j < s->nc; j++) { a0 += s->cw[j][0] * w[j]; a1 += s->cw[j][1] * w[j]; a2 += s->cw[j][2] * w[j]; }
    for (int k = 0; k < s->nu; k++) { a0 += s->cu[k][0] * u[k]; a1 += s->cu[k][1] * u[k]; a2 += s->cu[k][2] * u[k]; }
    kd_solve(s, a2[0], a2[1]);
    s->w[0] = a0 + s->ci[0][0] * s->d1 + s->ci[1][0] * s->d2; s->w[1] = a1 + s->ci[0][1] * s->d1 + s->ci[1][1] * s->d2;
    a2 += s->ci[0][2] * s->d1 + s->ci[1][2] * s->d2; s->vm = a2[3]; return a2[2];
}

/* the monitored node of the next sample before its inputs, with the transistor as it is now (deviation from rest) */
static inline float kd_stage_node(const kd_stage_t *s) {
    float v = s->ci[0][2][3] * s->d1 + s->ci[1][2][3] * s->d2; for (int i = 0; i < s->nc; i++) v += s->cw[i][2][3] * ((const float *)s->w)[i]; return v;
}
#endif
