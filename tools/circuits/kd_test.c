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
    kd_build_tone(&d->v[v].st, &KD_TONES[t], 44100, size, times, 0, 1); kd_drums_trigger(d, v, vel); kd_dvoice_t *q = &d->v[v];
    for (int j = 0; j < n; j++) { float is = 0; if (q->strike > 0) { q->strike--; is = kd_strike(q, 1.0f / 44100); } if (q->st.vm < -0.1f) is += kd_clamp(q->st.vm0 + kd_stage_node(&q->st), q->st.Rm); o[j] = kd_stage_tick(&q->st, &is); k[j] = q->st.vm0 + q->st.vm; } kd_free(d);
}
int kd_op(int t, float times, float *r) { kd_drums_t *d = kd_new(44100); int ok = kd_build_tone(&d->v[0].st, &KD_TONES[t], 44100, 1.0, times, 0, 1); kd_stage_t *s = &d->v[0].st; r[0] = s->i0 * 1e3f; r[1] = s->vbe0; r[2] = s->vbc0; r[3] = s->vm0; r[4] = s->nc; kd_free(d); return ok; }
void kd_amp(const float *u, float *o, int n) { kd_stage_t s; kd_build_out(&s, 44100); for (int i = 0; i < n; i++) o[i] = kd_stage_tick(&s, u + i); }
void kd_noise_only(float *o, int n) { kd_drums_t *d = kd_new(44100); kd_dvoice_t *v = &d->v[6]; (void)v; float h = 1.f / 44100; d->nk1 = expf(-6.2831853f * 2400 * h); d->nk2 = expf(-6.2831853f * 2300 * h); d->nz = 1; for (int i = 0; i < n; i++) o[i] = kd_noise(d) * d->noise_level * 2.05f; kd_free(d); }
double kd_time(int nv, int blocks) { kd_drums_t *d = kd_new(44100); float o[128]; struct timespec a, b; double t = 0; for (int k = 0; k < blocks; k++) { if (k % 40 == 0) for (int i = 0; i < nv; i++) kd_drums_trigger(d, i, 1.0f);
    clock_gettime(CLOCK_MONOTONIC, &a); kd_drums_render(d, o, 128); clock_gettime(CLOCK_MONOTONIC, &b); t += (b.tv_sec - a.tv_sec) * 1e6 + (b.tv_nsec - a.tv_nsec) * 1e-3; } kd_free(d); return t / blocks; }
int kd_size(void) { return (int)sizeof(kd_drums_t); }
void kd_gate_op(int g, int on, float *r) { kd_stage_t s; memset(&s, 0, sizeof s); int ok = kd_build_gate(&s, &KD_GATES[g], 44100, 1.0, on, 0); r[0] = ok; r[1] = s.i0 * 1e3f; r[2] = s.vbe0; r[3] = s.vbc0; r[4] = s.vm0; r[5] = s.kf; }
void kd_gate_run(int g, const float *nz, float *o, float *e, int n) { kd_drums_t *d = kd_new(44100); int v = g == 0 ? 5 : g == 1 ? 6 : 7; kd_drums_trigger(d, v, 1); kd_dvoice_t *q = &d->v[v]; q->strike = 0;
    for (int i = 0; i < n; i++) { if (q->mono > 0) { o[i] = kd_stage_tick(&q->g_on, nz + i); e[i] = q->g_on.vm0 + q->g_on.vm; if (--q->mono == 0) kd_gate_release(q); } else { o[i] = kd_stage_tick(&q->g_off, nz + i); e[i] = q->g_off.vm0 + q->g_off.vm; } } kd_free(d); }
