"""synthi_check.py: src/dsp/kd_synthi.h against the acceptance numbers of docs/circuits/synthi.md, section 6, then the knobs, the tone and abuse.   bash run.sh "synthi_check.py" """
import ctypes as C, os, shutil, subprocess, tempfile, time, numpy as np
import synthi_sim as S
FS = 44100; FP = C.POINTER(C.c_float); HERE = os.path.dirname(os.path.abspath(__file__)); INC = "-I" + HERE + "/../../src/dsp"
SRC = '''#include "kd_synthi.h"
static kd_synthi_t a;
float unity(void) { return KD_SYNTHI_UNITY; }
void knobs(float fc, float reso) { kd_synthi_init(&a, 44100); kd_synthi_set(&a, fc, reso, 1); }          /* as in the module */
void start(float fc, float reso) { knobs(fc, reso); a.in = a.in_t = 1.0f; }                             /* as in the machine: the bass is not given back */
void raw(float F, float r) { kd_synthi_init(&a, 44100); kd_synthi_raw(&a, F, r, KD_SYNTHI_GO * KD_SYNTHI_UNITY, 1); }          /* no knobs: ring frequency and share */
void run(float *x, int n) { for (int i = 0; i < n; i += 128) kd_synthi_process(&a, x + i, n - i < 128 ? n - i : 128); }
/* one knob position per block, block lengths given */
void moves(float *x, const int *len, const float *fc, const float *reso, int blocks) { for (int b = 0; b < blocks; b++) { kd_synthi_set(&a, fc[b], reso[b], 0); kd_synthi_process(&a, x, len[b]); x += len[b]; } }
'''
FLAGS = ["-O2", "-shared", "-fPIC", "-ffast-math", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", INC]
def lib():
    d = tempfile.mkdtemp(); open(d + "/w.c", "w").write(SRC); subprocess.check_call(["gcc"] + FLAGS + ["-o", d + "/w.so", d + "/w.c", "-lm"]); l = C.CDLL(d + "/w.so")
    l.unity.restype = C.c_float; l.start.argtypes = l.raw.argtypes = [C.c_float, C.c_float]; l.run.argtypes = [FP, C.c_int]; l.moves.argtypes = [FP, C.POINTER(C.c_int), FP, FP, C.c_int]
    arm = "not checked here"
    if shutil.which("aarch64-linux-gnu-gcc"):
        subprocess.check_call(["aarch64-linux-gnu-gcc"] + FLAGS + ["-o", d + "/arm.so", d + "/w.c", "-lm"]); t = subprocess.check_output(["aarch64-linux-gnu-objdump", "-d", d + "/arm.so"], text=True)
        t = t[t.index("<kd_synthi_process"):]; p = [x.split("\t") for x in t[:t.index("\n\n")].splitlines() if x.count("\t") > 2]; calls = sorted({q[3].split("<")[1].split("@")[0].strip(">") for q in p if q[2].strip() == "bl"})
        arm = "builds without a warning, %d instructions, calls: %s (once per block, before and after the loop)" % (len(p), " ".join(calls)); judge(set(calls) <= {"powf", "memset", "memcpy"}) or print("FAIL a call too many: " + arm)
    shutil.rmtree(d); return l, arm
bad = tests = 0
def judge(ok): global bad, tests; tests += 1; bad += not ok; return ok
L, ARM = lib(); UN = 20 * np.log10(L.unity())
ptr = lambda a, t=C.c_float: a.ctypes.data_as(C.POINTER(t))
def go(x): o = np.array(x, np.float32); L.run(ptr(o), len(o)); return o.astype(float)
def run(x, fc, reso): L.start(fc, reso); return go(x)
def raw(x, F, r): L.raw(F, r); return go(x)
def module(x, fc, reso): L.knobs.argtypes = [C.c_float, C.c_float]; L.knobs(fc, reso); return go(x)
def moves(x, ln, fc, re): o = np.array(x, np.float32); ln, fc, re = np.asarray(ln, np.int32), np.asarray(fc, np.float32), np.asarray(re, np.float32); L.moves(ptr(o), ptr(ln, C.c_int), ptr(fc), ptr(re), len(ln)); return o.astype(float)
def before_highpass(y): return y + np.cumsum(y) * 2.835e-4 / (1 - 2.835e-4)          # undoes the 2 Hz high-pass exactly
def line(what, got, want, tol): print("  %-4s %-66s %9.3f  wanted %8.3f +-%g" % ("ok" if judge(abs(got - want) <= tol) else "FAIL", what, got, want, tol))
def under(what, got, lim): print("  %-4s %-66s %9.3g  wanted under %.3g" % ("ok" if judge(got < lim) else "FAIL", what, got, lim))
def over(what, got, lim): print("  %-4s %-66s %9.3g  wanted over %.3g" % ("ok" if judge(got > lim) else "FAIL", what, got, lim))
missed = explained = 0
def row(name, got, want, tol, form="%7.1f", numpy=None):
    """one table line; ('u', x) = under x. A value out of tolerance is marked !, and then the line of the numpy recipe is shown as well"""
    global missed, explained
    a = b = ""; good = True
    for g, w, t in zip(got, want, tol):
        ok = judge(g < w[1]) if isinstance(w, tuple) else judge(abs(g - w) <= t); good &= ok
        a += form % g + (" " if ok else "!"); b += ("<%g" % w[1]).rjust(len(form % 0)) + " " if isinstance(w, tuple) else form % w + " "
    print("  %-4s %-26s" % ("ok" if good else "FAIL", name) + a + "\n" + " " * 33 + b)
    if not good:
        q = numpy(); print("       numpy recipe" + " " * 14 + "".join(form % v + " " for v in q))
        for g, w, t, v in zip(got, want, tol, q):
            if not isinstance(w, tuple) and abs(g - w) > t: missed += 1; explained += abs(g - v) < max(.03, .1 * abs(g - w))
db = S.dB; U7 = ("u", -70)

def small():
    print("\nSmall signals, gain in dB less the %.2f dB of make-up; second line: wanted" % UN); f = np.array([50, 200, 500, 1000, 2000, 4000, 6000, 8000, 10000, 12000, 16000.]); print(" " * 33 + "".join("%7.0f " % v for v in f))
    T = {(15000, .2): (-5.0, -4.9, -4.9, -4.9, -4.9, -4.8, -4.7, -4.6, -4.5, -4.5, -4.9), (15000, .5): (-12.0, -12.0, -12.0, -12.0, -11.9, -11.8, -11.7, -11.4, -11.1, -10.6, -9.5), (12000, .2): (-4.8, -4.8, -4.8, -4.8, -4.7, -4.4, -4.1, -4.3, -5.4, -7.4, -12.1),
         (8000, .2): (-4.8, -4.7, -4.7, -4.5, -4.1, -4.9, -10.4, -16.0, -20.6, -24.5, -31.0), (4000, .2): (-4.7, -4.7, -4.5, -4.0, -4.8, -15.8, -24.4, -30.9, -36.3, -41.0, -48.9), (4000, .8): (-15.8, -15.7, -15.6, -15.1, -12.8, -5.4, -22.4, -30.3, -36.1, -41.0, -49.0),
         (1000, .2): (-4.6, -4.1, -4.6, -15.8, -30.9, -48.9, -61.2, U7, U7, U7, U7), (1000, .8): (-15.7, -15.3, -12.8, -5.0, -30.2, -49.0, -61.2, U7, U7, U7, U7), (300, .5): (-11.4, -4.2, -26.1, -43.9, -64.8) + (U7,) * 6, (100, .2): (-4.3, -31.1, -55.8) + (U7,) * 8}
    n = np.arange(FS); keep = []
    def numpy(i):                                              # 0.15 s of it is enough above 100 Hz
        if not keep: K = list(T); m = int(.15 * FS); x = np.zeros((m, 2 * len(K))); x[10] = np.repeat([.05, -.05], len(K)); y = S.Recipe(2 * len(K)).run(x, [S.cutoff_to_ring(k[0]) for k in K] * 2, [S.reso_to_share(k[1]) for k in K] * 2); keep.append((y[:, :len(K)] - y[:, len(K):]) / .1)
        return [db(np.sum(keep[0][:, i] * np.exp(-2j * np.pi * v / FS * n[:len(keep[0])]))) for v in f]
    for i, ((fc, re), want) in enumerate(T.items()):
        x = np.zeros(FS); x[10] = .05; h = (run(x, fc, re) - run(-x, fc, re)) / .1; got = [db(np.sum(h * np.exp(-2j * np.pi * v / FS * n))) - UN for v in f]; F = S.cutoff_to_ring(fc)
        row("Cutoff %5d Reso %.2f" % (fc, re), got, want, [3 if isinstance(w, tuple) or w < -40 else 1.3 if fc <= 300 or abs(np.log2(v / F)) <= .25 else .5 for v, w in zip(f, want)], numpy=lambda: numpy(i))
    x = np.zeros(2 * FS); x[10] = .05; h = (run(x, 15000, .2) - run(-x, 15000, .2)) / .1; g = lambda v: db(np.sum(h * np.exp(-2j * np.pi * v / FS * np.arange(2 * FS))))
    line("make-up: 1 kHz at the default knobs, dB", g(1000), 0, .1)
    for v, w in ((20, -.2), (10, -.9), (5, -2.9), (2, -10.3)): line("high-pass at the default knobs, %d Hz against 100 Hz, dB" % v, g(v) - g(100), w, .3)

def sines():
    print("\nSines, 14 to 24 ms after the start: gain dB, H2, H3 dB, bias, highest, lowest (make-up and 2 Hz high-pass taken off)")
    T = [(15000, .2, 1000, .1, -5.0, -61, -90, -.000, .056, -.056), (15000, .2, 1000, .5, -5.0, -46, -74, 0, .283, -.280), (15000, .2, 1000, 1., -5.0, -40, -61, .001, .568, -.555), (15000, .2, 1000, 1.5, -5.2, -28, -32, .012, .857, -.722), (15000, .2, 1000, 2., -6.1, -17, -22, .054, 1.137, -.720),
         (15000, .2, 5000, 1., -4.9, -36, -41, .007, .577, -.567), (1000, .2, 1000, .1, -15.9, -43, -76, 0, .016, -.016), (1000, .2, 1000, 1., -20.2, -26, -44, .056, .158, -.050), (1000, .2, 1000, 2., -24.7, -24, -39, .144, .269, .012), (1000, .2, 100, 1., -4.6, -35, -43, -.009, .582, -.598),
         (1000, .96, 1000, .1, -4.2, -30, -54, .004, .066, -.059), (1000, .96, 1000, 1., -19.1, -24, -42, .040, .149, -.075), (4000, .61, 1000, 1., -12.7, -35, -37, .001, .233, -.239), (4000, .61, 4000, 1., -19.4, -25, -43, .041, .147, -.071)]
    N = int(FS * .024); K = np.array(S.CASES, float).T; keep = []      # CASES: the shares the page's numbers were made with (0.95 is its Reso 0.96, 0.6 its 0.61)
    def six(w, f, A): d, h = S.harmonics(w[-int(FS * .01):], f, FS, 4 if f < 5000 else 3); w = w[-int(FS * .01):]; return [db(h[0] / A), db(h[1] / h[0]), db(h[2] / h[0]), d, w.max(), w.min()]
    x = K[3] * np.sin(2 * np.pi * K[2] * np.arange(1, N + 1)[:, None] / FS)
    def numpy(i):
        if not keep: keep.append(S.Recipe(len(T)).run(x, K[0], K[1], False, False))
        return six(keep[0][:, i], K[2][i], K[3][i])
    for i, (fc, re, f, A, *want) in enumerate(T):
        star = f in (100, 5000); ht = [(4 if star else 2) if v > -50 else 5 for v in want[1:3]]; want[2] = ("u", -90) if want[2] == -90 else want[2]
        row("%5d %.2f %4d Hz %.1f" % (fc, re, f, A), six(before_highpass(raw(x[:, i], K[0][i], K[1][i])) / L.unity(), f, A), want, [1.2 if (re, A) == (.96, .1) else .4] + ht + [.01] * 3, "%8.3f", lambda: numpy(i))

def pitch(y): y = y - y.mean(); z = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]; tz = z - y[z] / (y[z + 1] - y[z]); return FS * (len(tz) - 1) / (tz[-1] - tz[0]) if len(tz) > 2 else 0.
def others():
    print("\nOther lines of the page"); t = np.arange(FS) / FS; y = before_highpass(run(3 * np.sin(2 * np.pi * 100 * t), 15000, .2))[FS // 2:] / L.unity(); line("clip at the default knobs, 100 Hz at level 3, lowest", y.min(), -.72, .03); line("  highest", y.max(), 1.26, .03)
    for F, a, b, p in ((261, 249.5, 253.8, .22), (8000, 7695, 7846, .21)):
        x = np.zeros(FS); x[:20] = .3; y = raw(x, F, 1.5)[FS // 2:] / L.unity(); q = pitch(y); print("       share forced to 1.5, ring %d: sings at %.1f Hz" % (F, q)); line("  cents from the circuit", 1200 * np.log2(q / a), 0, 40); line("  cents from the recipe", 1200 * np.log2(q / b), 0, 40); line("  peak to peak", np.ptp(y), p, .02)
    x = np.zeros(int(1.2 * FS)); x[:20] = 1; y = raw(x, 1000, .9875); under("share 0.9875 (the page's Reso 1.0), 1 s after a click, dBFS", db(abs(y[FS:]).max()), -80)

def level(y, f, w):
    """level of the tone f in windows of w seconds (Hann), the hiss and the slow bias left out"""
    m = int(w * FS); k = len(y) // m; h = np.hanning(m) * 4 / m; return np.abs((y[:k * m] * np.exp(-2j * np.pi * f / FS * np.arange(k * m))).reshape(k, m) @ h)
def knob():
    print("\nReso from here on is the module's knob, with its new end\n  Cutoff | sings from Reso | silence at 1.0: 70 % of the level after, pitch, cents, pk-pk, peak dBFS, change in 1 s | 60 dB ring at Reso 0.94 | at 0.945")
    for fc in (100, 200, 500, 1000, 2000, 4000, 6000, 8000):
        W = 20 / fc
        def rate(re):
            """dB per second of a small ring, between its periods 30 and 90"""
            x = np.zeros(int(FS * W * 5.1)); x[:max(1, int(.25 * FS / fc))] = .005; e = db(level(run(x, fc, re), fc, W)); return (e[4] - e[1]) / (3 * W)
        lo, hi = .90, 1.
        for _ in range(12): mid = (lo + hi) / 2; lo, hi = (lo, mid) if rate(mid) > 0 else (mid, hi)
        y = run(np.zeros(5 * FS), fc, 1.); w = y[4 * FS:]; pk = abs(w).max(); q = pitch(w); t0 = np.argmax(abs(y) > .7 * pk) / FS; st = np.ptp(w) / np.ptp(y[3 * FS:4 * FS]) - 1; a, b = rate(.94), rate(.945)
        print("  %6d | %.4f | %.2f s, %.1f Hz, %.1f, %.3f, %.1f, %.2f %% | %.2f s | %.2f s" % (fc, lo, t0, q, 1200 * np.log2(max(q, 1) / fc), np.ptp(w), db(pk), 100 * st, -60 / a, -60 / b))
        judge(.95 <= lo < .957) or print("  FAIL sings from another Reso than 0.953"); judge(abs(1200 * np.log2(max(q, 1) / fc)) < 25) or print("  FAIL more than 25 cents off the dial"); judge(abs(st) < .01 and .1 < np.ptp(w) < .5) or print("  FAIL not a steady tone"); judge(a < 0 and b < 0) or print("  FAIL ring does not die")
        x = np.zeros(6 * FS); x[:200] = 10; e = level(run(x, fc, .945), fc, .1); judge(e[-1] < .05 * e[2] or e[-1] < 1e-5) or print("  FAIL Reso 0.945 keeps ringing after a loud hit: %.2g then %.2g" % (e[2], e[-1]))
    for fc in (9000, 10000, 10500, 11000, 13000, 15000): y = run(np.zeros(2 * FS), fc, 1.); print("  Cutoff %5d, Reso 1.0, silence: peak %.1f dBFS" % (fc, db(abs(y[FS:]).max())))
    s = lambda fc, re: db(run(np.zeros(2 * FS), fc, re)[FS:].std()); print("  hiss in silence, dBFS rms: default knobs %.1f, Reso 0 %.1f, Cutoff 1000 Reso 0.94 %.1f" % (s(15000, .2), s(15000, 0), s(1000, .94))); under("hiss at the default knobs, dBFS rms", s(15000, .2), -100)
    x = np.zeros(FS); x[10] = .05; print("  gain at 100 Hz over Reso (Cutoff 15000), dB: " + "  ".join("%.1f: %.1f" % (re, db(np.sum((run(x, 15000, re) - run(-x, 15000, re)) / .1 * np.exp(-2j * np.pi * 100 / FS * np.arange(FS))))) for re in np.linspace(0, 1, 11)))

def drums(n, level, gap=.03, seed=3):
    t = np.arange(n) / FS; x = np.zeros(n); g = np.random.default_rng(seed); k = 0; i = 0
    while i < n:
        u = t[:n - i]; m = n - i
        if k % 4 == 0: x[i:] += .9 * np.exp(-u / .12) * np.sin(2 * np.pi * 56 * u)
        if k % 4 == 2: x[i:] += .5 * g.standard_normal(m) * np.exp(-u / .05) + .4 * np.exp(-u / .05) * np.sin(2 * np.pi * 190 * u)
        if k % 2: x[i:] += .5 * np.exp(-u / .03) * np.sin(2 * np.pi * 2100 * u)
        x[i:] += .2 * np.diff(g.standard_normal(m + 1)) * np.exp(-u / .02); k += 1; i = int(k * gap * FS)
    return x * level / abs(x).max()

def reference():
    n = int(.13 * FS); print("\nAgainst the numpy recipe on drums (%.2f s), error under the signal, dB; largest third-octave difference, dB" % (n / FS)); K = [(15000, .2, 1.), (15000, .2, 4.), (15000, .6, 1.), (12000, .5, 1.), (12000, .95, 1.), (8000, .2, 1.), (8000, .9, 1.), (4000, .6, 4.), (1000, .2, 1.), (1000, .96, 1.), (300, .5, 1.)]
    x = np.array([drums(n, a) for *_, a in K]).T; F = np.array([S.cutoff_to_ring(k[0]) for k in K]); r = np.array([S.reso_to_share(k[1]) for k in K]); y = S.Recipe(len(K)).run(x, F, r); f = np.fft.rfftfreq(n, 1 / FS)
    for i, k in enumerate(K):
        o = raw(x[:, i], F[i], r[i]) / L.unity(); A, B = abs(np.fft.rfft(y[:, i])) ** 2, abs(np.fft.rfft(o)) ** 2; d = [10 * np.log10(B[m].sum() / A[m].sum()) for c in 1000 * 2 ** (np.arange(-13, 13) / 3) for m in [(f > c / 1.1225) & (f <= c * 1.1225)] if m.any() and A[m].sum() > 1e-8 * A.sum()]
        under("Cutoff %5d Reso %.2f level %.0f: largest band difference %.3f dB" % (*k, max(map(abs, d))), db((o - y[:, i]).std() / y[:, i].std()), -40); judge(max(map(abs, d)) < .1) or print("  FAIL over 0.1 dB")

def sweeps():
    print("\nKnobs moving (100 Hz sine at 0.5): blocks of 128 against a new position at every sample, error under the signal"); n = 344 * 128; t = np.arange(n) / FS; x = .5 * np.sin(2 * np.pi * 100 * t); ph = np.arange(n) / n; up = lambda p: 100 * 150 ** p; tri = 1 - abs(2 * ph - 1); e = np.arange(127, n, 128)
    for nm, fc, re in (("Cutoff 100 to 15000 and back in 1 s, Reso 0.2", up(tri), .2 + 0 * tri), ("the same, Reso 0.9", up(tri), .9 + 0 * tri), ("Reso 0 to 0.94 and back, Cutoff 2000", 2000 + 0 * tri, .94 * tri)):
        L.start(fc[0], re[0]); a = moves(x, [128] * 344, fc[e], re[e]); L.start(fc[0], re[0]); b = moves(x, [1] * n, fc, re); under(nm + ", dB", db((a - b).std() / b.std()), -30); D = abs(np.diff(a, 2)).max() / abs(a).max(); print("         largest second difference %.4f of the peak, a new position at every sample %.4f" % (D, abs(np.diff(b, 2)).max() / abs(b).max()))
    for nm, f0, f1, r0, r1 in (("Cutoff 100 to 15000 in one block", 100, 15000, .2, .2), ("Cutoff 15000 to 100 in one block", 15000, 100, .2, .2), ("Reso 0 to 1 in one block, Cutoff 15000", 15000, 15000, 0, 1), ("Reso 1 to 0 in one block, Cutoff 1000", 1000, 1000, 1, 0)):
        L.start(f0, r0); a = moves(x[:12800], [128] * 100, [f0] * 50 + [f1] * 50, [r0] * 50 + [r1] * 50); j = abs(np.diff(a))[6300:6700].max(); s = max(abs(np.diff(run(x, f, r)))[FS // 2:].max() for f, r in ((f0, r0), (f1, r1))); print("       %-42s largest step between samples %.4f, steady %.4f, peak %.3f" % (nm, j, s, abs(a).max())); judge(j < .12) or print("  FAIL click")

def abuse():
    print("\nAbuse"); g = np.random.default_rng(5); n = 4 * FS; t = np.arange(n) / FS; bound = 2 * .994 * L.unity() * 1.774 * 1.15; print("  (limit %.1f: the whole clip range, 2.0, at the gain of Reso 0, 15 %% for the ripple of the half-band filters)" % bound)
    sig = {"noise +20 dBFS": 10 * g.uniform(-1, 1, n), "square 50 Hz +20 dBFS": 10 * np.sign(np.sin(2 * np.pi * 50 * t)), "9 kHz square +20 dBFS": 10 * np.sign(np.sin(2 * np.pi * 9001 * t)), "DC +20 dBFS, then silence": 10. * (t < 2), "single samples +20 dBFS": 10. * (g.random(n) < .001) * g.choice([-1, 1], n), "silence": 0 * t}
    for nm, x in sig.items():
        ln = []; left = n
        while left > 0: k = min(left, int(g.integers(1, 129))); ln.append(k); left -= k
        m = len(ln); w = 0; ok = True
        for fc, re in ((g.choice([100., 15000.], m), g.choice([0., 1.], m)), (100 * 150 ** g.random(m), g.random(m)), (np.full(m, 15000.), np.ones(m)), (np.full(m, 9000.), np.ones(m)), (np.full(m, 100.), np.ones(m))): L.start(fc[0], re[0]); y = moves(x, ln, fc, re); ok &= bool(np.isfinite(y).all()); w = max(w, abs(y).max())
        print("  %-4s %-30s finite %s, peak %.2f" % ("ok" if judge(ok and w < bound) else "FAIL", nm, ok, w))
    d = drums(FS, 1.); clean = run(d, 4000, .5)
    for nm, v in (("NaN", np.nan), ("infinity", np.inf), ("1e30", 1e30)):
        L.start(4000, .5); x = np.zeros(4 * 128); x[200] = v; b = go(x); y = go(d); ok = np.isfinite(b).all() and np.isfinite(y).all(); under("one sample of %s: finite %s, then back to the clean sound, dB" % (nm, ok), db((y - clean)[FS // 2:].std() / clean[FS // 2:].std()) if ok else 99, -40)

def cost():
    x = np.array(drums(FS, 1., .125), np.float32); print("\nCost here, ns per sample (drums at 1.0, 8 hits a second, unless said)")
    def ns(x, fc, re):
        best = 9e9
        for _ in range(12): o = x.copy(); L.start(fc, re); a = time.process_time_ns(); L.run(ptr(o), len(o)); best = min(best, time.process_time_ns() - a)
        return best / len(x)
    print("  default %.0f, Cutoff 4000 Reso 0.6 %.0f, Cutoff 1000 Reso 0.2 %.0f, singing at 8000 %.0f, noise +20 dBFS wide open (worst) %.0f, silence %.0f" % (ns(x, 15000, .2), ns(x, 4000, .6), ns(x, 1000, .2), ns(x, 8000, 1.), ns(np.array(10 * np.random.default_rng(1).uniform(-1, 1, FS), np.float32), 15000, 1.), ns(0 * x, 15000, .2))); print("  aarch64: " + ARM)

def bass():
    print("\nBass against Reso, as in the module: 60 Hz, dB against Reso 0.2. In brackets the machine without the compensation"); t = np.arange(FS) / FS; R = (.2, .4, .6, .8, .9); f60 = np.exp(-2j * np.pi * 60 * t[FS // 2:])
    lv = lambda y: db(abs(np.mean(y[FS // 2:] * f60)) * 2)
    for fc, tol in ((300, 1.), (1000, .3), (3000, .3), (8000, .3), (15000, .3)):
        for A in (.02, .4): x = A * np.sin(2 * np.pi * 60 * t); g = [lv(module(x, fc, r)) for r in R]; m = [lv(run(x, fc, r)) for r in R]; under("Cutoff %5d level %.2f: %s" % (fc, A, " ".join("%+.1f(%+.1f)" % (a - g[0], b - m[0]) for a, b in zip(g[1:], m[1:]))), max(abs(a - g[0]) for a in g), tol)
    x = .4 * np.sin(2 * np.pi * 60 * t); y = module(x, 3000, .8); h = lambda k: abs(np.mean(y[FS // 2:] * np.exp(-2j * np.pi * 60 * k * t[FS // 2:]))) * 2; under("60 Hz at 0.4, Reso 0.8: harmonics 2 to 6 under the tone, dB", db(np.sqrt(sum(h(k) ** 2 for k in range(2, 7))) / h(1)), -30)
    n = 344 * 128; x = .4 * np.sin(2 * np.pi * 60 * np.arange(n) / FS); r = np.interp(np.arange(344), [0, 60, 200, 344], [.2, .2, .9, .9]); y = moves(x, [128] * 344, [3000.] * 344, r); e = [y[i:i + 1470].std() for i in range(4 * 1470, n - 1470, 1470)]; under("Reso turned from 0.2 to 0.9 in 0.4 s: the bass moves by, dB", db(max(e) / min(e)), .6)

if __name__ == "__main__":
    small(); sines(); others(); knob(); bass(); reference(); sweeps(); abuse(); cost(); print("\nALL OK, %d numbers" % tests if not bad else "\n%d FAIL of %d. Table numbers missed: %d, of them missed by the numpy recipe in the same way: %d" % (bad, tests, missed, explained))
