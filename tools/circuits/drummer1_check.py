"""drummer1_check.py: the C engine (src/dsp/kd_drummer1.h) against the full circuit simulation.   sh run.sh "drummer1_check.py op" ... """
import sys, os, ctypes as C, math, time, numpy as np
from csim import crossings
FP = C.POINTER(C.c_float); L = C.CDLL(os.environ["KD_SO"]); L.kd_new.restype = C.c_void_p; L.kd_time.restype = C.c_double
for f, a in dict(kd_new=[C.c_double], kd_free=[C.c_void_p], kd_levels=[C.c_void_p, FP], kd_tune=[C.c_void_p, C.c_int, C.c_float, C.c_float], kd_hit=[C.c_void_p, C.c_int, C.c_float], kd_run=[C.c_void_p, FP, C.c_int],
                 kd_tone=[C.c_int, C.c_double, C.c_float, C.c_float, FP, FP, C.c_int], kd_op=[C.c_int, C.c_float, FP], kd_amp=[FP, FP, C.c_int], kd_noise_only=[FP, C.c_int], kd_time=[C.c_int, C.c_int], kd_gate_op=[C.c_int, C.c_int, FP], kd_bell_run=[FP, FP, FP, FP, C.c_int], kd_gate_run=[C.c_int, FP, FP, FP, C.c_int]).items(): getattr(L, f).argtypes = a
P = lambda a: a.ctypes.data_as(FP); NAMES = ["bass", "conga", "tom1", "tom2", "claves", "snare"]; FS = 44100
def cyc(t, y, n=8):
    z = crossings(t, y); o = []
    for a, b in zip(z[:-1], z[1:]): w = (t >= a) & (t < b); o.append((1000 * a, 1 / (b - a), y[w].max(), y[w].min()))
    return o[:n]
def op():
    r = np.zeros(5, np.float32)
    for i, n in enumerate(NAMES): ok = L.kd_op(i, 1.0, P(r)); print("%-7s build %d  Ic %.3f mA  Vbe %.4f  Vbc %.3f  K %.3f V  caps %d" % (n, ok, *r))
    print("struct %d bytes; x86 us per block: 1 voice %.1f, 9 voices %.1f, 16 voices %.1f" % (L.kd_size(), *(L.kd_time(k, 400) for k in (1, 9, 16))))
def tone(i):          # the circuit in fine steps: at 1/176400 the trapezoidal rule upsets the monostable
    from drummer1_voices_sim import full, TAU, V
    n = int(.25 * FS); o, k = np.zeros(n, np.float32), np.zeros(n, np.float32); L.kd_tone(i, 1.0, 1.0, 1.0, P(o), P(k), n); t = np.arange(n) / FS; name = NAMES[i]
    from drummer1_voices_sim import TRIM; trim = TRIM[name]; c, st = full(name, trim); t0 = c.t; T, y = c.run(.12, 1 / 705600, ["o" if V[name]["co"] else "C", "K", "c2"], trap=False); T = T - t0; r = y[:, 0] - y[-400:, 0].mean()
    s = T[y[:, 2] < 1.0][-1] if name != "snare" else 2.2e-4
    print("%s: strike node peak  C %.3f  circuit %.3f V" % (name, k.max(), y[:, 1].max())); a = cyc(t, o); b = [q for q in cyc(T - s, r, 40) if q[0] > -.05][:8]
    print("  C       " + " ".join("%5.1f:%.1f(%.3f/%.3f)" % q for q in a)); print("  circuit " + " ".join("%5.1f:%.1f(%.3f/%.3f)" % q for q in b))
def amp():
    for mv in (2, 30, 60, 120, 240):
        t = np.arange(8820) / FS; u = (1e-3 * mv * np.sin(2 * np.pi * 1000 * t)).astype(np.float32); o = np.zeros_like(u); L.kd_amp(P(u), P(o), len(u)); w = o[4410:].astype(float); q = t[4410:]
        H = [abs(np.sum((w - w.mean()) * np.exp(-2j * np.pi * 1000 * m * q)) * 2 / len(w)) for m in range(1, 5)]; print("bus %3d mV: out %.2f V (gain %.1f)  H2 %.1f H3 %.1f H4 %.1f dB" % (mv, H[0], H[0] / mv * 1e3, *[20 * math.log10(h / H[0] + 1e-9) for h in H[1:]]))
