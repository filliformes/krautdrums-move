#!/usr/bin/env python3
"""re201_sim.py - Roland RE-201 Space Echo: the circuit from the 1978 service notes, and the recipe that replaces it.

    python -I tools/circuits/re201_sim.py            everything (3 to 4 minutes)
    python -I tools/circuits/re201_sim.py quick      without the transistor transients (1 to 2 minutes)
    python tools/circuits/re201_sim.py table         refits the loss table (needs scipy)

Part 1 is a small nodal solver (R C L, bipolar transistors: DC, AC, transient). Part 2 is the drawing: values and part numbers
as printed. Part 3 is the tape: a curve and a wavelength loss, fitted to the scope drawings of the manual. Part 4 is the
recipe, sample by sample, as the C code should do it. Part 5 prints reference and recipe side by side.
Needs numpy. Filliformes, MIT. See docs/circuits/re201.md."""
import math, sys
import numpy as np

VT = 0.02585
db = lambda z: 20 * np.log10(np.abs(z) + 1e-30)

# ------------------------------------------------------------------ 1. solver
class Net:
    def __init__(s): s.n = {'0': -1}; s.R = []; s.C = []; s.L = []; s.V = []; s.Q = []; s.op = None
    def k(s, a): return s.n.setdefault(str(a), len(s.n) - 1)
    def r(s, a, b, v): s.R.append((s.k(a), s.k(b), max(v, 1e-3)))
    def c(s, a, b, v): s.C.append((s.k(a), s.k(b), v))
    def l(s, a, b, v): s.L.append((s.k(a), s.k(b), v))
    def v(s, a, f, ac=0.0): s.V.append((s.k(a), f, ac))
    # hFE 300 (rank GR: 200 to 400), Is, Early 100 V, Cob, fT: data-sheet typicals, ASSUMED for the unit
    def q(s, c, b, e, pnp=False, bf=300., Is=1e-14, va=100., cbc=3.5e-12, ft=80e6):
        s.Q.append((s.k(c), s.k(b), s.k(e), -1 if pnp else 1, bf, Is, va, 6e-12 if pnp else cbc, ft))
    @staticmethod
    def _g(A, a, b, y):
        if a >= 0: A[a, a] += y
        if b >= 0: A[b, b] += y
        if a >= 0 and b >= 0: A[a, b] -= y; A[b, a] -= y
    @staticmethod
    def _bjt(q, x):
        c, b, e, p, bf, Is, va = q[:7]; X = lambda i: 0. if i < 0 else x[i]
        vbe = p * (X(b) - X(e)); vbc = p * (X(b) - X(c)); br = 4.; m = 0.9
        ef0 = math.exp(min(vbe, m) / VT); er0 = math.exp(min(vbc, m) / VT)
        ef = ef0 * (1 + max(vbe - m, 0) / VT); er = er0 * (1 + max(vbc - m, 0) / VT)
        gf = Is * ef0 / VT; gr = Is * er0 / VT; k = max(1 - vbc / va, 0.1); it = Is * (ef - er)
        return (it * k - Is * (er - 1) / br, Is * (ef - 1) / bf + Is * (er - 1) / br,
                gf * k, -gr * k - (it / va if k > 0.1 else 0) - gr / br, gf / bf, gr / br)
    def _nl(s, A, f, x):
        for q in s.Q:
            c, b, e, p = q[:4]; ic, ib, a1, a2, b1, b2 = s._bjt(q, x)
            for nd, i, de, dc in ((c, p * ic, a1, a2), (b, p * ib, b1, b2), (e, -p * (ic + ib), -(a1 + b1), -(a2 + b2))):
                if nd < 0: continue
                f[nd] += i
                if b >= 0: A[nd, b] += de + dc
                if e >= 0: A[nd, e] -= de
                if c >= 0: A[nd, c] -= dc
    def _newton(s, x, A0, rhs, tol):
        for _ in range(300):
            A = A0.copy(); f = A0 @ x - rhs; s._nl(A, f, x); d = np.linalg.solve(A, -f); m = np.max(np.abs(d[:s.N]))
            x = x + (d if m < 0.3 else d * 0.3 / m)
            if m < tol: return x
        raise RuntimeError('no convergence')
    def _stamp(s, rl):
        s.N = len(s.n) - 1; M = s.N + len(s.L) + len(s.V); A = np.zeros((M, M))
        for a, b, v in s.R: s._g(A, a, b, 1 / v)
        for i in range(s.N): A[i, i] += 1e-12
        for j, (a, b, v) in enumerate(s.L):
            r = s.N + j
            if a >= 0: A[a, r] += 1; A[r, a] += 1
            if b >= 0: A[b, r] -= 1; A[r, b] -= 1
            A[r, r] -= rl * v
        for j, (a, _, _) in enumerate(s.V): r = s.N + len(s.L) + j; A[a, r] += 1; A[r, a] += 1
        return A, M
    def _src(s, t): return [f(t) if callable(f) else f for _, f, _ in s.V]
    def dc(s):
        A, M = s._stamp(0.); rhs = np.zeros(M); rhs[s.N + len(s.L):] = s._src(0.); s.op = s._newton(np.zeros(M), A, rhs, 1e-9); return s
    def vdc(s, *names): return [s.op[s.n[k]] for k in names]
    def ac(s, f, *out):
        if s.op is None: s.dc()
        G, M = s._stamp(0.); s._nl(G, np.zeros(M), s.op); C = np.zeros((M, M))
        for a, b, v in s.C: s._g(C, a, b, v)
        for j, (_, _, v) in enumerate(s.L): C[s.N + j, s.N + j] -= v
        for q in s.Q:
            gm = s._bjt(q, s.op)[2]; s._g(C, q[1], q[0], q[7]); s._g(C, q[1], q[2], max(gm / (2 * math.pi * q[8]) - q[7], 2e-12))
        rhs = np.zeros(M, complex); rhs[s.N + len(s.L):] = [m for _, _, m in s.V]; o = [s.n[k] for k in out]
        return np.array([np.linalg.solve(G + 2j * math.pi * w * C, rhs)[o] for w in np.atleast_1d(f)]).T
    def tran(s, T, h, *out):
        if s.op is None: s.dc()
        A, M = s._stamp(2 / h)
        for a, b, v in s.C: s._g(A, a, b, 2 * v / h)
        x = s.op.copy(); X = lambda i: 0. if i < 0 else x[i]; ci = [0.] * len(s.C); vl = [0.] * len(s.L); n = int(round(T / h))
        o = [s.n[k] for k in out]; Y = np.zeros((n + 1, len(o))); Y[0] = x[o]
        for m in range(1, n + 1):
            rhs = np.zeros(M); cv = [X(a) - X(b) for a, b, _ in s.C]
            for (a, b, v), u, i0 in zip(s.C, cv, ci):
                j = 2 * v / h * u + i0
                if a >= 0: rhs[a] += j
                if b >= 0: rhs[b] -= j
            for j, (_, _, v) in enumerate(s.L): rhs[s.N + j] = -(2 * v / h * x[s.N + j] + vl[j])
            rhs[s.N + len(s.L):] = s._src(m * h); x = s._newton(x, A, rhs, 1e-8)
            for k, (a, b, v) in enumerate(s.C): ci[k] = 2 * v / h * ((X(a) - X(b)) - cv[k]) - ci[k]
            for j, (a, b, _) in enumerate(s.L): vl[j] = X(a) - X(b)
            Y[m] = x[o]
        return Y.T

