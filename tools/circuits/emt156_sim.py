#!/usr/bin/env python3
"""emt156_sim.py - reference simulation of the EMT 156 PDM compressor-limiter (Filliformes, MIT).

    python tools/circuits/emt156_sim.py          everything: 5 to 8 minutes, prints the acceptance table of docs/circuits/emt156.md
    python tools/circuits/emt156_sim.py fast     only the static parts: response, pulse-width law, gain cell, limiter detector (10 s)

Parts and values: EMT 156 / 156 TV manual, March 1978, main diagram (PDF page 34), compared with the board drawings (pages 36 to 44).
(plain python: scipy is installed for the user, which -I would hide; the script reads no file)
Four independent pieces:
  1. AC      small-signal nodal analysis of the audio path
  2. PDM     control voltage -> pulse width, from the three differentiators and the comparator
  3. CELL    one 5 us switching period of the diode gain cell, nanosecond steps: distortion
  4. Machine the complete compressor and limiter control loop in the time domain, one state per capacitor, 176.4 kHz
     Recipe  the 44.1 kHz float32 model for the module, compared with Machine
Device data are ASSUMPTIONS (typical sheets): 1N4154 Is 4.35 nA n 1.906; BC108B Is 18 fA beta 300; 2N3906 Is 1.4 fA beta 150; ASY26 Is 2 uA beta 50;
OA182 Is 0.5 uA, 30 mV per e-fold. Levels: 0 dB = nominal line level = 0.2 V rms at the gain cell = 1.1 V rms on each half of the output transformer primary.
Digital: a sine that peaks at 1.0 is +6.02 dB."""
import sys, time
import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq, fsolve
from scipy.signal import resample_poly
VT = .02585; IS, NVT = 4.35e-9, 1.906 * VT                       # thermal voltage; 1N4154
dB = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-12))

# ------------------------------------------------------------------ 1. audio path, small signal
class AC:
    def __init__(s): s.n = {}; s.e = []
    def i(s, a): return -1 if a == '0' else s.n.setdefault(a, len(s.n))
    def r(s, a, b, R): s.e.append((s.i(a), s.i(b), lambda w: 1 / R))
    def c(s, a, b, C): s.e.append((s.i(a), s.i(b), lambda w: 1j * w * C))
    def l(s, a, b, L, Rs): s.e.append((s.i(a), s.i(b), lambda w: 1 / (Rs + 1j * w * L)))
    def q(s, c, b, e, Ic, beta=200, fT=200e6, Cmu=4e-12):
        gm = Ic / VT; s.r(b, e, beta / gm); s.c(b, e, gm / (2 * np.pi * fT)); s.c(b, c, Cmu); s.r(c, e, 80 / Ic); s.e.append((s.i(c), s.i(e), s.i(b), s.i(e), gm))
    def h(s, f, src, out):
        N = len(s.n); A = np.zeros((N + 1, N + 1), complex); w = 2 * np.pi * f          # last row and column = ground
        for e in s.e:
            if len(e) == 3: a, b, y = e; y = y(w); A[a, a] += y; A[b, b] += y; A[a, b] -= y; A[b, a] -= y
            else: c, x, b, y, g = e; A[c, b] += g; A[c, y] -= g; A[x, b] -= g; A[x, y] += g
        A = A[:N, :N]; k = s.i(src); A[k] = 0; A[k, k] = 1; v = np.zeros(N, complex); v[k] = 1
        return np.linalg.solve(A, v)[s.i(out)]

