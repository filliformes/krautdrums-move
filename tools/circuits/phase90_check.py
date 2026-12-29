"""phase90_check.py: src/dsp/kd_phase90.h against the acceptance numbers of docs/circuits/phase90.md, section 6, and against phase90_sim.py.
bash tools/circuits/run.sh "phase90_check.py"      Filliformes, MIT."""
import ctypes as C, os, subprocess, tempfile, warnings, numpy as np
import phase90_sim as S
warnings.filterwarnings("ignore", message=".*subnormal.*")                # the C side flushes them, numpy notices
FS = 44100; FP = C.POINTER(C.c_float); HERE = os.path.dirname(os.path.abspath(__file__)); db = S.dB; f32 = np.float32
SRC = r'''#include "kd_phase90.h"
#include <time.h>
#include <xmmintrin.h>
#define FTZ _mm_setcsr(_mm_getcsr() | 0x8040)                  /* as the Move's audio thread */
/* the real audio loop with the gates held at vl and vr: the test hook. w = 1 */
void fixed(const float *x, float *l, float *r, int n, float vl, float vr, int block) { FTZ; kd_phase90_t a; kd_phase90_init(&a, 44100); kd_phase90_set(&a, 1, 0, block, 0, 1); a.vo = a.tvo = kd_ph_pair(vl, vr);
    for (int i = 0; i < n; i += 128) kd_phase90_audio(&a, x + i, l + i, r + i, n - i < 128 ? n - i : 128); }
/* everything, as the module calls it. par: 5 floats per block of nb samples: knob, speed, block, free, snap. gate: vo of both sides at the end of each block */
void run(const float *x, float *l, float *r, int n, int nb, const float *par, float *gate) { FTZ; kd_phase90_t a; kd_phase90_init(&a, 44100);
    for (int i = 0; i < n; i += nb, par += 5, gate += 2) { kd_phase90_set(&a, par[0], par[1], par[2] > 0, par[3] > 0, par[4] > 0); kd_phase90_process(&a, x + i, l + i, r + i, n - i < nb ? n - i : nb); gate[0] = a.vo[0]; gate[1] = a.vo[1]; } }
void in_place(float *l, float *r, int n) { FTZ; kd_phase90_t a; kd_phase90_init(&a, 44100); for (int i = 0; i < n; i += 128) { kd_phase90_set(&a, i < n / 3 ? 0 : 1, 0, 0, 0, 0); kd_phase90_process(&a, l + i, l + i, r + i, n - i < 128 ? n - i : 128); } }
float wave(float p) { return kd_ph_wave(p); }
double cost(const float *x, int n, float knob, int block) { FTZ; static float l[128], r[128]; kd_phase90_t a; kd_phase90_init(&a, 44100); kd_phase90_set(&a, knob, 0, block, 0, 1); struct timespec t0, t1; volatile float sink = 0; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t0);
    for (int i = 0; i + 128 <= n; i += 128) { kd_phase90_set(&a, knob, 0, block, 0, 0); kd_phase90_process(&a, x + i, l, r, 128); sink += l[5] + r[77]; }
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t1); return ((t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec)) / (n / 128 * 128); }
'''
D = tempfile.mkdtemp(dir=tempfile.gettempdir()); open(D + "/w.c", "w").write(SRC)
def lib(name, *flags):
    subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-ffast-math", "-Wall", "-Wextra", "-std=gnu99", "-I" + HERE + "/../../src/dsp", *flags, "-o", D + "/" + name, D + "/w.c", "-lm"]); l = C.CDLL(D + "/" + name)
    l.fixed.argtypes = [FP, FP, FP, C.c_int, C.c_float, C.c_float, C.c_int]; l.run.argtypes = [FP, FP, FP, C.c_int, C.c_int, FP, FP]; l.in_place.argtypes = [FP, FP, C.c_int]; l.wave.argtypes = [C.c_float]; l.wave.restype = C.c_float; l.cost.argtypes = [FP, C.c_int, C.c_float, C.c_int]; l.cost.restype = C.c_double; return l
