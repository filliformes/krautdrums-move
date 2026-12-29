#!/usr/bin/env python3
"""synthi_sim.py: the EMS Synthi A / VCS3 filter board, simulated from its drawing, and the recipe for KrautDrums beside it.

    python tools/circuits/synthi_sim.py          everything (about 4 minutes)
    python tools/circuits/synthi_sim.py --quick  bias, control law, small signals (about 20 s)

Values: docs/circuits/synthi.md. Needs numpy and scipy. Volts, amperes, hertz.
Part 1 is a small nodal simulator (capacitors by the trapezoidal rule, diodes, transistors, a JFET, Newton).
Part 2 is the circuit. Part 3 is the recipe a C programmer types in, in float32. Part 4 prints and compares.
Filliformes, MIT."""
import sys, time
import numpy as np

VT = 0.02585                      # kT/q at 27 C
np.set_printoptions(precision=2, suppress=True, linewidth=170)


# ---------------------------------------------------------------- 1. simulator
class Net:
    """B copies of one circuit are solved together. Node '0' is ground."""
    def __init__(s): s.n = {}; s.R = []; s.C = []; s.D = []; s.Q = []; s.J = []; s.V = []; s.I = []
    def nd(s, a): return -1 if a == '0' else s.n.setdefault(a, len(s.n))
    def r(s, a, b, v): s.R.append((s.nd(a), s.nd(b), v))
    def c(s, a, b, v): s.C.append((s.nd(a), s.nd(b), v))
    def d(s, a, k, Is, nvt): s.D.append((s.nd(a), s.nd(k), Is, nvt))
    def q(s, c, b, e, bf, pol=1, Is=1e-14, br=4., va=100.): s.Q.append((s.nd(c), s.nd(b), s.nd(e), Is, bf, br, va, pol))
    def j(s, d, g, so, K, vp): s.J.append((s.nd(d), s.nd(g), s.nd(so), K, vp))
    def v(s, a, val): s.V.append((s.nd(a), val))
    def i(s, a, b, name): s.I.append((s.nd(a), s.nd(b), name))

    def build(s, B=1):
        N = s.N = len(s.n); s.B = B
        def inc(a, b=-1):
            x = np.zeros(N)
            if a >= 0: x[a] += 1
            if b >= 0: x[b] -= 1
            return x
        A = lambda rows: np.array(rows).reshape(-1, N)
        s.G = np.zeros((B, N, N))
        for a, b, v in s.R: u = inc(a, b); s.G += np.outer(u, u)[None] / (np.ones(B) * v)[:, None, None]
        s.Ac = A([inc(a, b) for a, b, _ in s.C]); s.cv = np.array([v for *_, v in s.C])
        s.Ad = A([inc(x[0], x[1]) for x in s.D]); s.dIs = np.array([x[2] for x in s.D]); s.dn = np.array([x[3] for x in s.D])
        q = s.Q; col = lambda k: np.array([x[k] for x in q], float)
        s.qIs, s.qbf, s.qbr, s.qva = col(3), col(4), col(5), col(6)
        s.Abe = A([x[7] * inc(x[1], x[2]) for x in q]); s.Abc = A([x[7] * inc(x[1], x[0]) for x in q]); s.Nc = A([x[7] * inc(x[0], x[2]) for x in q])
        s.Jd = A([inc(x[0], x[2]) for x in s.J]); s.Jg = A([inc(x[1], x[2]) for x in s.J]); s.jK = np.array([x[3] for x in s.J]); s.jVp = np.array([x[4] for x in s.J])
        op = lambda a, b: np.einsum('ki,kj->kij', a, b).reshape(-1, N * N)
        s.P = np.concatenate([op(s.Ad, s.Ad), op(s.Nc, s.Abe), op(s.Nc, s.Abc), op(s.Abe, s.Abe), op(s.Abc, s.Abc), op(s.Jd, s.Jg), op(s.Jd, s.Jd)])
        s.ii = [(inc(a, b), nm) for a, b, nm in s.I]; s.vi = [a for a, _ in s.V]; s.x = np.zeros((B, N)); s.ic = np.zeros((B, len(s.C)))
        return s

    def dev(s, x):
        e = lambda u: np.exp(np.minimum(u, 80.))
        ex = e(x @ s.Ad.T / s.dn); idd = s.dIs * (ex - 1); gd = s.dIs * ex / s.dn + 1e-12
        vbc = x @ s.Abc.T; ef = e(x @ s.Abe.T / VT); er = e(vbc / VT); ea = np.maximum(1 - vbc / s.qva, .2)
        it = s.qIs * (ef - er) * ea; gf = s.qIs * ef / VT * ea; gr = -s.qIs * er / VT * ea - s.qIs * (ef - er) / s.qva
        ibe = s.qIs / s.qbf * (ef - 1); gbe = s.qIs / s.qbf * ef / VT + 1e-12; ibc = s.qIs / s.qbr * (er - 1); gbc = s.qIs / s.qbr * er / VT + 1e-12
        vds = x @ s.Jd.T; vgs = x @ s.Jg.T; rev = vds < 0; vd = np.abs(vds); vo = np.maximum(np.where(rev, vgs - vds, vgs) - s.jVp, 0); tri = vd < vo
        ij = s.jK * np.where(tri, vo * vd - vd * vd / 2, vo * vo / 2); gm = s.jK * np.where(tri, vd, vo); go = s.jK * np.where(tri, vo - vd, 0) + 1e-12
        I = idd @ s.Ad + it @ s.Nc + ibe @ s.Abe + ibc @ s.Abc + np.where(rev, -ij, ij) @ s.Jd
        g = np.concatenate([gd, gf, gr, gbe, gbc, np.where(rev, -gm, gm), np.where(rev, go + gm, go)], axis=1)
        return I, (g @ s.P).reshape(-1, s.N, s.N)

    def step_limit(s, x, xn):
        """shorten a Newton step that would push a conducting junction up by many kT/q"""
        A = np.concatenate([s.Ad / s.dn[:, None] if len(s.dn) else s.Ad, s.Abe / VT, s.Abc / VT]); vc = np.r_[np.log(s.dn / (1.414 * s.dIs)) if len(s.dn) else [], np.full(2 * len(s.Q), 27.)]
        v0 = x @ A.T; v1 = xn @ A.T; dv = v1 - v0; bad = (v1 > vc) & (dv > 2)
        lim = np.where(v0 > 0, np.minimum(dv, 2 + np.log1p(np.maximum(dv, 0))), np.maximum(vc - v0, 2))
        return x + np.where(bad, lim / np.maximum(dv, 1e-9), 1.).min(axis=1)[:, None] * (xn - x)

    def solve(s, inp, h=None, it=30, tol=1e-7):
        G = s.G; rhs = np.zeros((s.B, s.N))
        if h is not None:
            gc = 2 * s.cv / h; G = G + np.einsum('ki,k,kj->ij', s.Ac, gc, s.Ac)[None]; v0 = s.x @ s.Ac.T; rhs += (gc * v0 + s.ic) @ s.Ac
        for u, nm in s.ii: rhs -= (np.ones(s.B) * inp[nm])[:, None] * u
        x = s.x.copy()
        for a, v in s.V: x[:, a] = inp[v] if isinstance(v, str) else v
        for _ in range(it):
            I, J = s.dev(x); A = G + J; F = np.einsum('bij,bj->bi', G, x) + I - rhs
            for a in s.vi: A[:, a, :] = 0; A[:, a, a] = 1; F[:, a] = 0
            xn = s.step_limit(x, x + np.clip(np.linalg.solve(A, -F[..., None])[..., 0], -2, 2)); e = np.abs(xn - x).max(); x = xn
            if e < tol: break
        if h is not None: s.ic = gc * (x @ s.Ac.T - v0) - s.ic
        s.x = x
    def dc(s, inp): s.solve(inp, None, 3000, 1e-10); s.ic[:] = 0
    def V_(s, nm): return s.x[:, s.n[nm]]
    def lin(s, src, out, f):
        """small-signal gain from a forced node to a list of nodes at the present bias: array (B, len(f), len(out))"""
        _, J = s.dev(s.x); C = np.einsum('ki,k,kj->ij', s.Ac, s.cv, s.Ac); r = np.zeros((s.B, len(f), len(out)), complex)
        for i, ff in enumerate(f):
            A = s.G + J + 2j * np.pi * ff * C[None]; b = np.zeros((s.B, s.N, 1), complex); b[:, s.n[src]] = 1
            for k in s.vi: A[:, k, :] = 0; A[:, k, k] = 1
            y = np.linalg.solve(A, b)[..., 0]; r[:, i] = y[:, [s.n[o] for o in out]]
        return r


