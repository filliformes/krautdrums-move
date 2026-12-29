#!/usr/bin/env python3
"""ep3_sim.py: the Maestro Echoplex EP-3 (serial 12961 to 28591) from its drawing, as a reference for the C model.

    python -I ep3_sim.py            all reference numbers (some minutes)
    python -I ep3_sim.py quick      small-signal part only (about 10 s)

Nodal analysis with numpy: resistors, capacitors, inductors, bipolar transistors, one JFET. Values are read from the schematic
page `ep3_12961-28591.pdf`; device parameters and what they rest on are in docs/circuits/ep3.md. Filliformes, MIT.
"""
import sys, math
import numpy as np
np.seterr(all='ignore')
VT = 0.02585

# ---------------------------------------------------------------- a small batched nodal solver
class Net:
    def __init__(s): s.n = {'0': 0}; s.R = []; s.C = []; s.L = []; s.V = []; s.Q = []; s.J = []; s.D = []; s.T = []
    def i(s, a): return s.n.setdefault(a, len(s.n))
    def r(s, a, b, v): s.R.append((s.i(a), s.i(b), v))
    def c(s, a, b, v): s.C.append((s.i(a), s.i(b), v))
    def l(s, a, b, v, r=0.0, name=None): s.L.append((s.i(a), s.i(b), v, r, name))    # with its series resistance
    def v(s, name, a, b, dc=0.0): s.V.append((name, s.i(a), s.i(b), dc))
    def q(s, c, b, e, bf=200.0, Is=1e-14, br=4.0, va=100.0): s.Q.append((s.i(c), s.i(b), s.i(e), Is, bf, br, va))
    def j(s, d, g, so, idss, vp, lam=0.01): s.J.append((s.i(d), s.i(g), s.i(so), idss / vp**2, -vp, lam))
    def d(s, a, k, Is=1e-14, n=1.0): s.D.append((s.i(a), s.i(k), Is, n * VT))
    def t(s, p, g, k, law): s.T.append((s.i(p), s.i(g), s.i(k), law))          # triode, see echorec_sim.py
    def build(s):
        N = len(s.n); M = N + len(s.V) + len(s.L); G = np.zeros((M, M)); C = np.zeros((M, M)); s.N, s.M = N, M
        def st(A, a, b, y): A[a, a] += y; A[b, b] += y; A[a, b] -= y; A[b, a] -= y
        for a, b, v in s.R: st(G, a, b, 1 / v)
        for a, b, v in s.C: st(C, a, b, v)
        for k in range(1, N): G[k, k] += 1e-12
        s.b0 = np.zeros(M); s.src = {}
        for k, (nm, a, b, dc) in enumerate(s.V):
            m = N + k; G[a, m] += 1; G[b, m] -= 1; G[m, a] += 1; G[m, b] -= 1; s.b0[m] = dc; s.src[nm] = m
        s.il = {}
        for k, (a, b, v, r, nm) in enumerate(s.L):
            m = N + len(s.V) + k; G[a, m] += 1; G[b, m] -= 1; G[m, a] += 1; G[m, b] -= 1; G[m, m] -= r; C[m, m] -= v; s.il[nm] = m
        G[0, :] = 0; G[:, 0] = 0; C[0, :] = 0; C[:, 0] = 0; G[0, 0] = 1
        s.G, s.Cm = G, C
        S = sorted({k for t in s.Q for k in t[:3]} | {k for t in s.J for k in t[:3]} | {k for t in s.D for k in t[:2]} | {k for t in s.T for k in t[:3]} | {0}); m = {k: i for i, k in enumerate(S)}
        s.S = np.array(S); s.red = ([tuple(m[k] for k in t[:3]) + t[3:] for t in s.Q], [tuple(m[k] for k in t[:3]) + t[3:] for t in s.J], [tuple(m[k] for k in t[:2]) + t[2:] for t in s.D], [tuple(m[k] for k in t[:3]) + t[3:] for t in s.T])
        return s
    def nl(s, x, reduced=False):
        """device currents leaving each node, and their Jacobian, for a batch of solutions x[B, M] (or x[B, device nodes])"""
        B, M = x.shape; F = np.zeros((B, M)); J = np.zeros((B, M, M)); Q, JF, D, TR = s.red if reduced else (s.Q, s.J, s.D, s.T)
        def ex(v, vt, Is):                                                    # exponential, straight line above 1 mA..1 A
            vm = vt * math.log(0.3 / Is); e = np.exp(np.minimum(v, vm) / vt); hi = v > vm
            return Is * np.where(hi, e * (1 + (v - vm) / vt), e) - Is, Is * e / vt
        def add(a, i, *dv):
            F[:, a] += i
            for n, g in dv: J[:, a, n] += g
        for c, b, e, Is, bf, br, va in Q:
            i1, g1 = ex(x[:, b] - x[:, e], VT, Is); i2, g2 = ex(x[:, b] - x[:, c], VT, Is); k = 1 + (x[:, c] - x[:, b]) / va
            ic = (i1 - i2) * k - i2 / br; ib = i1 / bf + i2 / br
            db = (g1 - g2) * k - (i1 - i2) / va - g2 / br; de = -g1 * k; dc = g2 * k + (i1 - i2) / va + g2 / br
            hb = g1 / bf + g2 / br; he = -g1 / bf; hc = -g2 / br
            add(c, ic, (b, db), (e, de), (c, dc)); add(b, ib, (b, hb), (e, he), (c, hc)); add(e, -ic - ib, (b, -db - hb), (e, -de - he), (c, -dc - hc))
        for d, g, so, be, vto, lam in JF:
            vgs = x[:, g] - x[:, so]; vds = x[:, d] - x[:, so]; ov = np.maximum(vgs - vto, 0); sat = vds >= ov; vd = np.maximum(vds, 0)
            i = np.where(sat, be * ov**2, be * vd * (2 * ov - vd)) * (1 + lam * vd)
            gm = np.where(sat, 2 * be * ov, 2 * be * vd) * (1 + lam * vd)
            gd = np.where(sat, 0, 2 * be * (ov - vd)) * (1 + lam * vd) + np.where(sat, be * ov**2, be * vd * (2 * ov - vd)) * lam + 1e-9
            add(d, i, (g, gm), (d, gd), (so, -gm - gd)); add(so, -i, (g, -gm), (d, -gd), (so, gm + gd))
        for a, k, Is, vt in D:
            i, g = ex(x[:, a] - x[:, k], vt, Is); add(a, i, (a, g), (k, -g)); add(k, -i, (a, -g), (k, g))
        for p, g, k, law in TR:
            (ik, dg, da), (ig, dig) = law(x[:, g] - x[:, k], x[:, p] - x[:, k])
            add(p, ik - ig, (g, dg - dig), (p, da), (k, -dg - da + dig)); add(g, ig, (g, dig), (k, -dig)); add(k, -ik, (g, -dg), (p, -da), (k, dg + da))
        F[:, 0] = 0; J[:, 0, :] = 0; J[:, :, 0] = 0; return F, J
    def dc(s, step=0.5):
        s.build(); x = np.zeros((1, s.M))
        for scale in (0.02, 0.05, 0.1, 0.2, 0.4, 0.7, 1.0, 1.0):
            for _ in range(400):
                F, J = s.nl(x); r = x @ s.G.T + F - s.b0 * scale; dx = np.linalg.solve(s.G + J, -r[..., None])[..., 0]
                m = np.abs(dx[:, :s.N]).max(); x = x + dx * min(1.0, step / m if m > step else 1.0)
                if m < 1e-10: break
        s.x0 = x[0]; return {k: x[0, v] for k, v in s.n.items()}
    def ac(s, f, src, probes):
        """complex transfer from source `src` (1 V) to node names, or to the inductor current ('L', name)"""
        _, J = s.nl(s.x0[None]); A = (s.G + J[0])[None] + 2j * np.pi * np.asarray(f)[:, None, None] * s.Cm
        b = np.zeros((len(f), s.M, 1), complex); b[:, s.src[src], 0] = 1; X = np.linalg.solve(A, b)[..., 0]
        return [X[:, s.il[p[1]]] if isinstance(p, tuple) else X[:, s.n[p]] for p in probes]
    def tran(s, u, h, src, probes, th=0.5, step=0.7):
        """u[B, T] volts on source `src` around its rest value; trapezoid, Newton on the device nodes only; returns [probe][B, T] minus rest"""
        B, T = u.shape; m = s.src[src]; S = s.S; K = s.Cm / h; dyn = np.abs(s.Cm).sum(1) > 0; w0 = np.where(dyn, 1 - th, 0.0); w1 = np.where(dyn, th, 1.0)
        Ai = np.linalg.inv(K + w1[:, None] * s.G); Z = Ai[np.ix_(S, S)] * w1[S]; As = Ai[:, S] * w1[S]; Id = np.eye(len(S))
        ix = [s.il[p[1]] if isinstance(p, tuple) else s.n[p] for p in probes]; out = np.zeros((len(ix), B, T))
        x = np.repeat(s.x0[None], B, 0); F, _ = s.nl(x[:, S], True); Kt = K.T; Gt = s.G.T; Ait = Ai.T; b = np.repeat(s.b0[None], B, 0); r0 = x @ Gt - b; r0[:, S] += F
        v = x[:, S]; vp = v
        for t in range(T):
            b[:, m] = s.b0[m] + u[:, t]; y = (x @ Kt - w0 * r0 + w1 * b) @ Ait; ys = y[:, S]; g = 2 * v - vp; vp = v
            for it in range(40):
                F, J = s.nl(g, True); r = g - ys + F @ Z.T; dx = np.linalg.solve(Id + Z @ J, -r[..., None])[..., 0]; mm = np.abs(dx).max(1)
                g = g + dx * np.minimum(1.0, step / np.maximum(mm, 1e-30))[:, None]
                if mm.max() < 1e-7: break
            v = g; F, _ = s.nl(v, True); x = y - F @ As.T; r0 = x @ Gt - b; r0[:, S] += F
            for q, k in enumerate(ix): out[q, :, t] = x[:, k] - s.x0[k]
        return out