# ------------------------------------------------------------------ 2. the drawing (service notes page 4, pdf page 6)
TRIM = 20.35e3          # R73 10k + VR12 set to 10.35k: runaway at Intensity 0.757, the position drawn in adjustment 2-7
W11 = 0.6               # VR11 position that gives the printed 240 mV at the emitter of Q4
def supply(n): n.v('V17', 17.0)
def input_amp(n, vin=0, ac=1.0):                                 # MIC 1, volume at maximum
    n.v('IN', vin, ac); n.r('IN', '0', 1e3); n.r('IN', 'P6', 4.7e3)                         # VR1, R1
    n.r('P6', '0', 4.7e3); n.r('P6', '0', 47e3); n.c('P6', 'a', 1e-6); n.r('a', 'B1', 1e3)  # R2, R3, C22, R21
    n.r('VA1', 'V17', 820.); n.c('VA1', '0', 100e-6); n.r('VB1', 'VA1', 15e3); n.c('VB1', '0', 100e-6)   # R34 C29 R25 C23
    n.r('VB1', 'D1', 82e3); n.r('D1', '0', 56e3); n.r('D1', 'B1', 47e3)                     # R22 R23 R24
    n.c('C1', 'B1', 100e-12); n.r('C1', 'VA1', 15e3); n.q('C1', 'B1', 'E1')                 # C24 R27 Q1
    n.r('E1', '0', 39e3); n.c('E1', 'F1', 100e-6); n.r('F1', '0', 270.)                     # R26 C25 R28
    n.c('C1', 'K1', 47e-12); n.q('K1', 'C1', 'E12', pnp=True, ft=100e6)                     # C26 Q12
    n.r('E12', 'G1', 180.); n.r('G1', 'VA1', 1.5e3); n.c('G1', 'VA1', 100e-6)               # R30 R29 C27
    n.r('K1', '0', 10e3); n.c('K1', '0', 470e-12); n.q('VA1', 'K1', 'E2')                   # R31 C28 Q2
    n.r('E2', '0', 5.6e3); n.r('E2', 'F1', 120e3); n.c('E2', 'N11', 10e-6); n.r('N11', '0', 1e6)         # R32 R33 C30
    n.c('N11', 'r10', 0.33e-6); n.r('r10', '0', 15e3 + 12e3)                                # C6 R10 into the mixer
def rec_amp(n, x):                                               # x = INTENSITY 0..1
    n.r('N11', 'N12', 27e3); n.r('N12', 'W', 20e3 * (1 - x) + 1); n.r('W', '0', 20e3 * x + 1); n.c('W', '0', 2.2e-9)     # R35 VR5 C61
    n.r('W', 'N18', TRIM); n.r('N18', '0', 20e3); n.c('E6', 'N18', 0.1e-6)                  # R73 + VR12, VR6 as a load, C58
    n.c('N12', 'b', 1e-6); n.r('b', 'B3', 1e3); n.r('C3', 'B3', 1e6); n.c('C3', 'B3', 100e-12); n.r('B3', '0', 470e3)    # C31 R36 R38 C32 R37
    n.r('C3', 'V17', 10e3); n.q('C3', 'B3', 'E3'); n.r('E3', '0', 1e3)                      # R39 Q3 R40
    n.c('C3', 'T11', 10e-6); n.r('T11', 'W11', 20e3 * (1 - W11)); n.r('W11', 'L11', 20e3 * W11); n.r('L11', '0', 22e3)   # C33 VR11 R41
    n.c('L11', 'm', 1e-6); n.r('m', '0', 131e3)                                             # meter amplifier: R103, C105
    n.r('W11', 'd', 27e3); n.c('d', 'B4', 1e-6); n.r('B4', 'V17', 150e3); n.r('B4', '0', 22e3)           # R42 C34 R43 R44
    n.q('C4', 'B4', 'E4'); n.r('C4', 'V17', 4.7e3); n.r('E4', '0', 1e3); n.c('E4', '0', 0.068e-6)        # Q4 R45 R47 C35
    n.c('C4', 'A', 1e-6); n.r('A', 't', 6.8e3); n.l('t', 'H', 14e-3); n.c('t', 'H', 470e-12)             # C36 R48 L21 C37
    n.l('H', 'Hs', 5e-3); n.r('Hs', '0', 30.)                                               # record head, ASSUMED 5 mH 30 ohm
    n.c('H', 'bi', 330e-12); n.r('bi', '0', 25e3)                                           # C101 VR21
