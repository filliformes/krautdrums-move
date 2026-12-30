/* port_check.c: the engine outside the Move. Plays both engines and every effect, compares the level in nine octaves with the
 * reference build (gcc, as for the Move), and looks at what silence costs. Filliformes, MIT.
 *   cc -O2 -ffast-math -o port_check tools/port_check.c src/dsp/krautdrums.c src/dsp/kd_classic.c -lm && ./port_check
 * It is also the shortest example of a host: create, set, midi, render.
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { uint32_t v; void *(*create)(const char *, const char *); void (*destroy)(void *); void (*midi)(void *, const uint8_t *, int, int); void (*set)(void *, const char *, const char *); int (*get)(void *, const char *, char *, int); void *err; void (*render)(void *, int16_t *, int); } api_t;
api_t *move_plugin_init_v2(const void *);
static float bpm(void) { return 118.0f; }
static struct { uint32_t v; int sr, fr; void *mem; int oo, io; void *log, *a, *b, *c, *m1, *m2, *m3; float (*bpm)(void); void *pad[8]; } host = {2, 44100, 128, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, bpm, {0}};
static const struct { const char *name, *set; float want[9]; } T[] = {
#include "port_check.inc"
};
#define NT ((int)(sizeof T / sizeof *T))
static api_t *A;
static void *start(const char *set) {
    char b[512], *k = b; void *p = A->create("", "{}"); int16_t o[256]; snprintf(b, sizeof b, "tempo_mode=Free;tempo=118;drift=0;%s", set);
    while (k && *k) { char *n = strchr(k, ';'), *v; if (n) *n++ = 0; v = strchr(k, '='); if (v) { *v++ = 0; A->set(p, k, v); } k = n; }
    for (int i = 0; i < 80; i++) A->render(p, o, 128);
    A->set(p, "rhythm_1", "Rock"); A->set(p, "rhythm_2", "Rumba"); { uint8_t m = 0xFA; A->midi(p, &m, 1, 0); } return p;
}
static int up(const void *a, const void *b) { double x = *(const double *)a - *(const double *)b; return (x > 0) - (x < 0); }
static double slice(void *p) { int16_t o[256]; clock_t a = clock(); for (int i = 0; i < 40; i++) A->render(p, o, 128); return (double)(clock() - a) / CLOCKS_PER_SEC / 40 * 1e6; }
/* What silence costs against playing. Two instances take turns, slice by slice, so that a machine whose speed drifts slows both; the
 * middle of 15 slices, so that a hiccup does not count. The worst of 24 stretches of 1.7 s: denormals come late in a tail */
static double silence(const char *set, double *playing) {
    void *p = start(set), *q = start(set); double worst = 0; for (int i = 0; i < 10; i++) { slice(p); slice(q); } A->set(q, "rhythm_1", "Off"); A->set(q, "rhythm_2", "Off"); *playing = 1e9;
    for (int k = 0; k < 24; k++) { double a[15], b[15]; for (int i = 0; i < 15; i++) { a[i] = slice(p); b[i] = slice(q); } qsort(a, 15, sizeof *a, up); qsort(b, 15, sizeof *b, up); if (b[7] / a[7] > worst) worst = b[7] / a[7]; if (a[7] < *playing) *playing = a[7]; }
    A->destroy(p); A->destroy(q); return worst;
}
int main(int c, char **v) {
    int gen = c > 1 && !strcmp(v[1], "gen"), bad = 0; A = move_plugin_init_v2(&host);
    for (int t = 0; t < NT; t++) {
        void *p = start(T[t].set); int16_t o[256]; double e[9] = {0}, z[9][2] = {{0}}, q[9][3], worst = 0; long n = 0; int peak = 0;
        for (int b = 0; b < 9; b++) { double w = 2 * M_PI * 55.0 * (1 << b) / 44100, al = sin(w) / 1.4, a0 = 1 + al; q[b][0] = al / a0; q[b][1] = -2 * cos(w) / a0; q[b][2] = (1 - al) / a0; }
        for (int k = 0; k < 2800; k++) { int len = k % 7 == 3 ? 40 : 64; A->render(p, o, len); for (int i = 0; i < len; i++, n++) { double x = (o[2 * i] + o[2 * i + 1]) / 65536.0; if (abs(o[2 * i]) > peak) peak = abs(o[2 * i]); for (int b = 0; b < 9; b++) { double y = q[b][0] * x + z[b][0]; z[b][0] = z[b][1] - q[b][1] * y; z[b][1] = -q[b][0] * x - q[b][2] * y; e[b] += y * y; } } }
        A->destroy(p); if (gen) printf("    {\"%s\", \"%s\", {", T[t].name, T[t].set); else printf("%-22s", T[t].name);
        for (int b = 0; b < 9; b++) { double d = 10 * log10(e[b] / n + 1e-12); if (gen) printf("%.2ff%s", d, b < 8 ? ", " : "}},\n"); else { if (fabs(d - T[t].want[b]) > worst || d != d) worst = d != d ? 99 : fabs(d - T[t].want[b]); } }
        if (!gen) { int ok = worst < 0.5 && peak > 300; bad += !ok; printf(" furthest octave %.2f dB off the reference  %s\n", worst, ok ? "ok" : "WRONG"); }
    }
    if (gen) return 0;
    for (int t = 0; t < NT; t += 5) { double us, r = silence(T[t].set, &us); int ok = r < 1.3; bad += !ok; printf("%-22s %5.1f us a block of 128; silence costs at most %.2f times as much as playing  %s\n", T[t].name, us, r, ok ? "ok" : "WRONG"); }
    printf("%s\n", bad ? "FAULT" : "ALL OK"); return bad != 0;
}
