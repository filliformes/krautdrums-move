#!/usr/bin/env python3
"""bx20_sim.py: the AKG BX 20 (torsional spring, both ends driven, differential pickup, motional feedback) as numbers. Filliformes, MIT.
Doc: docs/circuits/bx20.md. Values: AKG BX 20 service manual (circuit p. 25, parts p. 40-42, curves p. 8).
  python bx20_sim.py            circuit, then the recipe against the published curves (about 2 minutes)
  python bx20_sim.py circuit    the amplifier only (2 s)
  python bx20_sim.py dents      the tables of dents that the C code must reproduce
  python bx20_sim.py phys       a spring with 260 dents and dispersion, solved in the frequency domain
numpy + scipy. The recipe runs sample by sample, exactly in the order of the doc."""
import sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy.signal import butter, sosfilt, sosfiltfilt, lfilter
VT = 0.02585; FS = 44100.0; FH = FS / 2                      # the springs run at half rate
db = lambda x: 20 * np.log10(np.abs(x) + 1e-30)
# ---- published curves, read off manual p. 8 (tag [read], +-3 % in time, +-0.5 dB) ----
F3 = np.array([50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000.])
T45 = np.array([6.85, 6.4, 6.05, 5.8, 5.5, 5.25, 5.05, 4.9, 4.73, 4.6, 4.5, 4.38, 4.25, 4.12, 4.0, 3.87, 3.72, 3.52, 3.27, 2.95, 2.6, 2.15, 1.5])
T20 = np.array([3.55, 3.13, 2.76, 2.5, 2.35, 2.17, 2.1, 2.04, 2.03, 2.02, 2.0, 2.02, 2.03, 2.03, 2.03, 2.02, 2.0, 1.99, 1.96, 1.9, 1.82, 1.6, 1.15])
FR = np.array([-8.6, -7.1, -5.2, -3.2, -2.1, -1.2, -.9, -.9, -.8, -.3, 0, -.2, -.9, -1.5, -1.8, -1.6, -1.5, -1.4, -1.3, -2.5, -5.5, -9.9, -14.4])   # pink noise, 1/3 octave, 2 s

# ======================= A. the amplifier =======================
def control(Rp):
    """remote R 20: pot R77 (25k, used 0..25k) // R73 16k + R75 6.2k from the control line to 0 V; R26 330 to +20 V. Volts below +20 V at I (= K) and J"""
    par = 16e3 * Rp / (16e3 + Rp) if Rp > 0 else 0.0
    vi = 20 * 330 / (330 + 6200 + par); return vi, vi + (20 - vi) * 3.9e3 / (3.9e3 + 1e6)
def ipnp(v, Re=475.0, Is=2e-14):
    lo, hi = 0.0, 5e-3
    for _ in range(80):
        m = (lo + hi) / 2; lo, hi = (m, hi) if VT * np.log(m / Is + 1) + m * Re < v else (lo, m)
    return m
def cell(ib, beta=450.0, br=6.0):
    """follower T2 whose base-emitter is shorted by the saturated T3: r = r_pi // r_ce, K = current gain left"""
    gm = max(9.4 / 4750 - ib, 1e-9) / VT; rpi = beta / gm; rce = VT / ib * (1 / (1 + br) + 1 / beta); r = rpi * rce / (rpi + rce); return r, 1 + gm * r
def fb_gain(Rp):
    """A -> B through R16 475k: the motional feedback control"""
    r, K = cell(ipnp(control(Rp)[0])); RL = 1 / (1 / 4750 + 1 / 100e3); return RL / (RL + (r + 475e3) / K)