def play_amp(n):                                                 # HP = head voltage
    n.v('HP', 0, 1.); n.c('HP', 'p', 1e-6); n.r('p', 'B5', 1e3)                             # C51 R60
    n.r('VA5', 'V17', 820.); n.c('VA5', '0', 100e-6); n.r('VB5', 'VA5', 15e3); n.c('VB5', '0', 100e-6)   # R72 C60 R63 C52
    n.r('VB5', 'D5', 82e3); n.r('D5', '0', 56e3); n.r('D5', 'B5', 47e3); n.c('D5', 'E5', 47e-6)          # R61 R62 R64 C54
    n.c('C5', 'B5', 100e-12); n.r('C5', 'VA5', 15e3); n.q('C5', 'B5', 'E5'); n.r('E5', '0', 39e3)        # C53 R66 Q5 R65
    n.c('E5', 'F5', 22e-6); n.r('F5', '0', 270.); n.c('E6', 'F5', 6.8e-9)                   # C55 R67 C59: the integrator
    n.q('K5', 'C5', 'E13', pnp=True, ft=100e6); n.r('E13', 'G5', 180.); n.r('G5', 'VA5', 1.5e3); n.c('G5', 'VA5', 100e-6)
    n.r('K5', '0', 10e3); n.c('K5', '0', 470e-12); n.q('VA5', 'K5', 'E6'); n.r('E6', '0', 5.6e3)         # Q13 R69 R68 C56 R70 C57 Q6 R71
    n.c('E6', 'N18', 0.1e-6); n.r('N18', '0', 14e3)
def echo_out(n, y=.5, bass=.5, treble=.5, fl7=True, plug=True):  # N18 -> OUTPUT, switch at H. plug: direct sound removed
    n.r('N18', 'N20', 20e3 * (1 - y) + 1); n.r('N20', '0', 20e3 * y + 1); n.r('N20', 'e', 1e3)           # VR6 R74
    n.c('e', 'B7', 0.47e-6); n.c('B7', 'V17', 4.7e-9); n.r('B7', 'V17', 47e3); n.r('B7', '0', 100e3)     # C62 C63 R75 R76
    n.q('V17', 'B7', 'E7'); n.r('E7', '0', 39e3); n.c('E7', 'NT', 1e-6); n.r('NT', '0', 1e6)             # Q7 R77 C64 R79
    n.r('NT', 'ba', 10e3); n.r('ba', 'bw', 100e3 * (1 - bass) + 1); n.r('bw', 'bc', 100e3 * bass + 1)    # R78 VR7
    n.c('ba', 'bw', 39e-9); n.c('bw', 'bc', 39e-9); n.r('bc', 'OT', 10e3); n.r('bw', 'S', 10e3)          # C65 C66 R82 R80
    n.r('S', 'tt', 4.7e3); n.c('tt', 'tw', 3.9e-9); n.r('NT', 'tw', 100e3 * (1 - treble) + 1); n.r('tw', 'OT', 100e3 * treble + 1)  # R81 C67 VR8
    n.c('S', 'B8', 4.7e-6); n.r('B8', 'V17', 68e3); n.r('B8', '0', 27e3); n.q('C8', 'B8', 'E8')          # C68 R84 R83 Q8
    n.r('E8', '0', 2.2e3); n.c('E8', '0', 47e-6); n.r('C8', 'V17', 3.9e3); n.c('C8', 'OT', 4.7e-6); n.r('C8', 'N21', 22e3)          # R87 C70 R85 C69 R86
    if not plug: n.r('N21', 'r10', 15e3); n.c('r10', '0', 0.33e-6)
    mixer(n, fl7)
def mixer(n, fl7=True):
    n.r('N21', 'x9', 27e3); n.c('x9', 'C11', 0.47e-6); n.r('C11', 'V17', 27e3); n.r('C11', 'B11', 220e3); n.c('C11', 'B11', 47e-12)     # R9 C3 R8 R5 C2
    n.r('B11', '0', 47e3); n.q('C11', 'B11', 'E11'); n.r('E11', '0', 560.); n.c('E11', '0', 10e-6)       # R6 Q11 R7 C4
    n.q('V17', 'N21', 'E9'); n.r('E9', '0', 4.7e3); n.c('E9', 'P23', 10e-6)                 # Q9 R88 C72
    if fl7:                                                      # FL-7, twin T at 72 kHz against the bias
        n.c('P23', 'u', 2.2e-9); n.c('u', 'OUT', 2.2e-9); n.r('u', '0', 470.); n.r('P23', 'w', 1e3); n.r('w', 'OUT', 1e3); n.c('w', '0', 4.4e-9)
    else: n.r('P23', 'OUT', 1.5e3)                               # R89, units before serial 587250
    n.r('OUT', '0', 3.3e3 + 1.5e3 + 560.)                        # R92 R91 R90
def rec_net(x, v11=(0, 1.), e6=(0, 0.)):
    n = Net(); supply(n); n.v('N11', *v11); n.v('E6', *e6); rec_amp(n, x); return n

# ------------------------------------------------------------------ 3. the tape
IS, D_THICK, D_SPACE, GAP = 400e-6, 10e-6, 7e-6, 3e-6            # A, m, m, m: fitted and assumed, see the page
V_MIN, V_MID, V_MAX = 0.140, 0.280, 0.386                        # m/s at Repeat Rate 0, noon, maximum
HEADS = (0.0231, 0.0454, 0.0680)                                 # m from the record head
CHAIN = 1.41                                                     # E6 / N11 at 1 kHz, V_MID, Intensity 0: 550 mV / 390 mV, as printed
curve = lambda u: u / np.sqrt(1 + u * u)
def loss(f, v):
    k = 2 * np.pi * np.asarray(f, float) / v; x = np.maximum(k * D_THICK, 1e-9)
    return (1 - np.exp(-x)) / x * np.exp(-k * D_SPACE) * np.sinc(np.asarray(f) * GAP / v)
def play_flux(f):                                                # flux -> E6, 1 at 1 kHz
    n = Net(); supply(n); play_amp(n); g = lambda q: n.ac(q, 'E6')[0] * 1j * np.atleast_1d(q) / 1000
    return g(f) / abs(g(1000.)[0])
def head_current(f, x, loop=False):
    n = rec_net(x, (0, 0. if loop else 1.), (0, 1. if loop else 0.)); return n.ac(f, 'Hs')[0] / 30
_K = None
def flux_gain():                                                 # E6 volts per ampere of record current, 1 kHz
    global _K
    if _K is None: _K = CHAIN / abs(head_current(1000., 0.)[0]) / loss(1000., V_MID)
    return _K
def echo_gain(f, x, v): return head_current(f, x) * loss(f, v) * play_flux(f) * flux_gain()          # N11 -> E6
def loop_gain(f, x, v): return head_current(f, x, True) * loss(f, v) * play_flux(f) * flux_gain()    # E6 -> E6

