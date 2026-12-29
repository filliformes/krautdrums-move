#!/usr/bin/env python3
"""phase90_sim.py: the MXR Phase 90 (1974 'script' version), simulated from its component values, and the recipe for KrautDrums beside it.

    python tools/circuits/phase90_sim.py         everything (about 1 minute)

Values: docs/circuits/phase90.md. Needs numpy. Volts, amperes, hertz.
Part 1: the circuit (LFO, gate network, four JFET stages solved exactly at 352.8 kHz, output transistor).
Part 2: the recipe a C programmer types in, float32, 44.1 kHz. Part 3: numbers. Filliformes, MIT."""
import sys
import numpy as np
np.set_printoptions(precision=2, suppress=True, linewidth=170)
VB = 5.1                          # zener D2
C, R5 = 47e-9, 24e3               # each stage: C2..C5, the resistor across the JFET
K = 1.08e-3                       # JFET, 2 Idss / Vp^2, A/V^2: gives the measured notch range with the drawn LFO swing [derived]
VOMIN, SWING = 0.030, 0.306       # gate voltage above pinch-off at the bottom of the sweep, and its travel at slow speed
dB = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-12))


# ---------------------------------------------------------------- 1. the circuit
def lfo(R, T, h, OH=8.1, OL=1.9, C7=15e-6, C8=10e-9, R19=150e3, R18=3.9e6, R17=1e6, C10=47e-9):
    """741 relaxation oscillator: R = R20 + Speed. Columns: C7 voltage, op-amp output, gate voltage due to the LFO"""
    a = 150 / 620.; Vc, Vo, vg = 4.3, OH, 0.; vm = Vc; Rg = 1 / (1 / R18 + 1 / R17); kg = R17 / (R17 + R18); o = np.zeros((int(T / h), 3))
    for i in range(len(o)):
        vp = VB + (Vo - VB) * a; ic = (Vc - vm) / R19; Vc += h * ((Vo - Vc) / R - ic - (Vc - VB) / (R17 + R18)) / C7
        if (Vo >= OH and vp > vm) or (Vo <= OL and vp < vm): vm += h * ic / C8                     # output against a rail
        else:                                                                                     # linear: C8 slows the change-over
            Vo = min(OH, max(OL, Vo + h * ic / C8 / (a - 1))); vm = VB + (Vo - VB) * a + (1e-9 if Vo == OL else -1e-9 if Vo == OH else 0)
        vg += h * ((Vc - VB) * kg - vg) / (Rg * C10); o[i] = Vc, Vo, vg
    return o

def jfet(x, vo):
    """drain current and slope. x = drain to source, vo = gate to source minus pinch-off. Below 0 V drain and source swap"""
    on = vo > 0; tri = (x < vo) & on; off = ~on & (x < vo)
    return np.where(tri, K * (vo * x - x * x / 2), np.where(on, K * vo * vo / 2, np.where(off, -K * (x - vo) ** 2 / 2, 0))), np.where(tri, K * (vo - x), np.where(off, K * (vo - x), 0))

def stages(u, vo, fs, kf=0., dvo=np.zeros(4)):
    """four all-pass stages, trapezoidal rule, Newton to convergence. kf = 10k / feedback resistor (0 = script)"""
    N, B = u.shape; gc = 2 * C * fs; s = np.zeros((4, B)); X = np.zeros((4, B)); w = np.zeros((N, B)); fb = np.zeros(B)
    for n in range(N):
        for outer in range(1 if kf == 0 else 30):
            i = u[n]; S = []
            for k in range(4):
                x = X[k]
                for _ in range(30):
                    j, g = jfet(x, vo[n] + dvo[k]); d = (gc * (i - x) + s[k] - x / R5 - j) / (gc + 1 / R5 + g); x = x + d
                    if np.abs(d).max() < 1e-12: break
                X[k] = x; S.append(-(2 * gc * (i - x) + s[k])); i = (2 + (kf if k == 1 else 0)) * x - i - (kf * fb if k == 1 else 0)
            e = np.abs(i - fb).max(); fb = fb + .6 * (i - fb) if kf else i
            if e < 1e-9: break
        s[:] = S; w[n] = i
    return w

