/* kd_test.c: hooks for the Python checks. gcc -O2 -shared -fPIC -ffast-math -I../../src/dsp -o kd.so kd_test.c -lm */
#include "kd_drummer1.h"
#include <stdlib.h>
#include <time.h>
kd_drums_t *kd_new(double fs) { kd_drums_t *d = malloc(sizeof *d); kd_drums_init(d, fs); float l[8] = {1,1,1,1,1,1,1,1}; kd_drums_levels(d, l, 1); return d; }
void kd_free(kd_drums_t *d) { free(d); }
void kd_levels(kd_drums_t *d, const float *l) { kd_drums_levels(d, l, 1); }
void kd_tune(kd_drums_t *d, int i, float p, float t) { kd_drums_tune(d, i, p, t); }
void kd_hit(kd_drums_t *d, int i, float v) { kd_drums_trigger(d, i, v); }
void kd_run(kd_drums_t *d, float *o, int blocks) { for (int b = 0; b < blocks; b++) kd_drums_render(d, o + 128 * b, 128); }
/* one tone stage alone: collector or output volts, and the strike node */
void kd_tone(int t, double size, float times, float vel, float *o, float *k, int n) {
    kd_drums_t *d = kd_new(44100); int v = 0; for (int i = 0; i < 16; i++) if (KD_VOICES[i].tone == t) { v = i; break; }
    kd_build_tone(&d->v[v].st, &KD_TONES[t], 44100, size, times, 0); kd_drums_trigger(d, v, vel); kd_dvoice_t *q = &d->v[v];
    for (int j = 0; j < n; j++) { float is = 0; if (q->strike > 0) { q->strike--; is = kd_strike(q, 1.0f / 44100); } if (q->st.vm < -0.1f) is += kd_clamp(q->st.vm0 + kd_stage_node(&q->st), q->st.Rm); o[j] = kd_stage_tick(&q->st, &is); k[j] = q->st.vm0 + q->st.vm; } kd_free(d);
}
int kd_op(int t, float times, float *r) { kd_drums_t *d = kd_new(44100); int ok = kd_build_tone(&d->v[0].st, &KD_TONES[t], 44100, 1.0, times, 0); kd_stage_t *s = &d->v[0].st; r[0] = s->i0 * 1e3f; r[1] = s->vbe0; r[2] = s->vbc0; r[3] = s->vm0; r[4] = s->nc; kd_free(d); return ok; }
void kd_amp(const float *u, float *o, int n) { kd_stage_t s; kd_build_out(&s, 44100); for (int i = 0; i < n; i++) o[i] = kd_stage_tick(&s, u + i); }
void kd_noise_only(float *o, int n) { kd_drums_t *d = kd_new(44100); kd_dvoice_t *v = &d->v[6]; (void)v; float h = 1.f / 44100; d->nk1 = expf(-6.2831853f * 2400 * h); d->nk2 = expf(-6.2831853f * 2300 * h); d->nz = 1; for (int i = 0; i < n; i++) o[i] = kd_noise(d) * d->noise_level * 2.05f; kd_free(d); }
double kd_time(int nv, int blocks) { kd_drums_t *d = kd_new(44100); float o[128]; struct timespec a, b; double t = 0; for (int k = 0; k < blocks; k++) { if (k % 40 == 0) for (int i = 0; i < nv; i++) kd_drums_trigger(d, i, 1.0f);
    clock_gettime(CLOCK_MONOTONIC, &a); kd_drums_render(d, o, 128); clock_gettime(CLOCK_MONOTONIC, &b); t += (b.tv_sec - a.tv_sec) * 1e6 + (b.tv_nsec - a.tv_nsec) * 1e-3; } kd_free(d); return t / blocks; }
int kd_size(void) { return (int)sizeof(kd_drums_t); }
void kd_gate_op(int g, int on, float *r) { kd_stage_t s; memset(&s, 0, sizeof s); int ok = kd_build_gate(&s, &KD_GATES[g], 44100, 1.0, on, 0); r[0] = ok; r[1] = s.i0 * 1e3f; r[2] = s.vbe0; r[3] = s.vbc0; r[4] = s.vm0; r[5] = s.kf; }
void kd_gate_run(int g, const float *nz, float *o, float *e, int n) { kd_drums_t *d = kd_new(44100); int v = g == 0 ? 5 : g == 1 ? 6 : 7; kd_drums_trigger(d, v, 1); kd_dvoice_t *q = &d->v[v]; q->strike = 0;
    for (int i = 0; i < n; i++) { if (q->mono > 0) { o[i] = kd_stage_tick(&q->g_on, nz + i); e[i] = q->g_on.vm0 + q->g_on.vm; if (--q->mono == 0) kd_gate_release(q); } else { o[i] = kd_stage_tick(&q->g_off, nz + i); e[i] = q->g_off.vm0 + q->g_off.vm; } } kd_free(d); }
void kd_bell_run(float *o, float *e, float *b, float *a, int n) { kd_drums_t *d = kd_new(44100); kd_dvoice_t *v = &d->v[8]; float h = 1.f / 44100; for (int i = 0; i < n; i++) { if (i == 2205) kd_drums_trigger(d, 8, 1); o[i] = kd_bell_tick(v, h); e[i] = v->bell.vm0 + v->bell.vm; b[i] = v->bell.vbe0 + v->bell.be; a[i] = v->osc_out; } kd_free(d); }