# ---------------------------------------------------------------- 2. the circuit (manual p. 49 of the PDF)
ETA, DIS = 1.752, 2.52e-9         # 1N4148
BN, BP = 500., 250.               # BC169C (all 2N5172 were replaced by it), BC258B / 2N4288
VP, RON = -3.0, 337.              # Q26: pinch-off chosen at the factory 2.5 to 3.5 V; channel resistance at Vgs 0 [assumed]
RTH = 22e3 * 100e3 / 122e3        # R88 in parallel with R87
KOSC = 9.8218                     # loop gain at which the ladder oscillates, in the units of part 3
AMP = 74.5                        # ladder output to Q31, volts per volt [sim]
RING = 0.9655                     # small-signal ring frequency over the unbiased formula [sim]
def i0_of(F): return 2 * np.pi * F / 0.97333 * 4 * ETA * VT * 0.1e-6          # tail current for an unbiased ring frequency F
def i0_ring(F): return i0_of(np.asarray(F, float) / RING) - 1.25e-6            # the same for a wanted real ring frequency; R288 adds 1.25 uA
def rf_of(r): b = np.asarray(r, float) * KOSC / (AMP * ETA) / (100 / 122.); return RTH * b / (1 - b)   # Q26 for a share r of the threshold

def board(B, rfet=None, fet=False):
    n = Net(); nv = ETA * VT
    n.v('in', 'vin'); n.v('p', 12.); n.v('m', -9.); n.v('top', 7.65)          # 'top' = Q23 emitter, R79 R80 R81
    n.r('in', 'a', 8.2e3); n.r('a', '0', 2.2e3); n.c('b22', 'a', 16e-6); n.r('p', 'b22', 150e3); n.r('b22', '0', 27e3)   # R84 R85 C32 R82 R83
    n.q('cl', 'b22', 'e', BN); n.q('cr', 'b25', 'e', BN); n.i('e', '0', 'i0'); n.r('e', '0', 1e6)                        # Q22 Q25 Q24 R288
    for s, co in (('l', 'cl'), ('r', 'cr')):                                  # D10..D23, the three top diodes as one
        n.d(s + '1', co, DIS, nv); n.d(s + '2', s + '1', DIS, nv); n.d(s + '3', s + '2', DIS, nv); n.d(s + '4', s + '3', DIS, nv); n.d('top', s + '4', DIS, 3 * nv)
    for k in '1234': n.c('l' + k, 'r' + k, 0.1e-6)                            # C36 C35 C34 C33
    n.q('c27', 'l4', 'e27', BN); n.q('c28', 'r4', 'e28', BN); n.r('p', 'c27', 15e3); n.r('p', 'c28', 15e3)               # Q27 Q28 R92 R94
    n.r('e27', 'e28', 10e3); n.r('e27', 'm', 68e3); n.r('e28', 'm', 68e3)                                                # R93X R93 R95
    n.q('m', 'c27', 'e29', BP, -1); n.q('c30', 'c28', 'e30', BP, -1); n.r('p', 'e29', 2.7e3); n.r('p', 'e30', 2.7e3); n.r('e29', 'e30', 470.); n.r('c30', 'm', 15e3)
    n.q('c31', 'c30', 'out', BN); n.r('p', 'c31', 470.); n.r('out', 'm', 2.7e3); n.c('out', 'lv', 16e-6); n.r('lv', '0', 5e3)   # Q31 R101 R102 C39 VR1
    n.r('out', 'b25', 22e3); n.r('p', 'b25', 100e3); n.c('b25', 'fd', 100e-6)                                            # R88 R87 C37
    if fet: n.j('fd', 'g', '0', 1 / (RON * -VP), VP); n.r('fd', '0', 1e9)                                                # Q26
    else: n.r('fd', '0', rfet)
    n.r('g', 'vr2', 220e3); n.r('g', '0', 220e3); n.v('vr2', 'vr'); n.c('g', 'n91', 47e-9); n.r('n91', '0', 1.8e3); n.r('n91', 'out', 68e3)   # R90 R89 C38 R91 R100
    return n.build(B)