def db(x): return 20 * np.log10(np.maximum(np.abs(x), 1e-30))

# ---------------------------------------------------------------- the EP-3
B22 = 22.0                                           # D1 1N4748
FET = dict(idss=4e-3, vs=1.1)                        # TIS58: Idss assumed (2.5 to 8 mA class); Vp then follows from the 1.1 V on the drawing
def fet_vp(idss, vs=1.1, rs=3300.0): return vs / (1 - math.sqrt(vs / rs / idss))
HF = dict(bf=170.0, cbc=4e-12, ft=120e6)              # TIS98
HEAD = dict(L=0.8, R=395.0, C=60e-12, Rc=150e3)      # Nortronics 2K code; lead capacitance and core loss assumed
RECH = dict(L=0.05, R=70.0)                          # Nortronics 4R code
LOAD = dict(R=1e6, C=150e-12)                        # what the output jack sees

def ep3(vol=0.5, sus=0.1, rec=1.0, load=LOAD, fet=FET, hf=HF, head=HEAD, trap=250e-12, part='all'):
    """The unit without the tape. Sources: 'in' (jack), 'hd' (playback head EMF). Inductor 'rec' = record head current.
    part: 'all', 'front' (up to the record head, echo line held at 0 V), 'play' (playback amplifier and output). Knobs 0..1, linear."""
    n = Net(); e = 1.0; front = part != 'play'; play = part != 'front'
    pot = lambda R, p: (max(R * (1 - p), e), max(R * p, e))                   # (top to wiper, wiper to ground)
    cbe = lambda ic: ic / VT / (2 * math.pi * hf['ft'])
    n.v('b', 'b22', '0', B22)
    sa, sb = pot(500e3, sus); va, vb = pot(500e3, vol); ra, rb = pot(500e3, rec)
    if front:
        n.v('in', 'jack', '0'); n.l('p3', '0', RECH['L'], RECH['R'], 'rec')
        n.l('col4t', 'p3', 18e-3, 40.0); n.l('e4t', '0', 18e-3, 40.0)         # bias trap, emitter coil (coil resistance assumed)
        # input FET
        n.c('jack', 'p4', 47e-9); n.r('p4', 'g5', 100e3); n.c('g5', '0', 100e-12); n.r('g5', '0', 1e6)
        n.j('d5', 'g5', 's5', fet['idss'], fet_vp(fet['idss'], fet['vs'])); n.r('s5', '0', 3300.0); n.d('g5', 's5')
        n.c('g5', 'd5', 1.5e-12); n.c('g5', 's5', 4e-12); n.r('b3', 'd5', 22e3); n.r('b22', 'b3', 1e3); n.c('b3', '0', 35e-6)
        n.c('d5', 'p23', 0.1e-6); n.r('p23', 'dry', 100e3)
        # record level, summing node, Q3
        n.r('p23', 'wr', ra); n.r('wr', '0', rb); n.r('wr', 'p20', 47e3); n.c('p23', 'p20', 2e-9)
        n.c('p20', 'b3q', 0.1e-6); n.r('b3q', '0', 47e3); n.r('b3q', 'c3', 470e3); n.r('b3', 'c3', 22e3)
        n.q('c3', 'b3q', 'e3', hf['bf']); n.r('e3', '0', 1e3); n.c('e3', '0', 100e-6); n.c('b3q', 'c3', hf['cbc']); n.c('b3q', 'e3', cbe(.4e-3))
        # pre-emphasis, Q4, head
        n.c('c3', 'x', 0.1e-6); n.c('x', 'b4', 2e-9); n.r('x', 'b4', 22e3); n.r('b22', 'b4', 4.7e6); n.c('b4', 'y', 0.33e-6); n.r('y', '0', 10e3)
        n.q('c4', 'b4', 'e4', hf['bf']); n.r('b22', 'c4', 10e3); n.r('e4', '0', 2.2e3); n.c('e4', 'e4t', 3e-9); n.r('e4t', '0', 3.3e3)
        n.c('b4', 'c4', hf['cbc']); n.c('b4', 'e4', cbe(.8e-3)); n.c('c4', 'col4t', 1e-6); n.c('col4t', 'p3', trap)
        n.c('p3', 'er', 470e-12); n.r('er', '0', 111e3)                       # bias feed to the erase line: a load on the head
    else: n.v('dryline', 'dry0', '0'); n.r('dry0', 'dry', 100e3 + 19e3)       # the FET as a source
    if play:
        n.v('hd', 'emf', '0'); n.l('emf', 'p8', head['L'], head['R']); n.r('emf', 'p8', head['Rc']); n.c('p8', '0', head['C'])
        n.c('p8', 'b1q', 1e-6); n.r('b1q', 'e2', 470e3); n.r('b22', 'b1', 10e3); n.c('b1', '0', 35e-6)
        n.q('c1', 'b1q', 'e1', hf['bf']); n.r('b1', 'c1', 22e3); n.r('e1', 'k', 1e3); n.c('e1', 'k', 100e-6); n.r('k', '0', 100.0)
        n.c('b1q', 'c1', hf['cbc']); n.c('b1q', 'e1', cbe(.6e-3)); n.q('c2', 'c1', 'e2', hf['bf']); n.r('e2', '0', 3.3e3); n.c('e2', '0', 100e-6)
        n.r('b22', 'c2', 10e3); n.c('c1', 'c2', hf['cbc']); n.c('c1', 'e2', cbe(.73e-3)); n.c('c2', 'z', 3e-9); n.r('z', 'k', 18e3)
        n.c('c2', 'p19', 0.02e-6); n.r('p19', '0', 220e3)                     # the sound-on-sound trimmer is always across the line
    else: n.v('hd', 'p19', '0')                                               # drives the echo line directly
    n.r('p19', 'ws', sa); n.r('ws', '0', sb); n.c('ws', '0', 100e-12); n.c('ws', 'f1', 1.5e-9)
    n.r('f1', 'p20' if front else '0', 470e3)
    # echo volume (its wiper is grounded: it shorts the wet side at 0 and the dry side at 1), output
    n.r('dry', '0', va); n.r('dry', 'out', 100e3); n.r('p19', 'p10', 220e3); n.r('p10', '0', vb); n.r('p10', 'out', 100e3)
    n.r('p10', '0', 100e3); n.c('p10', '0', 470e-12); n.r('out', '0', load['R']); n.c('out', '0', max(load['C'], 1e-13))
    return n

