"""reverb_check.py: src/dsp/kd_plate.h, kd_chamber.h and kd_bx20.h against every acceptance line of docs/circuits/emt140.md (7), chamber.md (5) and
bx20.md (7), against the numpy prototypes, and in use: knobs moving under a tail, silence, overload, level, cost. Filliformes, MIT.
  bash run.sh "reverb_check.py plate" "reverb_check.py chamber" "reverb_check.py bx20" """
import ctypes as C, os, subprocess, sys, tempfile, time, types, warnings, numpy as np
warnings.filterwarnings("ignore")                              # numpy notices that denormals are flushed
FS = 44100; FP = C.POINTER(C.c_float); DP = C.POINTER(C.c_double); IP = C.POINTER(C.c_int); VP, I, F_ = C.c_void_p, C.c_int, C.c_float; HERE = os.path.dirname(os.path.abspath(__file__)); bad = 0; T0 = time.time()
KIND = sys.argv[1] if len(sys.argv) > 1 else "plate"
SRC = '''#include <time.h>
#include <stdlib.h>
#ifdef __SSE__
#include <xmmintrin.h>
#define FTZ _mm_setcsr(_mm_getcsr() | 0x8040)
#else
#define FTZ
#endif
#include "kd_KIND.h"
typedef kd_KIND_t T;
int w_size(void) { return (int)sizeof(T); }
T *w_new(float d, float t) { FTZ; T *q = malloc(sizeof *q); kd_KIND_init(q, 44100); kd_KIND_set(q, d, t, 1); return q; }
void w_free(T *q) { free(q); }
int w_clear(T *q, int pos, int bytes) { return kd_KIND_clear(q, pos, bytes); }
/* a run: knob values per block of 128, through the module's smoother (0.252 per block) or raw; step: block sizes, 0 = 128 */
void w_run(T *q, const float *x, float *l, float *r, int n, const float *d, const float *t, int smooth, const int *step) {
  FTZ; float a = d ? d[0] : 0, b = t ? t[0] : 0; for (int i = 0, k = 0, m; i < n; i += m, k++) { m = step ? step[k] : 128; if (m > n - i) m = n - i;
    if (d) { if (smooth) { a += 0.252f * (d[i / 128] - a); b += 0.252f * (t[i / 128] - b); } else { a = d[i / 128]; b = t[i / 128]; } kd_KIND_set(q, a, b, 0); } kd_KIND_process(q, x + i, l + i, r + i, m); } }
/* time of each block, the best of `reps` passes */
void w_time(T *q, const float *x, int n, const float *d, const float *t, int reps, double *best) {
  FTZ; float l[128], r[128]; struct timespec a, b; for (int k = 0; k < n / 128; k++) best[k] = 1e9;
  for (int p = 0; p < reps; p++) for (int k = 0; k < n / 128; k++) { clock_gettime(CLOCK_MONOTONIC, &a); kd_KIND_set(q, d[k], t[k], 0); kd_KIND_process(q, x + 128 * k, l, r, 128); clock_gettime(CLOCK_MONOTONIC, &b);
    double e = (b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec); if (e < best[k]) best[k] = e; } }
void lf(const double *b, const double *a, int m, const double *x, double *y, int n, double *z) { for (int i = 0; i < n; i++) { double u = x[i], v = b[0] * u + z[0]; for (int k = 1; k < m; k++) z[k - 1] = b[k] * u - a[k] * v + z[k]; y[i] = v; } }
'''
EXTRA = dict(plate='''void w_disp(const float *x, float *l, float *r, int n) { T *q = w_new(0.5f, 0); float a[180], b[180]; for (int i = 0; i + 128 <= n; i += 128) { kd_plate_disperse(q, x + i, a, b, 128); memcpy(l + i, a, 512); memcpy(r + i, b, 512); } free(q); }
void w_sheet(T *q, const float *x, float *l, float *r, int n) { for (int i = 0; i + 128 <= n; i += 128) kd_plate_sheet(q, x + i, l + i, r + i, 128); }
void w_coef(float d, float *o) { T *q = w_new(d, 0); memcpy(o, q->net.c, sizeof q->net.c); free(q); }
''', chamber='''void w_room(T *q, const float *x, float *l, float *r, int n) { for (int i = 0; i + 128 <= n; i += 128) kd_chamber_room(q, x + i, l + i, r + i, 128, 1.0f); }
''', bx20='''void w_front(float d, float t, const float *x, float *v, int n) { T *q = w_new(d, t); float in[129]; in[0] = 0; for (int i = 0; i + 128 <= n; i += 128) { memcpy(in + 1, x + i, 512); kd_bx20_front(q, in, v + i / 2, 64); in[0] = in[128]; } free(q); }
double w_m(double R) { return kd_bx20_m(R); }
void w_dents(T *q, int s, int *p, float *r, int *j, float *g) { for (int i = 0; i < 96; i++) { p[i] = q->pos[s][i]; r[i] = q->r[s][i]; j[i] = q->loss[s][i]; } *g = q->ge[s]; }
''')
d = tempfile.mkdtemp(dir=tempfile.gettempdir()); open(d + "/w.c", "w").write((SRC + EXTRA[KIND]).replace("KIND", KIND))
subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-ffast-math", "-Wall", "-Wextra", "-Wno-unused-function", "-I" + HERE + "/../../src/dsp", "-o", d + "/w.so", d + "/w.c", "-lm"])
L = C.CDLL(d + "/w.so")
for n, r, a in (("w_new", VP, [F_, F_]), ("w_free", None, [VP]), ("w_clear", I, [VP, I, I]), ("w_run", None, [VP, FP, FP, FP, I, FP, FP, I, IP]), ("w_time", None, [VP, FP, I, FP, FP, I, DP]), ("lf", None, [DP, DP, I, DP, DP, I, DP])): f = getattr(L, n); f.restype = r; f.argtypes = a
P = lambda a: a.ctypes.data_as(FP); PD = lambda a: a.ctypes.data_as(DP); PI = lambda a: a.ctypes.data_as(IP); f32 = lambda x: np.ascontiguousarray(x, np.float32)