def control(dial, pr6, cv=None):
    """tail current for the Frequency dial 0..10, preset PR6 0..1 and a voltage at PB30"""
    dial = np.atleast_1d(np.asarray(dial, float)); n = Net(); n.v('p', 12.); n.v('m', -9.); n.v('col', 1.2); n.v('w3', 'vk'); n.v('pb', 'cv')
    n.r('p', 'w6', 100e3 * (1 - pr6)); n.r('w6', 'm', 100e3 * pr6); n.r('w6', 'b', 47e3); n.r('w3', 'b', 82e3); n.r('b', '0', 1e3)
    if cv is not None: n.r('pb', 'b', 10e3)
    n.q('c', 'b', 'e', BN); n.r('p', 'c', 1.8e3); n.q('e', 'c', 'p', BP, -1); n.q('col', '0', 'e', BN); n.r('e', 'm', 1.5e3); n.build(len(dial))
    n.dc(dict(vk=12 - 2.1 * dial, cv=cv or 0.)); return 1e-14 * np.exp(-n.V_('e') / VT) * 1.012

def fsig(I): return I / i0_of(1.) * RING


# ---------------------------------------------------------------- 3. the recipe, float32, 44.1 kHz in and out, core at 88.2 kHz
f32 = np.float32
HA = np.array([0.0628249251, 0.4243985502, 0.7818857566], f32); HB = np.array([0.2238163974, 0.6165594354, 0.9274844554], f32)
VFS = 0.35                        # volts at PB24 for 1.0
def cutoff_to_ring(fc): return fc if fc <= 8000 else 8000. * 5. ** ((fc - 8000.) / 7000.)
def reso_to_share(q): return max(0.1975, 0.9875 * q)      # Response at 0 already is 0.1975
def reso_gain(q): return 1.774 / (1 + 3.87 * q) if q < 0.2 else 1.   # keeps today's level below Reso 0.2