# ------------------------------------------------------------------ 4. the recipe
FS = 44100.0
VREF = 1.10             # volts at pin 11 for 1.0 in the module: 0 VU (0.55 V peak) sits at -6 dBFS
LOSS_TAB = (            # v, b0, n1, n2, a1, a2, d1 : H = b0 (1 + n1 z + n2 z2) / ((1 + d1 z)(1 + a1 z + a2 z2)), z = one-sample delay
    (0.386, 0.11691,  0.74412, -1.49481, -0.82338, 0.11303, -0.92178),
    (0.334, 0.09452,  0.65858, -1.41360, -0.96972, 0.20262, -0.92248),
    (0.289, 0.07486,  0.58426, -1.31550, -1.11207, 0.30114, -0.91649),
    (0.250, 0.05906,  0.50016, -1.18417, -1.23595, 0.39513, -0.90719),
    (0.217, 0.04631,  0.46791, -1.09537, -1.32507, 0.46544, -0.90187),
    (0.187, 0.03636,  0.39573, -0.94045, -1.39282, 0.52410, -0.89831),
    (0.162, 0.02965,  0.25384, -0.65843, -1.41785, 0.55681, -0.89646),
    (0.140, 0.02488,  0.02241, -0.22764, -1.39035, 0.55175, -0.89955))
def loss_coef(v):
    v = min(max(v, LOSS_TAB[-1][0]), LOSS_TAB[0][0]); t = math.log(LOSS_TAB[0][0] / v) / math.log(0.386 / 0.140) * 7
    i = min(int(t), 6); t -= i; return [a + t * (b - a) for a, b in zip(LOSS_TAB[i][1:], LOSS_TAB[i + 1][1:])]
def mix_coef(x):
    """INTENSITY: resistor network solved once per block. ga: N11 -> emitter of Q4, gf: N18 -> emitter of Q4, volts per volt"""
    Ra, Rb = 20e3 * (1 - x) + 1, 20e3 * x + 1; Rq = 1 / (1 / 27e3 + 1 / 68e3); A = 6.955 * 0.2738
    lo = Ra + 1 / (1 / Rb + 1 / TRIM); ga = A / 27e3 / (1 / Rq + 1 / lo)
    p = 1 / (1 / Rb + 1 / (Ra + Rq)); gf = A * p / (p + TRIM) * Rq / (Ra + Rq)
    f1 = 1 / (2 * math.pi * 0.1e-6 / (1 / 20e3 + 1 / (TRIM + p))); return ga, gf, f1, 16900 / (1 + 1.2 * x)
IQ, SOFT2 = 1.43, 0.25                                          # mA, mA^2: standing current of Q4, softness of its cut-off
IQ0 = 0.5 * (IQ + math.sqrt(IQ * IQ + SOFT2))
_s = 0.5 + 0.5 * IQ / math.sqrt(IQ * IQ + SOFT2); _G = 1 / (math.exp(0.5 / FS / 68e-6) - 1)                 # slope of the corner at rest, C35 at 88.2 kHz
KI = 441.9 / 400.0 * (1 + _s * _G) / (_s * (1 + _G))            # tape units per mA: 441.9 uA in the head per mA in Q4, IS = 400 uA
HB_A, HB_B = (0.0645765455, 0.4897492113), (0.2396621102, 0.8043504933)       # half band, flat to 16 kHz, 69 dB for aliases under 15 kHz
def allpass(c, z, x):                                            # two sections, three states
    y = c[0] * (x - z[1]) + z[0]; z[0] = x; w = c[1] * (y - z[2]) + z[1]; z[1] = y; z[2] = w; return w
def highpass2(f0, Q):
    w = 2 * math.pi * f0 / FS; al = math.sin(w) / 2 / Q; c = math.cos(w); a0 = 1 + al
    b = (1 + c) / 2 / a0; return b, -2 * c / a0, (1 - al) / a0