def audio_path():
    a = AC()                                                     # T1 follower, T2-T4 inverting amplifier; R2 at mid travel (3k source)
    a.r('src', 'w', 3e3); a.c('w', 'b1', 1e-6); a.c('b1', '0', 150e-12); a.r('b1', '0', 33e3); a.q('0', 'b1', 'e1', 8.3e-3); a.r('e1', '0', 1e3); a.c('e1', '0', 1.5e-9)
    a.c('e1', 'x', 100e-6); a.r('x', 'b2', 2.2e3); a.r('b2', '0', 270e3); a.q('0', 'b2', 'e', 1.45e-3, 180); a.q('b4', '0', 'e', 1.45e-3, 180); a.r('e', '0', 3.3e3)
    a.r('b4', '0', 470); a.q('o', 'b4', '0', 40e-3, 100, 100e6, 8e-12); a.c('b4', 'o', 18e-12); a.r('o', '0', 248); a.r('b2', 'o', 1.5e3); a.c('b2', 'o', 3.3e-9); a.c('o', '0', 48.5e-9); a.r('o', '0', 690)
    b = AC()                                                     # T8 summing amplifier and the LC low-pass
    b.r('src', 'b', 2.2e3); b.r('b', '0', 2.2e3); b.r('b', '0', 4.7e3); b.q('o', 'b', '0', 12e-3, 300, 300e6, 2.5e-12); b.r('o', '0', 470); b.r('b', 'o', 4.7e3); b.c('b', 'o', 560e-12)
    b.c('o', 'p', 25e-6); b.r('p', '1', 1e3); b.c('1', '0', 3.9e-9); b.l('1', '2', 4.89e-3, 15); b.c('1', '2', 125e-12); b.c('2', '0', 7.8e-9); b.l('2', '3', 4.94e-3, 15); b.c('2', '3', 39e-12)
    b.c('3', '0', 3.9e-9); b.r('3', '0', 1e3); b.c('3', 'y', 10e-6); b.r('y', '0', 9.88e3)
    c = AC()                                                     # T9-T14 output amplifier, 600 ohm load seen as 300 ohm per half primary; transformer = ideal
    c.q('c9', 'src', 'e', 1.4e-3, 300); c.q('0', 'b', 'e', 1.4e-3, 300); c.r('e', '0', 3.3e3); c.r('c9', '0', 1e3); c.q('v', 'c9', '0', 10e-3, 180); c.c('c9', 'v', 18e-12); c.r('v', 'z', 220); c.r('z', '0', 1e3)
    c.r('z', 'b', 10e3); c.c('z', 'b', 330e-12); c.c('b', 'm', 250e-6); c.r('m', '0', 27); c.r('m', 'B', 1.5e3); c.q('A', 'z', 'ea', 65e-3, 100, 100e6, 8e-12); c.q('B', '0', 'eb', 65e-3, 100, 100e6, 8e-12)
    c.r('ea', 't', 18); c.r('eb', 't', 18); c.r('t', '0', 5e3); c.r('A', '0', 250); c.c('A', '0', 15e-9); c.r('B', '0', 300); c.c('B', '0', 15e-9)
    return lambda f: a.h(f, 'src', 'o') * b.h(f, 'src', 'y') * c.h(f, 'src', 'B')

def recipe_response(f):
    z = np.exp(-2j * np.pi * f / 44100); return (1 - z) / (1 - .999074 * z) * (.91296 + .19437 * z) / (1 + .10733 * z)

# ------------------------------------------------------------------ 2. pulse-width law
def pulse_width(V, r112, r118, dV=4.5):
    """C52 R119, C54 R120, C56 R123 into R122; comparator uA710; width limited to 4 us by the 1 us recharge"""
    A = .82 * dV; v14 = lambda t: -A * (np.exp(-t / 2.7e-6) / 1.5 + np.exp(-t / .264e-6) / 2.2 + np.exp(-t / 33e-9) / 1.5)
    v2 = -V * (1200 + r112) / 2200 * 12 / 12.82 - .82 / 12.82 * 10 * r118
    return min(brentq(lambda t: v14(t) - v2, 1e-11, 5e-5), 4e-6)

# ------------------------------------------------------------------ 3. gain cell
def cell_harmonics(pk, width, C=6e-12, tt=1.5e-9, h=1e-10):
    """node 1: R15 680 to +10 V, diodes to the audio node and to -4.7 V, T5 sinks 46 mA except during the pulse. 
    C (stray) and tt (diode storage) are not published: they are the largest that respect the maker's 'under 1 %' with +20 dB in and 20 dB of limiting (last line of the printout)."""
    va = pk * np.sin(2 * np.pi * np.arange(32) / 32); Is, n, Vz = 2e-9, .047, -4.7; v = np.full(32, Vz - .75); area = np.zeros(32)
    ex = lambda x: np.exp(np.clip(x / n, -60, 30))
    def step(v, isw):
        x = v.copy(); q0 = tt * Is * (ex(v - va) - ex(Vz - v))
        for _ in range(12):
            e1, e2 = ex(x - va), ex(Vz - x); f = (C * (x - v) + tt * Is * (e1 - e2) - q0) / h - (10 - x) / 680 + isw + Is * (e1 - e2) + (x - .65) / 2200
            d = np.clip(-f / ((C + tt * Is * (e1 + e2) / n) / h + 1 / 680 + Is * (e1 + e2) / n + 1 / 2200), -.15, .15); x += d
            if abs(d).max() < 1e-9: break
        return x
    for _ in range(300): v = step(v, 46e-3)
    low = v.copy()
    for k in range(int((width + 100e-9) / h)):
        t = k * h; s = min(t / 5e-9, 1) if t < width else max(0, 1 - (t - width) / 5e-9); v = step(v, 46e-3 * (1 - s)); area += (v - low) * h
    X = np.fft.rfft(area) / 16; return abs(X[1]) / pk, dB(X[2] / X[1]), dB(X[3] / X[1])

