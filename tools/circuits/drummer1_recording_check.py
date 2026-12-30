"""drummer1_recording_check.py: the drum board against numbers measured on a recorded Drummer One (machine 1 of docs/circuits/drummer1-recordings.md).
    bash tools/circuits/run.sh "drummer1_recording_check.py"
The rhythms are played as in the recording, the same steps are cut, the same measurements made. The recording itself is not here."""
import sys, numpy as np
FS = 44100; STEP = 7056
R = ["Waltz", "Tango", "Polka", "Paso Doble", "Swing", "Slow", "Beguine", "Cha-Cha", "Rumba", "Samba", "Mambo", "Bossa-Nova", "Rock", "Slow Rock", "Shake", "R & Blues"]
TONE = {"bass": ("Polka", (1, 9), 63, .3), "conga": ("Rumba", (9, 12), 95, .3), "tom1": ("Mambo", (7,), 209, .15), "tom2": ("Samba", (5,), 279, .15), "claves": ("Mambo", (5,), 2140, .012), "snare": ("Rock", (4, 12), 295, .1)}
FADE = {"short": ("R & Blues", (3,), .31), "short again": ("Bossa-Nova", (2, 3, 6, 10, 15), .15), "long": ("Slow", (9,), .6), "snare hiss": ("Paso Doble", (4, 8, 12), .15)}
LEVEL = {"bass": ("Polka", (1, 9), 30, 400), "conga": ("Rumba", (9, 12), 50, 500), "tom1": ("Mambo", (7,), 120, 900), "tom2": ("Samba", (5,), 150, 1100), "claves": ("Mambo", (5,), 1500, 3200), "snare": ("Rock", (4, 12), 150, 800),
         "snare hiss": ("Rock", (4, 12), 5000, 15000), "short": ("R & Blues", (3,), 5000, 15000), "long": ("Slow", (9,), 5000, 15000), "bell": ("Cha-Cha", (5,), 500, 4500)}
T = (5, 10, 20, 30, 40, 60, 80, 100, 130, 160, 200, 260, 320, 400, 480)
# measured on the machine: pitch Hz, ring ms; fade in dB against the loudest at T ms; level against the bass drum; noise: kurtosis, 2 to 3.5 kHz and 10 to 14.5 kHz against 6 to 9 kHz
M_TONE = {'bass': [61.3, 9.52], 'conga': [95.8, 20.53], 'tom1': [211.9, 7.21], 'tom2': [279.9, 8.94], 'claves': [2158.4, 1.81], 'snare': [297.2, 10.79]}
M_FADE = {'short': [-2.3, -0.5, -0.9, -4.8, -10.2, -19.0, -25.7, -31.5, -39.3, -46.5, -53.9, -57.6, None, None, None], 'short again': [-1.8, -0.7, -0.2, -3.6, -8.1, -16.7, -23.7, -29.7, None, None, None, None, None, None, None], 'long': [-4.0, -0.6, -2.0, -0.4, -1.1, -0.8, -1.5, -2.7, -6.2, -8.1, -11.0, -14.0, -16.3, -20.7, -24.8], 'snare hiss': [-3.2, -0.6, -0.1, -1.5, -2.5, -6.1, -9.8, -13.9, None, None, None, None, None, None, None]}
M_LEVEL = {'bass': 0.0, 'conga': -1.7, 'tom1': -3.1, 'tom2': -5.0, 'claves': -20.9, 'snare': 1.6, 'snare hiss': -11.0, 'short': -10.3, 'long': -10.7, 'bell': -16.8}
M_NOISE = {'short': [1.9, -16.4, 3.2], 'long': [0.0, -17.3, 3.2], 'snare': [0.3, -5.0, 1.4]}

def band(x, a, b):
    n = len(x); m = 1 << int(np.ceil(np.log2(n + 8192))); X = np.fft.rfft(x, m); F = np.fft.rfftfreq(m, 1 / FS); g = 1 / np.sqrt(1 + (a / np.maximum(F, 1e-3)) ** 8) / np.sqrt(1 + (F / b) ** 8); return np.fft.irfft(X * g, m)[:n]