class Recipe:
    """one tape channel. process(list) -> list. heads: active heads. T: delay of the last active head in seconds"""
    TICK = 32
    def __init__(s, T=0.24, x=0.35, heads=(2,), noise=0., flutter=0., glide=True, clamp=True, seed=1):
        s.x, s.heads, s.noise, s.flutter, s.glide, s.clamp = x, heads, noise, flutter, glide, clamp
        s.N = 1 << 18; s.tape = [0.] * s.N; s.w = 0; s.rng = np.random.default_rng(seed)
        s.P = [0.]; s.set_time(T); s.v = s.vt; s.m = s.mt; s.ph = [0.] * 2; s.dr = 0.
        s.d = [HEADS[h] * s.m / s.v * FS for h in heads]; s.v0 = s.v
        s.lp = s.ve = s.hy = 0.; s.ua, s.ub, s.da, s.db = ([0.] * 3 for _ in range(4)); s.z = [0.] * 3; s.fx1 = s.fx2 = 0.; s.q = [0.] * 4; s.nx = s.ny = 0.; s.o = [0.] * 3
    def set_time(s, T):
        d = HEADS[max(s.heads)]; s.vt = min(max(d / T, V_MIN), V_MAX); s.mt = T * s.vt / d            # inside the machine's range m = 1
    def tick(s):
        dt = s.TICK / FS
        if s.glide:                                              # motor: 1.74 s to speed up, 1.23 s to slow down
            s.v0 += (s.vt - s.v0) * (1 - math.exp(-dt / (1.74 if s.vt > s.v0 else 1.23)))
            lim = 0.5 * s.v0 * dt / HEADS[max(s.heads)]; s.m += min(max((s.mt - s.m) * dt / 0.3, -lim), lim)
        else: s.v0 = s.vt; s.m = s.mt
        fp, fc = s.v0 / (math.pi * 0.0335), s.v0 / (math.pi * 0.007)                                  # pinch roller, capstan
        s.ph[0] += 2 * math.pi * fp * dt; s.ph[1] += 2 * math.pi * fc * dt; a = 1 - math.exp(-2 * math.pi * dt)
        s.dr += a * (s.rng.standard_normal() * math.sqrt((2 - a) / a) - s.dr)                         # 1 rms, under 1 Hz
        cents = s.flutter * (4 * s.dr + 3 * math.sin(s.ph[0]) + 4 * math.sin(s.ph[1]) + 1.5 * math.sin(2 * s.ph[1] + 1))
        s.v = s.v0 * (1 + 5.7762e-4 * cents); s.P.append(s.P[-1] + s.v * dt)
        now = len(s.P) - 1; out = []                             # P[k] = tape position at sample k*TICK
        for h, d0 in zip(s.heads, s.d):
            q = s.P[now] - HEADS[h] * s.m
            if q <= 0: out.append(HEADS[h] * s.m / s.v0 * FS); continue
            j = min(int(now - d0 / s.TICK), now - 1); j = max(j, 0)
            while j + 1 < now and s.P[j + 1] <= q: j += 1
            while j > 0 and s.P[j] > q: j -= 1
            out.append((now - j - (q - s.P[j]) / (s.P[j + 1] - s.P[j])) * s.TICK)
        return out
    def process(s, xin):
        out = []; T = s.TICK; N = s.N; msk = N - 1; tape = s.tape
        ga, gf, f1, f2 = mix_coef(s.x); c2 = 1 - math.exp(-2 * math.pi * f2 / FS); r1 = math.exp(-2 * math.pi * f1 / FS); g1 = (1 + r1) / 2
        ch = 1 - math.exp(-2 * math.pi * 13.8 / FS); G = 1 / (math.exp(0.5 / FS / 68e-6) - 1); IP = 3.0; ua, ub, da, db_ = s.ua, s.ub, s.da, s.db
        hb, ha1, ha2 = highpass2(38.61, 0.534); Gp = flux_gain_u(); go, co, ho = OUT_COEF; ih = 1. / len(s.heads)
        ns = s.rng.standard_normal(len(xin)) * s.noise if s.noise else None
        for k0 in range(0, len(xin), T):
            d1 = s.tick(); step = [(b - a) / T for a, b in zip(s.d, d1)]; b0, n1, n2, a1, a2, p1 = loss_coef(s.v)
            for k in range(k0, min(k0 + T, len(xin))):
                fl = 0.
                for i in range(len(d1)):                         # read: Hermite, 4 points
                    s.d[i] += step[i]; r = s.w - s.d[i]; j = math.floor(r); t = r - j
                    y0, y1, y2, y3 = tape[(j - 1) & msk], tape[j & msk], tape[(j + 1) & msk], tape[(j + 2) & msk]
                    fl += y1 + 0.5 * t * (y2 - y0 + t * (2 * y0 - 5 * y1 + 4 * y2 - y3 + t * (3 * (y1 - y2) + y3 - y0)))
                fl *= ih                                         # heads in parallel: the mean
                if ns is not None: fl += ns[k]
                y = b0 * (fl + n1 * s.fx1 + n2 * s.fx2) - p1 * s.z[0]; s.fx2 = s.fx1; s.fx1 = fl; s.z[0] = y      # medium and head loss
                y = y - a1 * s.z[1] - a2 * s.z[2]; s.z[2] = s.z[1]; s.z[1] = y
                e6 = hb * (y - 2 * s.q[0] + s.q[1]) - ha1 * s.q[2] - ha2 * s.q[3]; s.q[1] = s.q[0]; s.q[0] = y; s.q[3] = s.q[2]; s.q[2] = e6
                e6 *= Gp; n18 = r1 * s.ny + g1 * (e6 - s.nx); s.nx = e6; s.ny = n18                               # C58
                a = (n18 - s.o[0]) * co; y = a + s.o[0]; s.o[0] = y + a; s.o[1] += ho * (y - s.o[1]); out.append(go * (y - s.o[1]))   # echo volume at 5
                v = ga * VREF * xin[k] + gf * n18; s.lp += c2 * (v - s.lp)                                        # mixing node, C61 C32
                m = [0., 0.]; dc = 0.
                for h, v in ((0, allpass(HB_A, ua, s.lp)), (1, allpass(HB_B, ub, s.lp))):                         # 2x
                    i = v + G * (v - s.ve); ve = v                                                                # Q4: mA through R47 and C35
                    if s.clamp:
                        q = i + IQ; i = 0.5 * (q + math.sqrt(q * q + SOFT2)) - IQ0; i = i if i < IP else IP               # cut-off corner
                        ve = (i + G * s.ve) / (1 + G)                                                             # the capacitor discharges alone
                    s.ve = ve; I = (KI if s.clamp else 441.9 / 400.0) * i; dc += 0.5 * I                                               # record current / IS
                    u = I - s.hy; m[h] = u / math.sqrt(1 + u * u)                                                 # C36, the tape
                s.hy += ch * (dc - s.hy)
                s.w += 1; tape[s.w & msk] = 0.5 * (allpass(HB_A, da, m[1]) + allpass(HB_B, db_, m[0]))
            s.d = d1
        return out
_g = math.tan(math.pi * 5400 / FS)
OUT_COEF = (0.659, _g / (1 + _g), 1 - math.exp(-2 * math.pi * 11.2 / FS))       # module units per volt at N18, C63 + input amplifier, C62 C64 C72
_GP = None
def flux_gain_u():
    """volts at E6 per unit of tape signal: the calibration 390 mV in, 550 mV out at 1 kHz, V_MID, Intensity 0"""
    global _GP
    if _GP is None:
        f = 1000.; H = recipe_flux(f, 0., V_MID); _GP = CHAIN / abs(H)
    return _GP
def recipe_flux(f, x, v):                                        # small signal, N11 volts -> E6 with Gp = 1, delay removed
    z = np.exp(-2j * np.pi * np.asarray(f, float) / FS); ga, gf, f1, f2 = mix_coef(x); c = 1 - math.exp(-2 * math.pi * f2 / FS)
    G = 1 / (math.exp(0.5 / FS / 68e-6) - 1); rh = math.exp(-2 * math.pi * 13.8 / FS); b0, n1, n2, a1, a2, p1 = loss_coef(v); hb, h1, h2 = highpass2(38.61, .534)
    return (ga * c / (1 - (1 - c) * z) * (1 + G - G * np.sqrt(z)) * 441.9 / 400 * (1 + rh) / 2 * (1 - z) / (1 - rh * z) * hermite(f)
            * b0 * (1 + n1 * z + n2 * z * z) / ((1 + p1 * z) * (1 + a1 * z + a2 * z * z)) * hb * (1 - z) ** 2 / (1 + h1 * z + h2 * z * z))
