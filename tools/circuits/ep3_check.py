"""ep3_check.py: the C Echoplex EP-3 (src/dsp/kd_ep3.h) against section 7 of docs/circuits/ep3.md and against ep3_sim.py.
bash tools/circuits/run.sh "ep3_check.py"      Author: Filliformes. MIT.
The harness on top is shared with echorec_check.py and re201_check.py."""
import ctypes as C, math, os, subprocess, tempfile, time
import numpy as np
import ep3_sim as S

np.finfo(np.float64), np.finfo(np.float32)                         # before the C code sets flush-to-zero, or numpy warns
FS = 44100
RING = 196608
WRAP = r'''
#include "kd_@.h"
#include <stdlib.h>
#include <time.h>
typedef struct { kd_@_t e; float *ring; } W;
static void set(W *w, const float *p) { kd_@_set(&w->e, $); }
/* the ring is full of rubbish at init, on purpose */
W *w_new(int len) { W *w = malloc(sizeof *w); w->ring = malloc(len*sizeof(float)); for (int i = 0; i < len; i++) w->ring[i] = i & 1 ? .7f : -.9f; kd_@_init(&w->e, w->ring, len, 44100); return w; }
void w_free(W *w) { free(w->ring); free(w); }
int w_clear(W *w) { int p = 0, k = 0; do { p = kd_@_clear(&w->e, p); k++; } while (p >= 0); for (int i = 0; i < w->e.d.len + 3; i++) if (w->ring[i] != 0) return -1; return k; }
/* one row of parameters per block. trk: per block, read delay in samples of heads 0..3, speed error, speed */
void w_run(W *w, const float *x, float *wet, float *dry, int n, int block, const float *par, int np, int rows, double *trk) {
    for (int i = 0, b = 0; i < n; i += block, b++) { int m = n - i < block ? n - i : block; set(w, par + np*(b < rows ? b : rows - 1)); kd_@_process(&w->e, x + i, wet + i, dry + i, m);
        if (trk) { for (int h = 0; h < 4; h++) trk[6*b + h] = (double)w->e.d.count - w->e.d.h[h].r1; trk[6*b + 4] = w->e.ERR; trk[6*b + 5] = SPEED; } } }
double w_time(W *w, const float *x, int n, const float *par, int reps) { float a[128], b[128], sink = 0; struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
    for (int r = 0; r < reps; r++) for (int i = 0; i + 128 <= n; i += 128) { set(w, par); kd_@_process(&w->e, x + i, a, b, 128); sink += a[127]; }
    clock_gettime(CLOCK_MONOTONIC, &t1); volatile float s = sink; (void)s; return ((t1.tv_sec - t0.tv_sec)*1e9 + (t1.tv_nsec - t0.tv_nsec))/((double)reps*(n/128)*128); }
'''
FP, DP = C.POINTER(C.c_float), C.POINTER(C.c_double)


def P(a, t=FP): return a.ctypes.data_as(t)
def db(x): return 20*np.log10(np.maximum(np.abs(x), 1e-30))


class Machine:
    """name, the knobs of its set() in order with test defaults, C fields for the speed error and the speed"""
    def __init__(s, name, knobs, err, speed, extra=""):
        s.knobs = knobs; args = ", ".join("(int)p[%d]" % i if isinstance(v, int) else "p[%d]" % i for i, v in enumerate(knobs.values()))
        d = tempfile.mkdtemp(dir=tempfile.gettempdir()); src, so = os.path.join(d, "w.c"), os.path.join(d, "w.so")
        open(src, "w").write((extra + WRAP).replace("@", name).replace("$", args).replace("ERR", err).replace("SPEED", speed))
        inc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "dsp")
        subprocess.run(["gcc", "-O2", "-ffast-math", "-Wall", "-Wextra", "-shared", "-fPIC", "-std=gnu99", "-I", inc, "-o", so, src, "-lm"], check=True)
        s.L = L = C.CDLL(so); L.w_new.restype = C.c_void_p; L.w_new.argtypes = [C.c_int]; L.w_free.argtypes = L.w_clear.argtypes = [C.c_void_p]
        L.w_run.argtypes = [C.c_void_p, FP, FP, FP, C.c_int, C.c_int, FP, C.c_int, C.c_int, DP]; L.w_time.argtypes = [C.c_void_p, FP, C.c_int, FP, C.c_int]; L.w_time.restype = C.c_double

    def par(s, rows, kw):
        bad = set(kw) - set(s.knobs); assert not bad, bad
        a = np.zeros((rows, len(s.knobs)), np.float32)
        for i, (k, v) in enumerate(s.knobs.items()): a[:, i] = kw.get(k, v)
        return a

    def run(s, x, block=128, poke=None, **kw):
        """knobs: a number, or one value per block. poke(L, w): touch the fresh instance"""
        x = np.ascontiguousarray(x, np.float32); n = len(x); nb = (n + block - 1)//block; p = s.par(nb, kw); wet, dry, trk = np.zeros(n, np.float32), np.zeros(n, np.float32), np.zeros((nb, 6))
        w = s.L.w_new(RING)
        if poke: poke(s.L, w)
        s.L.w_run(w, P(x), P(wet), P(dry), n, block, P(p), p.shape[1], nb, P(trk, DP)); s.L.w_free(w)
        s.dry, s.trk = dry.astype(float), trk; return wet.astype(float)

    def ns(s, x, **kw): w = s.L.w_new(RING); x = np.ascontiguousarray(x, np.float32); t = min(s.L.w_time(w, P(x), len(x), P(s.par(1, kw)), 5) for _ in range(6)); s.L.w_free(w); return t


