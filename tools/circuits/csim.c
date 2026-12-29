/* csim.c: fast inner loop of circuit_sim.py (R, C, V, diode, BJT with base-emitter breakdown). Filliformes, MIT.
 * gcc -O2 -shared -fPIC -o csim.so csim.c -lm      node -1 = ground, unknowns = nodes then source currents */
#include <math.h>
#include <string.h>
#define MX 64
#define VT 0.02585
typedef struct { int nR; const int *Ra, *Rb; const double *R; int nC; const int *Ca, *Cb; const double *C; int nV; const int *Vn; int nD; const int *Da, *Dk; const double *DIs, *Dnvt;
                 int nQ; const int *Qc, *Qb, *Qe; const double *Qs, *QIs, *Qbf, *Qbr, *Qbv; int N; } net_t;

static int solve(double A[MX][MX + 1], int n) {
    for (int k = 0; k < n; k++) {
        int p = k; double m = fabs(A[k][k]);
        for (int i = k + 1; i < n; i++) if (fabs(A[i][k]) > m) { m = fabs(A[i][k]); p = i; }
        if (!(m > 1e-18)) return 0;
        if (p != k) for (int j = k; j <= n; j++) { double t = A[k][j]; A[k][j] = A[p][j]; A[p][j] = t; }
        for (int i = k + 1; i < n; i++) { double f = A[i][k] / A[k][k]; if (f != 0.0) for (int j = k; j <= n; j++) A[i][j] -= f * A[k][j]; }
    }
    for (int k = n - 1; k >= 0; k--) { double s = A[k][n]; for (int j = k + 1; j < n; j++) s -= A[k][j] * A[j][n]; A[k][n] = s / A[k][k]; }
    return 1;
}
static double limit(double vn, double vo, double vt, double vc) {
    if (vn > vc && fabs(vn - vo) > 2 * vt) { if (vo > 0) { double a = 1 + (vn - vo) / vt; vn = a > 0 ? vo + vt * log(a) : vc; } else vn = vt * log(vn / vt > 1e-9 ? vn / vt : 1e-9); }
    return vn > 1.15 ? 1.15 : vn;
}
#define G(a, b, y) do { int a_ = (a), b_ = (b); double y_ = (y); if (a_ >= 0) A[a_][a_] += y_; if (b_ >= 0) A[b_][b_] += y_; if (a_ >= 0 && b_ >= 0) { A[a_][b_] -= y_; A[b_][a_] -= y_; } } while (0)
#define ADD(r, c, y) do { if ((r) >= 0 && (c) >= 0) A[r][c] += (y); } while (0)
#define RHS(r, y) do { if ((r) >= 0) A[r][M] += (y); } while (0)
#define XV(k) ((k) >= 0 ? x[k] : 0.0)