def coeffs(F, r):
    """per block. F = ring frequency 20..40000 Hz, r = share of the oscillation threshold"""
    k = r * KOSC; Rf = float(rf_of(min(r, 10.))) if r < 10 else 1e9; x = np.pi * F / 88200.
    c = dict(g=min(np.tan(x) if F < 43000 else 1e9, 1.105 * x) / 0.9337, k=k)
    c['sc'] = 1 / (1 + F * 2.26e-9 * (1630 + RTH * Rf / (RTH + Rf)))                              # base current of Q22 Q25
    Rq = min(max(Rf, RON), 2600.); q = 6.75 * RTH / (Rq + RTH) * Rq / (3.0 * RON); c['cg'] = 0.0258 * q; c['cx'] = 0.41 * Rq / (Rq + RTH) * q   # Q26 bends: by its gate (R100 R91 C38), by its drain
    c['wc'] = 1 / (44100. * (RTH + Rf) * 100e-6); c['kd'] = max(0., 107. - k)                              # C37
    return c

class Recipe:
    EB, XG, OUT, HC, HG = f32(-0.205), f32(VFS * 0.1966 / (2 * VT)), f32(0.994), f32(2 * np.pi * 1.99 / 44100), f32(2 * np.pi * 30.8 / 44100)
    def __init__(s, B, steps=2, tol=0.01):
        z = lambda *a: np.zeros(a + (B,), f32); s.y = z(4); s.w = z(); s.dc = z(); s.gl = z(); s.ap = [[z(3), z(3)] for _ in range(4)]; s.steps = steps; s.tol = tol; s.n = s.m = 0
    def halfband(s, x, c, i):
        xs, ys = s.ap[i]
        for k in range(3): y = c[k] * (x - ys[k]) + xs[k]; xs[k] = x; ys[k] = y; x = y
        return x
    @staticmethod
    def tanh(x):
        x = np.clip(x, f32(-3), f32(3)); x2 = x * x; q = f32(1) / (f32(3) + x2); e = (f32(9) - x2) * q * f32(1 / 3.); return x * (f32(27) + x2) * q * f32(1 / 9.), e * e
    @staticmethod
    def clip(v):                                                             # Q31 and Q30 at their limits
        a = np.abs(v); lim = np.where(v < 0, f32(.73), f32(1.27)); h = np.where(v < 0, f32(.10), f32(.06)); e = np.clip(a - lim + h, 0, 2 * h)
        return np.sign(v) * (np.minimum(a, lim + h) - e * e / (4 * h)), 1 - e / (2 * h)
    def core(s, X, c):
        T = s.tanh; EB = s.EB; y = s.y; g, k, sc, c2 = c['g'], c['k'], c['sc'], c['c2']; m = y.copy(); one = f32(1); live = np.ones(len(X), bool)
        for it in range(s.steps):
            v, dv = s.clip(m[3]); t0, d0 = T(EB + sc * (X - k * v * (one + c2 * v))); t1, d1 = T(EB + (m[0] - m[1])); t2, d2 = T(EB + (m[1] - m[2])); t3, d3 = T(EB + (m[2] - m[3])); t4, d4 = T(EB + m[3] * f32(1 / 3.))
            r1 = y[0] - m[0] + g * (t0 - t1); r2 = y[1] - m[1] + g * (t1 - t2); r3 = y[2] - m[2] + g * (t2 - t3); r4 = y[3] - m[3] + g * (t3 - t4)
            a1 = g * d1; a2 = g * d2; a3 = g * d3; af = g * d0 * sc * k * dv * (one + 2 * c2 * v)
            q4 = one / (one + a3 + g * d4 * f32(1 / 3.)); p4 = a3 * q4; b4 = r4 * q4
            q3 = one / (one + a2 + a3 * (one - p4)); p3 = a2 * q3; b3 = (r3 + a3 * b4) * q3
            q2 = one / (one + a1 + a2 * (one - p3)); p2 = a1 * q2; b2 = (r2 + a2 * b3) * q2
            c3 = p3 * b2 + b3; c4 = p4 * c3 + b4
            x1 = (r1 + a1 * b2 - af * c4) / (one + a1 * (one - p2) + af * p4 * p3 * p2); x2 = p2 * x1 + b2; x3 = p3 * x2 + b3; x4 = p4 * x3 + b4
            m = np.where(live, m + np.stack([x1, x2, x3, x4]), m); s.n += live.sum(); s.m += len(X); live = live & (np.abs(x1) + np.abs(x4) > s.tol)
            if not live.any(): break
        s.y = (2 * m - y).astype(f32); return s.clip(m[3])[0].astype(f32)
    def run(s, x, F, r, volts=False, block_dc=True):
        """x (N, B) in module units, F and r of length B. Output in module units, or in volts at Q31"""
        cs = [coeffs(a, b) for a, b in zip(np.atleast_1d(F), np.atleast_1d(r))]; c = {k: np.array([q[k] for q in cs], f32) for k in cs[0]}; o = np.zeros(x.shape)
        for n in range(len(x)):
            e = f32(1) + c['cg'] * s.gl; d = dict(c, k=c['k'] * e, c2=(c['cx'] - c['cg']) / e)
            u = x[n].astype(f32) * s.XG - s.w; a = s.halfband(u, HA, 0); b = s.halfband(u, HB, 1); v1 = s.core(a, d); v2 = s.core(b, d)
            y = f32(.5) * (s.halfband(v1, HB, 2) + s.halfband(v2, HA, 3)); s.w = s.w + c['wc'] * (c['kd'] * v2 - s.w); s.gl = s.gl + s.HG * (v2 - s.gl)
            if block_dc: s.dc = s.dc + s.HC * (y - s.dc); y = y - s.dc
            o[n] = y * (f32(6.75) if volts else s.OUT)
        return o