def hermite(f):                                                  # rms response of the 4-point read over all fractions
    w = 2 * np.pi * np.asarray(f, float) / FS; H = 0
    for t in np.arange(32) / 32:
        h = (-.5 * t + t * t - .5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3, .5 * t + 2 * t * t - 1.5 * t ** 3, -.5 * t * t + .5 * t ** 3)
        H = H + np.abs(sum(a * np.exp(1j * w * k) for k, a in enumerate(h))) ** 2
    return np.sqrt(H / 32)

# ------------------------------------------------------------------ 5. numbers
FQ = np.array([50, 100, 200, 500, 1000, 2000, 3000, 5000, 7000, 10000.])
row = lambda a, k='%7.2f': ' '.join(k % q for q in np.atleast_1d(a))
def recipe_out(f, x, v):                                         # 1.0 in the module -> module output, one repeat, small signal
    z = np.exp(-2j * np.pi * np.asarray(f, float) / FS); f1 = mix_coef(x)[2]; r = math.exp(-2 * math.pi * f1 / FS); go, co, ho = OUT_COEF
    return recipe_flux(f, x, v) * flux_gain_u() * VREF * (1 + r) / 2 * (1 - z) / (1 - r * z) * go * co * (1 + z) / (1 - (1 - 2 * co) * z) * (1 - ho) * (1 - z) / (1 - (1 - ho) * z)
def circuit_out(f, x, v):                                        # the same thing from the drawing, scaled at 1 kHz only
    def h(q):
        n = Net(); supply(n); input_amp(n); a = n.ac(q, 'N11')[0]
        n = rec_net(x, (0, 0.), (0, 1.)); b = n.ac(q, 'N18')[0]
        n = Net(); supply(n); n.v('N18', 0, 1.); echo_out(n); return np.abs(a * b * n.ac(q, 'OUT')[0] * echo_gain(q, x, v))
    return h(f) / _norm()
_N = []
def _norm():
    if not _N:
        def ref(q):
            n = Net(); supply(n); input_amp(n); a = n.ac(q, 'N11')[0]; n = rec_net(0., (0, 0.), (0, 1.)); b = n.ac(q, 'N18')[0]
            n = Net(); supply(n); n.v('N18', 0, 1.); echo_out(n); return np.abs(a * b * n.ac(q, 'OUT')[0] * echo_gain(q, 0., V_MID))
        _N.append(ref(np.array([1000.]))[0])
    return _N[0]
def tone(r, f, amp, n, skip):                                    # drives a Recipe, returns harmonics 1..5 of the last n samples
    N = skip + n; y = np.array(r.process([amp * math.sin(2 * math.pi * f * k / FS) for k in range(N)]))[-n:]
    w = np.hanning(n); k = np.arange(n); return [abs(2 * np.sum(w * y * np.exp(-2j * np.pi * h * f * k / FS)) / w.sum()) for h in range(1, 6)], y
def circuit_harm(f0, amp, x, v):
    """record amplifier as transistors, sine at N11; then tape curve, loss, playback chain harmonic by harmonic"""
    P = 1 / f0; n = max(250, min(1000, int(5e5 * P))); cyc = max(5, int(6e-3 * f0)); net = rec_net(x, (lambda t: amp * math.sin(2 * math.pi * f0 * t), 1.), (0, 0.))
    I = net.tran(cyc * P, P / n, 'Hs')[0][-n:] / 30; I = I - I.mean(); X = np.fft.rfft(curve(I / IS)) * 2 / n
    q = f0 * np.arange(1, 6); q = np.minimum(q, 40000.); nn = rec_net(x, (0, 0.), (0, 1.)); b = nn.ac(q, 'N18')[0]; nn = Net(); supply(nn); nn.v('N18', 0, 1.); echo_out(nn)
    ia = Net(); supply(ia); input_amp(ia); a = np.abs(ia.ac(q, 'N11')[0]); H = np.abs(b * nn.ac(q, 'OUT')[0]) * loss(q, v) * np.abs(play_flux(q)) * a / a.max()
    return np.abs(X[1:6]) * H, I
def growth(f, x, v): L = np.abs(loop_gain(f, x, v)); k = int(np.argmax(L)); return db(L[k]), f[k]
def spectrum_peak(y):
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y)))); k = int(np.argmax(Y[5:])) + 5; return k * FS / len(y)
def a_weight(f):
    f = np.maximum(f, 1e-3); f2 = f * f; return 1.2589 * 12194. ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194. ** 2))

def fit_table():
    """needs scipy. New LOSS_TAB for the constants of part 3: digital filter = circuit path / rest of the recipe, 8 speeds and the 7 between them"""
    from scipy.optimize import least_squares
    f = np.geomspace(60, 16000, 150); z = np.exp(-2j * np.pi * f / FS); vs = np.array([t[0] for t in LOSS_TAB]); mv = np.concatenate([vs, np.sqrt(vs[1:] * vs[:-1])])
    ls = lambda c: c[0] * (1 + c[1] * z + c[2] * z ** 2) / ((1 + c[5] * z) * (1 + c[3] * z + c[4] * z ** 2))
    tg = [db(echo_gain(f, .35, v)) - db(recipe_flux(f, .35, v) * flux_gain_u()) + db(ls(loss_coef(v))) for v in mv]
    wt = [np.where(f > 12000, .1, np.where(t > -25, np.where(f < 5000, 2., 1), np.where(t > -45, .2, .03))) for t in tg]
    def dec(p):
        q = p.reshape(-1, 6); a2 = .97 * np.tanh(q[:, 4])
        return np.stack([np.exp(q[:, 0]), q[:, 1], q[:, 2], (1 + a2) * .985 * np.tanh(q[:, 3]), a2, .985 * np.tanh(q[:, 5])], 1)
    def res(p, reg):
        c = dec(p); q = p.reshape(-1, 6); return np.concatenate([w * (db(ls(k)) - t) for k, t, w in zip(np.concatenate([c, (c[1:] + c[:-1]) / 2]), tg, wt)] + [reg * (q[2:] - 2 * q[1:-1] + q[:-2]).ravel()])
    c = np.array([t[1:] for t in LOSS_TAB]); p = np.stack([np.log(c[:, 0]), c[:, 1], c[:, 2], np.arctanh(c[:, 3] / (1 + c[:, 4]) / .985), np.arctanh(c[:, 4] / .97), np.arctanh(c[:, 5] / .985)], 1).ravel()
    for reg in (.5, .1, .02): p = least_squares(res, p, args=(reg,), max_nfev=300).x
    print(',\n'.join('    (%.3f, %.5f, %8.5f, %8.5f, %8.5f, %.5f, %.5f)' % ((v,) + tuple(k)) for v, k in zip(vs, dec(p))))

