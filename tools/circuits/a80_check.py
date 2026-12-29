"""a80_check.py: the C tape stage (src/dsp/kd_tape.h) against section 9 of docs/circuits/a80.md and against a80_sim.py.
bash tools/circuits/run.sh "a80_check.py"      Author: Filliformes. MIT."""
import ctypes as C, math, os, subprocess, tempfile
import numpy as np
import a80_sim as S

WRAP = r'''
#include "kd_tape.h"
#include <stdlib.h>
#include <time.h>
void *w_new(void) { kd_a80_t *a = malloc(sizeof *a); kd_a80_init(a, 44100); return a; }
void w_free(void *a) { free(a); }
/* one knob value per block of 128 */
void w_run(kd_a80_t *a, float *x, int n, const float *k) { for (int i = 0, b = 0; i < n; i += 128, b++) { kd_a80_set(a, k[b], 0); kd_a80_process(a, x + i, n - i < 128 ? n - i : 128); } }
/* steps 6 and 7 bypassed: the core alone */
void w_core(float *x, int n, float knob) { kd_a80_t a; kd_a80_init(&a, 44100); kd_a80_set(&a, knob, 1); for (int i = 0; i < n; i++) x[i] = kd_tapecore_tick(&a.core, x[i], a.gi, a.go); }
void w_slow(float *x, int n, float gi, float k_e) { kd_tapecfg_t m = KD_TAPE_19_NAB; m.k_e = k_e; kd_tapecore_t c; kd_tapecore_init(&c, &m); for (int i = 0; i < n; i++) x[i] = kd_tapecore_tick(&c, x[i], gi, 1.0f / gi); }
double w_time(const float *in, int n, float knob, int reps) { kd_a80_t a; kd_a80_init(&a, 44100); kd_a80_set(&a, knob, 1); float buf[128], sink = 0; struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
    for (int r = 0; r < reps; r++) for (int i = 0; i + 128 <= n; i += 128) { memcpy(buf, in + i, sizeof buf); kd_a80_set(&a, knob, 0); kd_a80_process(&a, buf, 128); sink += buf[127]; }
    clock_gettime(CLOCK_MONOTONIC, &t1); volatile float s = sink; (void)s; return ((t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec)) / ((double)reps * (n / 128) * 128); }
'''
FS = 44100
tmp = tempfile.mkdtemp(dir=tempfile.gettempdir()); src, so = os.path.join(tmp, "w.c"), os.path.join(tmp, "w.so")
open(src, "w").write(WRAP)
inc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "dsp")
subprocess.run(["gcc", "-O2", "-ffast-math", "-Wall", "-shared", "-fPIC", "-std=gnu99", "-I", inc, "-o", so, src, "-lm"], check=True)
L = C.CDLL(so)
FP = C.POINTER(C.c_float)
L.w_new.restype = C.c_void_p; L.w_free.argtypes = [C.c_void_p]; L.w_run.argtypes = [C.c_void_p, FP, C.c_int, FP]
L.w_core.argtypes = [FP, C.c_int, C.c_float]; L.w_slow.argtypes = [FP, C.c_int, C.c_float, C.c_float]
L.w_time.argtypes = [FP, C.c_int, C.c_float, C.c_int]; L.w_time.restype = C.c_double
P = lambda a: a.ctypes.data_as(FP)


def full(x, knob):
    """the whole stage, settled on `knob`; knob may be one value per block"""
    y = np.array(x, np.float32); nb = (len(y) + 127)//128
    k = np.full(nb, knob, np.float32) if np.isscalar(knob) else np.array(knob, np.float32)
    a = L.w_new()
    z = np.zeros(128, np.float32); L.w_run(a, P(z), 128, P(k[:1]))          # silence: the pots reach their place
    L.w_run(a, P(y), len(y), P(k)); L.w_free(a)
    return y.astype(float)


def core(x, knob):
    y = np.array(x, np.float32); L.w_core(P(y), len(y), knob); return y.astype(float)


def db(x): return float(20*math.log10(abs(x) + 1e-30))