# ---- the little of scipy that the prototypes use: the container has numpy only ----
def lfilter(b, a, x, axis=-1, zi=None):
    b = np.atleast_1d(np.asarray(b, float)); a = np.atleast_1d(np.asarray(a, float)); x = np.asarray(x, float); m = max(len(b), len(a)); b = np.concatenate([b, np.zeros(m - len(b))]) / a[0]; a = np.concatenate([a, np.zeros(m - len(a))]) / a[0]
    if x.ndim == 2: return np.stack([lfilter(b, a, c) for c in (x.T if axis == 0 else x)], 1 if axis == 0 else 0)
    x = np.ascontiguousarray(x); y = np.empty_like(x); z = np.zeros(m)
    if zi is not None: z[:m - 1] = np.asarray(zi).ravel()
    L.lf(PD(b), PD(a), m, PD(x), PD(y), len(x), PD(z)); return y if zi is None else (y, z[:m - 1].copy())
def butter(n, W, btype="low", fs=2.0, output="sos"):
    """second-order sections of a Butterworth band-pass, high-pass or low-pass of even order, gain 1 at the centre (top, bottom) of the band"""
    p = np.exp(1j * np.pi * (2 * np.arange(1, n + 1) + n - 1) / (2 * n)); w = 2 * fs * np.tan(np.pi * np.atleast_1d(np.asarray(W, float)) / fs)
    if btype in ("band", "bandpass"): bw, w0 = w[1] - w[0], np.sqrt(w[0] * w[1]); q = p * bw / 2; s = np.concatenate([q + np.sqrt(q * q - w0 * w0), q - np.sqrt(q * q - w0 * w0)]); num = [1, 0, -1]; ref = np.exp(2j * np.arctan(w0 / 2 / fs))
    elif btype.startswith("high"): s = w[0] / p; num = [1, -2, 1]; ref = -1.0
    else: s = w[0] * p; num = [1, 2, 1]; ref = 1.0
    z = (2 * fs + s) / (2 * fs - s); o = []
    for q in z[z.imag > 1e-12]: a = np.array([1, -2 * q.real, abs(q) ** 2]); g = abs(np.polyval(a, ref) / np.polyval(num, ref)); o.append(np.r_[np.array(num, float) * g, a])
    if len(o) * 2 < len(s): q = np.sort(z[abs(z.imag) <= 1e-12].real); a = np.array([1, -q.sum(), q.prod()]); assert len(q) == 2 and len(o) * 2 + 2 == len(s); o.append(np.r_[np.array(num, float) * abs(np.polyval(a, ref) / np.polyval(num, ref)), a])
    return np.array(o)
def sosfilt(sos, x, axis=-1):
    for s in sos: x = lfilter(s[:3], s[3:], x, axis)
    return x