def mixer(d, w, fs, bf=100., Is=1e-14, VT=0.02585):
    """Q5: R24 R27 150k from both signals, R26 150k collector to base, R28 56k, C9 47n into R29 150k. Output and rest voltages"""
    N, B = d.shape; G = 1 / 150e3; gc = 2 * 47e-9 * fs; o = np.zeros((N, B)); b = np.full(B, 4.5); c = np.full(B, 3.2); q = None
    for n in range(-1, N):
        a = 2 * VB if n < 0 else 2 * VB + d[n] + w[n]
        for _ in range(200):
            eb = np.exp((VB - b) / VT); ec = np.exp(np.minimum((c - b) / VT, 40)); ic = Is * (eb - ec); ib = Is * (eb - 1) / bf + Is * (ec - 1) / 4; iout = 0 if n < 0 else (c * gc - q) / (1 + gc * 150e3)
            F1 = a * G + ib + (c - b) * G - 2 * b * G; F2 = ic + (b - c) * G - c / 56e3 - iout - Is * (ec - 1) / 4
            gb, gm = -Is * eb / VT / bf - Is * ec / VT / 4, -Is * (eb - ec) / VT; J11 = gb - 3 * G; J12 = G + Is * ec / VT / 4; J21 = gm + G + Is * ec / VT / 4; J22 = -Is * ec / VT * 1.25 - G - 1 / 56e3 - (0 if n < 0 else gc / (1 + gc * 150e3))
            D = J11 * J22 - J12 * J21; db = -(F1 * J22 - J12 * F2) / D; dc = -(J11 * F2 - J21 * F1) / D; db = np.clip(db, -.05, .05); dc = np.clip(dc, -.5, .5); b = b + db; c = c + dc
            if max(np.abs(db).max(), np.abs(dc).max()) < 1e-11: break
        if n < 0: rest = (b[0], c[0]); q = c * gc
        else: vo = (c * gc - q) / (1 + gc * 150e3) * 150e3; i = vo / 150e3; q = gc * (c - vo) * 1. + i; q = gc * (c - vo) + i; o[n] = vo
    return o, rest


# ---------------------------------------------------------------- 2. the recipe
f32 = np.float32
VFS = 0.10                        # volts at the pedal's input for 1.0
def wave(p, rise=.51):
    """one period of the charge on C7, 0..1, p = phase 0..1: two exponential arcs, each as x (1.252 - 0.252 x)"""
    up = p < rise; x = np.where(up, p / rise, (p - rise) / (1 - rise)); y = x * (1.252 - .252 * x); return np.where(up, y, 1 - y)

class Recipe:
    KN, G5, Z = f32(K / (2 * C * 44100)), f32(1 / (R5 * 2 * C * 44100)), f32(0)
    HI, HO = f32(2 * np.pi * 33.2 / 44100), f32(2 * np.pi * 22.6 / 44100)
    def __init__(s, B, dvo=np.zeros(4)): s.z = np.zeros((4, B), f32); s.x = np.zeros((4, B), f32); s.hi = np.zeros(B, f32); s.ho = np.zeros(B, f32); s.dvo = dvo.astype(f32)
    def tick(s, u, vo, hp=True, wet=f32(.5)):
        """u in volts, vo in volts. Returns the sum, volts (both signals halved)"""
        KN, G5 = s.KN, s.G5
        if hp: s.hi = s.hi + s.HI * (u - s.hi); u = u - s.hi
        i = u
        for k in range(4):
            v = vo + s.dvo[k]; x0 = s.x[k]; m = np.minimum(x0, v); x = x0 + (i + s.z[k] - x0 * (1 + G5) - KN * m * (v - f32(.5) * m)) / (1 + G5 + KN * (v - m))
            s.z[k] = -(f32(2) * (i - x) + s.z[k]); s.x[k] = x; i = f32(2) * x - i
        y = f32(.5) * u + wet * i
        if hp: s.ho = s.ho + s.HO * (y - s.ho); y = y - s.ho
        return y
    def run(s, u, vo, hp=False): return np.array([s.tick(u[n].astype(f32), f32(vo[n]), hp) for n in range(len(u))], float)


# ---------------------------------------------------------------- 3. numbers
def harm(y, f, fs, nh=3):
    t = np.arange(len(y)) / fs; M = [np.ones(len(y))]
    for k in range(1, nh + 1): M += [np.cos(2 * np.pi * f * k * t), np.sin(2 * np.pi * f * k * t)]
    c = np.linalg.lstsq(np.array(M).T, y, rcond=None)[0]; return np.hypot(c[1::2], c[2::2])
fbreak = lambda vo: (K * vo + 1 / R5) / (2 * np.pi * C)