def voices():
    n = np.zeros(FS, np.float32); L.kd_noise_only(P(n), FS); print("noise at the trimmer %.3f V rms" % n.std())
    for i in range(16):
        d = L.kd_new(44100.0); o = np.zeros(128 * 700, np.float32); L.kd_hit(d, i, 1.0); L.kd_run(d, P(o), 700); L.kd_free(d); e = np.array([abs(o[j:j + 220]).max() for j in range(0, len(o) - 220, 220)]); p = e.max()
        if not p > 0: print('voice', i, 'silent or bad', p); continue
        at = lambda q: (np.where(e > p * 10 ** (-q / 20))[0][-1] + 1) * 220 / FS * 1000; w = o[:8192] * np.hanning(8192); S = np.abs(np.fft.rfft(w)) ** 2; F = np.fft.rfftfreq(8192, 1 / FS); k = S.argmax()
        print("voice %2d peak %.3f  at %.0f ms  -20 dB %.0f ms  -40 dB %.0f ms  -60 dB %.0f ms  strongest %.0f Hz  centroid %.0f Hz  bad %d" % (i, p, e.argmax() * 5, at(20), at(40), at(60), F[k], (F * S).sum() / S.sum(), int(not np.isfinite(o).all())))
def gate(g, amp=.5):
    from drummer1_voices_sim import gate as ref, noise_source
    nm = ["snare_n", "short", "long"][g]; r = np.zeros(6, np.float32)
    for on in (1, 0): L.kd_gate_op(g, on, P(r)); print("%s %s: build %d Ic %.4f mA Vbe %.3f Vbc %.3f E %.2f V" % (nm, "on " if on else "off", *r[:5]))
    secs = [.25, .15, .6][g]; h = 1 / 352800; hf = 352800; t, y = ref(nm, max(amp, 1e-6), secs, h); n = int(secs * FS); nz = noise_source(max(amp, 1e-6), secs + .01, 1 / FS).astype(np.float32)[:n]; o, e = np.zeros(n, np.float32), np.zeros(n, np.float32); L.kd_gate_run(g, P(nz), P(o), P(e), n)
    q = lambda x, f: " ".join("%6.3f" % x[int(a * f):int(b * f)].std() for a, b in zip(ed[:-1], ed[1:])); ed = np.array([0, .005, .01, .02, .04, .07, .1, .15, .2, .3, .45, .6]); ed = ed[ed <= secs]
    lo = t[y[:, 0] < 1.0]; print("  monostable %.2f to %.2f ms" % (1e3 * lo[0], 1e3 * lo[-1])); print("  window ms  " + " ".join("%6.0f" % (1000 * a) for a in ed[1:])); print("  C       V  " + q(o, FS)); print("  circuit V  " + q(y[:, 4], hf)); print("  C       E  " + " ".join("%6.2f" % e[int(a * FS) - 1] for a in ed[1:])); print("  circuit E  " + " ".join("%6.2f" % y[int(a * hf) - 1, 1] for a in ed[1:]))
def bell():
    n = int(.25 * FS); o, e, b, a = [np.zeros(n, np.float32) for _ in range(4)]; L.kd_bell_run(P(o), P(e), P(b), P(a), n); t = np.arange(n) / FS
    print("oscillator 1: %.2f to %.2f V, %.0f Hz" % (a[4000:].min(), a[4000:].max(), 1 / np.diff(crossings(t[4000:], a[4000:].astype(float))).mean()))
    print("ms: emitter V, highest Vbe, output rms mV"); print("  " + "  ".join("%d:%.2f/%.3f/%.1f" % (1e3 * (k / FS - .05), e[k:k + 220].mean(), b[k:k + 220].max(), 1e3 * o[k:k + 220].std()) for k in range(1500, n - 220, 441)))