def sosfiltfilt(sos, x):
    e = 3 * (2 * len(sos) + 1); x = np.concatenate([2 * x[0] - x[e:0:-1], x, 2 * x[-1] - x[-2:-e - 2:-1]])
    def one(x):
        u = x[0]
        for s in sos:                                          # each section starts settled on its first input
            b, a = s[:3], s[3:]; g = b.sum() / a.sum(); z2 = (b[2] - a[2] * g) * u; x, _ = lfilter(b, a, x, zi=[(b[1] - a[1] * g) * u + z2, z2]); u *= g
        return x
    return one(one(x)[::-1])[::-1][e:-e]
def freqz(b, a, w): z = np.exp(-1j * np.asarray(w)); return w, np.polyval(np.asarray(b)[::-1], z) / np.polyval(np.asarray(a)[::-1], z)
sp, sg, op = [types.ModuleType(n) for n in ("scipy", "scipy.signal", "scipy.optimize")]; sp.signal, sp.optimize = sg, op; op.least_squares = op.minimize = None
for f in (lfilter, butter, sosfilt, sosfiltfilt, freqz): setattr(sg, f.__name__, f)
sys.modules.update({"scipy": sp, "scipy.signal": sg, "scipy.optimize": op}); sys.path.insert(0, HERE); import emt140_sim as E

# ---- tools ----
db = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-30)); pw = lambda x: 10 * np.log10((np.asarray(x, float) ** 2).mean() + 1e-60)
def line(n, what, got, want, tol, u=""):
    global bad; ok = abs(got - want) <= tol; bad += not ok; print("%-3s %-4s %-58s %9.4g  wanted %8.4g +-%.3g %s" % (n, "ok" if ok else "FAIL", what, got, want, tol, u))
def below(n, what, got, lim, u=""):
    global bad; ok = bool(got < lim); bad += not ok; print("%-3s %-4s %-58s %9.4g  wanted below %.4g %s" % (n, "ok" if ok else "FAIL", what, got, lim, u))
def say(n, what, ok, txt=""): global bad; bad += not ok; print("%-3s %-4s %s %s" % (n, "ok" if ok else "FAIL", what, txt))
def rows(n, what, F, got, want, tol, rel=False, u=""):
    for f, g, w in zip(F, got, want): line(n, "%s, %g Hz" % (what, f), g, w, abs(w) * tol if rel else tol, u)
def knobs(k, n): return np.full(n, k, np.float32) if np.isscalar(k) else f32(k)
def run(x, decay=.55, tone=.5, smooth=0, step=None, level=True, q=None):
    """the C machine; level False: the wet level constant taken out again, as in the documents"""
    x = f32(x); l, r = np.zeros_like(x), np.zeros_like(x); nb = len(x) // 128 + 1; D, T = knobs(decay, nb), knobs(tone, nb); own = q is None
    if own: q = L.w_new(D[0], T[0])
    L.w_run(q, P(x), P(l), P(r), len(x), P(D), P(T), smooth, PI(np.ascontiguousarray(step, np.int32)) if step is not None else None)
    if own: L.w_free(q)
    o = np.stack([l, r], 1).astype(float); return o if level else o / LEVEL