def main():
    print('== LFO from the drawn values (741 output 1.9 to 8.1 V [assumed])')
    for P in (0, 10e3, 50e3, 150e3, 500e3):
        R = 4700 + P; h = 2e-5 if R < 60e3 else 1e-4; o = lfo(R, max(1.2, 24 * R * 15e-6), h); q = o[len(o) // 3:]; up = np.where((q[:-1, 1] < 5) & (q[1:, 1] >= 5))[0]; T = np.diff(up).mean(); q = q[-int(T):]
        print('  Speed pot %6.0f ohm: %.3f Hz, C7 %.2f to %.2f V, gate travel %.3f Vpp, rising %.0f %%' % (P, 1 / T / h, q[:, 0].min(), q[:, 0].max(), np.ptp(q[:, 2]), 100 * np.mean(np.diff(q[:, 0]) > 0)))
    print('== Sweep: gate above pinch-off, break frequency, notches at 0.414 and 2.414 times')
    for v in (VOMIN, VOMIN + SWING / 4, VOMIN + SWING / 2, VOMIN + SWING * .75, VOMIN + SWING): print('  vo %.3f V  break %5.0f Hz  notches %4.0f and %5.0f Hz   channel %.0f ohm' % (v, fbreak(v), .41421 * fbreak(v), 2.41421 * fbreak(v), 1 / (K * v)))
    fs = 352800.
    print('== Output transistor, both inputs in phase')
    t = np.arange(int(fs * .02))[:, None] / fs; a = np.array([.05, .1, .2, .5, 1., 1.5]); u = a * np.sin(2 * np.pi * 1000 * t); o, rest = mixer(u, u, fs); print('  rest: base %.2f V, collector %.2f V below the zener rail of 5.1' % rest)
    for i, q in enumerate(a): h = harm(o[-3528:, i], 1000., fs); print('  %.2f V: gain %.2f dB (inverted), H2 %.1f, H3 %.1f dB' % (q, dB(h[0] / q), dB(h[1] / h[0]), dB(h[2] / h[0])))
    print('== Four stages plus dry, halved: gain, H2, H3 in dB re the INPUT; circuit, then recipe at 44.1 kHz')
    T = [(v, f, a) for v in (.030, .183, .336) for f in (100., 300., 1000., 3000., 8000.) for a in (.1, 1., 3.)]; v, f, a = np.array(T).T
    def go(fs, fn): t = np.arange(int(fs * .04))[:, None] / fs; u = a * VFS * np.sin(2 * np.pi * f * t); return u, fn(u, np.broadcast_to(v, u.shape))
    u, w = go(fs, lambda u, V: stages(u, V, fs)); y = .5 * (u + w); _, q = go(44100., lambda u, V: Recipe(len(v)).run(u, V))
    for i, c in enumerate(T):
        n = 3 if f[i] < 6000 else 2; A = dB(harm(y[-int(fs * .02):, i], f[i], fs, n) / (a[i] * VFS)); B = dB(harm(q[-882:, i], f[i], 44100., n) / (a[i] * VFS)); print('  vo %.3f %5.0f Hz level %.1f ' % c, A, B)
    print('== Response at three points of the sweep, level 0.01, dB (circuit law, exact) and recipe minus it')
    fr = np.array([50, 100, 200, 400, 800, 1600, 3200, 6400, 12800.])
    for v0 in (.030, .183, .336):
        s = 1j * fr / fbreak(v0); H = dB(.5 * (1 + ((s - 1) / (s + 1)) ** 4)); x = np.zeros((16384, 1)); x[0] = .01 * VFS; r = Recipe(1).run(x, np.full((16384, 1), v0))[:, 0] / (.01 * VFS)
        print('  vo %.3f' % v0, H, '|', dB([np.sum(r * np.exp(-2j * np.pi * k / 44100 * np.arange(16384))) for k in fr]) - H)
    print('== Block version: 22k from stage 4 to the inverting input of stage 2, vo 0.183, 1 mV sines'); fr = np.array([50, 100, 200, 330, 500, 800, 1100, 1650, 2500, 5000, 10000.]); fs2 = 176400.
    t = np.arange(int(fs2 * .06))[:, None] / fs2; u = .001 * np.sin(2 * np.pi * fr * t); w = stages(u, np.full(u.shape, .183), fs2, 10 / 22.); print('  f     ', fr); print('  script', dB(.5 * (1 + ((1j * fr / fbreak(.183) - 1) / (1j * fr / fbreak(.183) + 1)) ** 4))); print('  block ', dB(np.array([harm(.5 * (u + w)[-int(fs2 * .02):, i], g, fs2)[0] for i, g in enumerate(fr)]) / .001))
    print('== Unmatched JFETs, pinch-off +10 -7 +4 -8 mV, against matched: deepest points')
    f = np.geomspace(60, 6000, 4000); d = np.array([.010, -.007, .004, -.008])
    for v0 in (.030, .183, .336):
        for nm, dd in (('matched', 0 * d), ('spread ', d)):
            H = 1.; 
            for k in range(4): s = 1j * f / fbreak(v0 + dd[k]); H = H * (s - 1) / (s + 1)
            y = dB(.5 * (1 + H)); m = np.where((y[1:-1] < y[:-2]) & (y[1:-1] < y[2:]))[0] + 1; print('  vo %.3f %s notches at' % (v0, nm), np.round(f[m]))
if __name__ == '__main__': main()
