"""re201_check.py: the C Roland RE-201 (src/dsp/kd_re201.h) against section 7 of docs/circuits/re201.md and against re201_sim.py.
bash tools/circuits/run.sh "re201_check.py"      Author: Filliformes. MIT."""
import math, time
import numpy as np
import re201_sim as S
from ep3_check import FS, Machine, line, finish, sine, harm, pitch, drum, against, common, db

KN = dict(seconds=.243, feedback=0., heads=1, bass=.5, treble=.5, cancel=0, hiss=0., wobble=0., glide=1, snap=0)     # head 3 alone
D3 = .0680


def main():
    t0 = time.time(); M = Machine("re201", KN, "err", "w->e.v")
    print("== section 7: one repeat, -40 dBFS")
    def one(f, T, fb=.35):                                          # impulse response of the first repeat alone
        x = np.zeros(int((2*T - .005)*FS) + 64); x[64] = 1e-3; y = M.run(x, seconds=T, feedback=fb)[64:]/1e-3; return float(db(abs(np.dot(y, np.exp(-2j*np.pi*f*np.arange(len(y))/FS)))))
    for tag, T, fs, w, hi in (("1", D3/.28, (50, 100, 200, 500), (-12.2, -4.5, -.85, .15), None), ("2", D3/.28, (1000, 2000, 3000, 5000, 7000, 10000), (-.45, -1.3, -2.4, -5.7, -9.8, -16.6), 10000),
                              ("3", D3/.386, (100, 1000, 3000, 5000, 10000), (-4.4, .2, -.6, -2.65, -11.2), 10000), ("4", D3/.14, (100, 1000, 3000, 5000), (-4.9, -2.8, -8.8, -16.4), 5000)):
        for f, v in zip(fs, w): line(tag, "%.0f ms, %d Hz, dB" % (T*1e3, f), one(f, T), v, (.6 if tag == "4" else 1.) if f == hi else .3)
    print("== loud sines, head 1 at 82.5 ms, feedback 0")
    def loud(f, a): h = harm(M.run(sine(f, a, 30870), seconds=.0825, heads=3), f); return float(db(h[0])), float(db(h[1]/h[0])), float(db(h[2]/h[0]))
    for a, l, h3, h2 in ((.25, -12.3, -49.1, -70), (.5, -6.7, -37.8, -64), (1., -2.1, -27.9, -57), (2., .7, -20.7, -36)):
        r = loud(1000, a); line("5", "1 kHz, input %.2f, dBFS" % a, r[0], l, .3); line("6", "  H3, dB", r[2], h3, 1.); line("7", "  H2, dB", r[1], h2, 1. if a == 2 else 3.)
    for a, l, h3 in ((.25, -17., -40.6), (1., -6.6, -19.)): r = loud(100, a); line("8", "100 Hz, input %.2f, dBFS" % a, r[0], l, .3); line("8", "  H3, dB", r[2], h3, 1.)
    for a, l, h2 in ((.5, -11., -60), (1., -7.85, -46.5), (2., -6.7, -26.2)): r = loud(4000, a); line("9", "4 kHz, input %.2f, dBFS" % a, r[0], l, .5); line("10", "  H2, dB", r[1], h2, 2.)
    print("== repeats, heads, runaway, noise")
    x = np.zeros(int(1.4*FS)); x[:2205] = sine(1000, .25, 2205); D = int(.243*FS)
    for tag, fb, w, tol in (("11", .35, (-6., -11.9, -17.8), .4), ("12", .5, (None, None, -10.3), .5), ("12", .7, (None, None, -3.1), .5)):
        y = M.run(x, feedback=fb); e = [y[D*k:D*k + 2600].std() for k in range(1, 5)]
        for k, v in enumerate(w):
            if v is not None: line(tag, "feedback %.2f, repeat %d against 1, dB" % (fb, k + 2), float(db(e[k + 1]/e[0])), v, tol)
    x = np.zeros(int(.6*FS) + 64); x[64] = .01; y = M.run(x, heads=0)[64:]
    for h, w in enumerate((82.6, 162.4, 243.1)):
        o = M.run(x, heads=3 - h, seconds=.243*S.HEADS[h]/D3)[64:]; i = int((w/1e3 - .03)*FS); q = y[i:i + int(.06*FS)]
        line("13", "impulse, head %d of three, ms" % (h + 1), (i + int(np.argmax(np.abs(q))))/FS*1e3, w, .2); line("13", "  against that head alone, dB", float(db(np.dot(y, o)/np.dot(o, o))), -9.55, .2)
    for tag, h, w in (("14", 1, .67), ("15", 0, .50)):
        y = M.run(np.zeros(16*FS), feedback=1., heads=h, hiss=1.); z = y[11*FS:12*FS]; line(tag, "runaway from noise, 12 s, %.2f rms: dB re %.2f" % (z.std(), w), float(db(z.std()/w)), 0, 1.)
        if h: line(tag, "  peak %.2f: dB re 1.21" % np.abs(z).max(), float(db(np.abs(z).max()/1.21)), 0, 1.); f = S.spectrum_peak(z); line(tag, "  strongest line, Hz", float(f), 650, 350)
    x = np.zeros(int(30*FS)); x[:4410] = sine(500, 1., 4410)
    y = M.run(x, feedback=.7); L = lambda k: y[int(.243*k*FS):int(.243*(k + 1)*FS)].std(); line("16", "loud burst, feedback 0.70, repeat 25 re 1 %+.1f dB: decays" % db(L(25)/L(1)), float(db(L(25)/L(1))), -12, 4)
    y = M.run(x, feedback=.9); line("16", "  0.90: %s rms after 5, 10, 15, 20 s; end, dB re 0.55" % " ".join("%.2f" % y[int(k*FS):int((k + 1)*FS)].std() for k in (5, 10, 15, 20)), float(db(y[-FS:].std()/.55)), 0, 1.)
    y = M.run(np.zeros(4*FS), hiss=1.)[FS:]; Y = np.fft.rfft(y*np.hanning(len(y))); q = np.fft.rfftfreq(len(y), 1/FS); an = math.sqrt(2*np.sum(np.abs(Y*S.a_weight(q))**2)/np.sum(np.hanning(len(y))**2)/len(y)); line("17", "tape noise under 0 VU, dB(A)", float(db(an/(.5/math.sqrt(2)))), -59.7, 1.)
    print("== motor and wobble")
    nb = 9*FS//128; tb = np.arange(nb)*128/FS
    for a, b, w, c in ((.176, .487, 3.78, -172), (.487, .176, 2.14, 543)):
        M.run(np.zeros(nb*128), seconds=np.where(tb < 1, a, b)); d = M.trk[:, 2]/FS; k0 = np.argmax(tb >= 1); k = np.argmax(np.abs(d - a) > .86*abs(b - a)); cents = 1200*np.log2(1 - np.diff(d)*FS/128); cm = cents[np.argmax(np.abs(cents))]
        line("18", "%d to %d ms: 86 %% after, s" % (a*1e3, b*1e3), (k - k0 + 1)*128/FS, w, .03*w); line("18", "  largest pitch bend, cents", float(cm), c, 10)
    y = M.run(sine(1000, .05, 90*FS), wobble=1.); d = M.trk[:, 2][500:]/FS; c = 1200*np.log2(1 - np.diff(d)*FS/128); line("19", "wobble at 243 ms, cents rms", float(c.std()), 6.7, 1.); line("19", "  99 % peak, cents", float(np.percentile(np.abs(c), 99)), 17, 2.6)
    h = 1200*np.log2(pitch(y, 1000, 441)[2*FS:-FS]); print("         the same heard on a 1 kHz tone: %.1f cents rms" % h.std())
    rng = np.random.default_rng(4); T = 10**rng.uniform(-2, .61, 40).repeat(nb//40 + 1)[:nb]
    for g in (1, 0):
        M.run(np.zeros(nb*128), seconds=T, glide=g); st = 1 - np.diff(M.trk[:, 2])/128; print("         any jump of Delay Time, glide %d: read speed %.2f to %.2f (document, glide 1: 0.35 to 2.5)" % (g, st.min(), st.max())); line("20", "  always positive (slowest over 0.1, 1 = yes)", float(st.min() > .1), 1, 0)
    print("== options")
    ref = [one(f, .243) for f in (50, 100, 200, 500, 1000, 2000, 5000, 10000)]
    def tone(**k): x = np.zeros(int(.481*FS) + 64); x[64] = 1e-3; y = M.run(x, feedback=.35, **k)[64:]/1e-3; return [float(db(abs(np.dot(y, np.exp(-2j*np.pi*f*np.arange(len(y))/FS)))) - r) for f, r in zip((50, 100, 200, 500, 1000, 2000, 5000, 10000), ref)]
    for nm, k, w in (("bass 1", dict(bass=1.), (16.2, 12.4, 7., 1.7, .2, 0, 0, 0)), ("bass 0.75", dict(bass=.75), (5.5, 2.7, .2, -.6, -.3, 0, 0, 0)), ("treble 1", dict(treble=1.), (.2, .5, .8, 1.3, 2.7, 5.7, 11.3, 14.5)), ("treble 0.75", dict(treble=.75), (.1, .3, .4, .9, 1.7, 2.6, 3.2, 3.3))):
        g = tone(**k); i = int(np.argmax(np.abs(np.subtract(g, w)))); line("o1", nm + ", largest error against section 8, dB (at %d Hz)" % (50, 100, 200, 500, 1000, 2000, 5000, 10000)[i], g[i] - w[i], 0, 1.2)
    b, c = tone(bass=0.), tone(treble=0.); print("         bass 0 at 100 Hz %.1f, treble 0 at 5 kHz %.1f dB (service notes -11.8, -11.4)" % (b[1], c[6]))
    n = 6*FS; nb = (n + 127)//128; tb = np.arange(nb)*128/FS; x = sine(330, .25, n); y = M.run(x, feedback=.5, cancel=1.*((tb > 2) & (tb < 4))); seg = lambda a, b: y[int(a*FS):int(b*FS)]
    line("o2", "echo cancel: level 60 ms after the switch and on", float(np.abs(seg(2.08, 4.)).max()), 1e-3, under=True); line("o2", "  back 0.8 s after the release, dB re before", float(db(seg(4.8, 6).std()/seg(1.5, 2).std())), 0, 1.)
    print("         largest second difference while it stops and starts, against the steady tone: %.2f x" % (np.abs(np.diff(seg(1.95, 4.4), 2)).max()/np.abs(np.diff(seg(1., 1.9), 2)).max()))
    print("== C against numpy (float64)")
    x = drum(); M2 = Machine("re201", KN, "err", "w->e.v", "#define KD_RE201_LAT (-1.0)\n")
    for T, hd, fb in ((.243, (2,), 0.), (.243, (0, 1, 2), .35), (.176, (2,), .6), (.6, (0, 1, 2), .5), (.12, (0, 1, 2), 1.)):
        r = S.Recipe(T=T, x=fb, heads=hd, glide=False); r = np.array(r.process([float(v) for v in x]))
        # M2: every head 3 samples further. The prototype counts from the sample before, and does not take the 2 samples of the half-bands off
        line("n", "  rms difference, dB", against("%.0f ms, %d head(s), feedback %.2f" % (T*1e3, len(hd), fb), M2.run(x, seconds=T, heads=0 if len(hd) == 3 else 1, feedback=fb), r), -60, under=True)
    common(M, dict(heads=0, feedback=.35, seconds=.3), (.3, .5, .12, 1.4, .3, .06, .4, .4), (.1, .243, 1.), 2., dict(heads=1))
    print("\ntime: %.1f ns per sample with three heads, %.1f with one, %.1f with Bass and Treble (this container's CPU, not the Move's)" % tuple(M.ns(x, wobble=1., hiss=1., feedback=.35, **k) for k in (dict(heads=0), dict(heads=1), dict(heads=0, bass=.7, treble=.6))))
    finish(t0)


if __name__ == "__main__": main()