def imp(sec): x = np.zeros(int(FS * sec) // 128 * 128); x[0] = 1; return x
def drums(t):          # the test bar of emt156_sim.py
    y = 0 * t
    for k in range(4):
        u = t - .05 - .5 * k; p = u >= 0; y += p * .30 * np.sin(2 * np.pi * 71.6 * u) * np.exp(-np.maximum(u, 0) / .045); u = u - .25; p = u >= 0; y += p * .42 * (np.sin(2 * np.pi * 239 * u) + .5 * np.sin(2 * np.pi * 1830 * u)) * np.exp(-np.maximum(u, 0) / .012)
    for k in range(16): u = t - .05 - .125 * k; p = u >= 0; y += p * .10 * np.sin(2 * np.pi * 4000 * u) * np.exp(-np.maximum(u, 0) / .006)
    return y
BAR = drums(np.arange(2 * FS) / FS); rng = np.random.default_rng(1)
def pinknoise(sec): n = int(sec * FS); f = np.fft.rfftfreq(n, 1 / FS); X = np.exp(2j * np.pi * rng.random(len(f))) / np.sqrt(np.maximum(f, 20)) * (f >= 20) * (f < 20000); y = np.fft.irfft(X, n); return y / y.std() * .1
def kweight(x):        # ITU-R BS.1770
    K = np.tan(np.pi * 1681.974450955533 / FS); Q = .7071752369554196; V = 10 ** (3.999843853973347 / 20); B = V ** .4996667741545416; a = np.array([1 + K / Q + K * K, 2 * (K * K - 1), 1 - K / Q + K * K]); y = lfilter([V + B * K / Q + K * K, 2 * (K * K - V), V - B * K / Q + K * K], a, x, 0)
    K = np.tan(np.pi * 38.13547087602444 / FS); Q = .5003270373238773; return lfilter([1, -2, 1], [1, 2 * (K * K - 1) / (1 + K / Q + K * K), (1 - K / Q + K * K) / (1 + K / Q + K * K)], y, 0)
def raw(f, x, k):
    """the room or the sheet alone, no filters, no wet level"""
    x = f32(x); a, b = np.zeros_like(x), np.zeros_like(x); f.argtypes = [VP, FP, FP, FP, I]; q = L.w_new(k, .5); f(q, P(x), P(a), P(b), len(x)); L.w_free(q); return np.stack([a, b], 1).astype(float)
LEVEL = float([l for l in open(HERE + "/../../src/dsp/kd_%s.h" % KIND) if "_LEVEL" in l and "#define" in l][0].split()[2].rstrip("f"))
print("== %s, wet level constant %.4g (%.1f dB)" % (KIND, LEVEL, db(LEVEL))); below("", "bytes of state", L.w_size(), 262145)
near = lambda F, f: [int(np.argmin(abs(np.asarray(F) - q))) for q in f]
def at(nd, t): nd = np.array(nd, float); return nd[np.argmin(abs(nd[:, 0] - t)), 1]

# ======================= acceptance =======================
def plate():
    kT = lambda T: float(np.log(T / .92) / np.log(5.207)); B = lambda k, sec, F: E.bands(run(imp(sec), k, 0., level=False), np.array(F, float))
    F = [125, 500, 1000, 2000, 5000, 10000]; rows(1, "decay (s), knob 0", F, B(0., 2., F), [.77, .99, 1.13, 1.24, 1.15, .94], .06, True)
    F = [100, 200, 500, 1000, 2000, 5000, 10000]; h = run(imp(3.5), kT(1.93), 0., level=False); rows(2, "decay (s), T 1.93", F, E.bands(h, np.array(F, float)), [1.90, 1.78, 1.89, 2.07, 2.23, 1.98, 1.48], .06, True)
    h1 = run(imp(9.), 1., 0., level=False); rows(3, "decay (s), knob 1", F, E.bands(h1, np.array(F, float)), [10.2, 6.93, 4.75, 3.85, 3.25, 2.42, 1.57], .06, True)
    F = [125, 500, 2000, 8000]; rows(4, "decay (s), knob 0.55", F, B(.55, 5., F), [2.33, 2.21, 2.37, 1.69], .06, True); p = E.pink(h)
    for n, g, w in (("0.92", E.pink(run(imp(2.), 0., 0., level=False))[13], -5.0), ("1.93", p[13], -3.4), ("4.79", E.pink(h1)[13], -1.6)): line(5, "pink-noise gain at 1 kHz, T " + n, g, w, .7, "dB")
    F = [50, 100, 200, 500, 2000, 5000, 10000]; rows(6, "response re 1 kHz, T 1.93, Tone 0", F, (p - p[13])[near(E.F13, F)], [-9.2, -5.2, -2.0, -.9, -.1, -2.8, -7.7], 1.2, u="dB"); F = [50, 80, 125, 250, 500]
    for n, t, w in ((7, .5, [-11.8, -7.7, -4.7, -1.6, -.5]), (8, 1., [-23.4, -17.0, -12.0, -5.5, -2.0])): rows(n, "Tone %g minus Tone 0" % t, F, (E.pink(run(imp(3.5), kT(1.93), t, level=False)) - p)[near(E.F13, F)], w, .3, u="dB")
    x = f32(imp(.5)); a, b = np.zeros_like(x), np.zeros_like(x); L.w_disp.argtypes = [FP, FP, FP, I]; L.w_disp(P(x), P(a), P(b), len(x)); F = np.array([100, 500, 1000, 4000, 16000.]); k = np.arange(len(x)); z = np.exp(-2j * np.pi * np.outer(F, k) / FS)
    for n, s, y, w in ((9, "left", a, [13.76, 5.96, 4.30, 2.00, 1.36]), (10, "right", b, [19.42, 8.41, 6.03, 2.82, 1.90])): y = y.astype(float); rows(n, "group delay (ms), " + s, F, ((z @ (y * k)) / (z @ y)).real / 44.1, w, .01, True)
    h = raw(L.w_sheet, imp(3.), kT(1.93))                      # rows 11 to 13 of the document were read without the equaliser
    for t, w in ((10, .72), (24, 1.03), (40, .98), (100, 1.03)): line(11, "echo density at %d ms" % t, at(E.ned(h[:FS, 0]), t), w, .1)
    below(12, "spread of the tail spectrum, 1.6 to 6.4 kHz", E.lines(h[:, 0], .3, .8, 1600, 6400)[1], 6.3, "dB (5.6)"); below(13, "largest left-right correlation, octaves 500 Hz up", abs(E.corr(h, E.OCT[2:])).max(), .12)
    L.w_coef.argtypes = [F_, FP]; w = np.exp(-2j * np.pi * np.r_[0, np.geomspace(5, 22050, 400)] / FS); g = -99.
    for k in np.linspace(0, 1, 201): c = np.zeros((4, 16), np.float32); L.w_coef(k, P(c)); c = c.astype(float)[:, :, None]; g = max(g, db(4 * (c[0] + c[1] * w / (1 - .98585296 * w) + c[2] * w / (1 - .91797068 * w)) / (1 - c[3] * w)).max())
    below(14, "largest gain of any line, 201 knob positions", g, 0., "dB (-0.05)"); return E
def chamber():
    import chamber_sim as S
    kT = lambda T: float(np.log(T) / np.log(5)); h = sosfilt(butter(4, 120, "high", fs=FS), raw(L.w_room, imp(4.), kT(3.5)), 0)[:17640]
    for i, w in ((0, 452), (1, 481)): line(1, "first arrival, %s, in samples" % "LR"[i], int(np.argmax(abs(h[:, i]) > .02)), w, 1)
    for t, w in ((10, .11), (24, .43), (39, .62), (54, .80), (84, 1.01)): line(2, "echo density at %d ms" % t, at(E.ned(h[:, 0]), t), w, .1)
    e = h ** 2; line(3, "energy 100 to 350 ms over the first 21 ms", 10 * np.log10(e[4410:15435].sum() / e[:926].sum()), 6.8, .5, "dB"); c = E.cum(h[:, 0], sec=.39, F=np.array([1000, 4000.]))
    for n, i, j, w, tol, s in ((4, 0, 0, 19, 2, "2 % of the energy at 1 kHz"), (4, 1, 0, 34, 2, "10 % of the energy at 1 kHz"), (5, 3, 0, 113, 5, "50 % of the energy at 1 kHz"), (5, 3, 1, 82, 5, "50 % of the energy at 4 kHz")): line(n, s, c[i, j], w, tol, "ms")
    for lo, hi in ((400, 1600), (1600, 6400)): below(6, "tail spectrum spread, %d to %d Hz" % (lo, hi), E.lines(h[:, 0], .15, .39, lo, hi)[1], 6.3, "dB")
    below(7, "largest left-right correlation, octaves 250 Hz to 8 kHz", abs(E.corr(h, np.array([250, 500, 1000, 2000, 4000, 8000.]))).max(), .2); F = [125, 500, 2000, 4000, 8000, 10000]
    for n, T, w in ((8, 1., [1.05, 1.03, .99, .87, .74, .69]), (9, 3.5, [3.46, 3.44, 3.12, 2.49, 1.51, 1.28]), (10, 5., [4.94, 4.93, 4.24, 3.13, 1.73, 1.44])): rows(n, "decay (s), walls %g s" % T, F, E.bands(run(imp(2 * T + 1), kT(T), level=False), np.array(F, float)), w, .06, True)
    F = [50, 125, 250, 500, 1000, 2000, 4000, 8000]
    for n, t, w in ((11, 0., [-8.7, -2.2, -3.3, -3.4, -3.0, -3.8, -4.1, -6.9]), (12, .5, [-26.9, -10.2, -4.5, -3.5, -3.0, -3.8, -4.1, -6.9]), (13, 1., [-46.9, -29.4, -18.4, -8.2, -3.5, -3.8, -4.1, -6.9])): rows(n, "pink-noise response, Tone %g" % t, F, E.pink(run(imp(4.), kT(3.5), t, level=False))[near(E.F13, F)], w, 1., u="dB")
    line(14, "peak of the impulse response, default knobs", abs(run(imp(1.), level=False)).max(), .032, .0016); return S
def bx20():
    import bx20_sim as S
    A = 1e-3; go = lambda sec, k, t=.5: run(imp(sec) * A, k, t, level=False) / A           # small: the clip stays out of the way
    def bands(h, F): return [np.sqrt(np.prod([S.t60(S.third(h[:, i], f, FS), FS) for i in (0, 1)])) for f in F]
    h0, h1, hd = go(4., 0.), go(7., 1.), go(7., .55); F = [100, 200, 500, 1000, 2000, 4000, 6300]
    rows(1, "decay (s), knob 0", F, bands(h0, F), [2.22, 2.15, 1.99, 1.76, 1.83, 1.76, 1.66], .05, True); rows(2, "decay (s), knob 1", F, bands(h1, F), [5.60, 5.06, 4.36, 4.36, 3.82, 2.86, 2.09], .05, True); rows(3, "decay (s), knob 0.55", F[:6], bands(hd, F[:6]), [4.42, 3.93, 3.29, 3.35, 3.33, 2.71], .05, True)
    p0 = S.pink(h0, FS)
    # the document read row 4 off the impulse response at 22050 Hz, before step 9: an impulse at 44100 Hz arrives there halved, so the gain from input to output is 6 dB more (shown by `against`)
    for n, h, w in (("0", h0, -2.9), ("0.55", hd, -1.1), ("1", h1, -1.2)): g = S.pink(h, FS)[8:13].mean(); o = np.stack([S.halfband(h[:, i])[::2] for i in (0, 1)], 1); line(4, "pink-noise gain at 500 Hz, knob %s (input to output %+.1f)" % (n, g), S.pink(o)[8:13].mean(), w, .5, "dB")
    F = [63, 100, 200, 1000, 2000, 4000, 5000, 8000]; rows(5, "response re 500 Hz, knob 0", F, (p0 - p0[10])[near(S.F3, F)], [-7.1, -3.8, -1.5, -.3, .6, -2.1, -4.5, -14.2], 1., u="dB")
    F = [50, 100, 200, 500]; rows(6, "Tone 0 minus 0.5", F, (S.pink(go(4., 0., 0.), FS) - p0)[near(S.F3, F)], [9.5, 5.1, 2.4, .8], .3, u="dB"); F = [1000, 2000, 4000, 8000]; rows(7, "Tone 1 minus 0.5", F, (S.pink(go(4., 0., 1.), FS) - p0)[near(S.F3, F)], [.8, 2.1, 3.7, 4.2], .3, u="dB")
    L.w_front.argtypes = [F_, F_, FP, FP, I]
    def front(x, k=0.): x = f32(x); v = np.zeros(len(x) // 2, np.float32); L.w_front(k, .5, P(x), P(v), len(x)); return v.astype(float)
    v = front(imp(1.) * A) / A; F = np.array([50, 200, 500, 2000, 8000.]); g = db(2 * np.exp(-2j * np.pi * np.outer(F, np.arange(len(v))) / 22050) @ v)
    for f, a, w in zip(F, g, [-13.7, -7.0, -7.8, -12.9, -14.5]): line(8, "input stage alone, %g Hz" % f, a, w, 1. if f == 8000 else .2, "dB")
    L.w_m.restype = C.c_double; L.w_m.argtypes = [C.c_double]
    for R, w in ((25e3, 1.), (12e3, .507), (8e3, .124), (5e3, .0386), (0., .0147)): line(9, "m at R77 = %g" % R, L.w_m(R), w, .02 * w)
    nd = S.ned(h0[:, 0], FS)
    for t, w in ((10, .99), (20, .94), (40, 1.08), (100, .88)): line(10, "echo density at %d ms" % t, at(nd, t), w, .1)
    so = butter(2, [200, 500], "band", fs=FS); t = np.arange(len(h0)) / FS
    for i in (0, 1): e = np.sqrt(np.convolve(sosfilt(so, h0[:, i]) ** 2, np.ones(220) / 220, "same")); w = (t > .295) & (t < .325); bg = ((t > .2) & (t < .285)) | ((t > .335) & (t < .42)); below(11, "pulse at 0.30 s over the tail around it, " + "LR"[i], db(e[w].max() / np.sqrt((e[bg] ** 2).mean())), 4., "dB (%.1f)" % (.7, 2.4)[i])
    c = []
    for f in (250, 500, 1000, 2000, 4000): a, b = S.third(h0[:, 0], f, FS), S.third(h0[:, 1], f, FS); c.append(abs((a * b).sum()) / np.sqrt((a * a).sum() * (b * b).sum()))
    below(12, "largest left-right correlation, 250 Hz to 4 kHz", max(c), .12); y = h0[FS // 2:3 * FS // 2, 0] * np.hanning(FS); f = np.fft.rfftfreq(FS, 1 / FS); Q = abs(np.fft.rfft(y)) ** 2; k = (f >= 800) & (f < 3200); below(13, "tail 0.5 to 1.5 s, spread 800 to 3200 Hz", (10 * np.log10(Q[k] / np.convolve(Q, np.ones(61) / 61, "same")[k])).std(), 7., "dB (6.2)")
    s = np.sin(2 * np.pi * 200 * np.arange(2 * FS // 128 * 128) / FS)
    for a, w in ((.7, None), (1., -40), (1.4, -19)):
        X = abs(np.fft.rfft(front(a * s)[-11025:])); g = db(X[300] / X[100])
        if w: line(14, "200 Hz sine at %g: H3 at the clip node" % a, g, w, 2, "dB")
        else: below(14, "200 Hz sine at %g: H3 at the clip node" % a, g, -80, "dB (none)")
    for n, h, w in (("0", h0, .027), ("1", h1, .031)): line(15, "peak of the impulse response, knob " + n, abs(h).max(), w, .05 * w)
    q = L.w_new(0., .5); p, j = np.zeros(96, np.int32), np.zeros(96, np.int32); r = np.zeros(96, np.float32); g = np.zeros(1, np.float32)
    for i in (0, 1): L.w_dents(VP(q), i, PI(p), P(r), PI(j), P(g)); a, b = S.dents(S.SEEDS[i]); say("", "dents, %s: places, loss points" % "LR"[i], (p == a).all() and (np.argsort(np.where(j > 0, j, 99), kind="stable")[:10] == S.joints(a)).all() and abs(r - b).max() < 1e-6, "largest error of r %.1e, end factor %.6f" % (abs(r - b).max(), g[0]))
    L.w_free(q); return S

# ======================= against the prototype, and in use =======================
def against(S):
    x = 2 * BAR[:int((1. if KIND == "bx20" else 2.) * FS) // 128 * 128]; y = S.recipe(x, decay=.55, tone=.5); h = run(x, .55, .5, level=False); n = min(len(y), len(h)); below("A", "drums at default knobs, C less the numpy prototype", pw(h[:n] - y[:n]) - pw(y[:n]), -60 if KIND == "chamber" else -80, "dB of the wet signal")
    if KIND != "bx20": return
    e = S.recipe(imp(1.) * 1e-3, decay=0., tone=.5) * 1e3; o = S.recipe(imp(1.) * 1e-3, decay=0., tone=.5, half_out=True) * 1e3; c = run(imp(1.) * 1e-3, 0., .5, level=False) * 1e3      # which rate do rows 4 and 15 speak of
    print("       impulse, knob 0, first second: gain at 500 Hz / peak: prototype before step 9 (22050 Hz) %.1f dB %.4f, prototype's output %.1f dB %.4f, C %.1f dB %.4f" % (S.pink(o)[8:13].mean(), abs(o).max(), S.pink(e, FS)[8:13].mean(), abs(e).max(), S.pink(c, FS)[8:13].mean(), abs(c).max()))
def use():
    x = f32(1.5 * np.r_[BAR, BAR][:3 * FS // 128 * 128]); a = run(x); q = L.w_new(.55, .5); l, r = np.zeros_like(x), np.zeros_like(x); L.w_run(q, P(x), P(l), P(r), len(x), None, None, 0, PI(np.ascontiguousarray(rng.integers(1, 129, len(x)), np.int32))); b = np.stack([l, r], 1); below("B", "blocks of 1 to 128 samples against blocks of 128", pw(b - a) - pw(a), -100, "dB")
    k = c = 0
    while k >= 0: k = L.w_clear(q, k, 16384); c += 1
    say("C", "clear, %d pieces of 16 kB: then silence" % c, (run(np.zeros(FS), q=q) == 0).all()); L.w_free(q)
    # knobs under a tail: a 200 Hz tone, then its tail; what a click would put above 6 kHz
    n = 6 * FS // 128 * 128; nb = n // 128 + 1; t = np.arange(n) / FS; x = .3 * np.sin(2 * np.pi * 200 * t) * np.sin(np.pi / 2 * np.minimum(1, np.minimum(t, np.maximum(2 - t, 0)) / .2)) ** 2; hp = butter(4, 6000, "high", fs=FS); u = np.arange(nb) * 128 / FS; tri = lambda f: 1 - abs(1 - 2 * ((u * f) % 1)); sq = ((u * 5) % 1 < .5) * 1.
    fix = [run(x, k, w) for k in (0., .5, 1.) for w in (0., .5, 1.)]; ref = max(abs(y).max() for y in fix); print("       200 Hz tone, knobs still: peak %.3f, above 6 kHz %.0f dB of it" % (ref, db(max(abs(sosfilt(hp, y, 0)).max() for y in fix) / ref)))
    for nm, D, T, sm in (("Decay 0-1-0 twice a second", tri(2), .5, 1), ("Tone 0-1-0 twice a second", .55, tri(2), 1), ("both, 5 and 7 times a second", tri(5), tri(7), 1), ("both thrown 0 to 1 every 0.1 s", sq, sq, 1), ("the same, no smoother", sq, sq, 0)):
        y = run(x, knobs(D, nb), knobs(T, nb), sm); a, b = abs(y[int(2.3 * FS):4 * FS]).max(), abs(y[4 * FS:]).max(); below("D", nm + ": above 6 kHz", db(abs(sosfilt(hp, y, 0)).max() / ref), -60 if sm else -40, "dB of the tone"); say("", "  peak %.3f; the tail falls, %.4f then %.4f" % (abs(y).max(), a, b), abs(y).max() < 2 * ref and b < a)
    # silence and overload
    for kn in (.55, 1.):
        x = f32(np.r_[2 * BAR, np.zeros(30 * FS)]); nb = len(x) // 128; y = run(x, kn); q = L.w_new(kn, .5); b = np.zeros(nb); L.w_time(q, P(x), len(x), P(knobs(kn, nb)), P(knobs(.5, nb)), 1, PD(b)); L.w_free(q)
        below("E", "knob %g, 30 s of silence after a loud bar: what is left" % kn, db(abs(y[-FS:]).max()), -120, "dBFS"); m = FS // 128; below("", "  cost of the last second over the first", np.median(b[-m:]) / np.median(b[:m]), 1.2)
    y = run(10 * rng.uniform(-1, 1, 5 * FS), 1., 0.); z = run(10 * np.sign(np.sin(2 * np.pi * 60 * np.arange(5 * FS) / FS)), 1., 0.); say("F", "input at +20 dBFS, knob 1: peak %.1f (white noise), %.1f (60 Hz square)" % (abs(y).max(), abs(z).max()), np.isfinite(y).all() and np.isfinite(z).all() and max(abs(y).max(), abs(z).max()) < 100)
    x = f32(np.tile(BAR, 4)); g = run(x); x[5000] = np.nan; y = run(x); say("G", "one NaN at the input: heals itself", np.isfinite(y).all() and abs(pw(y[-FS:]) - pw(g[-FS:])) < .5, "last second %.1f dB, without it %.1f" % (pw(y[-FS:]), pw(g[-FS:])))
    # level
    lv = []; loud = lambda x, k=.55, w=.5: 10 * np.log10(np.mean([10 ** (pw(kweight(c)[4 * FS:]) / 10) for c in run(x, k, w).T])) - pw(kweight(x)[4 * FS:]); pk = pinknoise(8)
    for nm, x in (("pink noise at -20 dBFS", pk), ("drums, 4 bars", np.tile(BAR, 4)), ("white noise", .1 * rng.uniform(-1, 1, 8 * FS))):
        y = run(x)[4 * FS:]; print("       %s: left-right correlation %.2f, peak in %.2f out %.2f" % (nm, np.corrcoef(y.T)[0, 1], abs(x).max(), abs(y).max()))
        if nm[0] == "w": print("       %s: wet less dry %.1f dB (K-weighted)" % (nm, loud(x)))
        else: lv.append(loud(x)); line("H", "wet less dry, loudness (K-weighted), " + nm, lv[-1], 0, 2, "dB")
    print("       constant that puts the two on 0 dB: %.4f; pink noise at decay 0, 0.55, 1, then Tone 0, 1:" % (LEVEL * 10 ** (-np.mean(lv) / 20)), ["%.1f" % loud(pk, k, w) for k, w in ((0, .5), (.55, .5), (1, .5), (.55, 0), (.55, 1))], "dB")
    # cost
    x = f32(np.r_[BAR, BAR]); nb = len(x) // 128; b = np.zeros(nb); q = L.w_new(.55, .5); L.w_time(q, P(x), len(x), P(knobs(.55, nb)), P(knobs(.5, nb)), 25, PD(b)); s1 = b.mean() / 128, b.max() / 128
    m = f32(.5 + .4 * np.sin(np.arange(nb) * .1)); L.w_time(q, P(x), len(x), P(m), P(f32(m[::-1])), 25, PD(b)); L.w_free(q); print("       cost here: %.1f ns per sample, slowest block %.1f; both knobs moving %.1f, slowest block %.1f (best of 25 passes)" % (s1 + (b.mean() / 128, b.max() / 128)))
S = dict(plate=plate, chamber=chamber, bx20=bx20)[KIND](); against(S); use()
print("ALL OK" if not bad else "%d FAIL" % bad, "(%.0f s)" % (time.time() - T0))
