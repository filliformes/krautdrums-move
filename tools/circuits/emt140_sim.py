#!/usr/bin/env python3
"""emt140_sim.py: the EMT 140 reverberation plate as numbers. Filliformes, MIT. Doc: docs/circuits/emt140.md.
Values: EMT 140 TS brochure 1971 (decay curves p. 2, front view p. 3), EMT 140 TS manual (circuit EMT 162 TS p. 22, tolerance field p. 26), circuit V 54 st.
  python emt140_sim.py          amplifiers, then the plate as 26,000 modes against the recipe (about 1 minute)
  python emt140_sim.py amp      the amplifiers only
  python emt140_sim.py tables   every constant that the C code needs
The network `fdn` is shared with chamber_sim.py. numpy + scipy."""
import sys, numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt, lfilter, freqz
from scipy.optimize import least_squares
FS = 44100.0
db = lambda x: 20 * np.log10(np.abs(x) + 1e-30)
# ---- published decay, read off the brochure's graph by pixel (tag [read], +-3 %); the 4.5 s curve starts at 100 Hz, below is extrapolated ----
FE = np.array([50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500.])
E45 = np.array([14.5, 13.2, 11.6, 10.2, 9.0, 7.85, 6.95, 6.27, 5.67, 5.17, 4.79, 4.47, 4.22, 4.0, 3.75, 3.5, 3.26, 3.02, 2.8, 2.55, 2.31, 2.07, 1.80, 1.55, 1.33])
E20 = np.array([2.2, 2.04, 1.91, 1.79, 1.70, 1.65, 1.63, 1.63, 1.71, 1.82, 1.93, 2.04, 2.15, 2.19, 2.22, 2.22, 2.22, 2.17, 2.12, 2.05, 1.94, 1.82, 1.68, 1.5, 1.29])
E10 = np.array([.68, .73, .76, .77, .80, .84, .86, .87, .88, .89, .92, .98, 1.04, 1.10, 1.13, 1.17, 1.21, 1.24, 1.27, 1.25, 1.21, 1.15, 1.05, .95, .83])
# ---- tolerance field of the whole unit, T = 2 s, bass cut 0 (manual p. 26), dB ----
TF = np.array([50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000.]); TUP = np.array([-4.9, -.8, 1.5, 2.8, 3.2, 2.8, .4, -3.7, -12.1]); TLO = np.array([-15, -10.5, -6.9, -3.9, -3.2, -3.6, -6.5, -12, -19.3])
F13 = np.array([50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000.])
# geometry, metres, from the front view (perspective removed with the four corners of the plate)
DRV, PICK = (0.779, 0.407), ((0.158, 0.451), (1.658, 0.454))

# ======================= A. amplifiers =======================
par = lambda *z: 1 / sum(1 / q for q in z)
def drive162(f, pos=0):
    """EMT 162 TS excitation amplifier: summing bus -> C8..C11 -> R17 50k; feedback R23 39k with C13..C16, R25 3.9k // (R24 330 + C17 68n), R28 39k"""
    s = 2j * np.pi * f; Ci = [10e-6, 26.7e-9, 12e-9, 8.2e-9][pos]; Cf = [25e-6, 1e-6, .47e-6, .22e-6][pos]; Rs = par(22e3, 22e3, 15e3, 15e3)
    hp = 50e3 / (50e3 + Rs + 1 / (s * Ci)); zp = par(3.9e3, 330 + 1 / (s * 68e-9)); y = s * Cf; r = 1 / 39e3; a, c = r + y, r + y + 1 / zp; return hp * (a * c - y * y) / (r * c + y * r)
def play162(f):
    """playback amplifier: pickup 500 pF, C20 330 pF, C21 47n R35 2.7M, uA 709 with R40 82k // (R39 24k + C25 10n), R37 1k + C23, R38 1.2k + C24 30n"""
    s = 2j * np.pi * f; zf = par(82e3 + 0 * s, 24e3 + 1 / (s * 10e-9)); zg = par(1e3 + 1 / (s * 10e-6), 1.2e3 + 1 / (s * 30e-9)); return 500 / 830 * (s * 47e-9 * 2.7e6) / (1 + s * 47e-9 * 2.7e6) * (1 + zf / zg) / (1 + s * 39e-12 * 100e3)