# ---------------------------------------------------------------- the tape
I0 = 331e-6                                          # peak head current that puts the magnetisation curve at tanh(1)
EMF1K = 3.6e-3 / 75e-6                               # volts per ampere, record to playback head, 1 kHz, 7.5 ips (Nortronics)
IPS = 8.0
def loss(f, v=IPS, delta=19.04, d=2.05, g=2.9):      # speed in ips, lengths in um: effective coating, spacing, gap
    k = 2 * np.pi * np.asarray(f, float) / (v * 25.4e3); kd = np.maximum(k * delta, 1e-9)
    return np.exp(-k * d) * (1 - np.exp(-kd)) / kd * np.sinc(k * g / 2 / np.pi)
def tape(f, v=IPS):                                  # small-signal playback EMF per ampere of record current
    f = np.asarray(f, float); return 1j * (f / 1e3) * EMF1K * loss(f, v) / loss(1e3, 7.5)

def harm(y, f, fs, k=5, per=8):                      # amplitudes of harmonics 1..k over the last `per` periods
    P = fs / f; n = int(round(per * P)); w = np.hanning(n + 1)[:n]; w /= w.sum(); y = y[..., -n:]; T = np.arange(n)
    return np.array([2 * np.abs((y * w * np.exp(-2j * np.pi * f * h * T / fs)).sum(-1)) for h in range(1, k + 1)])