# ------------------------------------------------------------------ 4. limiter detector T51-T57, T62: static curve
U0 = 1.556                                                       # V peak on one half primary at 0 dB
def limiter_table(ath, R168=1250., R188=680., bn=300., bp=50.):
    """ath = wanted threshold in volts peak -> the R152+R153 that gives it. Returns excursion u, charging current of C78, voltage at test point 22"""
    q = (ath - .1) / 51.03; Rb = 5600 + R168; Rt = Rb * q / (1 - q); Vth, Rth = 10 - 20 * Rt / (Rt + Rb), Rt * Rb / (Rt + Rb); U, I, V = [], [], []
    vbe = lambda i, Is=1.8e-14: VT * np.log(i / Is + 1)
    for v22 in np.concatenate([np.linspace(-9.99, .2, 60), np.linspace(.21, 4.6, 700)]):
        e57 = lambda vb: 0. if vb < .4 else brentq(lambda i: vb - vbe(i) - i * 1e3, 0, .02)
        vb = 0. if v22 <= 0 else brentq(lambda vb: IS * (np.exp(min((v22 - vb) / NVT, 60)) - 1) - vb / 330 - e57(vb) / bn, -.01, v22 + .001)
        ic = e57(vb); i22 = (v22 + 10) / 8200 + (vb / 330 + ic / bn if v22 > 0 else 0)
        ic = min(ic, (9.9 - (vb - vbe(ic) if ic > 0 else 0)) / 1500); vr = 1500 * ic; i62 = 0.
        for _ in range(8):                                       # T62 and T59 bases load R213
            pn = lambda R: brentq(lambda x: vr - R * x - VT * np.log(x / 1.41e-15 + 1), 0, .1) if vr > .3 else 0.
            i62 = pn(R188); vr = max(0., 1500 * (ic - (i62 + pn(220.)) / 150))
        g = lambda i: i * (1 + 1 / bn) + vbe(i) / 1e4 - i22; i55 = brentq(g, 0, i22) if g(i22) > 0 and g(0) < 0 else 0.
        ip = max(i22 - i55, 1e-9); U.append(10 - (Vth - Rth * (ip * (1 + 1 / bp) + i55) - VT * np.log(ip / 2e-6 + 1)) + 8200 * ip / bp); I.append(i62); V.append(v22)
    return np.array(U), np.array(I), np.array(V)

# ------------------------------------------------------------------ 5. the machine
ROT = np.array([[0, -1.609], [1000, -2.872], [2000, -3.958], [3000, -4.910], [4000, -5.757], [5000, -6.520]])   # R96 -> rotation point, found with this simulation
def knob(a):
    """Bus Comp 0..1 -> COMPR. GAIN dB, COMPR. RATIO, COMPR. ROT. POINT dB, LIM. THRESHOLD dB"""
    return 18 * a, min(4., 2 + 3 * a), -6 + 4.5 * a, 7.5 - 15 * a if a < .5 else -4 * (a - .5)