CUT = np.array([[8.0, 2.0], [109.0, 22.4], [243.0, 47.7], [356.0, 102.0]])   # Hz: input high-pass, feedback shelf pole (its zero lies 6 times lower)
def basscut(pos):
    """switch position 0..3, continuous: two first-order sections -> b, a of one biquad, bilinear"""
    i = min(int(pos), 2); f1, f2 = np.exp(np.log(CUT[i]) * (1 - pos + i) + np.log(CUT[i + 1]) * (pos - i)); k1, k2, k3 = [np.tan(np.pi * q / FS) for q in (f1, f2, f2 / 6)]
    return np.convolve([1, -1], [1 + k3, k3 - 1]) / ((1 + k1) * (1 + k2)), np.convolve([1, (k1 - 1) / (1 + k1)], [1, (k2 - 1) / (1 + k2)])

# ======================= B. the plate as modes =======================
def modal(T60, dur, T0=600.0, D=DRV, P=PICK, fmax=20000.0):
    """2 x 1 m x 0.5 mm steel, supported edges, velocity at the pickups for a force impulse"""
    E, rho, nu, h = 2e11, 7850.0, .3, .5e-3; B = E * h ** 3 / 12 / (1 - nu ** 2); m = np.arange(1, 900)[:, None]; n = np.arange(1, 450)[None, :]; g = (m * np.pi / 2) ** 2 + (n * np.pi) ** 2; w = np.sqrt(T0 / rho / h * g + B / rho / h * g * g)
    k = (w < 2 * np.pi * fmax) & (w > 2 * np.pi * 15); mm, nn = np.where(k); w = w[k]; mm = mm + 1; nn = nn + 1; s = 6.9078 / np.exp(np.interp(np.log(w / 2 / np.pi), np.log(FE), np.log(T60)))
    ph = lambda x, y: np.sin(mm * np.pi * x / 2) * np.sin(nn * np.pi * y); a = np.array([ph(*D) * ph(*p) for p in P]) * np.clip((fmax - w / 2 / np.pi) / 3000, 0, 1) * 32 / len(w)
    L = int(dur * FS); Bk = 64; o = np.zeros((L, 2)); V = np.exp(np.outer(np.arange(Bk), (1j * w - s) / FS)).astype(np.complex64); Z = np.exp((1j * w - s) * Bk / FS); st = np.ones(len(w), complex)
    for i in range(0, L - Bk + 1, Bk): o[i:i + Bk] = (V @ (a * st).T.astype(np.complex64)).real; st *= Z
    return o, len(w)

# ======================= C. the recipe =======================
AP1 = [(6, .9766), (6, .875), (16, .6971)]; D1 = 56           # 28 first-order all-passes + 56 samples = 0.62 m of plate (driver to left pickup)
AP2 = [(1, .9753), (1, .9849), (2, .9293), (8, .6976)]; D2 = 22   # 12 more + 22 samples = the extra 0.26 m to the right pickup
DIF = ((211, .7), (159, .7), (562, .6), (411, .6)); EL, ER = ((113, .6), (241, .6)), ((149, .6), (293, .6)); GD, GE = 0.30, 0.90
LEN = np.array([1051, 1279, 1531, 1811, 2081, 2371, 2689, 3023, 3391, 3767, 4159, 4583, 5021, 5501, 5987, 6491])     # 54,736 samples
TAP = np.array([[97, 263, 402, 1187, 1459, 1723, 611, 921, 1571, 35, 794, 1310, 502, 1063, 178, 692], [331, 1129, 65, 1502, 877, 456, 1690, 214, 997, 1385, 138, 583, 1613, 389, 1241, 747]])
SG = np.array([[1, -1, 1, 1, -1, 1, -1, -1, 1, 1, -1, 1, -1, -1, 1, -1], [1, 1, -1, 1, 1, -1, -1, 1, -1, 1, 1, -1, -1, 1, -1, -1.]]); BI = np.array([1, 1, -1, 1, -1, -1, 1, 1, 1, -1, 1, -1, -1, 1, -1, -1.])
def had(n):
    h = np.array([[1.0]])
    while len(h) < n: h = np.block([[h, h], [h, -h]])
    return h / np.sqrt(n)