def chain(f0, levels, fs=44100 * 4, vol=0.5, cycles=None):
    """first echo of a steady sine: record amplifier, curve, tape, playback amplifier, each from the circuit. Peak volts in."""
    per = 8; T = max(0.03, 14 / f0) + 0.012; t = np.arange(int(T * fs)) / fs; r = np.minimum(1, t / 0.008); r = 0.5 - 0.5 * np.cos(np.pi * r)
    n = ep3(vol=vol, sus=0, part='front'); n.dc(); lv = np.array(levels)[:, None]
    i, = n.tran(lv * np.sin(2 * np.pi * f0 * t) * r, 1 / fs, 'in', [('L', 'rec')]); hi = harm(i, f0, fs)
    P = int(round(fs / f0)); m = np.tanh(i[:, -P:] / I0) * I0                  # one steady period, then the linear tape on its harmonics
    M = np.fft.rfft(m, axis=1); fk = np.arange(M.shape[1]) * fs / P; H = np.zeros(len(fk), complex); H[1:] = tape(fk[1:]); H[fk > 60e3] = 0
    e = np.fft.irfft(M * H, P, axis=1); reps = int(np.ceil(T * fs / P)); e = np.tile(e, (1, reps)) * np.resize(r, P * reps)[None] if P * reps <= len(r) else np.tile(e, (1, reps))[:, :len(t)] * r
    q = ep3(vol=vol, sus=0, part='play'); q.dc(); c2, o = q.tran(e, 1 / fs, 'hd', ['c2', 'out']); return hi, harm(c2, f0, fs), harm(o, f0, fs), c2