void kd_bell_run(float *o, float *e, float *b, float *a, int n) { kd_drums_t *d = kd_new(44100); kd_dvoice_t *v = &d->v[8]; float h = 1.f / 44100; for (int i = 0; i < n; i++) { if (i == 2205) kd_drums_trigger(d, 8, 1); o[i] = kd_bell_tick(v, h); e[i] = v->bell.vm0 + v->bell.vm; b[i] = v->bell.vbe0 + v->bell.be; a[i] = v->osc_out; } kd_free(d); }
static double now_us(void) { struct timespec a; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &a); return a.tv_sec * 1e6 + a.tv_nsec * 1e-3; }
/* fastest of many short runs: a stable cost on a busy machine */
#define BEST(res, reps, setup, code) do { double b_ = 1e9; for (int q_ = 0; q_ < (reps); q_++) { setup; double a_ = now_us(); code; a_ = now_us() - a_; if (a_ < b_) b_ = a_; } (res) = (float)b_; } while (0)
/* us: 0 retune by drift, 1 by All Decay (bass), 2 trigger; per block: 3 idle engine, 4 tone, 5 long cymbal, 6 claves, 7 cow bell, 8 snare, 9 all nine; 10 the block where nine are hit and retuned */
void kd_profile(float *r) {
    kd_drums_t *d = kd_new(44100); float o[128];
    BEST(r[0], 200, , kd_drums_tune(d, 1, 1.0f + 1e-4f * (q_ % 7 + 1), 1.0f)); BEST(r[1], 200, , kd_drums_tune(d, 0, 1.0f, 1.0f + 0.1f * (q_ % 7 + 1))); BEST(r[2], 200, , kd_drums_trigger(d, 5, 1.0f)); kd_drums_silence(d);
    BEST(r[3], 200, , kd_drums_render(d, o, 128));
    int v[5] = {1, 7, 4, 8, 5}; for (int k = 0; k < 5; k++) BEST(r[4 + k], 60, kd_drums_silence(d); kd_drums_trigger(d, v[k], 1.0f); kd_drums_render(d, o, 128); kd_drums_render(d, o, 128), kd_drums_render(d, o, 128));
    BEST(r[9], 60, kd_drums_silence(d); for (int i = 0; i < 9; i++) kd_drums_trigger(d, i, 1.0f); kd_drums_render(d, o, 128); kd_drums_render(d, o, 128), kd_drums_render(d, o, 128));
    BEST(r[10], 60, , { for (int i = 0; i < 9; i++) { kd_drums_tune(d, i, 1.0f + 1e-4f * (q_ % 7 + 1), 1.0f); kd_drums_trigger(d, i, 1.0f); } kd_drums_render(d, o, 128); });
    kd_free(d);
}
/* growth of a small free ring at the stage's own pitch, dB per second: below 0 it dies. v = one of the 16 voices */
double kd_growth(int v, double pitch, float times, double secs) { const kd_voice_def_t *q = &KD_VOICES[v]; const kd_tone_def_t *t = &KD_TONES[q->tone]; double size = q->size / pitch, P = 44100 / (t->f0 / size), om = 2 * M_PI / P, a = 0, b = 0, c = 0, e = 0; kd_stage_t s; memset(&s, 0, sizeof s); kd_build_tone(&s, t, 44100, size, times, 0, 1);
    int w = (int)(6 * P), i0 = (int)(1.5 * P) + 12, n = (int)(secs * 44100), on = (int)(P / 8) + 1; float is = 2e-5f, z = 0;
    for (int i = 0; i < i0 + n + w; i++) { double y = kd_stage_tick(&s, i < on ? &is : &z), h; if (i >= i0 && i < i0 + w) { h = .5 - .5 * cos(2 * M_PI * (i - i0) / w); a += y * h * cos(om * i); b += y * h * sin(om * i); } if (i >= i0 + n) { h = .5 - .5 * cos(2 * M_PI * (i - i0 - n) / w); c += y * h * cos(om * i); e += y * h * sin(om * i); } }
    return 10 * log10((c * c + e * e) / (a * a + b * b)) / secs; }
double kd_tau0(int v) { const kd_voice_def_t *q = &KD_VOICES[v]; return KD_TONES[q->tone].tau0 * q->size; }
#include "kd_rhythm.h"
/* one rhythm on the drum board, steps of `step` samples */
void kd_rhythm(int r, int steps, int step, const float *lv, float *o) { kd_drums_t *d = kd_new(44100); kd_drums_levels(d, lv, 1); int len = kd_rhythm_len(1u << r); for (long n = 0; n < (long)steps * step; n += 16) { if (n % step == 0) { unsigned h = kd_rhythm_step(1u << r, (int)(n / step) % len, 1); for (int i = 0; i < 9; i++) if (h >> i & 1) kd_drums_trigger(d, i, 1.0f); } kd_drums_render(d, o + n, 16); } kd_free(d); }