# ---------------------------------------------------------------- 4. measurements
def harmonics(y, f, fs, nh=5):
    t = np.arange(len(y)) / fs; M = [np.ones(len(y))]
    for k in range(1, nh + 1): M += [np.cos(2 * np.pi * f * k * t), np.sin(2 * np.pi * f * k * t)]
    c = np.linalg.lstsq(np.array(M).T, y, rcond=None)[0]; return c[0], np.hypot(c[1::2], c[2::2])
dB = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-12))

def bias():
    print('\n== Bias at 250 Hz against the voltages written on the drawing (a 20k/V meter on 25 V)')
    n = board(1, rf_of([1.0])); n.dc(dict(vin=0, i0=i0_of(250.), vr=0)); note = dict(b22=1.5, b25=1.75, cl=4.75, cr=4.6, e27=5.75, c27=8.5, c28=8.5, e30=9.25, c30=.1, out=0., c31=10.2)
    for k, v in note.items(): print('  %-4s sim %6.2f   drawing %6.2f' % (k, n.V_(k)[0], v))
    print('  imbalance: Q22 to Q25 bases %.1f mV, ladder output %.1f mV, so the two sides carry %.0f : %.0f' % ((n.V_('b22') - n.V_('b25'))[0] * 1e3, (n.V_('r4') - n.V_('l4'))[0] * 1e3, 50 * (1 + np.tanh(-.205)), 50 * (1 - np.tanh(-.205))))

