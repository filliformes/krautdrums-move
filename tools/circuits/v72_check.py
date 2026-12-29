"""v72_check.py: src/dsp/kd_v72.h against the acceptance numbers of docs/circuits/v72.md, section 7.   bash run.sh "v72_check.py" """
import ctypes as C, os, subprocess, sys, tempfile, time, numpy as np
import v72_sim as S
FS = 44100; FP = C.POINTER(C.c_float); HERE = os.path.dirname(os.path.abspath(__file__))
SRC = '''#include "kd_v72.h"
#include <stdlib.h>
/* input level fixed at `db` over module 1.0; make-up only when mk = 1 */
void run(const float *in, float *out, int n, float db, int mk) { kd_v72_t a; kd_v72_init(&a, 44100); kd_v72_set(&a, db / 30.0f, 1); if (!mk) a.go = a.tgo = 0.229516f; for (int i = 0; i < n; i++) out[i] = in[i]; for (int i = 0; i < n; i += 128) kd_v72_process(&a, out + i, n - i < 128 ? n - i : 128); }
void sweep(const float *in, float *out, int n) { kd_v72_t a; kd_v72_init(&a, 44100); kd_v72_set(&a, 0, 1); for (int i = 0; i < n; i++) out[i] = in[i]; for (int i = 0; i + 128 <= n; i += 128) { kd_v72_set(&a, (float)i / n, 0); kd_v72_process(&a, out + i, 128); } }
'''
def lib():
    d = tempfile.mkdtemp(); open(d + "/w.c", "w").write(SRC); subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-ffast-math", "-Wall", "-Wno-unused-function", "-I" + HERE + "/../../src/dsp", "-o", d + "/w.so", d + "/w.c", "-lm"])
    l = C.CDLL(d + "/w.so"); l.run.argtypes = [FP, FP, C.c_int, C.c_float, C.c_int]; l.sweep.argtypes = [FP, FP, C.c_int]; return l
L = lib()
def run(x, dbl=0.0, mk=0):
    x = np.ascontiguousarray(x, np.float32); o = np.empty_like(x); L.run(x.ctypes.data_as(FP), o.ctypes.data_as(FP), len(x), dbl, mk); return o.astype(float)
bad = 0
def line(n, what, got, want, tol):
    global bad; ok = abs(got - want) <= tol; bad += not ok; print("%-3s %-4s %-46s %8.2f  wanted %7.2f +-%.2f" % (n, "ok" if ok else "FAIL", what, got, want, tol))
def under(n, what, got, lim):
    global bad; ok = got < lim; bad += not ok; print("%-3s %-4s %-46s %8.2g  wanted under %.2g" % (n, "ok" if ok else "FAIL", what, got, lim))
db = S.db
def sine(f, lev, secs=.3): t = np.arange(int(secs * FS)) / FS; return np.sin(2 * np.pi * f * t) * np.minimum(1, t / .01) * 10 ** (min(lev, 0) / 20)
def harm(f, lev):
    """levels of harmonics 1 to 6 of the last 60 ms, by least squares (f need not divide the rate)"""
    y = run(sine(f, lev), max(lev, 0)); m = max(1, int(.06 * f)); k = int(round(m / f * FS)); y = y[-k:]; t = np.arange(len(sine(f, lev)))[-k:] / FS
    A = np.concatenate([[np.cos(2 * np.pi * f * h * t), np.sin(2 * np.pi * f * h * t)] for h in range(1, 7)] + [[np.ones(k)]]).T; c = np.linalg.lstsq(A, y, rcond=None)[0]
    return np.array([np.hypot(c[2 * i], c[2 * i + 1]) for i in range(6)])