def shelf(G, fc, low):
    """first-order shelf: linear gain G below fc (low) or above fc, 1 on the other side; b0 b1 a1"""
    k = np.tan(np.pi * fc / FS); return np.array([(1 + G * k), (G * k - 1), (k - 1)] if low else [(G + k), (k - G), (k - 1)]) / (1 + k)
FLO = (100.0, 600.0)                                          # corners of the two low shelves, the same at every position of the damping plate
def line_filter(p, q, FLO=FLO):
    """losses of a line of q seconds: biquad = gain x two low shelves, then a one-pole low-pass. p = g0, G1, G2 (dB/s), GH = loss in dB/s at 10 kHz due to the pole"""
    g0, G1, G2, GH = p; a = shelf(10 ** (G1 * q / 20), FLO[0], 1); b = shelf(10 ** (G2 * q / 20), FLO[1], 1); num = np.convolve(a[:2], b[:2]) * 10 ** (g0 * q / 20); den = np.convolve([1, a[2]], [1, b[2]])
    h = 10 ** (-GH * q / 10) - 1; c = 1 - np.cos(2 * np.pi * 10000 / FS); k = h / (2 * c); return num, den, 1 / (1 + 1 / (2 * k) + np.sqrt(1 / k + 1 / (4 * k * k))) if k > 0 else 0.0     # pole: 2 p (1-c10)/(1-p)^2 = h
def target(T):
    """published curves at 0.92, 1.93, 4.79 s (500 Hz); in between ln T60 is interpolated along ln T"""
    x = np.log(T); X = np.log([.92, 1.93, 4.79]); C = np.log([E10, E20, E45]); return np.exp([np.interp(x, X, C[:, i]) for i in range(len(FE))])
def loss_fit(T, f=FE, f0=0.0):
    """four numbers for one position of the damping plate; g0 + G1 + G2 and g0 + G2 stay below -2 dB/s, so that every line loses at every frequency"""
    k = f >= f0; f = np.append(f[k], 16000.0); L = -60 / np.append(T[k], T[-1] / 1.12); d = 3600 / FS; z = np.exp(-2j * np.pi * f / FS)
    def m(p): n, a, q = line_filter(p, d); return db(np.polyval(n[::-1], z) / np.polyval(a[::-1], z) * (1 - q) / (1 - q * z)) / d
    r = least_squares(lambda p: np.append((m(p) - L) / L, [max(0, p[0] + p[1] + p[2] + 2), max(0, p[0] + p[2] + 2)]), [-25, 10, -10, -18], bounds=([-200, -150, -150, -200], [0, 90, 90, 0])); return r.x, m(r.x) / L - 1
# printed by `tables`: T at 500 Hz, g0, G1, G2, GH
DAMP = np.array([[0.92, -46.19, -11.14, -28.34, -17.57], [1.30, -34.46, 6.47, -21.70, -17.37], [1.93, -24.59, 13.80, -15.60, -16.30], [3.10, -21.26, 10.16, 2.31, -18.57], [4.79, -17.98, 7.00, 8.75, -21.03]])
def damper(T):
    """linear in ln T between the rows"""
    x = np.log(np.clip(T, DAMP[0, 0], DAMP[-1, 0])); return [np.interp(x, np.log(DAMP[:, 0]), DAMP[:, i]) for i in range(1, 5)]