def drive_poly(Rp, C31=0.15e-6, R39=6.8e3):
    """G / input as polynomials in s (highest power first), input stage T6 T7 T14 with C31, C26, C16"""
    r, K = cell(ipnp(control(Rp)[1])); Gs = 1 / (15e3 + r); GL = 1 / 4750 + 1 / 100e3; Gb = 2 / 10e3; G9 = 1 / R39; C16 = 3.3e-9; KG = K * Gs
    P = np.polymul; A = np.polyadd
    d31, n31 = [2200 * C31, 1], [C31, 0]; d26, n26 = [3300 * 33e-9, 1], [33e-9, 0]
    a4, a1 = [C16 / KG, (GL + KG) / KG], [-C16 / KG, 0]; S2 = A(np.multiply(G9 + Gs, d26), n26)
    p = A(np.multiply(G9, d26), np.multiply(-1, P(a1, S2))); q = A(P(a4, S2), np.multiply(-Gs, d26))
    M = A(A(n31, P([C16, Gb + G9], d31)), np.multiply(-G9, P(a1, d31))); Q = P(d31, A([C16, 0], np.multiply(G9, a4)))
    N = P(n31, p); D = A(P(q, M), np.multiply(-1, P(p, Q))); return N[-4:], D[-4:]      # the s^4 term cancels exactly
def drive_h(f, Rp, **k): N, D = drive_poly(Rp, **k); s = 2j * np.pi * np.asarray(f, float); return np.polyval(N, s) / np.polyval(D, s)
def out_h(f, C5=470e-12, R68=22e3):
    """difference amplifier IC 3: A (minus) and D (plus), and the pickup amplifier's pole R10 C6"""
    s = 2j * np.pi * np.asarray(f, float); C47, C45 = 10e-9, 0.1e-6; Rs = 5e3 + 22e3
    y = s * C47 + s * C45 / (1 + s * R68 * C45); zi = Rs + 1 / y; zf = 1 / (1 / 180e3 + s * C5 / (1 + s * 10e3 * C5))
    return 0.5 * zf / zi / (1 + s * 10e3 * 2.2e-9)
LP = lambda f: 1 / (1 + 1j * np.sqrt(2) * f / 6000 - (f / 6000) ** 2)       # transducer: the only fitted filter, 2nd order at 6 kHz

# ======================= B. the spring =======================
N, KJ, KE, EDGE, KR2 = 6615, 96, 34, 1300, 2.3               # one way 0.3 s; 96 dents, 34 of them in the first 59 ms of each end; sum of r^2
SEEDS = (43, 37); FK, FL = 80.0, 1300.0                       # coil suspension, pole of the motional loop
JA = (0.8609955, 0.0, -0.0954125); JB = (0.9360872, -0.8604548, -0.9243676); PAT = "AABAABAABA"
DIF = ((13, .6), (29, .6), (47, .6), (83, .6)); CH_M, CH_A = 16, 0.6
class LCG:
    def __init__(s, x): s.x = x & 0xffffffff
    def u(s): s.x = (s.x * 1664525 + 1013904223) & 0xffffffff; return (s.x >> 8) / 16777216.0
def dents(seed, B=32):
    """positions (1..N-1) and reflection coefficients; every segment is at least B long, so that blocks of 32 can be vectorised"""
    g = LCG(seed)
    def place(n, L):
        w = [0.35 + 1.3 * g.u() for _ in range(n)]; s = sum(w); free = L - n * B; o = []; acc = 0.0; last = 0
        for q in w: acc += q / s * free; e = int(acc + 0.5); o.append(B + e - last); last = e
        return o
    a = place(KE, EDGE); b = place(KE, EDGE); mid = place(KJ - 2 * KE + 1, N - 2 * EDGE); seg = a + mid + b[::-1]; pos = np.cumsum(seg)[:-1]
    sp = np.array([(seg[i] + seg[i + 1]) / 2 for i in range(KJ)]); m = np.array([0.65 + 0.7 * g.u() for _ in range(KJ)]); sg = np.array([1 if g.u() < 0.5 else -1 for _ in range(KJ)])
    r = sg * m * np.sqrt(sp); return pos, r * np.sqrt(KR2 / (r ** 2).sum())
def joints(pos):
    """the ten loss points sit on a dent (just right of it), so that they need no slot of their own: index of the dent nearest to i N / 11"""
    n = len(PAT); return np.array([int(np.argmin(abs(pos - i * N / (n + 1)))) for i in range(1, n + 1)])