def tone(f, amp, knob, fn, win=8820, settle=8820):
    """spectrum (peak amplitudes) of `win` samples after `settle`; returns it and the bin of the tone"""
    k = round(f*win/FS); y = fn(amp*np.sin(2*np.pi*k*np.arange(settle + win)/win), knob)[settle:]
    return np.abs(np.fft.rfft(y))*2/win, k


bad = []


def line(tag, what, got, want, tol=None, under=False):
    ok = got < want if under else abs(got - want) <= tol + 1e-9
    if not ok: bad.append(tag)
    print("%-3s %-4s %-38s %9.3f   wanted %s" % (tag, "ok" if ok else "FAIL", what, got, ("under %g" % want) if under else "%g +-%g" % (want, tol)))


# 1, 1b: small signal with the bump
for tag, F, W in (("1", [20, 30, 40, 60, 80, 100, 200], [-2.5, 1.7, 1.8, 1.5, 1.0, .6, .1]), ("1b", [1000, 5000, 10000, 15000, 18000], [0, 0, 0, .1, -.1])):
    for f, w in zip(F, W):
        M, k = tone(f, 1e-3, .25, full); line(tag, "-60 dBFS %5d Hz, dB" % f, db(M[k]/1e-3), w, .1)

# 2 to 9: core alone, knob .75 = +18 dB
h2 = -999.


def level(f, Lv):
    global h2
    M, k = tone(f, 10**((Lv - 18)/20), .75, core)
    if 2*k < len(M): h2 = max(h2, db(M[2*k]/M[k]))
    return db(M[k]) + 18, lambda j: db(M[j*k]/M[k])


IN = [0, 6, 12, 18]
R1 = [level(1000, a) for a in IN]
for a, r, w in zip(IN, R1, [-.03, 5.87, 11.43, 15.02]): line("2", "1 kHz in %+d: out dB" % a, r[0], w, .1)
for a, r, w in zip(IN, R1, [-59.8, -47.3, -33.4, -18.0]): line("3", "1 kHz in %+d: H3 dB" % a, r[1](3), w, .5)
for a, r, w in zip(IN[1:], R1[1:], [-86, -63.8, -53.3]): line("4", "1 kHz in %+d: H5 dB" % a, r[1](5), w, 1.5)
for a, w in zip(IN, [-59.1, -46.6, -32.8, -17.4]): line("5", "100 Hz in %+d: H3 dB" % a, level(100, a)[1](3), w, .5)
R5 = [level(5000, a) for a in IN]
for a, r, w in zip(IN, R5, [-.09, 5.74, 10.86, 12.96]): line("6", "5 kHz in %+d: out dB" % a, r[0], w, .15)
for a, r, w in zip(IN, R5, [-59.8, -46.9, -32.2, -19.4]): line("6b", "5 kHz in %+d: H3 dB" % a, r[1](3), w, .7)
for tag, f, W, tol in (("7", 10000, [-.10, 5.46, 9.02, 9.67], .15), ("8", 16000, [-.24, 4.75, 6.60, 6.91], .2)):
    for a, w in zip(IN, W): line(tag, "%d Hz in %+d: out dB" % (f, a), level(f, a)[0], w, tol)
for f in (100, 1000, 5000):                                       # also the other knob settings
    for kn in (0, .25, .5, 1.):
        M, k = tone(f, 1., kn, core); h2 = max(h2, db(M[2*k]/M[k]))
line("9", "worst H2 seen, all levels, dB", h2, -100, under=True)


# 10, 11: aliasing
def alias(f, amp, knob):
    M, k = tone(f, amp, knob, core, 4410, 4410); M = M/M[k]; M[0] = 0
    for j in range(1, int(FS/2/f) + 1): M[max(0, k*j - 1):k*j + 2] = 0
    return db(M.max()), db(math.sqrt((M**2).sum()))


for kn, w in ((.25, -90), (.5, -85)):
    a, s = alias(9000, 1., kn); line("10", "9 kHz 0 dBFS k %.2f: worst alias dB" % kn, a, w, under=True); print("             (sum of all aliases %.1f dB)" % s)