def knob(decay): return DAMP[0, 0] * (DAMP[-1, 0] / DAMP[0, 0]) ** decay
def fdn(d, p, LEN=LEN, TAP=TAP, SG=SG, BI=BI):
    """sixteen lines, Hadamard feedback, one biquad + one pole per line, each line read at one early tap per side. d = input"""
    n = len(LEN); N = len(d); S = np.zeros((n, N + 1)); H = had(n); B = int(LEN.min()); zl = np.zeros((n, 2)); zh = np.zeros((n, 1)); F = [line_filter(p, L / FS) for L in LEN]
    for i in range(0, N, B):
        k = np.arange(i, min(i + B, N)); U = np.empty((n, len(k)))
        for j in range(n):
            q = k - LEN[j]; u = np.where(q >= 0, S[j, np.maximum(q, 0)], 0); nu, de, po = F[j]
            u, zl[j] = lfilter(nu, de, u, zi=zl[j]); U[j], zh[j] = lfilter([1 - po], [1, -po], u, zi=zh[j])
        S[:, k] = H @ U + BI[:, None] * d[k]
    o = np.zeros((N, 2))
    for c in (0, 1):
        for j in range(n): q = TAP[c][j]; o[q:, c] += SG[c][j] * S[j, :N - q]
    return o * 0.5
def delay(x, n): return np.concatenate([np.zeros(n), x])[:len(x)]
def allpass(x, spec):
    for c, p in spec:
        for _ in range(c): x = lfilter([-p, 1], [1, -p], x)
    return x
def schroeder(x, spec):
    for d, g in spec: b = np.zeros(d + 1); a = np.zeros(d + 1); b[0] = -g; b[d] = 1; a[0] = 1; a[d] = -g; x = lfilter(b, a, x)
    return x
# output equaliser (printed by `tables`): tolerance field / raw network at 2 s
EQ = [([1.0, -2.0, 1.0], [1.0, -1.9776194, 0.9777163]), ([1.0, 0.0533056, -0.105565], [1.0, -0.6823508, 0.0857131])]; KOUT = 0.08550
def recipe(x, decay=.5, tone=0.0, T=None, eq=True, parts=False):
    p = damper(knob(decay) if T is None else T); b, a = basscut(3 * tone); x = lfilter(b, a, x) if eq else x        # 1 bass cut
    l = delay(allpass(x, AP1), D1); r = delay(allpass(l, AP2), D2)                                                  # 2 dispersion: highs first
    e = np.stack([schroeder(l, EL), schroeder(r, ER)], 1); w = fdn(schroeder(l, DIF), p)                            # 3 first reflections, 4 network
    if parts: return np.stack([l, r], 1), e, w
    o = w + GD * np.stack([l, r], 1) + GE * e
    if eq:
        for b, a in EQ: o = lfilter(b, a, o, axis=0)                                                                # 5 amplifier and transducers
    return o * (KOUT if eq else 1)

# ======================= D. measurements =======================
OCT = np.array([125, 250, 500, 1000, 2000, 4000, 8000, 12500.])
def bsos(f, frac, o): return butter(o, [f / 2 ** (frac / 2), min(f * 2 ** (frac / 2), FS * .49)], "band", fs=FS, output="sos")
def t60(h, a=-5, b=-30):
    e = np.cumsum((h ** 2)[::-1])[::-1]; s = 10 * np.log10(e / e[0] + 1e-30); i, j = np.argmax(s < a), np.argmax(s < b); return np.nan if j == 0 else -60 / np.polyfit(np.arange(i, j) / FS, s[i:j], 1)[0]
def bands(h, F=FE): return np.array([np.exp(np.mean([np.log(t60(sosfilt(bsos(f, 1 / 3, 3), h[:, i]))) for i in (0, 1)])) for f in F])
def cum(h, Q=(.02, .1, .3, .5), sec=1.0, F=OCT):
    o = []
    for f in F: y = sosfiltfilt(bsos(f, 1, 2), np.concatenate([np.zeros(4000), h[:int(sec * FS)]])); e = np.cumsum(y ** 2); e /= e[-1]; o.append([(np.argmax(e > x) - 4000) / FS * 1000 for x in Q])
    return np.array(o).T