def tone(h, f0):                                             # pitch and ring of the averaged hit, by its complex envelope
    a = band(h.mean(0), .45 * f0, 2.2 * f0); n = len(a); X = np.fft.fft(a); X[n // 2 + 1:] = 0; X[1:n // 2] *= 2; z = np.fft.ifft(X); e = np.abs(z); p = int(e[:int(.03 * FS) + 882].argmax()); L = 20 * np.log10(e / e[p] + 1e-9)
    i = p + int(np.argmax(L[p:] < -3)); j = p + int(np.argmax(np.r_[L[p:], -99] < -18)); t = np.arange(i, j) / FS; ph = np.unwrap(np.angle(z))[i:j]; w = e[i:j]; return np.polyfit(t, ph, 1, w=w)[0] / 2 / np.pi, -8686 / np.polyfit(t, L[i:j], 1)[0]
def fade(h):                                                 # from the moment the hiss passes -12 dB
    w = np.hanning(265); w /= w.sum(); e = 10 * np.log10(np.mean([np.convolve(band(v, 5000, 15000) ** 2, w, "same") for v in h], 0) + 1e-14); e -= e[:int(.12 * FS)].max(); on = int(np.argmax(e > -12)); return [round(float(e[on + int(t * FS / 1e3)]), 1) if on + int(t * FS / 1e3) < len(e) - 400 else None for t in T]
def level(h, a, b): w = np.ones(441) / 441; return float(np.median([10 * np.log10(np.convolve(band(v, a, b) ** 2, w, "same")[600:int(.15 * FS)].max()) for v in h]))
def noise(h):
    k = []; P = 0
    for v in h: y = band(v, 3500, 15500)[882 + 661:882 + 2205]; y = y / y.std(); k.append((y ** 4).mean()); P = P + np.abs(np.fft.rfft(v[882 + 661:882 + 2205] * np.hanning(1544), 4096)) ** 2
    F = np.fft.rfftfreq(4096, 1 / FS); g = lambda a, b: 10 * np.log10(P[(F > a) & (F < b)].mean()); return [round(float(v), 1) for v in (np.mean(k) - 3, g(2000, 3500) - g(6000, 9000), g(10000, 14500) - g(6000, 9000))]
def measure(cut):                                            # cut(rhythm, steps, seconds) = array of hits, each starting 20 ms before its step
    l = {n: level(cut(r, s, .17), a, b) for n, (r, s, a, b) in LEVEL.items()}
    return ({n: [round(float(v), d) for v, d in zip(tone(cut(r, s, max(.06, secs)), f0), (1, 2))] for n, (r, s, f0, secs) in TONE.items()}, {n: fade(cut(r, s, secs)) for n, (r, s, secs) in FADE.items()},
            {n: round(v - l["bass"], 1) for n, v in l.items()}, {n: noise(cut(*FADE[k][:2], .1)) for n, k in (("short", "short again"), ("long", "long"), ("snare", "snare hiss"))})

def module():
    import ctypes as C, os
    L = C.CDLL(os.environ["KD_SO"]); FP = C.POINTER(C.c_float); L.kd_rhythm.argtypes = [C.c_int, C.c_int, C.c_int, FP, FP]; lv = np.array([.85, .65, .70, .70, .55, .80, .60, .55], np.float32); W = {}
    for r in range(16): o = np.zeros(STEP * 16 * 10, np.float32); L.kd_rhythm(r, 160, STEP, lv.ctypes.data_as(FP), o.ctypes.data_as(FP)); W[R[r]] = o.astype(float)
    return lambda r, st, secs: np.array([W[r][k * STEP - 882:k * STEP - 882 + int(secs * FS)] for k in range(16, 150) if k % 16 + 1 in st])

if __name__ == "__main__":
    tn, fd, lv, nz = measure(module()); bad = 0
    def say(name, got, want, ok): global bad; bad += not ok; print("%-22s module %-34s machine %-34s %s" % (name, got, want, "ok" if ok else "WRONG"))
    for n in M_TONE: (f, t), (g, u) = tn[n], M_TONE[n]; say(n, "%.1f Hz, ring %.1f ms" % (f, t), "%.1f Hz, ring %.1f ms" % (g, u), abs(f / g - 1) < .04 and .7 < t / u < 1.4)
    for n in M_LEVEL: say(n + " level", "%+.1f dB" % lv[n], "%+.1f dB" % M_LEVEL[n], abs(lv[n] - M_LEVEL[n]) < 1.0)
    for n in M_FADE:
        d = [a - b for a, b in zip(fd[n], M_FADE[n]) if a is not None and b is not None and b > -40]; say(n + " fade", "off by %.1f dB rms" % np.sqrt(np.mean(np.square(d))), "minus: " + " ".join("%+.0f" % v for v in d), np.sqrt(np.mean(np.square(d))) < 3.0)
    for n in M_NOISE: a, b = nz[n], M_NOISE[n]; say(n + " noise", "kurtosis %+.1f, slopes %+.0f %+.0f" % tuple(a), "%+.1f, %+.0f %+.0f" % tuple(b), abs(a[0] - b[0]) < .8 and abs(a[1] - b[1]) < 5 and abs(a[2] - b[2]) < 3)
    print("the recorded machine: %s" % ("ALL OK" if not bad else "%d FAULTS" % bad))