def recipe_loop(f, x, v):
    ga, gf, f1, _ = mix_coef(x); r = math.exp(-2 * math.pi * f1 / FS); z = np.exp(-2j * np.pi * np.asarray(f, float) / FS)
    return recipe_flux(f, x, v) * flux_gain_u() * gf / ga * (1 + r) / 2 * (1 - z) / (1 - r * z)
def main(quick):
    print('A. DC volts: simulated (printed on the drawing)')
    n = Net(); supply(n); input_amp(n); n.dc(); print('   Q1 base %.1f (5)  Q12 emitter %.1f (14)  Q12 collector %.1f (7)' % tuple(n.vdc('B1', 'E12', 'K1')), end='')
    gi = abs(n.ac(1000., 'N11', 'C1'))[:, 0]
    n = rec_net(0.); n.dc(); print('  Q3 base %.1f (1.5)  Q4 base %.1f (2) emitter %.1f (1.5) collector %.1f (10)' % tuple(n.vdc('B3', 'B4', 'E4', 'C4')))
    n = Net(); supply(n); play_amp(n); n.dc(); print('   Q5 base %.1f (5)  Q13 emitter %.1f (14)' % tuple(n.vdc('B5', 'E13')), end='')
    n = Net(); supply(n); n.v('N18', 0, 1.); echo_out(n); n.dc(); print('  Q7 base %.1f (11)  Q8 base %.1f (4.7) collector %.1f (9.5)  Q11 collector %.1f (5)' % tuple(n.vdc('B7', 'B8', 'C8', 'C11')))
    print('B. levels at 1 kHz for -50 dBm (2.4 mV) at MIC, in mV rms: simulated (printed)')
    a = 390 * abs(rec_net(.5).ac(1000., 'T11', 'E4', 'Hs'))[:, 0]; print('   N11 %.0f (390)  Q1 collector %.1f (9)  Q3 output %.0f (930)  Q4 emitter %.0f (240)  record current %.0f uA' % (2.4 * gi[0], 2.4 * gi[1], a[0], a[1], a[2] / 30 * 1000))
    n = Net(); supply(n); play_amp(n); g = abs(n.ac(1000., 'E6', 'C5'))[:, 0]; print('   playback amplifier gain %.1f = 1/(2 pi 1000 C59 R67); 5 mV gives %.0f mV (550), Q5 collector %.1f (12.7)' % (g[0], 5 * g[0], 5 * g[1]))
    for plug, nm in ((True, 'direct sound off'), (False, 'direct sound on')):
        n = Net(); supply(n); n.v('N18', 0, 1.); echo_out(n, 1., plug=plug); print('   490 mV at the ECHO pot, full volume, %s: output %.0f mV' % (nm, 490 * abs(n.ac(1000., 'OUT')[0][0])), '(195 = -12 dBm)' if plug else '')
    n = Net(); supply(n); n.v('N11', 0, 1.); n.c('N11', 'r', .33e-6); n.r('r', 'N21', 15e3); n.r('N21', '0', 22e3 + 2.4e3); mixer_bias(n); print('   direct sound, 390 mV at N11: output %.0f mV (140 = -15 dBm)' % (390 * abs(n.ac(1000., 'OUT')[0][0])))
    if not quick:
        n = Net(); supply(n); input_amp(n, lambda t: 2.4e-3 * (1 if (t * 1000) % 1 < .5 else -1)); n.v('E6', 0, 0.); rec_amp(n, 0.)
        y = n.tran(6e-3, 1e-6, 'N11', 'E4', 'C4', 'Hs')[:, -1000:]; print('C. 1 kHz square: N11 %.2f Vpp (0.8)  Q4 emitter %.2f Vpp (0.5)  Q4 collector %.1f Vpp (6.2)' % tuple(np.ptp(q) for q in y[:3]), end='')
        X = np.fft.rfft(curve((y[3] - y[3].mean()) / 30 / IS)); f = np.arange(1, 41) * 1000.; X[0] = 0; X[41:] = 0; n = rec_net(0., (0, 0.), (0, 1.)); X[1:41] *= loss(f, V_MID) * play_flux(f) * n.ac(f, 'N18')[0]
        w = np.fft.irfft(X, 1000); print('  echo pot %.2f Vpp when it reads 490 mV rms (1.4)' % (np.ptp(w) * .49 / w.std()))
    print('D. one repeat, INTENSITY 0.35, one head, dB; circuit then recipe\n        Hz ' + row(FQ, '%7d'))
    for v in (V_MAX, V_MID, 0.2, V_MIN): print('   %.0f cm/s ' % (v * 100) + row(db(circuit_out(FQ, .35, v)))); print('   recipe  ' + row(db(recipe_out(FQ, .35, v))))
    g = np.geomspace(100, 12000, 300)
    for v in (V_MAX, V_MID, V_MIN, .068): e = db(head_current(g, 0.) * loss(g, v)); print('   record amplifier and tape at %.1f cm/s: -3 dB at %.0f Hz' % (v * 100, g[np.where(e > e[g < 1000].max() - 3)[0].max()]))
    print('E. gain once round the loop, dB (circuit)\n              Hz ' + row(FQ, '%7d'))
    ff = np.geomspace(60, 8000, 90)
    for v in (V_MAX, V_MID, V_MIN):
        for x in (.35, .757, 1.): print('   %.0f cm/s x%.2f ' % (v * 100, x) + row(db(loop_gain(FQ, x, v))) + '   peak %+.2f dB at %.0f Hz' % growth(ff, x, v) + '; recipe within %.2f dB to 5 kHz' % np.abs(db(recipe_loop(FQ[:8], x, v)) - db(loop_gain(FQ[:8], x, v))).max())
        lo, hi = .3, 1.
        for _ in range(12): x = (lo + hi) / 2; lo, hi = (x, hi) if growth(ff, x, v)[0] < 0 else (lo, x)
        print('   runs away from INTENSITY %.2f' % x)
    print('F. distortion of one repeat, INTENSITY 0, %.0f cm/s: level of the repeat (1.0 = full scale), H2 and H3 in dB; circuit | recipe' % (V_MID * 100))
    for f0 in (100., 1000., 4000., 8000.):
        for a in (.25, .5, 1., 2.):
            r = Recipe(T=.0231 / V_MID, x=0., heads=(0,)); h, _ = tone(r, f0, a, 8820, 6000); s = '   %5.0f Hz %.2f  ' % (f0, a)
            if not quick: c, _ = circuit_harm(f0, a * VREF, 0., V_MID); c0 = CAL() * c; s += '%6.2f dB %6.1f %6.1f  |  ' % (db(c0[0]), db(c[1] / c[0]), db(c[2] / c[0]))
            print(s + '%6.2f dB %6.1f %6.1f' % (db(h[0]), db(h[1] / h[0]), db(h[2] / h[0])))
    print('G. runaway of the recipe from tape noise alone, 12 s')
    for T, hd in ((.0231 / V_MID, (0,)), (.243, (2,)), (.243, (0, 1, 2)), (.487, (2,)), (.176, (2,))):
        r = Recipe(T=T, x=1., heads=hd, noise=NOISE); y = np.array(r.process([0.] * int(12 * FS))); t = y[-44100:]; k = np.argmax(np.abs(y) > .1 * np.abs(t).max())
        print('   T %.0f ms heads %s: %.2f rms, %.2f peak; strongest line %.0f Hz; within 20 dB of it after %.1f s' % (T * 1e3, ','.join(str(q + 1) for q in hd), t.std(), np.abs(t).max(), spectrum_peak(t), k / FS))
    print('H. noise, repeats, transport')
    r = Recipe(x=0., noise=NOISE); y = np.array(r.process([0.] * 88200))[22050:]; Y = np.fft.rfft(y * np.hanning(len(y))); q = np.fft.rfftfreq(len(y), 1 / FS); an = math.sqrt(2 * np.sum(np.abs(Y * a_weight(q)) ** 2) / np.sum(np.hanning(len(y)) ** 2) / len(y))
    print('   noise of the repeats %.1f dB(A) under 0 VU (service notes: 60)' % -db(an / (.5 / math.sqrt(2))))
    for x in (.35, .5, .7):
        r = Recipe(T=.243, x=x); y = np.array(r.process([.25 * math.sin(2 * math.pi * 1000 * k / FS) if k < 2205 else 0. for k in range(int(1.4 * FS))])); D = int(.243 * FS)
        e = [y[D * k:D * k + 2600].std() for k in range(1, 5)]; print('   INTENSITY %.2f: repeats 2, 3, 4 of a 1 kHz burst at %s dB' % (x, row([db(a / e[0]) for a in e[1:]], '%.1f')))
    for a, b in ((.176, .487), (.487, .176)):
        r = Recipe(T=a, heads=(2,)); [r.tick() for _ in range(3000)]; r.d = r.tick(); r.set_time(b); d = []
        for k in range(int(6 * FS / 32)): r.d = r.tick(); d.append(r.d[0] / FS)
        d = np.array(d); t86 = np.argmax(np.abs(d - a) > .86 * abs(b - a)) * 32 / FS; print('   Delay Time %.0f to %.0f ms: 86 %% after %.2f s, pitch goes to %+.0f cents' % (a * 1e3, b * 1e3, t86, (lambda c: c[np.argmax(np.abs(c))])(1200 * np.log2(1 - np.diff(d) * FS / 32))))
    r = Recipe(T=.243, heads=(2,), flutter=1.); d = np.array([(r.tick(), r.v / r.v0)[0][0] for _ in range(30000)])[2000:] / FS; c = 1200 * np.log2(1 - np.diff(d) * FS / 32)
    print('   wow and flutter at 243 ms: %.1f cents rms, %.1f cents peak (99 %%), delay moves by %.0f us rms' % (c.std(), np.percentile(np.abs(c), 99), d.std() * 1e6))
    print('I. controls the module does not have, change at the output in dB\n                         Hz ' + row(FQ, '%7d'))
    def out(**k): n = Net(); supply(n); n.v('N18', 0, 1.); echo_out(n, **k); return db(n.ac(FQ, 'OUT')[0])
    for nm, k in (('BASS 10', dict(bass=1.)), ('BASS 7.5', dict(bass=.75)), ('BASS 2.5', dict(bass=.25)), ('BASS 0', dict(bass=0.)), ('TREBLE 10', dict(treble=1.)), ('TREBLE 7.5', dict(treble=.75)), ('TREBLE 2.5', dict(treble=.25)), ('TREBLE 0', dict(treble=0.)), ('ECHO VOLUME 10', dict(y=1.)), ('ECHO VOLUME 2.5', dict(y=.25)), ('no FL-7 board', dict(fl7=False))):
        print('   %-24s ' % nm + row(out(**k) - out()))
    print('J. constants for the C code: Gp %.4f  KI %.4f  G %.4f  IQ0 %.4f  VREF %.2f  out %.3f %.4f %.6f' % (flux_gain_u(), KI, 1 / (math.exp(0.5 / FS / 68e-6) - 1), IQ0, VREF, *OUT_COEF), ' high pass b %.6f a1 %.6f a2 %.6f' % highpass2(38.61, .534))
    print('   INTENSITY ga gf f1 f2:', '  '.join('%.2f: %.4f %.4f %.1f %.0f' % ((x,) + mix_coef(x)) for x in (0., .25, .5, .757, 1.)))
def mixer_bias(n):                                               # Q9 is biased from the collector of Q8 through R86
    n.v('bias', 9.5); n.r('bias', 'N21', 24.4e3 * 1e0); mixer(n)
    n.R = [q for q in n.R if not (q[0] == n.k('N21') and q[1] == -1)]
def CAL():                                                       # tape units through the circuit -> module units
    if not _N: circuit_out(np.array([1000.]), 0., V_MID)
    n = Net(); supply(n); input_amp(n); return IS * flux_gain() * abs(n.ac(1000., 'N11')[0][0]) / _N[0] / VREF
NOISE = 1e-3
if __name__ == '__main__':
    fit_table() if 'table' in sys.argv else main('quick' in sys.argv)