def main():
    g = {f: harm(f, -12)[0] for f in (10, 20, 27, 30, 40, 50, 60, 71.6, 100, 200, 1000, 5000, 10000, 15000, 20000)}; 
    y10 = run(sine(10, -12, 1.5)); g[10] = np.sqrt(2) * y10[-int(.5 * FS):].std(); y20 = run(sine(20, -12, 1.5)); g[20] = np.sqrt(2) * y20[-int(.5 * FS):].std()
    r = g[1000]; line(1, "gain at 1 kHz, dB", db(r) + 12, .04, .1)
    for f, w in ((10, -17.0), (20, -7.3), (27, -3.1), (30, -1.9)): line(2, "%g Hz re 1 kHz" % f, db(g[f] / r), w, .2)
    for f, w in ((40, .03), (50, .48), (60, .51), (71.6, .44), (100, .27), (200, .07)): line(3, "%g Hz" % f, db(g[f] / r), w, .1)
    for f in (5000, 10000, 15000, 20000): line(4, "%g Hz" % f, db(g[f] / r), 0, .1)
    thd = lambda h: 100 * np.sqrt((h[1:] ** 2).sum()) / h[0]
    h = harm(1050, 0); under(5, "1050 Hz 0 dB THD %", thd(h), .01)
    h = harm(1050, 5); line(6, "+5 dB level", db(h[0]), 5.02, .1); line(6, "+5 dB THD %", thd(h), .5, .2)
    for n, f, lev, want, tl, th in ((7, 1050, 9, (7.12, -18, -19), .2, 1), (8, 1050, 15, (8.02, -25, -11, -28, -20), .2, 1.5), (9, 1050, 21, (8.17, -32, -10, None, -15), .2, 1.5), (10, 1050, 30, (7.86, -12, -12), .3, 2), (12, 100, 9, (6.96, -17, -18), .2, 1), (13, 100, 21, (7.89, -30, -10, None, -15), .2, 2),
                                    (15, 50, 6, (5.67, -23, -23), .2, 1), (16, 50, 9, (6.38, -15, -16), .2, 1), (17, 50, 21, (None, -23, -9), .2, 1.5), (17, 50, 30, (None, -10, -12), .2, 1.5)):
        h = harm(f, lev)
        for i, w in enumerate(want):
            if w is not None: line(n, "%g Hz +%d dB %s" % (f, lev, "level" if i == 0 else "H%d" % (i + 1)), db(h[0]) if i == 0 else db(h[i] / h[0]), w, tl if i == 0 else th)
    under(11, "100 Hz 0 dB THD %", thd(harm(100, 0)), .01); line(11, "100 Hz +5 dB THD %", thd(harm(100, 5)), .7, .2); h = harm(50, 0); line(14, "50 Hz 0 dB level", db(h[0]), .52, .1); under(14, "THD %", thd(h), .01)
    for n, D, want in ((18, 21., (-29, -1, -4, 0, -16)), (19, 30., (-29, -39, -4, -7, -14, -10))):
        X, W, hh = S.hats(D, FS); o = np.array([run(x / S.source(D), D) for x in X]); n2 = []
        for j, a in enumerate(S.HT): i = int(.01 * FS) + int(a * FS); d = .5 * (o[2 * j] - o[2 * j + 1])[i:i + W]; n2.append(db((d ** 2).sum() ** .5 / (hh ** 2).sum() ** .5) - D)
        for a, v, w in zip(S.HT, n2, want): line(n, "hat %g ms after a kick, +%d dB" % (1e3 * a, D), v, w, 3 if w < -10 else 1)
    for lv, w in ((11, 38), (17, 67), (25, 122)):
        t = np.arange(int(.45 * FS)) / FS; b = np.sin(2 * np.pi * 1050 * t) * (t < .1); p = 10 ** ((-35 - lv) / 20) * np.sin(2 * np.pi * 2100 * t); o1, o2 = run(b + p, lv), run(b - p, lv); z = (o1 - o2) * np.exp(-2j * np.pi * 2100 * t)
        e = db(np.abs(np.convolve(z, np.ones(42) / 42, "same")) / 10 ** (-35 / 20)); dead = np.flatnonzero(e[int(.1 * FS):-200] < -6); line(20, "shut after a burst at +%d dB, ms" % lv, 1e3 * dead.max() / FS if len(dead) else 0, w, 5)
    s = np.abs(run(np.zeros(FS), 30)); under(21, "silence at Drive 1", s.max(), 1e-4); under(21, "silence after 0.5 s", s[FS // 2:].max(), 1e-6)
    n = FS * 4; t = np.arange(n) / FS; x = np.zeros(n); rng = np.random.default_rng(3)
    for k in range(32):
        i = int(k * .125 * FS); m = n - i; tt = np.arange(m) / FS
        if k % 4 == 0: x[i:] += .9 * S.ring(56, .075, FS, m, 1.)
        if k % 8 == 4: x[i:] += .35 * rng.standard_normal(m) * np.exp(-tt / .05)
        if k % 2 == 0: x[i:] += .15 * np.diff(rng.standard_normal(m + 1)) * np.exp(-tt / .02)
    x *= 10 ** (-3 / 20) / abs(x).max(); lv = [db(run(x, 30 * k, 1).std()) for k in np.linspace(0, 1, 11)]; print("22       loudness of a drum loop over the knob, dB: " + " ".join("%.2f" % (v - lv[0]) for v in lv)); under(22, "largest change, dB (another loop than the page: 0.6 there)", max(lv) - min(lv), 2.)
    y = run(sine(4186, 15, 1.), 15)[FS // 2:FS // 2 + 21504]; w = np.blackman(len(y)); Y = np.abs(np.fft.rfft(y * w)) ** 2; F = np.fft.rfftfreq(len(y), 1 / FS); near = np.zeros(len(F), bool)
    for k in range(0, 6): near |= abs(F - 4186 * k) < 12
    line(23, "4186 Hz +15 dB inharmonic energy, dB", 10 * np.log10(Y[~near & (F < 20000)].sum() / Y[near].sum()), -44, 3)
    q = np.ascontiguousarray(.01 * np.sin(2 * np.pi * 1000 * t), np.float32); o = np.empty_like(q); L.sweep(q.ctypes.data_as(FP), o.ctypes.data_as(FP), n); d2 = np.abs(np.diff(o[200:n - 300], 2)).max() / abs(o[200:n - 300]).max(); print("sweep 0 to 1 in 4 s: largest second difference %.4f of the peak (a clean sine has %.4f)" % (d2, (2 * np.pi * 1000 / FS) ** 2))
    for nm, z in (("noise +36 dB", 63 * rng.uniform(-1, 1, FS)), ("50 Hz square +36 dB", 63 * np.sign(np.sin(2 * np.pi * 50 * t[:FS]))), ("step", np.r_[np.zeros(2000), 63 * np.ones(FS - 2000)])): v = run(z, 30); print("   %-20s finite %s, peak %.2f" % (nm, np.isfinite(v).all(), abs(v).max()))
    best = 1e9
    for _ in range(20): a = time.process_time(); run(x[:FS], 9, 1); best = min(best, time.process_time() - a)
    print("cost %.0f ns per sample here" % (best / FS * 1e9)); print("ALL OK" if not bad else "%d FAIL" % bad)
main()