def ned(h, win=.02):
    n = int(win * FS) | 1; w = np.hanning(n); w /= w.sum(); o = []
    for c in range(n // 2, len(h) - n // 2, n // 4): q = h[c - n // 2:c + n // 2 + 1]; o.append((int(c / FS * 1000), round(float((w * (abs(q) > np.sqrt((w * q * q).sum()))).sum() / 0.31731), 2)))
    return o
def pink(h, F=F13):
    n = len(h); f = np.fft.rfftfreq(2 * n, 1 / FS); P = (abs(np.fft.rfft(h, 2 * n, axis=0)) ** 2).mean(1); return np.array([10 * np.log10((P[k] / f[k]).sum() / (1 / f[k]).sum()) for k in [(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6)) for c in F]])
def corr(h, F=OCT):
    o = []
    for f in F: y = sosfilt(bsos(f, 1, 3), h, axis=0); o.append((y[:, 0] * y[:, 1]).sum() / np.sqrt((y[:, 0] ** 2).sum() * (y[:, 1] ** 2).sum()))
    return np.round(o, 2)
def lines(h, t0, t1, lo, hi):
    n = int((t1 - t0) * FS); y = h[int(t0 * FS):int(t0 * FS) + n] * np.hanning(n); P = abs(np.fft.rfft(y)) ** 2; f = np.fft.rfftfreq(n, 1 / FS); m = int(max(15, lo * .06 * (t1 - t0))) | 1; q = P / np.convolve(P, np.ones(m) / m, "same"); q = q[(f >= lo) & (f < hi)]; return 10 * np.log10(q.max()), (10 * np.log10(q)).std()
def imp(sec): x = np.zeros(int(FS * sec)); x[0] = 1; return x

def eq_fit(raw):
    """two biquads and a gain that take the raw 2 s network to the middle of the tolerance field"""
    k = 13; mid = np.interp(np.log(F13), np.log(TF), (TUP + TLO) / 2); tg = mid - (raw - raw[k]); w = 2 * np.pi * F13 / FS
    mk = lambda p: [(np.convolve([1, -p[i]], [1, -p[i + 1]]), np.convolve([1, -p[i + 2]], [1, -p[i + 3]])) for i in (0, 4)]
    H = lambda p: sum(db(freqz(b, a, w)[1]) for b, a in mk(p)) + p[8]; best = None
    for s in range(12):
        g = np.random.default_rng(s).random(3); r = least_squares(lambda p: H(p) - tg, [.999, .97 + .02 * g[0], .985, .9, -.3, .3 * g[1], .3, .5 * g[2], 0], bounds=([-.999] * 8 + [-60], [.99999] * 8 + [60]))
        best = r if best is None or r.cost < best.cost else best
    return mk(best.x), best.x[8], best.fun
def tables():
    for T in (0.92, 1.3, 1.93, 3.1, 4.79): p, e = loss_fit(target(T), f0=100 if T > 2 else 0); print("[%.2f, %.2f, %.2f, %.2f, %.2f]," % ((T,) + tuple(p)), "  # largest fit error %.0f %%" % (100 * abs(e).max()))
    raw = pink(recipe(imp(3.0), T=1.93, eq=False)); q, g, e = eq_fit(raw); print("EQ fit error dB", np.round(e, 1))
    for b, a in q: print("  b", np.round(b, 7).tolist(), "a", np.round(a, 7).tolist())
    print("gain so that pink noise at 1 kHz leaves at -3 dB: KOUT = %.5f" % 10 ** ((g - raw[13] - 3) / 20)); print("LEN", LEN.tolist(), LEN.sum())
