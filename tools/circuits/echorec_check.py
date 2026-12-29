"""echorec_check.py: the C Binson Echorec 2 (src/dsp/kd_echorec.h) against section 7 of docs/circuits/echorec.md and against echorec_sim.py.
bash tools/circuits/run.sh "echorec_check.py"      Author: Filliformes. MIT."""
import math, time
import numpy as np
import echorec_sim as R
from ep3_check import FS, Machine, line, finish, sine, harm, slots, pitch, drum, against, no_servo, common, db

KN = dict(seconds=.0744, feedback=0., heads=0, tone=1, wobble=0., glide=1, snap=0)      # head 1 at 71 rpm
VO, VI = .016/.0218, .016                                          # module wet -> volts at the output jack; module in -> volts at the input jack
H = .0744
NAMES = "1 2 3 4 1+2 2+3 3+4 1+3 2+4 1+2+3 2+3+4 all".split()


def main():
    t0 = time.time(); M = Machine("echorec", KN, "err", "w->e.speed")
    print("== section 7, small signal")
    g = lambda f, n=30870, **k: float(db(harm(M.run(sine(f, .0005/VI, n), **k), f)[0]*VO/.0005))
    line("1", "first echo, 1 kHz, dB", g(1000), 33.9, .5)
    for tag, fs, w, tol in (("2", (50, 100, 200, 500), (18.2, 28.6, 32.9, 34.5), .5), ("3", (2000, 5000, 8000, 10000), (33.6, 36.0, 36.3, 34.4), .7), ("4", (12000,), (26.8,), 1.), ("4", (15000,), (9.6,), 2.5)):
        for f, v in zip(fs, w): line(tag, "first echo, %d Hz, dB" % f, g(f), v, tol)
    for f, v in ((5000, 31.0), (10000, 24.2)): line("5", "tone 0, %d Hz, dB" % f, g(f, tone=0), v, .7)
    print("         tone 2, 200 / 1000 / 10000 Hz: %.1f / %.1f / %.1f dB (circuit 28.4 / 31.4 / 34.9)" % tuple(g(f, tone=2) for f in (200, 1000, 10000)))
    loop = lambda sw: slots(M, int(4*H*FS) - 3, 2, seconds=4*H, heads=3, feedback=sw)
    for tag, sw, w, tol in (("6", .85, (-2.2, -.3, -.3, -7.3), .8), ("7", .30, (-9.0, -7.2, -8.6, -16.7), 1.)):
        A, B = loop(sw)
        for f, v in zip((200, 1000, 5000, 10000), w): line(tag, "loop gain, swell %.2f, %d Hz, dB" % (sw, f), float(db(B(f)/A(f))), v, tol)
    A, B = loop(1e-6); line("8", "second echo at swell 0 in Repeat, 1 kHz, dB", float(db(B(1000)/A(1000))), -15., 1.)
    A, B = loop(0.); print("         feedback exactly 0 (Echo position): %.0f dB" % db(B(1000)/A(1000)))
    print("== loud sines")
    def loud(f, mv): h = harm(M.run(sine(f, mv*1e-3/VI, 30870)), f); return h[0]*VO*1e3, float(db(h[1]/h[0])), float(db(h[2]/h[0]))
    for tag, mv, a, tol, h2, h3, t2 in (("9", 2, 96.8, .3, -39.5, -46.1, 1.5), ("10", 8, 295., .5, -27.7, -24.3, 1.5), ("11", 16, 375., 1., -22.8, -17., 2.)):
        r = loud(980, mv); line(tag, "980 Hz %d mV: %.1f mV, dB from the circuit" % (mv, r[0]), float(db(r[0]/a)), 0, tol); line(tag, "  H2, dB", r[1], h2, t2); line(tag, "  H3, dB", r[2], h3, t2)
    for mv, a, h3 in ((2, 52.5, -34.2), (8, 155., -13.1), (16, 192., -6.6)): r = loud(100, mv); line("12", "100 Hz %d mV: %.1f mV, dB from the circuit" % (mv, r[0]), float(db(r[0]/a)), 0, .6); line("12", "  H3, dB", r[2], h3, 1.)
    for mv, a, h2 in ((2, 115., -30.3), (8, 248., -21.3), (16, 267., -19.5)): r = loud(4900, mv); line("13", "4.9 kHz %d mV: %.1f mV, dB from the circuit" % (mv, r[0]), float(db(r[0]/a)), 0, 1.1); line("13", "  H2, dB", r[1], h2, 3.)
    print("== heads, wobble, swell, motor")
    n = 441; bst = np.zeros(22050); bst[:n] = .1*np.sin(2*np.pi*1000*np.arange(n)/FS)*np.hanning(n); env = lambda y: np.convolve(y*y, np.hanning(n), "same"); e0 = np.argmax(env(bst)); lv = []
    for h in range(4): y = M.run(bst, seconds=H*(h + 1), heads=h); E = env(y); k = int(np.argmax(E)); lv.append(E[k]); line("14", "head %d, ms" % (h + 1), (k - e0)/FS*1e3, H*1e3*(h + 1), .5)
    line("14", "  largest level difference between heads, dB", float(db(max(lv)/min(lv))/2), 0, .3)
    y = M.run(bst, seconds=4*H, heads=11); E = env(y); k = [int(np.argmax(E[int((H*q - .03)*FS):int((H*q + .03)*FS)])) + int((H*q - .03)*FS) - e0 for q in (1, 2, 3, 4)]; print("         all four heads, last on 297.6 ms: echoes at %s ms, each %.1f dB under one head alone" % (" / ".join("%.1f" % (v/FS*1e3) for v in k), -db(E[k[0] + e0]/lv[0])/2))
    drumline = lambda L, w: L.w_poke(w)
    M3 = Machine("echorec", KN, "err", "w->e.speed", '#include "kd_echorec.h"\nvoid w_poke(void *w) { kd_echorec_t *e = w; e->line[1] = e->line[2] = e->line[3] = 0; }\n'); import ctypes; M3.L.w_poke.argtypes = [ctypes.c_void_p]
    n = 6*FS; t = np.arange(n)/FS
    for h, w in enumerate((.8, 1.5, 2.1, 2.6)):
        y = M3.run(sine(1000, .05, n), seconds=H*(h + 1), heads=h, wobble=1., poke=drumline); c = 1200*np.log2(pitch(y, 1000, 441)[FS:-FS]); tt = t[FS:-FS]; q = np.linalg.lstsq(np.c_[np.sin(2*np.pi*1.183*tt), np.cos(2*np.pi*1.183*tt), np.ones(len(tt))], c, rcond=None)[0]
        line("15", "drum line heard at head %d, cents peak" % (h + 1), float(np.hypot(q[0], q[1])), w, .1*w + .05)
    M.run(sine(1000, .05, 40*FS), seconds=4*H, heads=3, wobble=1.); print("         speed error, all lines: %.3f %% rms (document 0.076)" % (M.trk[:, 4].std()*100))
    x = np.zeros(6*FS); x[:44] = .5
    for sw, sg, w in ((.8, -1, -12), (1., 1, 5)):
        y = M.run(x, seconds=4*H, heads=3, feedback=sw); L = [np.sqrt(np.mean(y[int((4*H*j - .02)*FS):][:int(.27*FS)]**2)) for j in (1, 19)]; v = float(db(L[1]/L[0])); line("16", "swell %.1f: echo 19 re echo 1 %+.1f dB (model %+d), sign" % (sw, v, w), np.sign(v), sg, 0)
    n = int(2.*FS); nb = (n + 127)//128; tb = np.arange(nb)*128/FS; y = M.run(sine(1000, .05, n), seconds=np.where(tb < .8, 4*H, 8*H), heads=3); q = pitch(y, 1000, 221); law = lambda s: .5 + .5*math.exp(-s/.25)
    line("17", "speed 1 to 0.5: what is on the drum, 0.35 s later, pitch", float(q[int(1.15*FS)]), law(.35), .1*law(.35)); line("17", "  drum speed after 0.5 s: part of the way, %", float((1 - M.trk[int(1.3*FS/128), 5])/.5*100), 86, 8.6); line("17", "  drum speed at the end", float(M.trk[-1, 5]), .5, .005)
    k = {"seconds": 8*H, "heads": 3}; print("         extra loss at half speed, 2 / 5 kHz: %.1f / %.1f dB (section 5: -8 / -19)" % (g(2000, 52920, **k) - g(2000, heads=3, seconds=4*H), g(5000, 52920, **k) - g(5000, heads=3, seconds=4*H)))
    print("== C against numpy (float64)")
    def small(f): m = R.Drum(); y = np.array([m.tick(.0005/VI*math.sin(2*math.pi*f*j/FS), [50.0]) for j in range(17640)])*VI; return float(db(harm(y, f)[0]/.0005))
    print("     line 2 on echorec_sim.Drum itself, run sample by sample: 50 Hz %.2f, 100 Hz %.2f dB: under the circuit (18.2, 28.6) by its 30 Hz servo, which the filter table does not count." % (small(50), small(100)))
    R.REC[0] = no_servo(R.REC[0], 79.4, R.sh(183.4, 79.38)); print("     with the servo divided out of the bass corner, as in the C code: %.2f, %.2f dB. The model below has that too" % (small(50), small(100)))
    x = drum()
    for hd, sw in ((3, None), (3, .5), (11, .5), (3, 1.)):
        T = 4*H; m = R.Drum(); dl = [H*q*FS - 3 for q in ((1, 2, 3, 4) if hd == 11 else (hd + 1,))]; r = np.array([m.tick(float(v), dl, sw) for v in x])*.0218
        line("n", "  rms difference, dB", against("heads %s, swell %s" % (NAMES[hd], sw), M.run(x, seconds=T, heads=hd, feedback=sw or 0.), r), -60, under=True)
    common(M, dict(heads=3, feedback=.5, seconds=.3), (.3, .5, .12, 1.4, .3, .06, .4, .4), (.12, .2976, .8), 1.5)
    n = int(1.5*FS); nb = (n + 127)//128; x = sine(220, .25, n); r = max(np.abs(np.diff(M.run(x, seconds=.3, heads=h, feedback=.3), 2)).max() for h in (0, 3, 6, 11)); hh = np.random.default_rng(2).integers(0, 12, nb//30 + 1).repeat(30)[:nb]
    line("o1", "head switch thrown every 87 ms: second difference, x", float(np.abs(np.diff(M.run(x, seconds=.3, heads=hh, feedback=.3, glide=1)[FS//2:], 2)).max()/r), 4., under=True)
    r = max(np.abs(np.diff(M.run(x, tone=h), 2)).max() for h in (0, 1, 2)); line("o2", "tone switch thrown every 87 ms: second difference, x", float(np.abs(np.diff(M.run(x, tone=hh % 3), 2)).max()/r), 1.6, under=True)
    x = drum(); print("\ntime: %.1f ns per sample with one head, %.1f with four, %.1f at half speed (this container's CPU, not the Move's)" % tuple(M.ns(x, wobble=1., feedback=.35, **k) for k in (dict(heads=3, seconds=.3), dict(heads=11, seconds=.3), dict(heads=3, seconds=.6))))
    finish(t0)


if __name__ == "__main__": main()
