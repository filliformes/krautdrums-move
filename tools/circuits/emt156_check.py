"""emt156_check.py: src/dsp/kd_emt156.h against the acceptance numbers of docs/circuits/emt156.md, section 7 (column "Recipe").   bash run.sh "emt156_check.py" """
import ctypes as C, os, subprocess, tempfile, time, numpy as np
FS = 44100; FP = C.POINTER(C.c_float); HERE = os.path.dirname(os.path.abspath(__file__)); bad = 0
SRC = '''#include "kd_emt156.h"
void run(float *l, float *r, float *g, int n, float knob, float rel, int mode, int step) { kd_emt156_t a; kd_emt156_init(&a, 44100); kd_emt156_set(&a, knob, rel, mode); a.mix = a.tmix;
  for (int i = 0; i < n; i += step) { if (g) { float v = a.v25 + 0.22f * (a.v25o - a.v25); g[i] = 6.0f * (3.6f - (v > 7.27f ? 7.27f : v)); } kd_emt156_process(&a, l + i, r + i, n - i < step ? n - i : step); } }
void sweep(float *l, float *r, int n, float cycles) { kd_emt156_t a; kd_emt156_init(&a, 44100); float k = 0; for (int i = 0; i + 128 <= n; i += 128) { float p = cycles * i / n; p -= (int)p; float t = p < 0.5f ? 2 * p : 2 - 2 * p; k += 0.252f * (t - k); kd_emt156_set(&a, k, 0, 0); kd_emt156_process(&a, l + i, r + i, 128); } }
float states(float *l, int n, float knob, float rel) { kd_emt156_t a; kd_emt156_init(&a, 44100); kd_emt156_set(&a, knob, rel, 0); float r[128], m = 0; for (int i = 0; i + 128 <= n; i += 128) { memcpy(r, l + i, sizeof r); kd_emt156_process(&a, l + i, r, 128); float s[8] = {a.v25, a.v23 + 10, a.v70, a.v66, a.va, a.vb, a.v71, a.v79}; for (int k = 0; k < 8; k++) if (!(fabsf(s[k]) < m)) m = fabsf(s[k]); } return m; }
'''
d = tempfile.mkdtemp(); open(d + "/w.c", "w").write(SRC); subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-ffast-math", "-Wall", "-Wno-unused-function", "-I" + HERE + "/../../src/dsp", "-o", d + "/w.so", d + "/w.c", "-lm"])
L = C.CDLL(d + "/w.so"); L.run.argtypes = [FP, FP, FP, C.c_int, C.c_float, C.c_float, C.c_int, C.c_int]; L.sweep.argtypes = [FP, FP, C.c_int, C.c_float]; L.states.argtypes = [FP, C.c_int, C.c_float, C.c_float]; L.states.restype = C.c_float
P = lambda a: a.ctypes.data_as(FP) if a is not None else None
def run(x, knob, rel=0.0, mode=0, r=None, trace=True):
    l = np.ascontiguousarray(x, np.float32).copy(); r = np.ascontiguousarray(x if r is None else r, np.float32).copy(); g = np.zeros(len(l), np.float32) if trace else None; L.run(P(l), P(r), P(g), len(l), knob, rel, mode, 1 if trace else 128); return l, r, g
def line(n, what, got, want, tol, u="dB"):
    global bad; ok = abs(got - want) <= tol; bad += not ok; print("%-3s %-4s %-52s %8.2f  wanted %8.2f %s +-%.3g" % (n, "ok" if ok else "FAIL", what, got, want, u, tol))