def amps():
    f = np.array([20, 40, 80, 125, 250, 500, 1000, 2000, 4000, 8000, 10000, 16000.]); k = 6; print("Hz               ", f.astype(int))
    for p in range(4): y = db(drive162(f, p)); print("drive, bass cut %d" % p, np.round(y - y[k], 1), " at 1 kHz %.1f dB" % y[k])
    y = db(play162(f)); print("playback         ", np.round(y - y[k], 1), " at 1 kHz %.1f dB (drawing: 6.12 mV to 150 mV at the gate side = 27.8 dB, pickup divider -4.4 dB)" % y[k])
    e = db(drive162(f)) + y; mid = np.interp(np.log(f), np.log(TF), (TUP + TLO) / 2); T = np.interp(np.log(f), np.log(FE), E20); r = mid - (e - e[k]) - 10 * np.log10(T / T[k]); print("left for plate and transducers", np.round(r - r[k], 1))
    for p in (1, 2, 3): b, a = basscut(p); print("bass cut %d recipe minus circuit" % p, np.round(db(freqz(b, a, 2 * np.pi * f / FS)[1]) - db(drive162(f, p) / drive162(f, 0)), 1))
def main():
    amps(); vg = lambda f: 2 * np.sqrt(2 * np.pi * f) * (2e11 * .5e-3 ** 3 / 12 / .91 / 7850 / .5e-3) ** .25; d = [np.hypot(p[0] - DRV[0], p[1] - DRV[1]) for p in PICK]
    F = np.array([100, 250, 500, 1000, 2000, 4000, 8000, 16000.]); print("driver to pickups %.2f and %.2f m; arrival by group speed, ms, at" % tuple(d), F.astype(int)); w = 2 * np.pi * F / FS
    gd = lambda spec, D: D + sum(c * (1 - p * p) / (1 - 2 * p * np.cos(w) + p * p) for c, p in spec)
    for n, q, y in (("left ", d[0], gd(AP1, D1)), ("right", d[1], gd(AP1 + AP2, D1 + D2))): print(n, "plate ", np.round(q / vg(F) * 1000, 2)); print(n, "recipe", np.round(y / FS * 1000, 2))
    ref, nm = modal(E20, 1.6); print("modal plate: %d modes, 1.31 per Hz; network: %.2f per Hz" % (nm, LEN.sum() / FS)); rec = recipe(imp(3.0), T=1.93, eq=False)
    for n, h in (("modes ", ref), ("recipe", rec)):
        c = [cum(h[:, i]) for i in (0, 1)]; print(n, "time (ms) of 2/10/30/50 % of the energy, left, at", OCT.astype(int)); print(np.round(c[0], 1)); print(n, "echo density 0.1 s:", ned(h[:, 0])[:20:3], " left-right correlation", corr(h))
        print(n, "tail 0.3-0.8 s: highest line / spread (dB)", ["%d-%d Hz: %.1f / %.1f" % ((lo, hi) + lines(h[:, 0], .3, .8, lo, hi)) for lo, hi in ((100, 400), (400, 1600), (1600, 6400))])
    print("== decay in 1/3 octaves\nHz       ", FE.astype(int))
    for n, T, s, k in (("1 s  ", .92, 2.0, E10), ("2 s  ", 1.93, 3.5, E20), ("4.5 s", 4.79, 9.0, E45)): h = recipe(imp(s), T=T); t = bands(h); print(n, "recipe", np.round(t, 2)); print(n, "error %", np.round(100 * (t / k - 1)).astype(int), " pink gain at 1 kHz %.1f dB" % pink(h)[13])
    t = bands(recipe(imp(5.0), decay=.55), np.array([125, 500, 2000, 8000.])); print("default knob 0.55: T at 125/500/2000/8000 Hz", np.round(t, 2)); l = pink(recipe(imp(3.0), T=1.93)); mid = np.interp(np.log(F13), np.log(TF), (TUP + TLO) / 2)
    print("response at 2 s minus middle of the tolerance field:", np.round(l - l[13] - mid, 1)); print("Tone 0.5, 1 minus Tone 0:", *[np.round(pink(recipe(imp(3.0), T=1.93, tone=q)) - l, 1)[[0, 2, 4, 7, 10, 13]] for q in (.5, 1.)], "at 50 80 125 250 500 1000 Hz")
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""; amps() if a == "amp" else tables() if a == "tables" else main()