# ---------------------------------------------------------------- the discrete model (what the C code does), 44.1 kHz
FS = 44100.0
class Bq:
    def __init__(s, c): s.c = [float(v) for v in c]; s.z = [0.0, 0.0]            # b0 b1 b2 a1 a2
    def __call__(s, x):
        b0, b1, b2, a1, a2 = s.c; y = b0 * x + s.z[0]; s.z[0] = b1 * x - a1 * y + s.z[1]; s.z[1] = b2 * x - a2 * y; return y
def tn(f): return math.tan(math.pi * min(f, 0.499 * FS) / FS)
def hp(f): k = tn(f); return [1 / (1 + k), -1 / (1 + k), 0, (k - 1) / (1 + k), 0]                     # one-pole high-pass
def sh(z, p): a, b = tn(z), tn(p); g = b / a; return [g * (1 + a) / (1 + b), g * (a - 1) / (1 + b), 0, (b - 1) / (1 + b), 0]   # zero z, pole p, gain 1 at 0 Hz
def lp(f): k = tn(f); return [k / (1 + k), k / (1 + k), 0, (k - 1) / (1 + k), 0]
def bq(zf, zq, pf, pq):                                                         # pair of zeros over pair of poles; zf 0 = double zero at 0 Hz
    n, m = tn(zf) if zf else 0.0, tn(pf); d = 1 + m / pq + m * m; return [(1 + (n / zq if zf else 0) + n * n) / d, 2 * (n * n - 1) / d, (1 - (n / zq if zf else 0) + n * n) / d, 2 * (m * m - 1) / d, (1 - m / pq + m * m) / d]
def mul(p, q): return [p[0] * q[0], p[0] * q[1] + p[1] * q[0], p[1] * q[1], p[3] + q[3], p[3] * q[3]]   # two first-order sections -> one biquad
def H(L, f): zz = np.exp(-2j * np.pi * np.asarray(f, float) / FS); return np.prod([(c[0] + c[1] * zz + c[2] * zz**2) / (1 + c[3] * zz + c[4] * zz**2) for c in L], axis=0)
def unit(L, g): k = g / abs(H(L, [1000.0])[0]); return [[k * v for v in L[0][:3]] + L[0][3:]] + L[1:]   # scale so that the gain at 1 kHz is g

VFS = 0.22                                           # volts at the input jack for a digital 1.0
REC_A = unit([mul(hp(63.3), sh(1473.0, 9181.0))], 11.17)                        # volts at the jack -> head current / I0
REC_B = unit([mul(hp(45.8), sh(3433.0, 18935.0)), mul(sh(13278.0, 6543.0), lp(18935.0))], 0.3157)          # line volts x pot -> the same, without the 1.5 nF corner (gain at 1 kHz, sustain 1)
PLAY = unit([bq(0, 1, 30.16, 1.679), mul(hp(38.8), sh(1069.0, 731.0)), bq(9891.5, 0.366, 6637.2, 0.374)], 8.707)   # magnetisation -> volts at Q2
LINE = unit([hp(84.1)], 0.9957); WET = unit([sh(14989.0, 5570.0)], 0.1199)      # Q2 -> echo line -> output jack
DRY = unit([mul(hp(26.6), sh(18287.0, 3665.0))], 0.9643)                        # the jack-to-jack dry path, if wanted
LEAK = 0.018                                         # echo that returns to the input through the output mixing resistors, Echo Volume at noon
AMP = dict(b=0.009, ln=2.17, lp=2.98, fc=30.0); CLIP = (-10.5, 7.55)
def wiper(sus):                                      # per block: gain, the 1.5 nF corner and the 100 pF pole, all moved by the wiper resistance
    Rw = max(500e3 * sus * (1 - sus), 1.0); k = 8.63e-5 * min((Rw + 470e3) / (2 * math.pi * 100e-12 * Rw * 470e3), 60e3)
    return sus * 470e3 / (470e3 + Rw), hp(235.6 * 470e3 / (470e3 + Rw)), [k / (1 + k), k / (1 + k), 0, (k - 1) / (1 + k), 0]