a, s = alias(3000, 1., 1.); line("11", "3 kHz 0 dBFS k 1: worst alias dB", a, -81, 3); print("             (sum of all aliases %.1f dB)" % s)

# 12: impulse
x = np.r_[np.zeros(10), 1e-3, np.zeros(200)]
line("12", "impulse peak delay, samples", float(np.argmax(np.abs(core(x, .25))) - 10), 3, 0)

# 13, 14: the kick of section 8
t = np.arange(22050)/FS
kick = np.r_[np.zeros(64), .9*np.sin(2*np.pi*71.6*t + 2*np.exp(-t/.004))*np.exp(-t/.08)]
y = full(kick, 1.)
line("13", "kick k 1: peak dB", db(np.abs(y).max()/np.abs(kick).max()), -4.3, .2)
line("13", "kick k 1: rms dB", db(math.sqrt(np.mean(y[:8820]**2)/np.mean(kick[:8820]**2))), -2.3, .2)
line("14", "kick k 1: |mean of the tail| x 1e4", abs(np.mean(y[-4410:]))*1e4, 1, under=True)

# 15: knob 0 to 1 in 1 s on a -40 dBFS 1 kHz sine
s0, s1 = 8820, 8820 + FS
n = s1 + 8820; x = .01*np.sin(2*np.pi*1000*np.arange(n)/FS)
knobs = np.clip((np.arange((n + 127)//128)*128 + 128 - s0)/FS, 0, 1)
y = full(x, knobs)


def amp(i):                                                      # ten periods = 441 samples
    ph = np.exp(-2j*np.pi*1000*np.arange(i, i + 441)/FS); return abs(np.dot(y[i:i + 441], ph))*2/441


ref = amp(s0 - 441*4)
err = max((db(amp(i)/ref) for i in range(s0 - 441, n - 441, 147)), key=abs)
line("15", "knob sweep: worst level change dB", err, 0, .05)
w = 2*np.pi*1000/FS
res = y[2:] - 2*math.cos(w)*y[1:-1] + y[:-2]                     # a steady 1 kHz sine cancels: what is left is a click
line("15", "knob sweep: largest click, dB re tone", db(np.abs(res[s0 - 441:]).max()/ref), -80, under=True)

# C against the numpy reference
rng = np.random.default_rng(1); t = np.arange(11025)/FS
hat = np.diff(rng.standard_normal(11025), prepend=0)*np.exp(-t/.03); hat *= .7/np.abs(hat).max()
k1 = .9*np.sin(2*np.pi*71.6*t + 2*np.exp(-t/.004))*np.exp(-t/.08)
drum = np.r_[np.zeros(64), k1 + hat, k1, hat, .3*(k1 + hat)].astype(np.float32)
print("\nC against numpy (float64), drum-like signal of %.1f s, whole stage:" % (len(drum)/FS))
for kn in (0, .25, .75, 1.):
    r = S.tape(drum, kn); d = full(drum, kn) - r
    print("   knob %.2f: largest difference %.1e (%.1f dB re peak), rms %.1f dB re rms" % (kn, np.abs(d).max(), db(np.abs(d).max()/np.abs(r).max()), db(math.sqrt(np.mean(d**2)/np.mean(r**2)))))

# the slow set (not in section 9): does self-erasure take treble off, as 1/sqrt(1 + 2 k_e env) says?
o = []
for ke in (0., .024):
    z = (10**(-6/20)*np.sin(2*np.pi*12500*np.arange(8820)/FS)).astype(np.float32); L.w_slow(P(z), len(z), float(.125418*.9865*10**(18/20)), ke)
    o.append(math.sqrt(np.mean(z[4410:].astype(float)**2)))
print("19 cm/s set, 12.5 kHz at +12 dB: self-erasure changes the level by %.1f dB" % db(o[1]/o[0]))

d32 = np.ascontiguousarray(drum)
for kn in (.25, 1.):
    print("time, knob %.2f: %.1f ns per sample (this container's CPU, not the Move's)" % (kn, L.w_time(P(d32), len(d32), kn, 40)))
print("\n%s" % ("ALL OK" if not bad else "FAILED lines: " + " ".join(sorted(set(bad)))))