class Machine:
    """len(knobs) stereo-linked units side by side. man = MAN release resistance (R194+R195 and R149+R150) or 0 = AUTO"""
    def __init__(s, knobs, man, h, tert=1.32, Ra=468., x141=139., R188=680.):
        S = len(knobs); s.h = h; P = np.array([knob(a) for a in knobs]); G, K, rot, T = P.T; s.man = np.asarray(man, float); s.tert, s.Ra, s.x = tert, Ra, x141
        s.vcl = 3.6 - G / 6; s.A = (K - 1) / .0866                # Gr60 floor; gain of T47-T49: 1 + (R143 + R148)/(R138 + R139)
        s.ug = np.linspace(0, 14, 4096); s.TI, s.TV = np.zeros((S, 4096)), np.zeros((S, 4096)); mem = {}
        for k in range(S):
            if T[k] not in mem: mem[T[k]] = limiter_table(U0 * 10 ** (T[k] / 20), R188=R188)
            u, i, v = mem[T[k]]; s.TI[k], s.TV[k] = np.interp(s.ug, u, i), np.interp(s.ug, u, v)
        R96 = np.interp(-rot, -ROT[:, 1], ROT[:, 0]); s.lg = np.linspace(np.log(1e-7), np.log(3e-2), 2048); s.TL = np.zeros((S, 2048))
        for k in range(S):                                       # log amplifier Gr38-42, reference chain Gr43-47 fed from -1.15 V through R135 + R96 + R97
            v17 = 5 * NVT * np.log((np.exp(s.lg) + 1.2e-6) / IS + 1); lo, hi = np.full(2048, -1.15 + 1e-9), np.full(2048, 6.)
            for _ in range(60): m = .5 * (lo + hi); p = v17 - 5 * NVT * np.log((m + 1.15) / (5950 + R96[k]) / IS + 1) > m; lo, hi = np.where(p, m, lo), np.where(p, hi, m)
            s.TL[k] = lo
        # C11 pole, then R26 C14 L1|C15 C16 L2|C17 C18|R27 : the filter sits inside the feedback loop
        M = np.diag([3.9e-9 + 125e-12, 7.8e-9 + 164e-12, 3.9e-9 + 39e-12, 4.89e-3, 4.94e-3, 1.]); M[0, 1] = M[1, 0] = -125e-12; M[1, 2] = M[2, 1] = -39e-12
        Q = np.zeros((6, 6)); w = 1 / (4.7e3 * 560e-12); Q[0, 0] = Q[2, 2] = -1e-3; Q[0, 3] = -1; Q[1, 3] = 1; Q[1, 4] = -1; Q[2, 4] = 1; Q[3, 0] = 1; Q[3, 1] = -1; Q[4, 1] = 1; Q[4, 2] = -1; Q[0, 5] = 1e-3; Q[5, 5] = -w
        Q = np.linalg.solve(M, Q); s.Ad = expm(Q * h); s.bd = np.linalg.solve(Q, s.Ad - np.eye(6)) @ np.array([0, 0, 0, 0, 0, w])
        z = np.zeros(S); s.X = np.zeros((6, S)); s.pre = z.copy(); s.hp = z.copy(); s.vi = s.v25 = s.v79 = s.vcl.copy(); s.v66 = z.copy(); s.v23 = z - 9.16; s.v70 = z - .4; s.v71, s.va, s.vb, s.vv = z.copy(), z.copy(), z.copy(), z.copy()
        s.ix = np.arange(S); s.a1, s.a2 = 1 - np.exp(-h / (1.5e3 * 3.3e-9)), 1 - np.exp(-h / (6.8e-9 * 1363)); s.ah = 2 * np.pi * 6.5 * h
    def look(s, T, x, x0, dx): p = np.clip((x - x0) / dx, 0, T.shape[1] - 1.001); i = p.astype(int); p -= i; return T[s.ix, i] * (1 - p) + T[s.ix, i + 1] * p
    def step(s, e):                                              # e: digital level of the louder channel
        h = s.h; ex, mn = np.exp, np.minimum; e = e * 2 * U0; s.hp += s.ah * (e - s.hp); s.pre += s.a1 * (e - s.hp - s.pre); s.vi = s.vi + s.a2 * (s.v25 - s.vi)
        g = 10 ** ((18 - 6 * (s.vi - .6)) / 20); s.X = s.Ad @ s.X + np.outer(s.bd, g * s.pre - 1.607e-4 * s.pre * s.pre); y = 2 * s.X[2]; a = abs(y)
        i62 = np.minimum(s.look(s.TI, a, 0, s.ug[1]), np.maximum(0, (9.9 - s.v25) / 680)); v22 = s.look(s.TV, a, 0, s.ug[1])
        i58 = np.maximum(0, -4.6 - s.v23) / 1.2e6; s.v23 = s.v23 + h / 3.3e-6 * (np.maximum(0, v22 - 1.05 - s.v23) / 5.6e3 - (s.v23 + 10) / 220e3 + i58); auto = s.man == 0; i58 = np.where(auto, i58, 0)
        w = a * s.tert; vx = np.maximum(w - .03 * np.log(np.maximum(w, 1e-9) / 51.7e3 / .5e-6 * .8 + 1), 0); s.v66 += h / 4.7e-6 * ((vx - s.v66) / 4.7e3 - s.v66 / s.Ra)
        z = s.look(s.TL, np.log(np.maximum(s.v66 / s.Ra, 1e-7)), s.lg[0], s.lg[1] - s.lg[0]); v49 = np.clip(s.A * z, -9.8, 9); up = 510 + s.x; voc = (v49 * up + 4700) / (470 + up)
        gt, ga, gb, gr, g7 = (470 + up) / (470 * up), .47e-6 / h, .15e-6 / h, 1 / 220e3, 1 / 37e3; A, B, V = s.va.copy(), s.vb.copy(), s.vv.copy(); n = NVT
        for _ in range(25):                                      # Gr51, Gr54, Gr52+53 with C72, C73 and node 20
            e1, e4, e2 = ex(mn((V - A) / n, 25)), ex(mn((V - B) / n, 25)), ex(mn((B - A) / 2 / n, 25)); g1, g4, g2 = IS * e1 / n + 1e-12, IS * e4 / n + 1e-12, IS * e2 / 2 / n + 1e-12
            fa = ga * (A - s.va) - IS * (e1 - 1) - IS * (e2 - 1) + (A - s.v71) * gr; fb = gb * (B - s.vb) - IS * (e4 - 1) + IS * (e2 - 1) + i58 / 250; fv = (V - voc) * gt + IS * (e1 + e4 - 2) + (V - s.v70) * g7
            J = gt + g1 + g4 + g7; aa, ab, bb = ga + g1 + g2 + gr - g1 * g1 / J, -g2 - g1 * g4 / J, gb + g4 + g2 - g4 * g4 / J; ra, rb = fa + g1 * fv / J, fb + g4 * fv / J; D = aa * bb - ab * ab
            da, db = -(ra * bb - ab * rb) / D, -(aa * rb - ab * ra) / D; dv = (-fv + g1 * da + g4 * db) / J; m = np.maximum(np.maximum(abs(da), abs(db)), abs(dv)); k = np.minimum(1, .25 / np.maximum(m, 1e-12)); A += k * da; B += k * db; V += k * dv
            if m.max() < 1e-5: break
        s.va, s.vb, s.vv = A, B, V; Rm = np.where(auto, 1, s.man); i146 = np.where(auto, np.maximum(0, s.v71 - s.v70 - .28) / 1e6, (s.v71 + 10) / Rm)
        s.v71 = np.maximum(s.v71 + h / 3.3e-6 * ((A - s.v71) * gr - i146), -.5); s.v70 = s.v70 + h / 10e-6 * ((np.maximum(V, -.5) - s.v70) * g7 + np.where(auto, i146, 0)); x = s.v25.copy(); c = .47e-6 / h
        for _ in range(25):                                      # C78 with T62, T58, T50, Gr60 and R189
            e5, e6 = 1.8e-14 * ex(mn((B - x) / VT, 28)), IS * ex(mn((s.vcl + .34 - x) / n, 25)); d = mn(np.maximum(-(c * (x - s.v25) - i62 + i58 + 45e-9 - e5 - e6 + (x - s.v79) * gr) / (c + e5 / VT + e6 / n + gr), -.1), .1); x += d
            if abs(d).max() < 1e-5: break
        s.v25 = x; s.v79 = s.v79 + h / 1e-6 * ((x - s.v79) * gr - np.where(auto, 0, (s.v79 + 10) / Rm)); return y / (2 * U0), 18 - 6 * (s.vi - .6)