class Half:                                          # half-band pair, 3 + 3 allpasses (constants: elliptic design rule, flat to 20 kHz, 78 dB)
    A = (0.0628249251, 0.4243985502, 0.7818857566); B = (0.2238163974, 0.6165594354, 0.9274844554)
    def __init__(s): s.u = [[0.0] * 4, [0.0] * 4]; s.d = [[0.0] * 4, [0.0] * 4]; s.h = 0.0
    @staticmethod
    def ap(z, c, x):                                 # z[0] = last input, z[i+1] = last output of stage i
        for i, k in enumerate(c): y = z[i] + k * (x - z[i + 1]); z[i] = x; x = y
        z[3] = x; return x
    def up(s, x): return s.ap(s.u[0], s.A, x), s.ap(s.u[1], s.B, x)
    def down(s, a, b): y = 0.5 * (s.ap(s.d[0], s.A, a) + s.h); s.h = s.ap(s.d[1], s.B, b); return y

class Model:
    """one channel: tick(input, delay in samples, sustain) -> wet. Digital units in and out of tick are volts at the jacks / VFS."""
    def __init__(s, leak=LEAK, amp=AMP):
        s.amp = amp
        s.a = [Bq(c) for c in REC_A]; s.b = [Bq(c) for c in REC_B]; s.p = [Bq(c) for c in PLAY]; s.l = Bq(LINE[0]); s.o = Bq(WET[0])
        s.buf = np.zeros(1 << 17); s.w = 0; s.d = s.u1 = s.F1 = 0.0; s.e1 = s.E1 = 0.0; s.wet = 0.0; s.leak = leak; s.cd = 1 - math.exp(-math.pi * amp['fc'] / FS)
        s.F1 = s.F(0.0); s.sus = None; s.hb = Half()
    def F(s, u):                                     # integral of tanh(clamp(u)); a 512-point table in C
        c = min(max(u, -s.amp['ln']), s.amp['lp']); return math.log(math.cosh(c)) + math.tanh(c) * (u - c)
    def record(s, x): a, b = s.hb.up(x); a = s.curve(a); return s.hb.down(a, s.curve(b))   # head current / I0 -> magnetisation, 2x
    def curve(s, x):
        u = x + s.amp['b'] * x * x - s.d; c = min(max(u, -s.amp['ln']), s.amp['lp']); s.d += s.cd * c; F = s.F(u); du = u - s.u1
        if abs(du) > 1e-2: m = (F - s.F1) / du
        else: k = 0.5 * (u + s.u1); m = math.tanh(min(max(k, -s.amp['ln']), s.amp['lp']))
        s.u1, s.F1 = u, F; return m
    def clip(s, x):                                  # hard limits; only the part cut off is antialiased
        lo, hi = CLIP; e = x - hi if x > hi else (x - lo if x < lo else 0.0); E = 0.5 * e * e; dx = x - s.e1
        r = (E - s.E1) / dx if abs(dx) > 1e-3 else (0.5 * (e + (s.e1 - hi if s.e1 > hi else (s.e1 - lo if s.e1 < lo else 0.0)))); s.e1, s.E1 = x, E; return x - r
    def play(s, m):
        for q in s.p: m = q(m)
        c2 = s.clip(m); p19 = s.l(c2); s.wet = s.o(p19); return p19, c2
    def tick(s, x, delay, sus):
        r = s.w - delay; i = int(math.floor(r)); t = r - i; B = s.buf; M = len(B) - 1
        a, b, c, d = B[(i - 1) & M], B[i & M], B[(i + 1) & M], B[(i + 2) & M]     # cubic Hermite
        m = b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
        p19, _ = s.play(m); y = x * VFS + s.leak * s.wet
        for q in s.a: y = q(y)
        if sus != s.sus: s.sus = sus; s.g, h, l = wiper(sus); s.wh, s.wl = Bq(h), Bq(l)
        z = s.wl(s.wh(p19 * s.g))
        for q in s.b: z = q(z)
        B[s.w & M] = s.record(y + z); s.w += 1; return s.wet / VFS

def transport_demo(d0=0.3, d1=0.5, ramp=0.4, secs=1.6, n=128):
    """moving record head: block-rate ring of 'tape position at which this moment reaches the playback head'. Returns heard pitch ratio against time."""
    pos = 0.0; Q = []; j = 0; out = []; r0 = None
    for b in range(int(secs * FS / n)):
        t = b * n / FS; X = (d0 + (d1 - d0) * min(max((t - 0.4) / ramp, 0), 1)) * FS; pos += n; Q.append(pos + X)
        while j + 1 < len(Q) and Q[j + 1] <= pos: j += 1
        if Q[j] <= pos and j + 1 < len(Q):
            r = (j + (pos - Q[j]) / (Q[j + 1] - Q[j])) * n
            if r0 is not None: out.append((t, (r - r0) / n))
            r0 = r
    return out

