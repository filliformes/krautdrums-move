#!/usr/bin/env python3
"""chamber_sim.py: a live echo chamber (loudspeaker, hard room of 2,000 cubic feet, two microphones) as numbers. Filliformes, MIT. Doc: docs/circuits/chamber.md.
  python chamber_sim.py         image-source room against the recipe (about 30 s)
  python chamber_sim.py tables  every constant that the C code needs
Uses the network, the line filters and the measurements of emt140_sim.py (same folder). numpy + scipy."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emt140_sim import FS, db, fdn, schroeder, delay, bands, t60, cum, ned, pink, corr, lines, imp, F13, sosfilt, butter, lfilter, freqz
ROOM = np.array([5.5, 4.1, 2.7]); V = ROOM.prod(); S = 2 * (ROOM[0] * ROOM[1] + ROOM[0] * ROOM[2] + ROOM[1] * ROOM[2]); C = 343.0
SRC = np.array([.55, .50, .90]); MIC = np.array([[3.9, 1.45, 1.4], [3.2, 3.05, 1.6]])          # loudspeaker in a corner, microphones off centre
AIR10 = 0.09                                                  # dB/m at 10 kHz: damp cellar; with 3.5 s walls it gives the published 1.25 s at 10 kHz
air = lambda f: AIR10 * (np.asarray(f, float) / 10000) ** 1.8
T_of = lambda f, Tw: 60 / (60 / Tw + air(f) * C)
# ---- the room as image sources ----
def images(mic, rmax):
    n = np.ceil(rmax / (2 * ROOM)).astype(int) + 1; X, Y, Z = np.meshgrid(*[np.arange(-k, k + 1) for k in n], indexing="ij"); o = []
    for q in range(8):
        p = np.array([q & 1, q >> 1 & 1, q >> 2]); pos = np.stack([(1 - 2 * p[i]) * SRC[i] + 2 * G * ROOM[i] for i, G in enumerate((X, Y, Z))], -1).reshape(-1, 3); r = np.sqrt(((pos - mic) ** 2).sum(1))
        k = r < rmax; o.append(np.stack([r, (abs(2 * X - p[0]) + abs(2 * Y - p[1]) + abs(2 * Z - p[2])).ravel()], 1)[k])
    a = np.concatenate(o); return a[np.argsort(a[:, 0], kind="stable")]
def room(Tw, dur=.4):
    """walls 2 % out of parallel (random length error after three bounces), air loss in slices of 23 ms, direct sound -4.4 dB (loudspeaker turned to the corner)"""
    al = .161 * V / (S * Tw); N = int(dur * FS); H = []; B = 1024; f = np.fft.rfftfreq(4 * B, 1 / FS)
    for i in (0, 1):
        im = images(MIC[i], dur * C); im[:, 0] *= 1 + .02 * np.random.default_rng(i + 1).normal(size=len(im)) * np.minimum(1, im[:, 1] / 3); g = np.sqrt(1 - al) ** im[:, 1] / im[:, 0]; g[0] *= .6
        t = im[:, 0] / C * FS; k = t.astype(int); m = k < N; h = np.zeros(N + B); np.add.at(h, k[m], (g * (1 - t + k))[m]); np.add.at(h, k[m] + 1, (g * (t - k))[m]); o = np.zeros(N + 5 * B)
        for b in range(0, N, B): x = np.zeros(4 * B); x[B:2 * B] = h[b:b + B]; y = np.fft.irfft(np.fft.rfft(x) * 10 ** (-air(f) * (b + B / 2) / FS * C / 20)); o[b:b + 4 * B] += y
        H.append(o[B:B + N])
    return np.array(H).T
# ---- the recipe ----
NER = 24; DL = 450; DIF = ((149, .6), (331, .6), (523, .6)); GL = 1.60
TAP = np.array([[41, 263, 402, 577, 131, 713, 611, 97, 521, 35, 794, 310, 452, 223, 178, 692], [331, 129, 65, 502, 677, 456, 90, 214, 757, 385, 138, 583, 613, 289, 741, 47]])
SG = np.array([[1, -1, 1, 1, -1, 1, -1, -1, 1, 1, -1, 1, -1, -1, 1, -1], [1, 1, -1, 1, 1, -1, -1, 1, -1, 1, 1, -1, -1, 1, -1, -1.]])
def early():
    """24 arrivals per microphone: delay in samples, gain 1/r x 0.985 per bounce"""
    o = []
    for i in (0, 1): im = images(MIC[i], 12.0)[:NER]; g = .985 ** im[:, 1] / im[:, 0]; g[0] *= .6; o.append((np.round(im[:, 0] / C * FS).astype(int), g))
    return o
ER = early()
def knob(decay): return 1.0 * 5.0 ** decay                    # wall part of the decay, 1 to 5 s
def loss(Tw): return [-60 / Tw, 0.0, 0.0, -AIR10 * C]         # line_filter of emt140_sim: flat walls, air as the one-pole
def rbj(kind, f, Q=.70710678):
    w = 2 * np.pi * f / FS; c, a = np.cos(w), np.sin(w) / 2 / Q; b = [(1 - c) / 2, 1 - c, (1 - c) / 2] if kind == "lp" else [(1 + c) / 2, -(1 + c), (1 + c) / 2]; return np.array(b) / (1 + a), np.array([1 + a, -2 * c, 1 - a]) / (1 + a)
def send(tone): return rbj("hp", 60 * 10 ** tone), rbj("lp", 10000.0)     # 60 Hz (the loudspeaker alone) to 600 Hz (the chamber filter of EMI), 10 kHz
KOUT = 0.1105
def recipe(x, decay=.5, tone=.5, Tw=None, eq=True, parts=False):
    if eq:
        for b, a in send(tone): x = lfilter(b, a, x)          # 1 send filter
        x = np.where(np.abs(x) < 1e-30, 0, x)                 # no denormals (the C code: flush to zero)
    e = np.zeros((len(x), 2))
    for i in (0, 1):
        for d, g in zip(*ER[i]): e[d:, i] += g * x[:len(x) - d]                                         # 2 early reflections
    w = fdn(schroeder(delay(x, DL), DIF), loss(knob(decay) if Tw is None else Tw), TAP=TAP, SG=SG)      # 3 late field
    return (e, w) if parts else (e + GL * w) * (KOUT if eq else 1)
def tables():
    for i in (0, 1): print("microphone %d: delays" % (i + 1), ER[i][0].tolist()); print("  gains", np.round(ER[i][1], 4).tolist())
    l = pink(recipe(imp(4.0), Tw=3.5, tone=0.)); print("KOUT for -3 dB, pink noise at 1 kHz, 3.5 s: %.4f" % (KOUT * 10 ** ((-3 - l[13]) / 20)))
def main():
    print("V %.1f m3 (%.0f cubic feet), S %.1f m2, mean free path %.2f m; absorption for 3.5 s: %.3f (published rule: 0.03)" % (V, V / .0283168, S, 4 * V / S, .161 * V / S / 3.5)); f = np.array([125, 500, 2000, 4000, 8000, 10000]); print("decay at", f, "Hz, walls 3.5 s:", np.round(T_of(f, 3.5), 2))
    hp = butter(4, 120, "high", fs=FS, output="sos"); ref = sosfilt(hp, room(3.5), axis=0); rec = sosfilt(hp, recipe(imp(4.0), Tw=3.5, eq=False), axis=0); F = np.array([250, 500, 1000, 2000, 4000, 8000.])
    for n, h in (("room  ", ref), ("recipe", rec)):
        h = h[:len(ref)]; print(n, "first arrivals (ms)", *["%.1f" % (np.argmax(abs(h[:, i]) > .02) / FS * 1000) for i in (0, 1)]); print(n, "time (ms) of 2/10/30/50 % of the first 0.4 s, left, at", F.astype(int)); print(np.round(cum(h[:, 0], sec=.39, F=F), 1)); print(n, "echo density:", ned(h[:, 0])[:26:3], " left-right correlation", corr(h, F))
        print(n, "energy 100-350 ms over first 21 ms: %.1f dB" % (10 * np.log10((h[int(.1 * FS):int(.35 * FS)] ** 2).sum() / (h[:int(.021 * FS)] ** 2).sum())), "; tail 0.15-0.39 s, highest line / spread (dB)", ["%d-%d Hz: %.1f / %.1f" % ((a, b) + lines(h[:, 0], .15, .39, a, b)) for a, b in ((400, 1600), (1600, 6400))])
    B = np.array([125, 250, 500, 1000, 2000, 4000, 6300, 8000, 10000.]); print("decay (s) at", B.astype(int))
    for Tw in (1.0, 2.42, 3.5, 5.0): t = bands(recipe(imp(2 * Tw + 1), Tw=Tw), B); print("walls %.2f s: wanted" % Tw, np.round(T_of(B, Tw), 2), "recipe", np.round(t, 2), "error %", np.round(100 * (t / T_of(B, Tw) - 1)).astype(int))
    for tn in (0., .5, 1.): l = pink(recipe(imp(4.0), Tw=3.5, tone=tn)); print("Tone %.1f (high-pass %3.0f Hz), pink noise response at 50 125 250 500 1000 2000 4000 8000 Hz:" % (tn, 60 * 10 ** tn), np.round(l[[0, 4, 7, 10, 13, 16, 19, 22]], 1))
    print("default knobs: T at 500 Hz %.2f s, peak of the impulse response %.3f" % (t60(sosfilt(butter(3, [445, 561], "band", fs=FS, output="sos"), recipe(imp(5.0), decay=.55)[:, 0])), abs(recipe(imp(1.0), decay=.55)).max()))
if __name__ == "__main__": tables() if sys.argv[1:] == ["tables"] else main()