def bil(b, fs=FH):
    """bilinear transform of a polynomial pair of order n, highest power first -> z^-1 polynomials, a0 = 1"""
    n = max(len(b[0]), len(b[1])) - 1; T = 2 * fs; out = []
    for p in b:
        p = np.concatenate([np.zeros(n + 1 - len(p)), p]); o = np.zeros(n + 1)
        for k in range(n + 1):                                # s^k -> T^k (1-z)^k (1+z)^(n-k)
            q = np.array([1.0])
            for _ in range(k): q = np.convolve(q, [1, -1])
            for _ in range(n - k): q = np.convolve(q, [1, 1])
            o += p[n - k] * T ** k * q
        out.append(o)
    return out[0] / out[1][0], out[1] / out[1][0]
def ends(m0, fs=FH):
    """end impedance over line impedance z = m0 wl/(s+wl) + wk/s ; rho = (1-z)/(1+z), q = 1/(1+z)"""
    T = 2 * fs; wk = T * np.tan(np.pi * FK / fs); wl = T * np.tan(np.pi * FL / fs); D = [1, wl + m0 * wl + wk, wk * wl]
    return bil(([1, wl - m0 * wl - wk, -wk * wl], D), fs), bil(([1, wl, 0], D), fs)
OUTC = (np.array([1.266566, 1.313822, 0.434967]), np.array([1, 1.423694, 0.587753]))      # transducer, fitted in z so that the bilinear error of the other two is cancelled: 0.11 dB to 9.3 kHz
def out_filters(C5):
    """three sections at half rate: input network of IC 3, C5 pole + pickup pole, transducer"""
    C47, C45, R68, Rs = 10e-9, 0.1e-6, 22e3, 27e3
    A = bil(([90e3 * R68 * C45 * C47, 90e3 * (C45 + C47), 0], [Rs * R68 * C45 * C47, R68 * C45 + Rs * (C45 + C47), 1]))
    B = bil(([10e3 * C5, 1], np.polymul([190e3 * C5, 1], [10e3 * 2.2e-9, 1]))); return A, B, OUTC
# half-band, polyphase all-pass, 4 coefficients: pass to 9.0 kHz, stop from 13.05 kHz
HB0, HB1 = (0.0840, 0.5596), (0.2956, 0.8418)
def hb_design():
    from scipy.optimize import minimize
    f = np.linspace(13050, 22050, 200); z = np.exp(-2j * np.pi * f / FS)
    def H(c, z): A = lambda a: (a + z ** 2) / (1 + a * z ** 2); return 0.5 * (A(c[0]) * A(c[1]) + z * A(c[2]) * A(c[3]))
    best = None
    for p in (8, 30, 100): best = minimize(lambda c: (abs(H(c, z)) ** p).mean() ** (1 / p) * 1e3 + (0 if np.all((c > 0) & (c < 1)) else 1e3), best.x if best is not None else [0.1088, 0.5723, 0.3338, 0.8405], method="Nelder-Mead", options=dict(maxiter=6000, xatol=1e-9, fatol=1e-9))
    c = best.x; return c, db(abs(H(c, z)).max())
def halfband(x):
    def ap(x, a): return lfilter([a, 0, 1], [1, 0, a], x)
    return 0.5 * (ap(ap(x, HB0[0]), HB0[1]) + np.concatenate([[0], ap(ap(x, HB1[0]), HB1[1])[:-1]]))
def schroeder(x, d, g): b = np.zeros(d + 1); a = np.zeros(d + 1); b[0] = -g; b[d] = 1; a[0] = 1; a[d] = -g; return lfilter(b, a, x)