# ------------------------------------------------------------------ 6. the recipe (docs/circuits/emt156.md), float32, 44.1 kHz
class Recipe:
    def __init__(s, knobs, man):
        f = np.float32; P = np.array([knob(a) for a in knobs]); G, K, rot, T = P.T; S = len(knobs); z = np.zeros(S, f); man = np.asarray(man, float)
        s.vfloor = f(3.6 - G / 6); s.A = f((K - 1) / .0866); s.irot = f(1 / ((1.30755 * 10 ** (rot / 20) - .085) * 468 / 5168)); s.iath = f(1 / (U0 * 10 ** (T / 20) - .1)); s.rm = f(np.where(man > 0, 1 / np.maximum(man, 1), 0))
        s.x1, s.u1, s.f1, s.v66, s.va, s.vb, s.v71 = (z.copy() for _ in range(7)); s.v25 = s.v25o = s.v79 = s.vfloor.copy(); s.v23 = z + f(-9.16); s.v70 = z + f(-.4); s.k = 0
    @staticmethod
    def diode(c, v, lk):                                         # a 1N4154 from v charges the capacitor at c during one sample; lk = ln(T Is / (n Vt C))
        d = v - c; a = v + NVT * np.log(np.exp(np.clip(-d / NVT, -60, 60)) + np.exp(lk)) - c; a = np.where(a > .0066, .0066 + (a - .0066) * .118, a); return np.where((d > .15) & (a > 0), c + a, c).astype(np.float32)
    def step(s, x):
        f = np.float32; x = x.astype(f); u = x - s.x1 + f(.999074) * s.u1; w = f(.91296) * u + f(.19437) * s.u1 - f(.10733) * s.f1; s.x1, s.u1, s.f1 = x, u, w
        vc = np.minimum(s.v25 + f(.22) * (s.v25o - s.v25), f(7.27)); s.v25o = s.v25; g = np.exp2((f(3.6) - vc) * f(.9965784)); y = g * w - f(5e-4) * w * w; a = f(3.112) * abs(y)
        q = (a - f(.1)) * s.iath; i62 = np.clip(np.maximum(np.maximum(1.6e-3 * (q - .995), 3.6e-3 * (q - 1.013)), 4.7e-3 * (q - 1.034)), 0, 5.62e-3)
        v22 = np.minimum(np.minimum(-10 + 61.1 * (q - .392), -1.05 + 2.72 * q), 4.6); s.v23 = (s.v23 + np.maximum(0, v22 - 1.05 - s.v23) * f(1 / (44100 * 5.6e3 * 3.3e-6))).astype(f)
        r = np.maximum(f(1.32) * a - f(.085), 0); s.v66 = (s.v66 + ((r - s.v66) / 4.7e3 - s.v66 / 468) / (44100 * 4.7e-6)).astype(f)
        lam = np.log(s.v66 * s.irot + f(.006)); v20 = .58 * np.clip(s.A * lam * (.2067 + .0048 * lam), -9.8, 9) + 4.2
        s.va, s.vb = s.diode(s.va, v20, -12.37), s.diode(s.vb, v20, -11.22); t = s.vb - .52 - s.v25; v = s.v25 + np.where(t > .104, t - .10, np.maximum(0, t) * .04) + i62 / (44100 * .47e-6); s.k += 1
        if s.k % 8 == 0:
            T8 = 8 / 44100; auto = s.rm == 0; i58 = np.maximum(0, -4.6 - s.v23) / 1.2e6; s.v23 = (s.v23 + T8 / 3.3e-6 * (i58 - (s.v23 + 10) / 220e3)).astype(f); i58 = np.where(auto, i58, 0)
            d = s.vb - s.va; nb = np.where(d > .2, np.minimum(s.vb, s.va - 2 * NVT * np.log(np.exp(-np.maximum(d, 0) / 2 / NVT) + 5.34e-5)), s.vb); s.va = s.va + (s.vb - nb) * .31915; s.vb = nb.astype(f)
            ia = (s.va - s.v71) / 220e3; i146 = np.where(auto, np.maximum(0, s.v71 - s.v70 - .28) / 1e6, (s.v71 + 10) * s.rm); s.va = (s.va - T8 / .47e-6 * ia).astype(f); s.v71 = (s.v71 + T8 / 3.3e-6 * (ia - i146)).astype(f)
            s.v70 = (s.v70 + T8 / 10e-6 * ((np.maximum(v20, -.5) - s.v70) / 37e3 + np.where(auto, i146, 0))).astype(f); i9 = (v - s.v79) / 220e3; s.v79 = (s.v79 + T8 * 1e6 * (i9 - (s.v79 + 10) * s.rm)).astype(f)
            v = np.maximum(v - T8 / .47e-6 * (i9 + i58 + 45e-9), s.vfloor)
        s.v25 = np.asarray(v, f); return y, 6 * (3.6 - vc)