def say(n, what, ok, txt=""): global bad; bad += not ok; print("%-3s %-4s %s %s" % (n, "ok" if ok else "FAIL", what, txt))
t = np.arange(2 * FS) / FS; dB = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-20)); tone = lambda f, lv: 10 ** (lv / 20) * np.sin(2 * np.pi * f * t)
x = np.random.default_rng(1).uniform(-1, 1, FS).astype(np.float32); say(1, "knob 0: output equals input bit for bit", (run(x, 0, trace=False)[0] == x).all())
end = lambda g: float(g[-4410:].mean())
for a, w in ((.25, 4.5), (.5, 9.), (1., 18.)): line(2, "gain at -40 dBFS, knob %.2f" % a, end(run(tone(1000, -40), a)[2]), w, .1)
def amp(f): y = run(tone(f, -50), .25, trace=False)[0].astype(float)[-FS:]; k = np.arange(FS) / FS; return abs((y * np.exp(-2j * np.pi * f * k)).mean())
ref = amp(1000)
for n, f, w, tol in ((3, 30, -.19, .05), (3, 50, -.07, .05), (3, 100, -.01, .05), (4, 3000, -.04, .1), (4, 5000, -.12, .1), (4, 8000, -.33, .1), (4, 10000, -.52, .1), (5, 12000, -.77, .1), (5, 15000, -1.19, .1), (5, 18000, -1.61, .1), (5, 20000, -1.80, .1)): line(n, "response at %g Hz" % f, dB(amp(f) / ref), w, tol)
for n, a, f, lv, w, tol in ((6, .25, 1000, -6, -3.22, .3), (6, .25, 1000, 0, -7.12, .3), (7, .5, 1000, -24, 9., .3), (7, .5, 1000, -18, 5.88, .3), (7, .5, 1000, -12, 1.52, .3), (7, .5, 1000, -6, -2.83, .3), (7, .5, 1000, 0, -7.16, .3), (8, 1., 1000, -24, 12.35, .3), (8, 1., 1000, -18, 7.81, .3), (8, 1., 1000, -12, 3.27, .3),
                            (8, 1., 1000, -6, -2.05, .3), (8, 1., 1000, 0, -8.05, .3), (9, .5, 50, -18, 4.15, .35), (9, .5, 50, -6, -4.54, .35), (9, 1., 50, 0, -7.98, .35), (10, 1., 100, -6, -2.39, .35)): line(n, "knob %.2f, %d Hz at %d dBFS: gain" % (a, f, lv), end(run(tone(f, lv), a)[2]), w, tol)
def harm(y, f): n = 8820; X = abs(np.fft.rfft(y[-n:].astype(float) * np.hanning(n))); p = lambda k: X[int(round(k * f * .2)) - 1:int(round(k * f * .2)) + 2].max(); return dB(p(2) / p(1)), dB(p(3) / p(1))
h3 = []
for n, a, f, lv, w in ((11, .5, 1000, -6, -75.2), (11, .5, 1000, 0, -64.9), (12, .5, 50, -6, -73.1), (12, 1., 50, 0, -63.2), (13, 1., 100, -6, None), (13, 1., 1000, 0, None)):
    p = harm(run(tone(f, lv), a)[0], f); h3.append(p[1])
    if w: line(n, "H2, %d Hz at %d dBFS, knob %.2f" % (f, lv, a), p[0], w, 3)