BAD = []


def line(tag, what, got, want, tol=None, under=False):
    ok = got < want if under else abs(got - want) <= tol + 1e-9
    if not ok: BAD.append(tag)
    print("%-3s %-4s %-52s %9.3f   wanted %s" % (tag, "ok" if ok else "FAIL", what, got, ("under %g" % want) if under else "%g +-%g" % (want, tol)), flush=True)


def finish(t0): print("\n%s   (%.1f s)" % ("ALL OK" if not BAD else "FAILED lines: " + " ".join(sorted(set(BAD))), time.time() - t0))


def sine(f, a, n): return a*np.sin(2*np.pi*f*np.arange(n)/FS)


def harm(y, f, n=8820, k=5):
    """peak amplitudes of harmonics 1..k over the last n samples (f a multiple of 5 Hz)"""
    y = y[-n:]; w = np.hanning(n + 1)[:n]; w = w/w.sum(); t = np.arange(n)
    return np.array([2*abs((y*w*np.exp(-2j*np.pi*f*h*t/FS)).sum()) if f*h < FS/2 else 0. for h in range(1, k + 1)])


def slots(M, D, k, a=1e-3, lead=20, **kw):
    """impulse response of echoes 1..k, D samples apart: one function gain(f) each"""
    x = np.zeros(D*(k + 1) + 200); x[64] = a; y = M.run(x, **kw)[64:]/a
    return [lambda f, h=y[D*i - lead:D*(i + 1) - lead]: abs(np.dot(h, np.exp(-2j*np.pi*f*np.arange(D)/FS))) for i in range(1, k + 1)]