/* one time step; cv, ci = capacitor voltages and currents (updated on success), j = junction memory */
static int step(const net_t *n, double h, int trap, const double *vs, double *x0, double *cv, double *ci, double *jm) {
    static double A[MX][MX + 1]; int M = n->N + n->nV; double x[MX], q[MX * 2]; memcpy(x, x0, sizeof(double) * M); memcpy(q, jm, sizeof(double) * (n->nD + 3 * n->nQ));
    static double B[MX][MX + 1]; memset(B, 0, sizeof B);
    { double (*S)[MX + 1] = B;
#undef G
#define G(a, b, y) do { int a_ = (a), b_ = (b); double y_ = (y); if (a_ >= 0) S[a_][a_] += y_; if (b_ >= 0) S[b_][b_] += y_; if (a_ >= 0 && b_ >= 0) { S[a_][b_] -= y_; S[b_][a_] -= y_; } } while (0)
      for (int i = 0; i < n->nR; i++) G(n->Ra[i], n->Rb[i], 1 / n->R[i]);
      for (int i = 0; i < n->N; i++) S[i][i] += 1e-12;
      for (int i = 0; i < n->nC; i++) { double g = (trap ? 2 : 1) * n->C[i] / h, I = g * cv[i] + (trap ? ci[i] : 0); G(n->Ca[i], n->Cb[i], g); if (n->Ca[i] >= 0) S[n->Ca[i]][M] += I; if (n->Cb[i] >= 0) S[n->Cb[i]][M] -= I; }
      for (int k = 0; k < n->nV; k++) { S[n->Vn[k]][n->N + k] += 1; S[n->N + k][n->Vn[k]] += 1; S[n->N + k][M] = vs[k]; } }
    for (int it = 0; it < 100; it++) {
        double (*S)[MX + 1] = A; memcpy(A, B, sizeof A);
        for (int i = 0; i < n->nD; i++) {
            int a = n->Da[i], k = n->Dk[i]; double Is = n->DIs[i], nv = n->Dnvt[i], v = limit(XV(a) - XV(k), q[i], nv, nv * log(nv / (1.414 * Is))); q[i] = v;
            double e = exp(v / nv < 60 ? v / nv : 60), y = Is * e / nv + 1e-12, I = Is * (e - 1) - y * v; G(a, k, y); RHS(a, -I); RHS(k, I);
        }
        for (int i = 0; i < n->nQ; i++) {
            int c = n->Qc[i], b = n->Qb[i], e = n->Qe[i]; double s = n->Qs[i], Is = n->QIs[i], bf = n->Qbf[i], br = n->Qbr[i], *jq = q + n->nD + 3 * i, vc = VT * log(VT / (1.414 * Is));
            double vbe = limit(s * (XV(b) - XV(e)), jq[0], VT, vc), vbc = limit(s * (XV(b) - XV(c)), jq[1], VT, vc); jq[0] = vbe; jq[1] = vbc;
            double ee = exp(vbe / VT > -80 ? vbe / VT : -80), ec = exp(vbc / VT > -80 ? vbc / VT : -80), IF = Is * (ee - 1), IR = Is * (ec - 1), gf = Is * ee / VT + 1e-13, gr = Is * ec / VT + 1e-13;
            double c1 = gf, c2 = -gr * (1 + 1 / br), b1 = gf / bf, b2 = gr / br, ic = IF - IR * (1 + 1 / br) - c1 * vbe - c2 * vbc, ib = IF / bf + IR / br - b1 * vbe - b2 * vbc;
            ADD(c, b, c1 + c2); ADD(c, e, -c1); ADD(c, c, -c2); RHS(c, -s * ic); ADD(b, b, b1 + b2); ADD(b, e, -b1); ADD(b, c, -b2); RHS(b, -s * ib);
            ADD(e, b, -(c1 + c2 + b1 + b2)); ADD(e, e, c1 + b1); ADD(e, c, c2 + b2); RHS(e, s * (ic + ib));
            if (n->Qbv[i] > 0) { double nv = 0.05, v = limit(s * (XV(e) - XV(b)) - n->Qbv[i], jq[2], nv, 0.6); jq[2] = v; double E = exp(v / nv > -60 ? v / nv : -60), y = 1e-9 * E / nv + 1e-13, I = 1e-9 * E - y * (v + n->Qbv[i]); G(e, b, y); RHS(e, -s * I); RHS(b, s * I); }
        }
        if (!solve(A, M)) return 0;
        double dx = 0; for (int i = 0; i < n->N; i++) { double d = fabs(A[i][M] - x[i]); if (d > dx) dx = d; }
        double w = it < 30 ? 1.0 : 0.5; for (int i = 0; i < M; i++) x[i] += w * (A[i][M] - x[i]);
        if (dx < 1e-7) {
            for (int i = 0; i < n->nC; i++) { double v = XV(n->Ca[i]) - XV(n->Cb[i]); ci[i] = trap ? 2 * n->C[i] / h * (v - cv[i]) - ci[i] : n->C[i] / h * (v - cv[i]); cv[i] = v; }
            memcpy(x0, x, sizeof(double) * M); memcpy(jm, q, sizeof(double) * (n->nD + 3 * n->nQ)); return 1;
        }
    }
    return 0;
}
/* vtab: nV values per step. Returns the number of steps that needed splitting, or -1 */
int csim_run(const net_t *n, double h, int trap, int steps, const double *vtab, double *x, double *cv, double *ci, double *jm, int np, const int *probe, double *out) {
    int hard = 0;
    for (int k = 0; k < steps; k++) {
        const double *vs = vtab + (long)k * n->nV;
        if (!step(n, h, trap, vs, x, cv, ci, jm)) {
            int m = 16, ok = 1; hard++;
            for (int r = 0; r < 3; r++, m *= 16) { double x1[MX], a[MX], b[MX], j[MX * 2]; memcpy(x1, x, sizeof x1); memcpy(a, cv, sizeof(double) * n->nC); memcpy(b, ci, sizeof(double) * n->nC); memcpy(j, jm, sizeof(double) * (n->nD + 3 * n->nQ)); ok = 1;
                for (int i = 0; i < m && ok; i++) ok = step(n, h / m, 0, vs, x1, a, b, j);
                if (ok) { memcpy(x, x1, sizeof(double) * (n->N + n->nV)); memcpy(cv, a, sizeof(double) * n->nC); memcpy(ci, b, sizeof(double) * n->nC); memcpy(jm, j, sizeof(double) * (n->nD + 3 * n->nQ)); break; } }
            if (!ok) return -1 - k;
        }
        for (int i = 0; i < np; i++) out[(long)k * np + i] = probe[i] >= 0 ? x[probe[i]] : 0;
    }
    return hard;
}