# ------------------------------------------------------------------ report
def harm(y, f): n = 8820; X = abs(np.fft.rfft(y[-n:] * np.hanning(n))); p = lambda k: X[int(round(k * f * .2)) - 1:int(round(k * f * .2)) + 2].max(); return dB(p(2) / p(1)), dB(p(3) / p(1))
def drums(t):
    """synthetic bar: kick every 0.5 s, snare-like hit between, ticks on 16ths. Fixed, so that the C code can be tested with the same signal"""
    y = 0 * t
    for k in range(4):
        u = t - .05 - .5 * k; p = u >= 0; y += p * .30 * np.sin(2 * np.pi * 71.6 * u) * np.exp(-np.maximum(u, 0) / .045)
        u = u - .25; p = u >= 0; y += p * .42 * (np.sin(2 * np.pi * 239 * u) + .5 * np.sin(2 * np.pi * 1830 * u)) * np.exp(-np.maximum(u, 0) / .012)
    for k in range(16): u = t - .05 - .125 * k; p = u >= 0; y += p * .10 * np.sin(2 * np.pi * 4000 * u) * np.exp(-np.maximum(u, 0) / .006)
    return y

def static_report():
    H = audio_path(); r = abs(H(1000.)); print('1. response, dB re 1 kHz (circuit | recipe)')
    for f in (30, 50, 100, 1000, 3000, 5000, 8000, 10000, 12000, 15000, 18000, 20000): print('   %5d Hz  %6.2f | %6.2f' % (f, dB(H(f) / r), dB(recipe_response(f) / recipe_response(1000.))))
    for f in (180e3, 200e3, 220e3, 400e3): print('   %5.0f kHz %6.1f' % (f / 1e3, dB(H(f) / r)), end='')
    print('\n2. pulse-width law after the two service trims (4000 ns at +0.6 V, 500 ns at +3.6 V): gain, and distance from 6 dB per volt')
    p = fsolve(lambda p: [1e6 * (pulse_width(.62, p[0] * 100, p[1]) - 3.95e-6), 1e7 * (pulse_width(3.6, p[0] * 100, p[1]) - .5e-6)], [1.6, .33])
    print('   R112 = %.0f ohm, R118 at %.2f of its travel:' % (p[0] * 100, p[1]), '  '.join('%.1f V %.1f dB (%+.2f)' % (V, g, g - 18 + 6 * (V - .6)) for V in (1, 1.5, 2, 2.5, 3, 4, 4.5, 5, 5.5, 6) for g in [dB(pulse_width(V, p[0] * 100, p[1]) / .5e-6)]))
    print('3. gain cell: pulse, audio at the cell, second and third harmonic')
    for w, v in ((4e-6, .283), (500e-9, .283), (500e-9, .566), (200e-9, .566), (50e-9, 2.83)): g, a, b = cell_harmonics(v, w); print('   %4.0f ns  %.2f V peak  H2 %6.1f dB  H3 %6.1f dB' % (w * 1e9, v, a, b))
    print('4. limiter detector: dB over threshold -> C78 charging current mA, test point 22 V')
    for T in (0., 7.5):
        ath = U0 * 10 ** (T / 20); u, i, v = limiter_table(ath); print('   threshold %+.1f:' % T, '  '.join('%+d: %.3f %.1f' % (d, 1e3 * np.interp(ath * 10 ** (d / 20), u, i), np.interp(ath * 10 ** (d / 20), u, v)) for d in (-6, -5, -4, 0, 1, 2, 4, 6, 10)))