def pitch(y, f0, smooth=441):
    """instantaneous frequency over f0"""
    n = len(y); Y = np.fft.fft(y); Y[n//2 + 1:] = 0; Y[:max(1, int(n*f0*.1/FS))] = 0; Y[int(n*min(f0*3.5, 20000)/FS):] = 0; ph = np.unwrap(np.angle(np.fft.ifft(Y)))
    return np.convolve(np.diff(ph, prepend=ph[0])*FS/2/np.pi/f0, np.ones(smooth)/smooth, "same")


def drum(level=.9):
    """1.3 s: kick with hat, kick, hat, quiet kick with hat, silence"""
    t = np.arange(11025)/FS; rng = np.random.default_rng(1); hat = np.diff(rng.standard_normal(11025), prepend=0)*np.exp(-t/.03); hat *= .7/np.abs(hat).max()
    k = .9*np.sin(2*np.pi*71.6*t + 2*np.exp(-t/.004))*np.exp(-t/.08)
    return np.r_[np.zeros(64), level*np.r_[k + hat, k, hat, .3*(k + hat), np.zeros(13000)]].astype(np.float32)


def against(name, c, r):
    """C against the numpy prototype"""
    d = c - r; print("     %-40s peak %.3f, largest difference %6.1f dB, rms %6.1f dB under the signal" % (name, np.abs(r).max(), db(np.abs(d).max()/np.abs(r).max()), db(math.sqrt(np.mean(d**2)/np.mean(r**2)))))
    return float(db(math.sqrt(np.mean(d**2)/np.mean(r**2))))


def no_servo(sec, f, other):
    """a prototype's section hp(f) x other, with the 30 Hz servo divided out: (s + 30)/(s + f) x other, gain kept"""
    k = sec[0]/S.mul(S.hp(f), other)[0]*S.tn(30.)/S.tn(f); q = S.mul(S.sh(30., f), other); return [k*v for v in q[:3]] + q[3:]


def d2(y): return float(np.abs(np.diff(y, 2)).max())


def d1(y): return float(np.abs(np.diff(y)).max())


def common(M, base, moves, machine_time, loud, one={}):
    """what every echo must do: base = knobs of a plain run, one = the knob for a single head, moves = Delay Time in seconds, one value every 0.8 s"""
    print("\nTime")
    b = np.zeros(int(4.6*FS)); n = 441; b[:n] = .2*np.sin(2*np.pi*1000*np.arange(n)/FS)*np.hanning(n); env = lambda y: np.convolve(y*y, np.hanning(n), "same")
    e0 = int(np.argmax(env(b))); worst = 0.
    for T in (.05, .125, .1875, .25, .375, .5, .75, 1., 1.5, 2., 3., 4.):          # from a silent start, and landing from another time
        for way in (0, 1):
            k = {**base, **one, "seconds": T, "feedback": 0.}; s = 0
            if way: s = 128*20; k["seconds"] = np.r_[np.full(20, .31), np.full(2000, T)][:(len(b) + s + 127)//128]; k["snap"] = 1
            y = M.run(np.r_[np.zeros(s), b], **k)[s:]; err = (int(np.argmax(env(y))) - e0)/FS - T; worst = max(worst, abs(err), key=abs)
    line("t1", "0.05 to 4 s, fresh or landed: worst error, ms", worst*1e3, 1., under=True)
    N = int(FS*.8)*len(moves); nb = (N + 127)//128; T = np.repeat(moves, int(FS*.8))[:N:128][:nb]; x = sine(220, .25, N)*np.minimum(1, np.arange(N)/8820)
    steady = lambda **k: max(d2(M.run(x, **{**base, "seconds": t, **k})[FS:]) for t in sorted(set(moves)))
    ref = max(d1(M.run(x, **{**base, "seconds": t, "feedback": 0.})[FS:]) for t in sorted(set(moves))); ring = steady()
    for tag, nm, k in (("t2", "machine's own glide", {}), ("t3", "quick glide", dict(glide=0)), ("t4", "landing at once (snap)", dict(snap=1))):
        y = M.run(x, **{**base, "seconds": T, "feedback": 0., **k}); q = 1 - np.diff(M.trk[:, :4], axis=0, prepend=M.trk[:1, :4])/128; q = np.where(M.trk[-1, :4] > 0, q, 0).max(1)
        if "snap" in k: q = np.ones(nb)
        q = np.maximum(1, np.maximum(q, np.maximum(np.roll(q, 1), np.roll(q, -1)))); e = np.r_[np.abs(np.diff(y)), 0]; e = np.array([e[128*i:128*i + 128].max() for i in range(nb)])
        line(tag, nm + ": step between samples / heard pitch, x steady", float((e/q)[180:].max()/ref), 1.6, under=True)      # a click is a step the pitch does not explain
        print("         highest pitch heard %.2f; with the echoes ringing (feedback %.2f), the largest 2nd difference is %.2f x a steady run" % (q.max(), base["feedback"], d2(M.run(x, **{**base, "seconds": T, **k})[FS//2:])/ring))
    fb = np.random.default_rng(5).choice((0., .6), nb//40 + 1).repeat(40)[:nb]; r = d2(M.run(x, **{**base, "feedback": fb}))/d2(M.run(x, **{**base, "feedback": .6})); line("t6", "feedback thrown between 0 and 0.6: second difference, x", r, 1.6, under=True)
    a, c = M.run(drum(), **base), M.run(drum(), block=37, **base); line("t5", "blocks of 37 against 128, difference, dB", float(db(np.abs(a - c).max()/np.abs(a).max())), -80, under=True)
    print("\nFeedback 1.0 for 20 s, one click then silence")
    for t in machine_time:
        x = np.zeros(20*FS); x[:44] = .5; y = M.run(x, **{**base, "seconds": t, "feedback": 1.}); z = y[-4*FS:]; Y = np.abs(np.fft.rfft(z*np.hanning(len(z))))**2; f = np.fft.rfftfreq(len(z), 1/FS)
        bands = [float(10*np.log10(Y[(f >= lo) & (f < hi)].sum()/Y.sum() + 1e-30)) for lo, hi in ((20, 100), (100, 300), (300, 1000), (1000, 3000), (3000, 8000), (8000, 20000))]
        print("     %.2f s: peak %.2f in 4 to 8 s, %.2f in the last 4; rms %.2f; mean %.4f; centre %5.0f Hz; 20-100-300-1k-3k-8k-20k Hz: %s dB" % (t, np.abs(y[4*FS:8*FS]).max(), np.abs(z).max(), z.std(), z.mean(), (Y*f).sum()/Y.sum(), " ".join("%.0f" % v for v in bands)))
        line("r1", "  peak, last 4 s", float(np.abs(z).max()), loud, under=True)
    print("\nRough treatment")
    rng = np.random.default_rng(3); n = 60*FS; nb = (n + 127)//128; k = {}
    for q, v in M.knobs.items(): k[q] = rng.uniform(0, 1, nb//8 + 1).repeat(8)[:nb]
    k["seconds"] = 10**rng.uniform(-2, .61, nb//64 + 1).repeat(64)[:nb]; k["snap"] = (rng.uniform(0, 1, nb) < .02)*1.; k["glide"] = (rng.uniform(0, 1, nb//100 + 1) < .5).repeat(100)[:nb]*1.
    for q, hi in (("heads", 12), ("tone", 3), ("preamp", 2), ("leak", 2), ("cancel", 1.02)):
        if q in k: k[q] = np.floor(rng.uniform(0, hi, nb//30 + 1)).repeat(30)[:nb]
    x = 10*np.clip(rng.standard_normal(n), -1, 1); x[n//2:] = 10*np.sign(np.sin(2*np.pi*55*np.arange(n - n//2)/FS)); y = M.run(x, **k)
    line("b1", "+20 dBFS, every knob moving, 60 s: wet peak", float(np.abs(y).max()) if np.isfinite(y).all() else 1e9, 3*loud, under=True)
    k["snap"] = 0.; M.run(x, **k); q = 1 - np.diff(M.trk[:, :4], axis=0)/128; line("b5", "no head ever reads backwards (slowest read speed, sign)", float(min(0., q[1:].min() + 1e-9) == 0.), 1, 0)
    x = np.r_[drum(), drum()]; x[5000] = np.nan; x[9000] = np.inf; x[13000] = -1e38; y = M.run(x, **base); line("b2", "NaN, infinity and 1e38 in the input: samples not finite", float((~np.isfinite(y)).sum()), .5, under=True)
    y = M.run(drum(), **{**base, **one, "seconds": .5}); line("b3", "rubbish in the ring at init: heard before the first echo", float(np.abs(y[:int(.49*FS)]).max()), 1e-4 if "hiss" not in M.knobs else 1e-2, under=True)
    got = []; M.run(np.zeros(128), poke=lambda L, w: got.append(L.w_clear(w)), **base); line("b4", "clear, pieces for the whole ring", got[0], 24, 0)


# ------------------------------------------------------------------------------------------------------------------ EP-3
KN = dict(seconds=.05, feedback=0., body=1., preamp=0, leak=0, wobble=0., glide=1, snap=0)
VO, VI = .22/.094, .22                                            # module wet -> volts at the output jack; module in -> volts at the input jack


def main():
    t0 = time.time(); M = Machine("ep3", KN, "speed", "w->e.x");
    fb = lambda sus: sus/.39 if sus <= .351 else .9 + (sus - .351)/6.49
    print("== section 7, small signal")
    g = lambda f, **k: float(db(harm(M.run(sine(f, .025, 30870), **k), f)[0]*VO/(.025*VI)))
    line("1", "first echo, 1 kHz, dB", g(1000), 21.3, .5)
    for tag, fs, w, tol in (("2", (50, 100, 200, 500), (12.9, 18.4, 20.8, 21.3), .5), ("3", (2000, 5000, 8000, 10000), (22.2, 24.3, 23.2, 21.7), .7), ("4", (12000, 15000), (20.1, 17.5), 1.)):
        for f, v in zip(fs, w): line(tag, "first echo, %d Hz, dB" % f, g(f), v, tol)
    D = 17640; T = (D + 3)/FS
    for tag, sus, w in (("5", .35, (-2.5, -.4, -.1, -1.4)), ("6", 1., (5.8, 9.1, 8.9, 8.6))):
        A, B = slots(M, D, 2, seconds=T, feedback=fb(sus), leak=1)
        for f, v in zip((200, 1000, 5000, 10000), w): line(tag, "loop gain, sustain %.2f, %d Hz, dB" % (sus, f), float(db(B(f)/A(f))), v, .7)
    A, B = slots(M, D, 2, seconds=T, leak=1); line("7", "second echo at sustain 0, 1 kHz, dB", float(db(B(1000)/A(1000))), -13.7, 1.)
    A, B = slots(M, D, 2, seconds=T, leak=0); print("     the same with leak = 0: %.0f dB" % db(B(1000)/A(1000)))
    print("== loud sines")
    def loud(f, v): h = harm(M.run(sine(f, v/VI, 30870)), f); return h[0]*VO, db(h[1]/h[0]), db(h[2]/h[0])
    for tag, v, a, tol, h2, h3, t3 in (("8", .0275, .313, .3, -50, -45.4, 1.5), ("9", .11, .944, .3, -45, -23.5, 1.5), ("10", .22, 1.111, .5, None, -16.7, 1.5)):
        r = loud(980, v); line(tag, "980 Hz %.4f V: %.3f V, dB from the circuit" % (v, r[0]), float(db(r[0]/a)), 0, tol)
        if h2: line(tag, "  H2, dB", float(r[1]), h2, under=True)
        else: line(tag, "  H2, dB", float(r[1]), -29.9, 2.)
        line(tag, "  H3, dB", float(r[2]), h3, t3)
    for v, a, h3 in ((.0275, .227, -45.6), (.11, .740, -22.4), (.22, .853, -15.6)): r = loud(100, v); line("11", "100 Hz %.4f V: %.3f V, dB from the circuit" % (v, r[0]), float(db(r[0]/a)), 0, .8); line("11", "  H3, dB", float(r[2]), h3, 3.)
    for v, a, h2 in ((.0275, .386, -41.8), (.11, .607, -22.7), (.22, .585, -16.9)):
        r = loud(4900, v); line("12", "4.9 kHz %.4f V: %.3f V, dB from the circuit" % (v, r[0]), float(db(r[0]/a)), 0, .8)
        if h2 > -30: line("12", "  H2, dB", float(r[1]), h2, 6.)
        else: print("         H2 %.1f dB (circuit %.1f; no tolerance under -30)" % (r[1], h2))
    print("== slider, runaway, aliasing, speed")
    n = int(2.2*FS); tb = np.arange((n + 127)//128)*128/FS; y = M.run(sine(1000, .1, n), seconds=.3 + .2*np.clip((tb - .8)/.4, 0, 1)); q = pitch(y, 1000, 221); t = np.arange(n)/FS
    line("13", "slider 300 to 500 ms in 0.4 s: lowest pitch ratio", float(q[(t > 1.) & (t < 1.9)].min()), .6667, .0034)
    k = np.argmax(M.trk[:, 0] > .3*FS); ons = t[np.argmax((t > 1.) & (np.convolve(np.diff(np.unwrap(np.angle(np.fft.ifft(np.where(np.arange(n) < n//2, np.fft.fft(y), 0)))), prepend=0), np.ones(45)/45, "same")*FS/2/np.pi < 990))]
    line("13", "  first heard after the move, ms", float((ons - .8)*1e3), 300, 5)
    r = d2(y[int(.9*FS):int(2.*FS)])/d2(y[int(.5*FS):int(.75*FS)]); line("13", "  largest second difference against the steady tone", r, 1.1, under=True)
    x = np.zeros(6*FS); x[:44] = .5; y = M.run(x, seconds=.3, feedback=1., leak=1); line("14", "runaway, sustain 1, 6 s: wet peak %.2f V, dB re 1.4 V" % (np.abs(y[-20000:]).max()*VO), float(db(np.abs(y[-20000:]).max()*VO/1.4)), 0, 1.5)
    for sus, sg in ((.30, -1), (.40, 1)):
        y = M.run(x, seconds=.3, feedback=fb(sus), leak=1); L = [np.sqrt(np.mean(y[int((.3*j - .02)*FS):int((.3*j + .25)*FS)]**2)) for j in (1, 18)]; v = float(db(L[1]/L[0])); line("15", "sustain %.2f: echo 18 re echo 1 %+.1f dB, sign" % (sus, v), np.sign(v), sg, 0)
    def alias(f0, a):
        N = 32768; k0 = round(f0*N/FS) | 1; Y = np.abs(np.fft.rfft(M.run(a*np.sin(2*np.pi*k0*np.arange(2*N)/N))[-N:]*np.blackman(N))); f = np.arange(len(Y)); m = np.ones(len(Y), bool); m[f*FS/N > 20000] = False; pk = Y[k0]
        for h in range(0, N//2//k0 + 1): m[max(0, h*k0 - 3):h*k0 + 4] = False
        return float(db(math.sqrt((Y[m]**2).sum())/pk))
    line("16", "4.2 kHz at -6 dBFS: inharmonic energy, dB", alias(4186, .5), -75, under=True)
    print("         also: 4.2 kHz at 0 dBFS %.0f, 7.9 kHz at -6 dBFS %.0f dB (document: -63, -47)" % (alias(4186, 1.), alias(7902, .5)))
    n = 40*FS; y = M.run(sine(1000, .1, n), seconds=.16, wobble=1.); line("17", "speed error, % rms", float(M.trk[:, 4].std()*100), .12, .03)
    q = pitch(y, 1000, 128)[FS:-FS]; print("         heard through 160 ms, after the comb: %.1f cents rms" % (1200*np.log2(q)).std())
    print("== options")
    ref = [g(f) for f in (200, 1000)]
    for r, w in ((.9, -4.7), (.5, -12.), (0., -16.)): line("o1", "body %.1f: 200 Hz against full, dB (1 kHz: %.1f)" % (r, g(1000, body=r) - ref[1]), g(200, body=r) - ref[0], w, .5)
    H = lambda f: float(db(harm((M.run(sine(f, .1, 30870), preamp=1), M.dry)[1], f)[0]/.1))
    for f, w in ((50, -1.2), (1000, -.3), (5000, -4.4), (10000, -10.8)): line("o2", "preamp, dry path %d Hz, dB" % f, H(f), w, .5)
    M.run(drum()); print("         preamp 0: dry is the input, largest difference %.1e" % np.abs(M.dry - drum()).max())
    print("== C against numpy (float64)")
    x = drum()
    def proto(f):
        m = S.Model(0); y = np.zeros(17640)
        for i in range(len(y)):
            v = .0055*math.sin(2*math.pi*f*i/FS)
            for z in m.a: v = z(v)
            m.play(m.record(v)); y[i] = m.wet
        return float(db(harm(y, f)[0]/.0055))
    print("     line 2 on ep3_sim.Model itself, run sample by sample: 50 Hz %.2f, 100 Hz %.2f dB: under the circuit (12.9, 18.4) by its 30 Hz servo, which the filter table does not count." % (proto(50), proto(100)))
    S.REC_A[0] = no_servo(S.REC_A[0], 63.3, S.sh(1473., 9181.)); S.REC_B[0] = no_servo(S.REC_B[0], 45.8, S.sh(3433., 18935.))
    print("     with the servo divided out of the bass corners, as in the C code: %.2f, %.2f dB. The model below has that too" % (proto(50), proto(100)))
    for T, sus in ((.12, .1), (.12, .35), (.25, 1.)):
        m = S.Model(); r = np.array([m.tick(float(v), round(T*FS), sus) for v in x])*.094; e = against("%.2f s, sustain %.2f" % (T, sus), M.run(x, seconds=(round(T*FS) + 3)/FS, feedback=fb(sus), leak=1), r)
        line("n", "  rms difference, dB", e, -60, under=True)
    common(M, dict(leak=1, feedback=.5, seconds=.3), (.3, .5, .12, 1.4, .3, .06, .4, .4), (.1, .3), 1.2)
    print("\ntime: %.1f ns per sample; echo running away %.1f; preamp on %.1f (this container's CPU, not the Move's)" % (M.ns(x, leak=1, wobble=1., feedback=.35, seconds=.3), M.ns(x, leak=1, wobble=1., feedback=1., seconds=.3), M.ns(x, leak=1, wobble=1., feedback=.35, preamp=1)))
    finish(t0)


if __name__ == "__main__": main()