def table(name, f, y, fmt='%7.1f'): print('%-34s' % name + ' '.join(fmt % v for v in y))

def main(quick=False):
    F = np.array([50, 100, 200, 500, 1000, 2000, 5000, 8000, 10000, 12000, 15000.])
    print('== bias points, volts (drawing in brackets)'); n = ep3(); d = n.dc()
    for k, w in (('d5', 14.4), ('s5', 1.1), ('b3q', 1.0), ('e3', 0.4), ('c3', 12.2), ('b4', 2.2), ('e4', 1.6), ('c4', 14.3), ('b1q', 1.2), ('e1', 0.6), ('c1', 3.0), ('e2', 2.4), ('c2', 15.0)): print('  %-4s %6.2f  (%.1f)' % (k, d[k], w))
    print('== small signal, dB; frequencies'); table('Hz', F, F, '%7.0f')
    for vol in (0.0, 0.5):
        n = ep3(vol=vol, sus=0); n.dc(); i, o = n.ac(F, 'in', [('L', 'rec'), 'out']); table('dry, jack to jack, vol %.1f' % vol, F, db(o))
    n = ep3(vol=0.5, sus=1.0); n.dc(); i, _ = n.ac(F, 'in', [('L', 'rec'), 'out']); i2, c2, p19, o2 = n.ac(F, 'hd', [('L', 'rec'), 'c2', 'p19', 'out']); T = tape(F)
    table('record current, uA per V', F, np.abs(i) * 1e6, '%7.0f'); table('  for the echo line (sustain 1)', F, np.abs(i2 / p19) * 1e6, '%7.0f')
    table('tape, EMF per ampere re 1 kHz', F, db(T / T[4])); table('playback amplifier gain', F, db(c2)); table('line to output, vol 0.5', F, db(o2 / p19))
    for rec in (0.0, 0.5, 0.9, 1.0):
        n = ep3(vol=0.5, sus=0, rec=rec); n.dc(); a, = n.ac(F, 'in', [('L', 'rec')]); b, = n.ac(F, 'hd', ['out']); table('first echo, record trim %.1f' % rec, F, db(a * T * b))
    mr = H(PLAY, F) * H(LINE, F) * np.cos(np.pi * F / FS / 2)                   # the cosine is the droop of the antialiased curve at 2x
    table('  the same, discrete model', F, db(H(REC_A, F) * mr * H(WET, F))); table('dry, discrete model', F, db(H(DRY, F)))
    for s in (0.0, 0.1, 0.2, 0.35, 0.5, 0.7, 1.0):
        n = ep3(vol=0.5, sus=s); n.dc(); a, = n.ac(F, 'hd', [('L', 'rec')]); table('loop gain, sustain %.2f' % s, F, db(a * T))
        if s: 
            g, h, l = wiper(s); table('  discrete model', F, db((g * H([h, l], F) * H(REC_B, F) + LEAK * H(WET, F) * H(REC_A, F)) * mr))
    # amplifier noise at the Q2 collector: head and Q1
    f = np.geomspace(20, 20000, 400); n = ep3(part='play'); n.dc(); c2, = n.ac(f, 'hd', ['c2']); w = 2 * np.pi * f; Zh = 1 / (1 / (HEAD['R'] + 1j * w * HEAD['L']) + 1 / HEAD['Rc'])
    en2 = 4 * 1.38e-23 * 300 * (Zh.real + 100) + (2e-9)**2 + 2 * 1.6e-19 * 3.5e-6 * np.abs(Zh)**2; v = math.sqrt(np.trapezoid(en2 * np.abs(c2)**2, f)); print('playback amplifier noise at Q2: %.2f mV rms = %.0f dB under its 5.3 V rms ceiling' % (v * 1e3, -db(v / 5.3)))
    r = transport_demo(); mid = [q for t, q in r if 0.75 < t < 1.1]; print('head moved 300 to 500 ms in 0.4 s: heard pitch ratio %.4f (law 1/(1+0.5) = 0.6667), starts %.0f ms after the move' % (np.median(mid), 1e3 * (next(t for t, q in r if q < 0.99) - 0.4)))
    if quick: return
    print('== steady sines: first echo at the output, Echo Volume 0.5, sustain 0. Harmonics 2 to 5 in dB under the fundamental'); lv = [0.0275, 0.11, 0.22]
    for f0 in (100, 980, 4900):                                              # whole periods at 176.4 kHz
        hi, hc, ho, c2 = chain(f0, lv)
        for q, l in enumerate(lv):
            m = Model(0); N = int(max(0.08, 12 / f0) * FS); y = np.zeros(N)
            for k in range(N):
                x = l * math.sin(2 * math.pi * f0 * k / FS)
                for z in m.a: x = z(x)
                m.play(m.record(x)); y[k] = m.wet
            hm = harm(y, f0, FS); R = lambda h: ' '.join('%6.1f' % v for v in db(h[1:] / h[0]))
            print('  %5d Hz %6.4f V (%.1f dBFS): circuit %.4f V %s | model %+.2f dB %s' % (f0, l, db(l / VFS), ho[0, q], R(ho[:, q]), db(hm[0] / ho[0, q]), R(hm)))
    print('== FET stage alone, dry output, Echo Volume 0.5, 1 kHz'); fs = 44100 * 4; t = np.arange(int(0.05 * fs)) / fs; r = 0.5 - 0.5 * np.cos(np.pi * np.minimum(1, t / 0.008)); lv = np.array([0.055, 0.22, 0.44, 0.88, 1.76])
    n = ep3(vol=0.5, sus=0, part='front'); n.dc(); o, = n.tran(lv[:, None] * np.sin(2 * np.pi * 1000 * t) * r, 1 / fs, 'in', ['out']); h = harm(o, 1000, fs)
    for q, l in enumerate(lv): print('  %.3f V: out %.4f V  H2..H5 %s' % (l, h[0, q], ' '.join('%6.1f' % v for v in db(h[1:, q] / h[0, q]))))
    print('== discrete model, closed loop, delay 300 ms, one 1 ms click then silence')
    for s in (0.0, 0.3, 0.4, 0.5, 1.0):
        m = Model(); N = int(6 * FS); y = np.zeros(N)
        for k in range(N): y[k] = m.tick(0.5 if k < 44 else 0.0, 0.3 * FS, s)
        L = [np.sqrt(np.mean(y[int((0.3 * j - 0.02) * FS):int((0.3 * j + 0.25) * FS)]**2)) for j in range(1, 19)]; S = np.abs(np.fft.rfft(y[-65536:] * np.hanning(65536))); ff = np.fft.rfftfreq(65536, 1 / FS)
        print('  sustain %.1f: echo 2..5 re echo 1 %s dB; echo 18 %.1f dB; end peak %.2f, spectrum centre %.0f Hz' % (s, ' '.join('%6.1f' % v for v in db(np.array(L[1:5]) / L[0])), db(L[17] / L[0]), np.abs(y[-20000:]).max(), (S**2 * ff).sum() / max((S**2).sum(), 1e-30)))
    print('== aliasing of the record curve: inharmonic energy under 20 kHz, dB under the fundamental, after the playback filters')
    from numpy.fft import rfft, irfft
    N = 1 << 15; w = np.blackman(N); ff = np.fft.rfftfreq(N, 1 / FS); up = lambda x, k: k * irfft(np.concatenate([rfft(x), np.zeros(len(x) // 2 * (k - 1))]), len(x) * k)
    def curve(x, ad):
        c = np.clip(x, -AMP['ln'], AMP['lp']); y = np.tanh(c)
        if not ad: return y
        G = np.log(np.cosh(c)) + y * (x - c); d = np.diff(x, prepend=x[-1]); return np.where(np.abs(d) > 1e-6, (G - np.roll(G, 1)) / np.where(np.abs(d) > 1e-6, d, 1), y)
    for f0 in (1234.0, 4186.0, 7902.0):
        k0 = round(f0 * N / FS) | 1; f1 = k0 * FS / N; row = []
        for level in (-12, -6, 0):
            x = 10**(level / 20) * VFS * np.abs(H(REC_A, [f1])[0]) * np.sin(2 * np.pi * k0 * np.arange(N) / N)
            for k, ad in ((1, 0), (1, 1), (2, 1), (4, 1)):
                X = rfft(curve(up(x, k), ad))[:N // 2 + 1] / k * np.abs(np.append(H(PLAY, np.maximum(ff[:-1], 1)), 0)); hz = np.zeros(len(ff), bool); hz[(np.arange(0, 30) * k0)[np.arange(0, 30) * k0 <= N // 2]] = True
                row.append(db(np.sqrt((np.abs(X[(~hz) & (ff < 20e3)])**2).sum()) / np.abs(X[k0])))
        print('  %4.0f Hz  ' % f1 + ' | '.join('%d dBFS: 1x plain %4.0f, 1x %4.0f, 2x %4.0f, 4x %4.0f' % ((l,) + tuple(row[i * 4:i * 4 + 4])) for i, l in enumerate((-12, -6, 0))))

if __name__ == '__main__': main(len(sys.argv) > 1 and sys.argv[1] == 'quick')