CLIP = 0.468                                                  # node G that a +12 dBm sine reaches at its worst frequency, 2 s; 1.0 at the input = 4.4 V peak
RP_T = np.array([25e3, 12.5e3, 11e3, 10e3, 9e3, 8e3, 7e3, 5e3, 2.5e3, 0.0]); T_RP = np.array([1.91, 2.00, 2.11, 2.24, 2.45, 2.74, 3.05, 3.63, 4.13, 4.43])    # printed by `law`
LEV = np.array([0, 0, -.8, -1.6, -2.4, -2.9, -3.1, -2.6, -1.3, 0])      # dB: holds the level within the 2 dB of manual p. 7 between the end stops; the simulated VCA pair alone gives a hump of 5 dB at 3 s
C39Z = np.array([5, 10.6, 16.0, 20.4, 25.6, 31.3, 37.5, 49.9, 60.7, 53.1]); C39P = np.array([5, 6.2, 8.1, 9.3, 10.3, 11.2, 11.9, 12.5, 11.8, 8.2])   # Hz: C39 100 uF in series with the saturated T7, as a first-order shelf (0.3 dB)
def c39(Rp): return bil(([1, 2 * np.pi * np.interp(-Rp, -RP_T, C39Z)], [1, 2 * np.pi * np.interp(-Rp, -RP_T, C39P)]))
def knob(decay): return float(np.interp(1.91 + 2.52 * decay, T_RP, RP_T))   # the knob is the scale of the R 20 in seconds
def tone_caps(t):
    """0 = C31 1.5 uF (bass lift), 0.5 = as delivered, 1 = C5 270 pF (treble lift); geometric in between"""
    return 0.15e-6 * 10 ** max(0.0, 1 - 2 * t), 470e-12 * (270 / 470) ** max(0.0, 2 * t - 1)
KOUT = 3.236                                                  # pink noise at 500 Hz leaves 3 dB below the input at 2 s (manual p. 7)
def recipe(x, decay=0.0, tone=0.5, Rp=None, seeds=SEEDS, half_out=False, diff=True, clip=True, dtype=np.float64):
    Rp = knob(decay) if Rp is None else Rp; C31, C5 = tone_caps(tone); m0 = fb_gain(Rp) / fb_gain(25e3); (rb, ra), (qb, qa) = ends(m0)
    v = halfband(x)[::2]                                       # 1 decimate
    nb, na = bil(drive_poly(Rp, C31)); v = lfilter(nb, na, v); v = lfilter(*c39(Rp), v)   # 2 input stage, C39
    if clip: v = CLIP * softclip(v / CLIP)                     # 3 driver
    v = lfilter(qb, qa, v)                                     # 4 end coupling
    for d, g in DIF: v = schroeder(v, d, g)                    # 5 fine structure of the etched wire
    for _ in range(CH_M): v = lfilter([CH_A, 0, 1], [1, 0, CH_A], v)   # 6 dispersion, peak at 5.5 kHz
    n = len(v); P = [dents(s) for s in seeds]; K = KJ; v = v.astype(dtype)
    pos = np.concatenate([p[0] for p in P]); r = np.concatenate([p[1] for p in P]).astype(dtype); off = np.repeat([0, 1], K) * N
    g = np.array([np.sqrt(np.prod((1 + p[1]) / (1 - p[1]))) for p in P]).astype(dtype); gi = 1 / g
    nj = len(PAT); jk = np.concatenate([joints(p[0]) + i * K for i, p in enumerate(P)])
    b0, b1, a1 = np.array([JA if t == "A" else JB for t in PAT] * 2, dtype).T; zr = np.zeros(2 * nj, dtype); zl = np.zeros(2 * nj, dtype)
    R = np.zeros((2, N), dtype); L = np.zeros((2, N), dtype); RF, LF = R.ravel(), L.ravel(); O = np.zeros((n, 2), dtype); z1 = np.zeros((2, 2), dtype); z2 = np.zeros((2, 2), dtype); sgn = -1 if diff else 1
    e0, e1, e2, f1, f2 = [dtype(c) for c in (rb[0], rb[1], rb[2], ra[1], ra[2])]
    for k in range(n):                                         # 7 the two springs
        i0 = k % N; iN = (N - 1 - k) % N
        a = np.array((L[:, i0], R[:, iN] * gi)); y = e0 * a + z1; z1 = e1 * a - f1 * y + z2; z2 = e2 * a - f2 * y
        p = a + y; O[k] = p[0] + sgn * p[1]                    # pickup velocity (1+rho) a; difference of the two ends
        y = y + v[k]; R[:, iN] = y[0]; L[:, i0] = y[1] * g
        m = k + 1; ir = (pos - 1 - m) % N + off; il = (pos + m) % N + off; u = RF[ir]; w = LF[il]
        t = w[jk]; o = b0 * t + zl; zl = b1 * t - a1 * o; w[jk] = o               # left-going wave: loss, then dent
        d = r * (u - w); u = u + d; t = u[jk]; o = b0 * t + zr; zr = b1 * t - a1 * o; u[jk] = o; RF[ir] = u; LF[il] = w + d
    for b, a in out_filters(C5): O = lfilter(b, a, O, axis=0)  # 8 output amplifier
    O = O * KOUT * 10 ** (np.interp(-Rp, -RP_T, LEV) / 20)
    if half_out: return O
    U = np.zeros((2 * n, 2)); U[::2] = 2 * O; return np.stack([halfband(U[:, i]) for i in (0, 1)], 1)   # 9 interpolate