def law():
    from scipy.optimize import brentq
    pr = brentq(lambda p: np.log(fsig(control(5., p) + 1.2e-6)[0] / 261.), .05, .95); d = np.arange(0, 11.); I = control(d, pr)
    print('\n== Frequency control. PR6 set for 261 Hz at 5 (position %.2f)' % pr); print('  dial', d); print('  ring frequency, Hz', np.round(fsig(I + 1.2e-6)))
    a, b = control(3., pr, -.2)[0], control(3., pr, .2)[0]; print('  PB30: %.3f V per octave, minus raises' % (.4 / np.log2(a / b)))
    print('  dial 10 with -1, -3 V at PB30: ', np.round(np.r_[fsig(control(10., pr, -1.)), fsig(control(10., pr, -3.))]), 'Hz: the ceiling set by R86')

def small():
    f = np.array([2, 5, 10, 20, 50, 100, 200, 500, 1000, 1500, 2000, 4000, 8000, 10000, 12000, 16000.])
    case = [(500., .1975), (1000., .1975), (1000., .6), (1000., .95), (4000., .6), (8000., .1975), (40000., .1975)]; F, r = np.array(case).T
    n = board(len(case), rf_of(r)); n.dc(dict(vin=0, i0=i0_ring(F), vr=0)); H = dB(n.lin('in', ['lv'], f)[..., 0])
    N = 44100; x = np.zeros((N, len(case))); x[10] = .02; y = Recipe(len(case)).run(x, F, r, True)
    D = np.array([[np.sum(y[:, b] * np.exp(-2j * np.pi * q / 44100 * np.arange(N))) for q in f] for b in range(len(case))]) / (.02 * VFS)
    print('\n== Small-signal gain, PB24 to the Level pot, dB (first line circuit, second recipe)'); print('  f', f)
    for c, h, d in zip(case, H, dB(D)): print('  ring %.0f share %.3f\n    ' % c, h, '\n    ', d)
    print('  slope of the circuit, ring 1000, share 0.2, dB per octave, 1-2, 2-4, 4-8 kHz:', H[1][10] - H[1][8], H[1][11] - H[1][10], H[1][12] - H[1][11])

CASES = [(40000, .1975, 1000, .1), (40000, .1975, 1000, .5), (40000, .1975, 1000, 1.), (40000, .1975, 1000, 1.5), (40000, .1975, 1000, 2.), (40000, .1975, 5000, 1.),
         (1000, .1975, 1000, .1), (1000, .1975, 1000, 1.), (1000, .1975, 1000, 2.), (1000, .1975, 100, 1.), (1000, .95, 1000, .1), (1000, .95, 1000, 1.), (4000, .6, 1000, 1.), (4000, .6, 4000, 1.)]