REAL = lib("real.so"); BARE = lib("bare.so", "-DKD_PH_WET=0.5f", "-DKD_PH_HI=0.0f", "-DKD_PH_HO=0.0f"); HALF = lib("half.so", "-DKD_PH_WET=0.5f")      # as shipped; as section 6 wants it; the same with its high-passes
P = lambda a: a.ctypes.data_as(FP); arr = lambda x: np.ascontiguousarray(x, f32)
def fixed(L, x, vl, vr, block=0): x = arr(x); l, r = np.empty_like(x), np.empty_like(x); L.fixed(P(x), P(l), P(r), len(x), vl, vr, block); return np.array([l, r], float)
def run(x, knob=1., speed=0., block=0, free=0, snap=0, nb=128, raw=False):
    """every parameter: one value, or one per block. The first block always snaps"""
    x = arr(x); m = (len(x) + nb - 1) // nb; par = np.empty((m, 5), f32)
    for i, v in enumerate((knob, speed, block, free, snap)): par[:, i] = v
    par[0, 4] = 1; l, r, g = np.empty_like(x), np.empty_like(x), np.empty((m, 2), f32); REAL.run(P(x), P(l), P(r), len(x), nb, P(par), P(g)); return (np.array([l, r]) if raw else np.array([l, r], float)), g
bad = 0
def verdict(ok, what, got, want): global bad; bad += not ok; print("%-4s %-52s %9s  wanted %s" % ("ok" if ok else "FAIL", what, got, want))
def line(what, got, want, tol, d=2): verdict(abs(got - want) <= tol, what, "%.*f" % (d, got), "%.*f +-%g" % (d, want, tol))
def under(what, got, lim, f="%.1f"): verdict(got < lim, what, f % got, "under " + f % lim)
def tone(f, lev, secs=.3): return lev * np.sin(2 * np.pi * f * np.arange(int(secs * FS)) / FS)
def harm(y, f, nh=3): y = y[-int(.1 * FS):]; return S.harm(y, f, FS, nh)