def kit():
    """the module's default level knobs: peak and loudness (K-weighting left out: rms of the loudest 50 ms above 300 Hz and in all)"""
    lv = np.array([.85, .65, .70, .70, .55, .80, .60, .55], np.float32); nm = NAMES + ["short", "long", "bell", "bass2", "tom3", "conga2", "claves2", "snare2", "midcym", "bell2"]
    for i in range(16):
        d = L.kd_new(44100.0); L.kd_levels(d, P(lv)); o = np.zeros(128 * 260, np.float32); L.kd_hit(d, i, 1.0); L.kd_run(d, P(o), 260); L.kd_free(d); S = np.fft.rfft(o); F = np.fft.rfftfreq(len(o), 1 / FS); S[F < 300] = 0; h = np.fft.irfft(S); r = lambda x: max(x[j:j + 2205].std() for j in range(0, 20000, 441))
        print("%-8s peak %6.1f dBFS   50 ms rms %6.1f   above 300 Hz %6.1f" % (nm[i], *[20 * math.log10(v + 1e-9) for v in (abs(o).max(), r(o), r(h))]))
def cost():
    r = np.zeros(11, np.float32); L.kd_profile.argtypes = [FP]; L.kd_profile(P(r))
    print("x86 us, fastest run: retune by drift %.1f, by All Decay (bass) %.1f, trigger %.2f | block: idle %.1f, tone %.1f, long cymbal %.1f, claves %.1f, cow bell %.1f, snare %.1f, all nine %.1f, nine hit and retuned %.1f" % tuple(r))
def colour():
    n = np.zeros(FS * 4, np.float32); L.kd_noise_only(P(n), len(n)); S = np.abs(np.fft.rfft(n)) ** 2; F = np.fft.rfftfreq(len(n), 1 / FS); d = lambda a, b: S[(F >= a) & (F < b)].mean(); r = d(2400, 4800)
    hp = lambda f: 1 / (1 + (2400 / f) ** 2) / (1 + (2300 / f) ** 2); w = lambda a, b: np.mean([hp(f) for f in np.linspace(a, b, 60)])
    print("noise %.3f V rms, crest %.1f, kurtosis %.2f (plain noise: 0); density against 2.4 to 4.8 kHz, dB, wanted in brackets:" % (n.std(), abs(n).max() / n.std(), ((n / n.std()) ** 4).mean() - 3), "  ".join("%d-%d %.1f (%.1f)" % (a, b, 10 * math.log10(d(a, b) / r), 10 * math.log10(w(a, b) / w(2400, 4800))) for a, b in ((300, 600), (600, 1200), (1200, 2400), (9600, 18000))))
def prof():
    from drummer1_voices_sim import tau_of
    import cProfile, pstats; q = cProfile.Profile(); q.enable(); tau_of("conga", .83); tau_of("conga", .95); q.disable(); pstats.Stats(q).sort_stats("tottime").print_stats(6)
def ring():
    """All Decay: ring of every tuned voice against 1, 3.2, 10, 32, 100 times the machine's; and none may sing, also 60 cents off"""
    L.kd_growth.argtypes = [C.c_int, C.c_double, C.c_float, C.c_double]; L.kd_growth.restype = C.c_double; L.kd_tau0.argtypes = [C.c_int]; L.kd_tau0.restype = C.c_double; bad = 0
    for v in (0, 1, 2, 3, 4, 5, 9, 10, 11, 12, 13):
        t0 = L.kd_tau0(v); r = []
        for m in (1, 3.2, 10, 32, 100): g = L.kd_growth(v, 1.0, m, min(.5, 1.5 * t0 * m)); r.append(-8.686 / g / t0 / m if g < 0 else float("inf"))
        w = max(L.kd_growth(v, 2 ** (c / 1200), 100, .8) for c in (-60, 0, 60)); ok = all(.8 < x < 1.25 for x in r) and w < 0; bad += not ok
        print("voice %2d: ring at 1 %.1f ms; measured / wanted at 1, 3.2, 10, 32, 100 times: %s; worst growth %.1f dB/s %s" % (v, 1e3 * t0, " ".join("%.2f" % x for x in r), w, "ok" if ok else "WRONG"))
    print("ring: %s" % ("ALL OK" if not bad else "FAULT"))
if __name__ == "__main__": a = sys.argv[1:]; {"op": op, "tone": lambda: tone(int(a[1])), "amp": amp, "voices": voices, "ring": ring, "bell": bell, "kit": kit, "colour": colour, "cost": cost, "gate": lambda: gate(int(a[1]), float(a[2]) if len(a) > 2 else .5), "prof": prof}[a[0]]()