def softclip(x):
    """linear to 0.8, then a quadratic knee to 1 at 1.2"""
    a = np.abs(x); return np.sign(x) * np.where(a < 0.8, a, np.where(a > 1.2, 1.0, a - (a - 0.8) ** 2 / 0.8))

# ======================= C. measurements =======================
def t60(h, fs, a=-5, b=-35):
    e = np.cumsum((h ** 2)[::-1])[::-1]; s = 10 * np.log10(e / e[0] + 1e-30); i, j = np.argmax(s < a), np.argmax(s < b)
    return np.nan if j == 0 else -60 / np.polyfit(np.arange(i, j) / fs, s[i:j], 1)[0]
def third(h, f, fs=FH): return sosfilt(butter(4, [f / 2 ** (1 / 6), min(f * 2 ** (1 / 6), fs * .49)], "band", fs=fs, output="sos"), h)
def bands(h, F=F3): return np.array([t60(third(h, f), FH) for f in F])
def pink(O, fs=FH):
    n = len(O); f = np.fft.rfftfreq(2 * n, 1 / fs); P = (abs(np.fft.rfft(O, 2 * n, axis=0)) ** 2).mean(1); w = [(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6)) for c in F3]
    return np.array([10 * np.log10((P[k] / f[k]).sum() / (1 / f[k]).sum()) for k in w])       # gain for pink noise in the band, dB