say(13, "worst third harmonic", max(h3) < -70, "%.1f dB, wanted under -70" % max(h3))
def burst(a, hold, rel=0.0): on = (t >= .05) & (t < .05 + hold); g = run(tone(1000, -6) * on, a, rel)[2]; e = int(FS * (.05 + hold)); back = lambda q: np.argmax(g[e:] > g[e - 5] + q) / 44.1; return g[int(.05 * FS):e].min(), back(3), back(6)
b = burst(.5, .005); line(14, "knob 0.5, 5 ms burst: lowest gain", b[0], -3.07, .5); line(15, "3 dB back", b[1], 37, 4.4, "ms"); line(15, "6 dB back", b[2], 72, 8.6, "ms")
b = burst(.5, .1); line(16, "100 ms burst, 3 dB back", b[1], 74, 8.9, "ms"); line(16, "6 dB back", b[2], 537, 64, "ms"); b = burst(.5, .5); line(17, "500 ms burst, 3 dB back", b[1], 720, 86, "ms"); line(17, "6 dB back", b[2], 1005, 120, "ms")
for hold, w in ((.005, 15), (.1, 30), (.5, 702)): line(18, "knob 1, %g ms burst, 3 dB back" % (1e3 * hold), burst(1., hold)[1], w, max(3, .12 * w), "ms")
for rel, w in ((1e-9, 132), (1., 993)): line(19, "manual release %.1f M, 500 ms burst, 6 dB back" % (2.2 + 10 * rel), burst(.5, .5, rel)[2], w, .12 * w, "ms")
for per, n, w in ((.125, 20, -4.30), (.5, 21, 13.82)): g = run(tone(1000, -3) * ((t % per) < .005), 1.)[2]; line(n, "5 ms hits every %g ms: gain before the last" % (1e3 * per), float(g[int((int(2 / per) - 1) * per * FS) - 9]), w, .7)
def drums(t):          # the test bar of emt156_sim.py
    y = 0 * t
    for k in range(4):
        u = t - .05 - .5 * k; p = u >= 0; y += p * .30 * np.sin(2 * np.pi * 71.6 * u) * np.exp(-np.maximum(u, 0) / .045); u = u - .25; p = u >= 0; y += p * .42 * (np.sin(2 * np.pi * 239 * u) + .5 * np.sin(2 * np.pi * 1830 * u)) * np.exp(-np.maximum(u, 0) / .012)
    for k in range(16): u = t - .05 - .125 * k; p = u >= 0; y += p * .10 * np.sin(2 * np.pi * 4000 * u) * np.exp(-np.maximum(u, 0) / .006)
    return y
for a, w in ((.5, -24.26), (1., -23.37)): line(22, "drums, knob %.1f: output rms" % a, 10 * np.log10((run(drums(t), a)[0].astype(float) ** 2).mean()), w, .3)
z = np.r_[.8 * np.random.default_rng(2).uniform(-1, 1, FS), np.zeros(10 * FS)]; y = run(z, .6, trace=False)[0]; say(24, "10 s after a loud bar", abs(y[-FS:]).max() < 1e-15, "output %.1e" % abs(y[-FS:]).max())
l, r, _ = run(.05 * np.sin(2 * np.pi * 300 * t), .7, r=tone(1000, -3)); l2, _, _ = run(tone(1000, -3), .7, r=.05 * np.sin(2 * np.pi * 300 * t)); say(25, "right channel alone moves the left by the same gain", abs(np.abs(l[-4410:]).max() - np.abs(run(.05 * np.sin(2 * np.pi * 300 * t), .7, r=tone(1000, -3))[0][-4410:]).max()) < 1e-9 and np.allclose(r, l2, atol=1e-6))
q = (.1 * np.sin(2 * np.pi * 200 * t)).astype(np.float32); u = q.copy(); L.sweep(P(q), P(u), len(q), 4.); print("knob swept 0-1-0 four times in 2 s on a 200 Hz tone: largest second difference %.5f, a steady tone of that size has %.5f" % (np.abs(np.diff(q[:-200], 2)).max(), (2 * np.pi * 200 / FS) ** 2 * abs(q).max()))
for nm, s in (("noise x4", 4 * np.random.default_rng(3).uniform(-1, 1, 2 * FS)), ("square x4", 4 * np.sign(np.sin(2 * np.pi * 60 * t))), ("DC 4", 4 + 0 * t), ("noise x10", 10 * np.random.default_rng(3).uniform(-1, 1, 2 * FS))):
    v = [L.states(P(s.astype(np.float32).copy()), len(s), a, rel) for a in (.05, .5, 1.) for rel in (0., .01, 1.)]; say("", "abuse, %s: largest state %.1f V" % (nm, max(v)), np.isfinite(v).all() and max(v) < 30)
best = 1e9; s = np.tile(drums(t), 2)
for _ in range(15): a = time.process_time(); run(s, .6, trace=False); best = min(best, time.process_time() - a)
print("cost %.0f ns per sample for the pair, here" % (best / len(s) * 1e9)); print("ALL OK" if not bad else "%d FAIL" % bad)