def large():
    F, r, f, A = np.array(CASES, float).T; fs = 352800.; n = board(len(F), fet=True); vr = np.minimum(2 * VP * (1 - RON / rf_of(r)), 0); i0 = i0_ring(F); n.dc(dict(vin=0, i0=i0, vr=vr)); rest = n.V_('out').copy()
    T = int(fs * .024); o = np.zeros((T, len(F))); t0 = time.time()
    for t in range(T): n.solve(dict(vin=A * VFS * np.sin(2 * np.pi * f * (t + 1) / fs), i0=i0, vr=vr), 1 / fs); o[t] = n.V_('out') - rest
    N = int(44100 * .024); q = Recipe(len(F)).run(A * np.sin(2 * np.pi * f * np.arange(1, N + 1)[:, None] / 44100), F, r, True, False)
    print('\n== Sine tests, window 14 to 24 ms after the start, at Q31 (%.0f s)' % (time.time() - t0)); print('  ring  share tone level |  gain dB, H2, H3, H4 re fundamental, dc V, max V, min V')
    for i, c in enumerate(CASES):
        for nm, y, s in (('circuit', o[:, i], fs), ('recipe ', q[:, i], 44100.)):
            w = y[-int(s * .01):]; d, h = harmonics(w, f[i], s, 4 if f[i] < 5000 else 3); h = np.r_[h, 0][:4]; z = dB(h[1:] / h[0])
            print('  %5d %.2f %5d %.1f %s %6.2f  %6.1f %6.1f %6.1f  %5.2f %5.2f %5.2f' % (*c, nm, dB(h[0] / (A[i] * VFS)), *z, d, w.max(), w.min()))

def sing():
    case = [(261., 1.1), (261., 1.5), (261., 8.), (2000., 1.5), (8000., 1.5)]; F, r = np.array(case).T; print('\n== Self-oscillation, volts peak to peak at Q31 (the manual: about 1.5)')
    fs = 176400.; n = board(len(F), rf_of(r)); i0 = i0_ring(F); n.dc(dict(vin=0, i0=i0, vr=0)); T = int(fs * .12); o = np.zeros((T, len(F)))
    for t in range(T): n.solve(dict(vin=.3 if t < 70 else 0., i0=i0, vr=0), 1 / fs); o[t] = n.V_('out')
    N = int(.4 * 44100); x = np.zeros((N, len(F))); x[:18] = 1.; q = Recipe(len(F)).run(x, F, r, True)
    def pitch(y, s): y = y - y.mean(); z = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]; tz = z - y[z] / (y[z + 1] - y[z]); return s * (len(tz) - 1) / (tz[-1] - tz[0])
    for i, c in enumerate(case):
        a, b = o[T // 2:, i], q[N // 2:, i]; print('  ring %.0f share %.1f: circuit %.1f Hz %.2f Vpp   recipe %.1f Hz %.2f Vpp' % (*c, pitch(a, fs), np.ptp(a), pitch(b, 44100.), np.ptp(b)))

def knobs():
    f = np.array([20, 50, 100, 200, 500, 1000, 2000, 3000, 4000, 6000, 8000, 10000, 12000, 16000.]); U = dB(VFS * 0.994 / 6.75)
    print('\n== Module units: gain in dB of the circuit at knob positions (Cutoff, Reso), then recipe minus circuit'); print('  f', f)
    case = [(15000, .2), (15000, .5), (12000, .2), (8000, .2), (4000, .2), (4000, .8), (1000, .2), (1000, .8), (300, .5), (100, .2)]; F = np.array([cutoff_to_ring(a) for a, _ in case]); r = np.array([reso_to_share(b) for _, b in case])
    n = board(len(F), rf_of(r)); n.dc(dict(vin=0, i0=i0_ring(F), vr=0)); H = dB(n.lin('in', ['lv'], f)[..., 0]) + U; x = np.zeros((44100, len(F))); x[10] = .05; y = Recipe(len(F)).run(x, F, r)
    for i, c in enumerate(case): d = dB([np.sum(y[:, i] * np.exp(-2j * np.pi * q / 44100 * np.arange(44100))) / .05 for q in f]); print('  %5d %.2f' % c, H[i], '\n     recipe ', d - H[i])

if __name__ == '__main__':
    bias(); law(); small(); knobs()
    if '--quick' not in sys.argv: large(); sing()