def ned(h, fs, win=.02):
    n = int(win * fs) | 1; w = np.hanning(n); w /= w.sum(); o = []
    for c in range(n // 2, len(h) - n // 2, n // 4): q = h[c - n // 2:c + n // 2 + 1]; o.append((c / fs * 1000, (w * (abs(q) > np.sqrt((w * q * q).sum()))).sum() / 0.31731))
    return np.array(o)
def imp(sec): x = np.zeros(int(FS * sec)); x[0] = 1; return x
def _job(a): return recipe(imp(a.pop("sec")), half_out=True, clip=False, **a)

# ======================= D. physics reference =======================
def phys(seed, T0=.3, ft=6500., K=260, m0=1., n=2 ** 16):
    """disordered line with the dispersion of a helical spring (transition frequency ft), both ends as in the machine"""
    rg = np.random.default_rng(seed); f = np.fft.rfftfreq(n, 1 / FH); sg = 2.0 * FH / n * 2; s = 2j * np.pi * f + sg; w = rg.gamma(4., size=K + 1); w[[0, -1]] *= 3.3; tau = w / w.sum() * T0
    r = rg.choice([-1, 1], K) * rg.uniform(.5, 1.5, K); r *= np.sqrt(KR2 / (r ** 2).sum()); c = np.sqrt(1 - r * r)
    X = np.linspace(0, .5301, 4000); beta = np.interp(np.minimum(f, ft * .999), ft / .33675 * X * (1 - X * X) / np.sqrt(1 + X * X), X) * 2 * np.pi * ft / .33675 if ft else 2 * np.pi * f
    g = 1j * beta + 6.9078 / np.interp(np.log(np.maximum(f, 1)), np.log(F3), T45 * .85) + sg; s11 = np.zeros(len(f), complex); s22 = s11.copy(); s12 = np.exp(-g * tau[0]); s21 = s12.copy()
    for k in range(K): e = np.exp(-g * tau[k + 1]); t = c[k] * e; d = 1 / (1 - s22 * r[k]); s11, s21, s12, s22 = s11 + s12 * s21 * r[k] * d, s21 * t * d, s12 * t * d, -r[k] * e * e + t * t * s22 * d
    z = m0 * 2 * np.pi * FL / (s + 2 * np.pi * FL) + 2 * np.pi * FK / s; rh = (1 - z) / (1 + z); q = 1 / (1 + z)
    A, B, C, D = 1 - s11 * rh, -s12 * rh, -s21 * rh, 1 - s22 * rh; b1, b2 = (s11 + s12) * q, (s21 + s22) * q; dt = A * D - B * C
    H = ((b1 * D - B * b2) - (A * b2 - C * b1)) / dt * 2 * q / (1 + (f / (ft or 1e9) / .96) ** 40); return np.fft.irfft(H, n) * np.exp(sg * np.arange(n) / FH)
OC = np.array([125, 250, 500, 1000, 2000, 3000, 4000, 5000.])
def cumt(h, Q=(.02, .1, .3)):
    o = []
    for f in OC:
        y = sosfiltfilt(butter(2, [f * 2 ** -.25, min(f * 2 ** .25, FH * .49)], "band", fs=FH, output="sos"), np.concatenate([np.zeros(3000), h[:int(FH)]])); e = np.cumsum(y ** 2); e /= e[-1]; o.append([(np.argmax(e > x) - 3000) / FH * 1000 for x in Q])
    return np.array(o).T

# ======================= E. print =======================
def circuit():
    print("== control and motional feedback (manual: I 0.40 V, J 0.48 V at 2 s, +-0.05)")
    for Rp in (25e3, 18e3, 12e3, 8e3, 5e3, 3e3, 0):
        vi, vj = control(Rp); print("R77 %5.0f ohm: I %.3f V  J %.3f V below +20 V;  I(T12) %8.3f uA;  A->B %6.1f dB;  input->G at 500 Hz %6.1f dB" % (Rp, vi, vj, ipnp(vi) * 1e6, db(fb_gain(Rp)), db(drive_h([500.], Rp))[0]))
    f = np.array([50, 100, 200, 500, 1000, 2000, 4000, 8000, 12000.]); print("== responses, dB\nHz                ", f.astype(int))
    for n, y in (("input stage 2 s", drive_h(f, 25e3)), ("input stage 4.5 s", drive_h(f, 0)), ("C31 1.5 uF, 2 s", drive_h(f, 25e3, C31=1.5e-6)), ("R39 4.7k", drive_h(f, 25e3, R39=4.7e3)), ("R39 10k", drive_h(f, 25e3, R39=10e3)), ("output stage", out_h(f)), ("C5 270 pF", out_h(f, C5=270e-12)), ("R68,69 100k", out_h(f, R68=100e3))): print("%-18s" % n, np.round(db(y), 1))
def law():
    global LEV; LEV = LEV * 0; global KOUT; KOUT = 1.0
    Rs = [25e3, 18e3, 15e3, 12.5e3, 11e3, 10e3, 9e3, 8e3, 7e3, 5e3, 2.5e3, 0.]; print("== R 20 pot against decay at 500 Hz (mean of 315 to 800 Hz, both springs)")
    R = [_job(dict(sec=5.0, Rp=r)) for r in Rs]
    T = [np.mean([bands(o[:, i], F3[8:13]) for i in (0, 1)]) for o in R]
    for r, t, o in zip(Rs, T, R): print("R77 %6.0f  T %.2f s   pink level at 500 Hz %.1f dB" % (r, t, pink(o)[8:13].mean()))
def main():
    circuit(); c, rej = hb_design(); print("half-band:", np.round(c, 4), "rejection above 13.05 kHz %.0f dB" % rej)
    J = [dict(sec=4.0, Rp=25e3), dict(sec=7.0, Rp=0.0), dict(sec=1.5, Rp=25e3, diff=False), dict(sec=7.0, decay=.55), dict(sec=3.0, Rp=25e3, tone=0.), dict(sec=3.0, Rp=25e3, tone=1.)]
    with ProcessPoolExecutor(6) as ex: R = list(ex.map(_job, J))
    print("== recipe: decay in 1/3 octaves (s) and pink-noise response (dB re 500 Hz)\nHz        ", F3.astype(int))
    for n, o, tg in (("2 s", R[0], T20), ("4.5 s", R[1], T45)):
        T = np.sqrt(bands(o[:, 0]) * bands(o[:, 1])); l = pink(o); print(n, "published", tg); print(n, "recipe   ", np.round(T, 2)); print(n, "error %  ", np.round(100 * (T / tg - 1)).astype(int)); print(n, "response minus published 2 s curve", np.round(l - l[10] - FR, 1), " gain at 500 Hz %.1f dB" % l[8:13].mean())
    T = np.sqrt(bands(R[3][:, 0]) * bands(R[3][:, 1])); print("default knob 0.55: T", np.round(T[[3, 6, 10, 13, 16, 19]], 2), "at", F3[[3, 6, 10, 13, 16, 19]].astype(int), " gain at 500 Hz %.1f dB" % pink(R[3])[8:13].mean())
    l0 = pink(R[0]); print("Tone 0 minus Tone 0.5:", np.round(pink(R[4]) - l0, 1)); print("Tone 1 minus Tone 0.5:", np.round(pink(R[5]) - l0, 1))
    h = R[0]; print("echo density (20 ms window, 1 = Gaussian):", [(int(a), round(b, 2)) for a, b in ned(h[:, 0], FH)[[0, 1, 2, 4, 6, 10, 20, 40]]])
    c = []
    for f in (125, 250, 500, 1000, 2000, 4000): a, b = third(h[:, 0], f), third(h[:, 1], f); c.append((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))
    print("left-right correlation 125..4000 Hz:", np.round(c, 2))
    so = butter(2, [200, 500], "band", fs=FH, output="sos")
    for n, o in (("difference of the ends (the machine)", R[0]), ("sum of the ends (R2, R3 out of adjustment)", R[2])):
        for i in (0, 1):
            e = np.sqrt(np.convolve(sosfilt(so, o[:, i]) ** 2, np.ones(110) / 110, "same")); t = np.arange(len(e)) / FH; w = (t > .295) & (t < .325); bg = ((t > .2) & (t < .285)) | ((t > .335) & (t < .42)); print("%s, spring %d: single pulse at 0.3 s, 200-500 Hz: %.1f dB over the tail around it" % (n, i + 1, db(e[w].max() / np.sqrt((e[bg] ** 2).mean()))))
    y = h[int(.5 * FH):int(1.5 * FH), 0] * np.hanning(int(FH)); f = np.fft.rfftfreq(len(y), 1 / FH); P = abs(np.fft.rfft(y)) ** 2
    for lo, hi in ((200, 800), (800, 3200)): k = (f >= lo) & (f < hi); q = P[k] / np.convolve(P, np.ones(61) / 61, "same")[k]; print("tail spectrum 0.5-1.5 s, %d-%d Hz: highest line %.1f dB over the mean, spread %.1f dB (dense field: 5.6)" % (lo, hi, 10 * np.log10(q.max()), (10 * np.log10(q)).std()))
    print("onset, 2/10/30 % of the energy (ms) at", OC.astype(int)); print(np.round(np.mean([cumt(R[0][:, i]) for i in (0, 1)], 0), 1))
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "circuit": circuit()
    elif a == "law": law()
    elif a == "dents":
        for s in SEEDS: p, r = dents(s); print("seed", s, "end factor g = %.6f" % np.sqrt(np.prod((1 + r) / (1 - r)))); print("pos", p.tolist()); print("r", np.round(r, 5).tolist()); print("joints", joints(p).tolist())
    elif a == "phys":
        for ft in (4500., 6500., 9000., 0): print("physics, ft", ft or "none", "onset 2/10/30 % (ms) at", OC.astype(int)); print(np.round(np.mean([cumt(phys(s, ft=ft)) for s in range(4)], 0), 1), flush=True)
    else: main()