def dynamic_report():
    fs = 44100; t = np.arange(int(2.0 * fs)) / fs; tone = lambda f, L: 10 ** (L / 20) * np.sin(2 * np.pi * f * t); on = lambda a, b: (t >= a) & (t < b); S = []
    for a in (.25, .5, 1.): S.append(('gain', a, 0, 1000, tone(1000, -40), .10))
    for a, LL in ((.25, (-6, 0)), (.5, (-24, -18, -12, -6, 0)), (1., (-24, -18, -12, -6, 0))): S += [('static %d' % L, a, 0, 1000, tone(1000, L), .30) for L in LL]
    for f, L, a in ((50, -18, .5), (50, -6, .5), (50, 0, 1.), (100, -6, 1.)): S.append(('static %d' % L, a, 0, f, tone(f, L), .35))
    for a in (.5, 1.):
        for hold in (.005, .1, .5): S.append(('burst %g' % hold, a, 0, 1000, tone(1000, -6) * on(.05, .05 + hold), .5))
    for m in (2.2e6, 12.2e6): S.append(('burst 0.5', .5, m, 1000, tone(1000, -6) * on(.05, .55), .5))
    for per in (.125, .5): S.append(('hits %g' % per, 1., 0, 1000, tone(1000, -3) * ((t % per) < .005), .7))
    for a in (.5, 1.): S.append(('drums', a, 0, 0, drums(t), .4))
    kn, man = [s[1] for s in S], [s[2] for s in S]; X = np.array([s[4] for s in S]).T; OS = 4; XO = resample_poly(X, OS, 1, axis=0); t0 = time.time()
    M, R = Machine(kn, man, 1 / (fs * OS)), Recipe(kn, man); YM, GM = np.zeros_like(XO), np.zeros_like(X); YR, GR = np.zeros_like(X), np.zeros_like(X)
    for k in range(len(XO)):
        YM[k], g = M.step(XO[k])
        if k % OS == 0: GM[k // OS] = g
        if k % 88200 == 0: print('   circuit: %3d %%, %.0f s' % (100 * k / len(XO), time.time() - t0), file=sys.stderr)
    for k in range(len(X)): YR[k], GR[k] = R.step(X[k])
    YM = resample_poly(YM, 1, OS, axis=0)[:len(X)]; print('5. acceptance (circuit | recipe), levels in dBFS = dB peak re 1.0; [x] = outside the tolerance'); bad = 0
    def line(txt, a, b, tol, u='dB'):
        nonlocal bad; ok = abs(a - b) <= tol; bad += not ok; print('   %-66s %8.2f | %8.2f %-3s +-%.3g%s' % (txt, a, b, u, tol, '' if ok else '  [x]'))
    for k, (kind, a, m, f, x, tol) in enumerate(S):
        g, r = GM[:, k], GR[:, k]; nm = 'knob %.2f %s' % (a, 'MAN %.1fM ' % (m / 1e6) if m else ''); w = kind.split()
        if kind == 'gain': line(nm + '1 kHz at -40 dBFS: gain', g[-4410:].mean(), r[-4410:].mean(), tol)
        elif w[0] == 'static':
            line(nm + '%d Hz at %s dBFS: gain' % (f, w[1]), g[-4410:].mean(), r[-4410:].mean(), tol)
            if f < 1000 or (w[1] in ('0', '-6') and a != .25): (p2, p3), (q2, q3) = harm(YM[:, k], f), harm(YR[:, k], f); print('      harmonics H2 %.1f H3 %.1f | H2 %.1f H3 %.1f dB (H2 +-3; H3 under -70)' % (p2, p3, q2, q3))
        elif w[0] == 'burst':
            e = int(fs * (.05 + float(w[1]))); s = int(fs * .05); line(nm + 'burst %s s at -6 dBFS: lowest gain' % w[1], g[s:e].min(), r[s:e].min(), tol); line('      gain at its end', g[e - 5], r[e - 5], tol)
            for d in (3, 6): A, B = [np.argmax(q[e:] > q[e - 5] + d) / 44.1 if (q[e:] > q[e - 5] + d).any() else np.nan for q in (g, r)]; line('      release, %d dB back' % d, A, B, max(3, .12 * A), 'ms') if A == A and B == B else print('      release, %d dB back: more than %.0f ms' % (d, (len(t) - e) / 44.1))
        elif w[0] == 'hits': i = [int(q * float(w[1]) * fs) - 9 for q in range(1, int(2 / float(w[1])))]; line(nm + '5 ms hits at -3 dBFS every %s s: gain before 2nd hit' % w[1], g[i[0]], r[i[0]], tol); line('      gain before the last hit', g[i[-1]], r[i[-1]], tol)
        else:
            d = r - g; line(nm + 'synthetic drums: lowest gain', g[2000:].min(), r[2000:].min(), .9); line('      output rms', 10 * np.log10((YM[:, k] ** 2).mean()), 10 * np.log10((YR[:, k] ** 2).mean()), .3); line('      output peak', dB(YM[:, k]).max(), dB(YR[:, k]).max(), 1.5)
            line('      rms difference of the two gain traces', np.sqrt((d ** 2).mean()), 0, tol)
    print('   outside tolerance: %d.  %.0f s' % (bad, time.time() - t0))

if __name__ == '__main__':
    static_report()
    if 'fast' not in sys.argv[1:]: dynamic_report()