def main():
    print("== small signal, level 0.01, wet 0.5, no high-pass: dB re input. Left and right at two gates at once, so a mix-up of the sides shows")
    F = (50, 100, 200, 400, 800, 1600, 3200, 6400, 12800); T = {.030: (-3., -25.5, -.9, -4.1, -9.2, -1.8, -.4, -.1, 0.), .183: (-.3, -1.1, -4.9, -11.7, 0., -10.5, -5.2, -1.2, -.3), .336: (-.1, -.4, -1.6, -7.5, -5.7, -.4, None, -3.6, -.8)}; V = list(T)
    got = {}
    for f in F:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            o = fixed(BARE, tone(f, .01), V[a], V[b]); got[V[a], f, 0], got[V[b], f, 1] = [db(harm(y, f, 1)[0] / .01) for y in o]
    for v in V:
        for f, w in zip(F, T[v]):
            near = min(abs(f / (r * S.fbreak(v)) - 1) for r in (.41421, 2.41421)) < .15; g = got[v, f, 0]; nm = "vo %.3f %5d Hz%s" % (v, f, ", by a notch" if near else "")
            under(nm, g, -25) if w is None else line(nm, g, w, 1. if near else .6 if f > 6000 else .3)
    under("largest difference left to right, dB", max(abs(got[v, f, 0] - got[v, f, 1]) for v in V for f in F), .02, "%.4f")
    print("== sines, wet 0.5, no high-pass: dB re input")
    for v, f, a, *w in ((.030, 300, .1, -.6, -42.7, None), (.030, 300, 1., -1.4, -28.8, -45.8), (.030, 1000, .1, -5.1, -38.5, -72.9), (.030, 1000, 1., -4.4, -23.1, -40.8), (.030, 1000, 3., -5.7, -20.3, -35.3), (.183, 1000, .1, -.8, -53.4, None),
                        (.183, 1000, 1., -1.1, -33.6, -71.9), (.183, 3000, 1., -5.6, -28.5, -52.6), (.183, 3000, 3., -3.2, -20.0, -36.4), (.336, 1000, .1, -1.8, -58.0, None), (.336, 1000, 1., -1.7, -37.9, -67.7), (.336, 1000, 3., -1.2, -27.5, -48.1)):
        h = db(harm(fixed(BARE, tone(f, a), v, v)[0], f) / a)
        for i in range(3):
            if w[i] is not None: line("vo %.3f %4d Hz level %.1f %s" % (v, f, a, ("gain", "H2", "H3")[i]), h[i], w[i], .3 if i == 0 else 1.5)
    print("     3 kHz, vo 0.183: gain, H2, H3 at level 1.0 | at 3.0. The page's circuit numbers hold; its own recipe misses H3, with one Newton step and without")
    for nm, fs, how in (("the C code", FS, None), ("numpy recipe", FS, S.Recipe(2).run), ("solved exactly, 44.1 kHz", FS, 1), ("solved exactly, 88.2 kHz", 2 * FS, 1), ("solved exactly, 352.8 kHz", 8 * FS, 1)):
        a = np.array([1., 3.]); u = .1 * a * np.sin(2 * np.pi * 3000 * np.arange(int(.02 * fs)) / fs)[:, None]; v = np.full(u.shape, .183)
        y = np.array([fixed(BARE, q, .183, .183)[0] for q in (10 * u).T]).T / 10 if how is None else how(u, v[:, 0]) if fs == FS and how != 1 else .5 * (u + S.stages(u, v, fs)); print("     %-26s" % nm + " | ".join("%7.2f %7.2f %7.2f" % tuple(db(S.harm(y[-int(.01 * fs):, i], 3000., fs) / (.1 * a[i]))) for i in (0, 1)))
    print("== sweep")
    n = 40 * FS; x = np.zeros(n); g = run(x, 1, .1)[1][20 * FS // 128:]
    for nm, v, w in (("bottom", g[:, 0].min(), (104, 606)), ("top", g[:, 0].max(), (567, 3307))):
        m = 65536; x = np.zeros(m); x[0] = .01; y = fixed(BARE, x, v, v)[0]; H = np.abs(np.fft.rfft(y, 8 * m)); fr = np.fft.rfftfreq(8 * m, 1 / FS)
        for j, a in enumerate(w): k = (fr > .6 * a) & (fr < 1.6 * a); line("notch %d at the %s, vo %.4f, Hz" % (j + 1, nm, v), fr[k][H[k].argmin()], a, .03 * a, 0)
    for p, w in zip((0, .1275, .255, .51, .6325, .755), (0, .297, .563, 1, .703, .437)): line("wave at %g" % p, REAL.wave(p), w, .01, 3)
    tr = [np.ptp(run(np.zeros(int(s * FS)), 1, r)[1][int(s * FS / 2) // 128:, 0]) for r, s in ((.6, 8), (.05, 80))]; line("gate travel at 0.6 Hz against 0.05 Hz", tr[0] / tr[1], .95, .02, 3)
    g = run(np.zeros(100 * FS), 1, 0.)[1][:, 0]; k = np.flatnonzero((g[1:] > .183) & (g[:-1] <= .183)); line("speed that follows the knob, at 1, Hz", 1 / (np.diff(k).mean() * 128 / FS), .6, .002, 3)
    g = run(np.zeros(100 * FS), 0, 0.)[1][:, 0]; k = np.flatnonzero((g[1:] > .183) & (g[:-1] <= .183)); line("speed that follows the knob, at 0 (it keeps running)", 1 / (np.diff(k).mean() * 128 / FS), .05, .0005, 4)
    ga = run(np.zeros(60 * FS), 1, 1., free=1)[1]; c = [np.diff(np.flatnonzero((ga[1:, i] > .183) & (ga[:-1, i] <= .183))).mean() for i in (0, 1)]; line("free: speed of the right pedal over the left", c[0] / c[1], 1.05, .002, 4)
    g = run(np.zeros(1200 * 128), 1, FS / (128 * 400))[1][400:]; under("locked: right against left a quarter period later, V", abs(g[:-100, 1] - g[100:, 0]).max(), .001, "%.5f")
    print("== high-passes, vo 0.336, w = 1: with them minus without, dB")
    for f, w in ((20, -9.3), (50, -2.4), (72, -1.2), (100, -.7)): a, b = [db(harm(fixed(L, tone(f, .01, 1.), .336, .336)[0], f, 1)[0] / .01) for L in (HALF, BARE)]; line("%d Hz" % f, a - b, w, .2)
    print("== knob at 0"); rng = np.random.default_rng(5); z = rng.standard_normal(FS) * 10. ** rng.uniform(-6, 1, FS)
    for nm, kw in (("follow", {}), ("speed 10 Hz, block, free", dict(speed=10, block=1, free=1))): o = run(z, 0, raw=True, **kw)[0]; verdict(all(q.tobytes() == arr(z).tobytes() for q in o), "bit for bit, " + nm, "equal" if all(q.tobytes() == arr(z).tobytes() for q in o) else "differs", "equal")
    k = np.ones((FS + 127) // 128); k[100:] = 0; o = run(z, k, raw=True)[0]; m = 110 * 128; verdict(o[0][m:].tobytes() == o[1][m:].tobytes() == arr(z)[m:].tobytes(), "bit for bit again 29 ms after the knob returned to 0", "", "equal")

    a, b = arr(z), np.empty(FS, f32); REAL.in_place(P(a), P(b), FS); k = (np.arange(0, FS, 128) >= FS / 3) * 1.; k = np.r_[0, k[1:]]; o = run(z, k, raw=True)[0]; verdict(a.tobytes() == o[0].tobytes() and b.tobytes() == o[1].tobytes(), "left written over the input: same sound", "", "equal")

    print("== against the numpy recipe: 1.5 s of drums, the LFO running, both pedals")
    n = 516 * 128; t = np.arange(n) / FS; d = np.zeros(n)
    for i in range(12):
        s = int(i * .125 * FS); q = t[:n - s]
        if i % 4 == 0: d[s:] += .9 * np.exp(-q / .11) * np.sin(2 * np.pi * (56 * q + .6 * (1 - np.exp(-q / .012))))
        if i % 4 == 2: d[s:] += .5 * np.exp(-q / .05) * (rng.standard_normal(n - s) * .5 + np.sin(2 * np.pi * 190 * q))
        d[s:] += .2 * np.exp(-q / .02) * np.diff(rng.standard_normal(n - s + 1))
    d /= abs(d).max()
    for nm, kn, sp in (("knob 1", 1., 0.), ("knob 0.5, speed 4 Hz", .5, 4.)):
        o, g = run(d, kn, sp); R = S.Recipe(2); wet = f32(.485); x = arr(d); y = np.empty((n, 2)); p = 0.; vg = S.wave(np.array([0., .25])); vo = .030 + .306 * vg; rate = sp or .05 * 12 ** kn
        for b in range(n // 128):
            p += rate * 128 / FS; vg = vg + (1 - np.exp(-128 / (FS * .0374))) * (S.wave(np.array([p, p + .25]) % 1) - vg); e = .030 + .306 * vg
            for i in range(128): s = x[b * 128 + i]; y[b * 128 + i] = s + kn * (10 * R.tick(np.full(2, s * f32(.1), f32), (vo + (e - vo) * (i + 1) / 128).astype(f32), True, wet).astype(float) - s)
            vo = e
        under("%s: rms difference re the signal, dB" % nm, db((o.T - y).std() / y.std()), -90); under("%s: largest difference, dB re 1.0" % nm, db(abs(o.T - y).max()), -80)

    print("== block version (section 5.4), vo 0.183: against the circuit")
    fr = np.array([50, 100, 200, 330, 500, 800, 1100, 1650, 2500, 5000.]); kf = 10 / 22; s = 1j * fr / S.fbreak(.183); A = (s - 1) / (s + 1); W = A ** 3 * ((2 + kf) * s / (1 + s) - 1) / (1 + kf * A * A); H = db(.5 * (1 + W)); G = np.array([db(harm(fixed(BARE, tone(f, .01), .183, .183, 1)[0], f, 1)[0] / .01) for f in fr])
    print("     dB, 50 to 5000 Hz: " + " ".join("%.2f" % v for v in G)); under("largest gain error up to 5 kHz, dB", abs(G - H).max(), .15, "%.3f")
    sc = np.array([db(harm(fixed(BARE, tone(f, .01), .183, .183)[0], f, 1)[0] / .01) for f in (50, 800)]); line("peak between the notches, dB", G[5:7].max(), 4.3, .3); line("50 Hz against the script version, dB", G[0] - sc[0], -1.4, .2)
    fs = 176400; u = .1 * np.sin(2 * np.pi * 1000 * np.arange(int(.012 * fs)) / fs)[:, None]; w = S.stages(u, np.full(u.shape, .183), fs, kf); a = db(S.harm(.5 * (u + w)[-int(.006 * fs):, 0], 1000., fs) / .1); b = db(harm(fixed(BARE, tone(1000, 1.), .183, .183, 1)[0], 1000)); line("1 kHz level 1.0, gain", b[0], a[0], .15); line("1 kHz level 1.0, H2", b[1], a[1], .3)

    print("== clicks: a 220 Hz sine at 0.7; what lies above 8 kHz, peak, dB re the peak of the sine (steady: harmonics and rounding)")
    n = 6 * FS // 128 * 128; m = n // 128; t = np.arange(m) / m; x = tone(220, .7, 6)[:n]; hp = -np.sinc(np.arange(-150, 151) * 16000 / FS) * 16000 / FS; hp[150] += 1; hp *= np.blackman(301)
    hf = lambda y: db(max(np.abs(np.convolve(q[256:], hp, "valid")).max() for q in np.atleast_2d(y)) / .7)
    base = max(hf(run(x, 1, r)[0]) for r in (.6, 10.)); print("     steady, knob 1: %.1f    what a hard switch would give: %.1f" % (base, hf(np.where(np.arange(n) // 9000 % 2, x, run(x, 1, .6)[0]))))
    saw = 1 - abs(1 - 2 * t); hop = (np.arange(m) // 37 % 2).astype(float); st = np.round(saw * 100) / 100
    for nm, kw in (("knob 0 to 1 to 0 by hundredths", dict(knob=st)), ("the same, speed 4 Hz", dict(knob=st, speed=4.)), ("knob jumping between 0 and 1", dict(knob=hop, speed=.6)), ("knob jumping between 0.2 and 1", dict(knob=.2 + .8 * hop, speed=2.)), ("knob 0 to 0.01 and back", dict(knob=.01 * hop)), ("speed 0.13 to 10 to 0.13 Hz", dict(speed=.13 * 77 ** saw)),
                   ("speed jumping between 0.13 and 10 Hz", dict(speed=.13 + 9.87 * hop)), ("script and block in turn", dict(block=hop, speed=.6)), ("locked and free in turn", dict(free=hop, speed=7.))): under(nm, hf(run(x, **kw)[0]), -60)
    for nb in (17, 64): under("blocks of %d samples, knob jumping" % nb, hf(run(x, (np.arange((n + nb - 1) // nb) * nb // 4736 % 2), .6, nb=nb)[0]), -60)
    for f in (50, 220):                                        # leaving 0: against a pedal kept running at a mix of a millionth and turned up 11 blocks later, when the settling is over
        x = tone(f, .7, 2); k = np.arange((len(x) + 127) // 128); e = max(abs(run(x, (k > 200 + j) * 1., .6)[0] - run(x, np.maximum(k > 211 + j, 1e-6), .6)[0]).max() for j in range(8)); under("%d Hz, knob from 0 to 1: bump of the capacitors, dB" % f, db(e / .7), -40)

    print("== +20 dBFS in, knob 1 (0.1 V x 10 = 1 V: a pedal's own limit)"); n = 2 * FS; t = np.arange(n) / FS
    for nm, z in (("white noise", rng.uniform(-10, 10, n)), ("50 Hz square", 10 * np.sign(np.sin(2 * np.pi * 50 * t))), ("3 kHz square", 10 * np.sign(np.sin(2 * np.pi * 3001 * t))), ("step", np.r_[np.zeros(2000), np.full(n - 2000, 10.)]), ("steps of 1 sample", 10. * (-1) ** np.arange(n))):
        for bl in (0, 1): o = run(z, 1, 10., bl)[0]; verdict(np.isfinite(o).all() and abs(o).max() < (40 if bl else 30), "%s, %s: peak" % (nm, ("script", "block")[bl]), "%.1f" % abs(o).max(), "finite, under %d" % (40 if bl else 30))
    z = d.copy() if len(d) < FS else d[:FS].copy(); z = np.r_[z, np.zeros(2 * FS)]
    for bl in (0, 1): o = run(z, 1, 0, bl)[0]; under("silence, 1 s after the drums, %s" % ("script", "block")[bl], abs(o[:, 2 * FS:]).max(), 1e-6, "%.1e")
    z = arr(tone(220, .5, 1.)); z[5000] = np.nan; z[12000] = np.inf; o = run(z, 1)[0]; clean = run(tone(220, .5, 1.), 1)[0]; verdict(np.isfinite(o).all() and abs(o - clean)[:, 20000:].max() < 1e-4, "a NaN and an infinity at the input: gone within 0.2 s", "%.1e" % abs(o - clean)[:, 20000:].max(), "finite, the same sound afterwards")
    x = arr(np.tile(d, 8)); print("== cost, x86, ns per sample for the pair (best of 9): script %.1f, block %.1f, knob at 0 %.2f" % tuple(min(REAL.cost(P(x), len(x), k, b) for _ in range(9)) for k, b in ((1, 0), (1, 1), (0, 0))))
    print("ALL OK" if not bad else "%d FAIL" % bad)
main()
