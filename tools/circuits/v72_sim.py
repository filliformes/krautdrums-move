#!/usr/bin/env python3
"""Telefunken / Siemens / TAB V72 tube amplifier (NWDR drawing S 843, units from no. 1001). Filliformes, MIT.

  python tools/circuits/v72_sim.py           reference numbers of docs/circuits/v72.md (4 minutes, uses all cores)
  python tools/circuits/v72_sim.py quick     operating point, responses and the small model only (20 s)
  python tools/circuits/v72_sim.py tables    the constants and the four tables of the small model, as C (88.2 kHz)

Two models, numpy only:
  V72    every part of the audio path and of the supply, 15 nodes, 17 capacitors and coils, two pentodes with grid and screen
         current, output core. Trapezoid rule, Newton on the 7 device voltages. Rows of the input run side by side.
  Small  the model for the module: 11 states, no iteration in the main loop (section 6 of the document)."""
import sys
import numpy as np

# ---------------------------------------------------------------- parts, as drawn (numbers = position numbers of the drawing)
R11, R12, R13, R14, R15, R16 = 400e3, 1.25e3, 50e3, 800e3, 800e3, 200e3
R18, R19, R20, R21, R22, R23, R24 = 80e3, 50e3, 5e3, 3e6, 500., 200e3, 30e3
R25, R26, R27 = 2e3, 2.5e3, 2.5e3
C30, C31, C32, C33, C34, C35, C36, C37, C38 = 1e-6, .05e-6, .025e-6, 2e-6, 8e-6, 8e-6, 8e-6, 8e-6, 8e-6
C39, C40 = 50e-12, 40e-12
# ---------------------------------------------------------------- not on the drawing: measured by others, or assumed
P0 = dict(
    N1=10.,          # input transformer, both primaries in series ("2 x 1:20")
    Rcu1=92., Rcu2=4.3e3,          # copper, measured on two units by a repairer
    Lp1=22.,         # primary inductance [derived from +-1 dB at 50 Hz]
    Lleak=.45, Cw=45e-12,          # leakage (at the secondary) and winding + stray capacitance [assumed: flat to 20 kHz]
    N2=11.2, Rcp=840., Rcs=10.,    # output transformer 3896:348, copper from the wire gauges
    L2=334., psis=.70, nsat=12.,   # primary inductance, saturation flux (mumetal 0.75 T x 2.4 cm2 x 3896), knee order
    Lch=300., Rch=11.76e3,         # plate choke
    Cp1=20e-12, Cp2=100e-12,       # stray at the two plates
    Voc=321., Rrect=2.5e3,         # rectifier: open voltage and mean source resistance -> about 250 V after R25
    Rs=200., RL=300.,              # source and load
    gsh=.3)                        # grid current starts this much earlier than on a 12AX7
CG1, CA, CGA = 4.3e-12, 5.5e-12, .06e-12       # EF804S sheet, p. 333

# ---------------------------------------------------------------- EF804S (volts, amperes), fitted to the curves of the sheet, p. 335
T1 = (35.6413, .7609, .8081, 6.7915, 3.7189e-3)       # below 2 mA
T2 = (37.5479, .604, 1.077, 3.7812, 3.4362e-3)        # above 90 V on the screen
TOT1, TOT2 = 1.19*.989, 1.19*.932                     # cathode over plate current: the screen takes 19 % at 250 V
def space(t, vg, vs):
    """cathode current without its screen share, and slope against vg"""
    mu, h, d, b, G = t
    e = vg + vs/mu + h; r = np.sqrt(e*e + d*d); u = .5*(e + r)
    I = G*u*u/(u + b); return I, G*u*(u + 2*b)/(u + b)**2*u/r
def tube1(vg, vs, va):
    I, g = space(T1, vg, vs); mu = T1[0]
    v = np.maximum(va, 0.); k = v/(v + 2.8); dk = np.where(va > 0, 2.8/(v + 2.8)**2, 2.8/7.84)
    k = np.where(va > 0, k, va/2.8); tot = TOT1
    return part(I, g, mu, k, dk, tot)
def tube2(vg, vs, va):
    I, g = space(T2, vg, vs); mu = T2[0]
    v = np.maximum(va, 0.); q = np.sqrt(v + .3); s = v/q; ds = (q - .5*v/q)/(v + .3)
    k = s/(s + 1.15); dk = 1.15*ds/(s + 1.15)**2
    d0 = 1/np.sqrt(.3)/1.15; k = np.where(va > 0, k, va*d0); dk = np.where(va > 0, dk, d0); tot = TOT2
    return part(I, g, mu, k, dk, tot)
def part(I, g, mu, k, dk, tot):
    # plate = I k ; screen = I (tot - k): the cathode current does not depend on the plate
    ia, is_ = I*k, I*(tot - k)
    return ia, is_, g*k, g*k/mu, I*dk, g*(tot - k), g*(tot - k)/mu, -I*dk
def grid(v, sh):
    Gg, xi, Cg = 6.177e-4, 1.314, 9.901
    x = Cg*(v + sh); s = np.logaddexp(0, x)/Cg; ig = Gg*s**xi
    return ig, Gg*xi*s**(xi - 1)*.5*(1 + np.tanh(.5*x))
# ---------------------------------------------------------------- network
NN = 'p g1 p1 s1 k1 g2 k2 s2 p2 B34 B35 B38 B37 B36 q'.split(); ix = {n: i for i, n in enumerate(NN)}

class V72:
    def __init__(s, fs, B=1, **kw):
        s.p = P = {**P0, **kw}; s.fs = fs; s.B = B; n = P['N1']; T = 1/fs; s.T = 0
        s.Ra = n*n*(P['Rs'] + P['Rcu1']); Ca = C30/n/n
        RL2 = P['N2']**2*(P['RL'] + P['Rcs']); s.RL2 = RL2
        s.res = [('g1', 0, R11), ('k1', 0, R12), ('B35', 'B34', R13), ('s1', 0, R14), ('s1', 'B34', R15), ('p1', 'B34', R16),
                 ('p2', 'k1', R18 + R20), ('k1', 'k2', R19), ('g2', 0, R21), ('k2', 0, R22), ('s2', 'k2', R23), ('s2', 'B35', R24),
                 ('B38', 'B35', R25), ('B37', 'B38', R27), ('B36', 'B37', R26), ('q', 0, RL2)]
        s.cap = [('g1', 0, P['Cw'] + CG1), ('g1', 'p1', CGA), ('p1', 0, CA + P['Cp1']), ('p1', 'g2', C32), ('g2', 0, CG1), ('g2', 'p2', CGA),
                 ('p2', 0, CA + P['Cp2']), ('p2', 'k1', C39 + C40), ('s1', 0, C31), ('B34', 0, C34), ('B35', 0, C35), ('B38', 0, C38),
                 ('B37', 0, C37), ('B36', 0, C36)]
        # series branches R + C (+ source) and R + L
        s.rc = [('IN', 'p', s.Ra, Ca), ('p2', 'q', P['Rcp'], C33)]
        s.rl = [('p', 'g1', P['Rcu2'], P['Lleak']), ('B35', 'p2', P['Rch'], P['Lch']), ('p', 0, 0., P['Lp1']*n*n)]
        s.build(T); s.T = 0; s.dc(); s.T = T
    def lin(s, T):
        N = len(NN); G = np.zeros((N, N))
        def st(a, b, g):
            for i, j in ((a, b), (b, a)):
                if i not in (0, 'IN'):
                    G[ix[i], ix[i]] += g
                    if j not in (0, 'IN'): G[ix[i], ix[j]] -= g
        for a, b, r in s.res: st(a, b, 1/r)
        G[ix['B36'], ix['B36']] += 1/s.p['Rrect']
        return G, st
    def ports(s):
        N = len(NN); Nv = np.zeros((7, N)); Ni = np.zeros((N, 7))
        for r, (a, b) in enumerate((('g1', 'k1'), ('s1', 'k1'), ('p1', 'k1'), ('g2', 'k2'), ('s2', 'k2'), ('p2', 'k2'), ('q', None))):
            Nv[r, ix[a]] = 1
            if b: Nv[r, ix[b]] = -1
        Ni = -Nv.T                      # each port current leaves the first node and enters the second
        return Nv, Ni
    def build(s, T):
        G, st = s.lin(T); N = len(NN)
        s.gc = np.array([2*c/T for _, _, c in s.cap])
        for (a, b, c), g in zip(s.cap, s.gc): st(a, b, g)
        s.zrc = np.array([r + T/(2*c) for _, _, r, c in s.rc]); s.hrc = np.array([T/(2*c) for _, _, r, c in s.rc])
        for (a, b, r, c), z in zip(s.rc, s.zrc): st(a, b, 1/z)
        s.zrl = np.array([r + 2*l/T for _, _, r, l in s.rl]); s.lrl = np.array([2*l/T - r for _, _, r, l in s.rl])
        for (a, b, r, l), z in zip(s.rl, s.zrl): st(a, b, 1/z)
        s.H = np.linalg.inv(G); s.Nv, s.Ni = s.ports()
        s.A = s.Nv @ s.H; s.K = s.A @ s.Ni
        def inc(br):
            M = np.zeros((len(br), N))
            for r, b in enumerate(br):
                if b[0] not in (0, 'IN'): M[r, ix[b[0]]] = 1
                if b[1] not in (0, 'IN'): M[r, ix[b[1]]] = -1
            return M
        s.Mc, s.Mrc, s.Mrl = inc(s.cap), inc(s.rc), inc(s.rl); s.T = T
    def dc(s):
        """rest point: capacitors open, coils short"""
        G, st = s.lin(1.); 
        for a, b, r, l in s.rl: st(a, b, 1/max(r, 1e-3))
        G[ix['q'], ix['q']] += 1e3; G[ix['g2'], ix['g2']] += 0
        src = np.zeros(len(NN)); src[ix['B36']] = s.p['Voc']/s.p['Rrect']
        Nv, Ni = s.ports(); H = np.linalg.inv(G); A = Nv @ H; K = A @ Ni; v = np.array([[-3., 90, 100, -2.5, 150, 180, 0]]); 
        for it in range(4000):
            i, J = s.dev(v); r = (A @ src)[None] + i @ K.T - v; r[:, 6] = -v[:, 6]
            M = K[None] @ J - np.eye(7)[None]; M[:, 6] = 0; M[:, 6, 6] = -1
            dv = np.linalg.solve(M, -r[..., None])[..., 0]; v = v + np.clip(dv, -5, 5)*.5
            if abs(dv).max() < 1e-10: break
        else: raise RuntimeError('no rest point')
        i, _ = s.dev(v); i[:, 6] = 0; x = H @ (src + Ni @ i[0]); s.x0 = x
        s.x = np.tile(x, (s.B, 1)); s.v = np.tile(v[0], (s.B, 1))
        s.vc = s.x @ s.Mc.T; s.ic = np.zeros((s.B, len(s.cap)))
        s.vcrc = s.x @ s.Mrc.T; s.irc = np.zeros((s.B, 2))
        vl = s.x @ s.Mrl.T; s.irl = np.zeros((s.B, 3)); s.irl[:, 1] = (x[ix['B35']] - x[ix['p2']])/s.p['Rch']; s.vrl = vl
        s.psi = np.zeros(s.B); s.vq = np.zeros(s.B); s.ein = np.zeros(s.B); s.src = src; s.i0 = i[0]
        s.imax = 0
    def dev(s, v):
        B = len(v); i = np.empty((B, 7)); J = np.zeros((B, 7, 7))
        for o, tube in ((0, tube1), (3, tube2)):
            ia, is_, a1, a2, a3, b1, b2, b3 = tube(v[:, o], v[:, o + 1], v[:, o + 2]); ig, g = grid(v[:, o], s.p['gsh'])
            i[:, o], i[:, o + 1], i[:, o + 2] = ig, is_, ia
            J[:, o, o] = g
            J[:, o + 1, o], J[:, o + 1, o + 1], J[:, o + 1, o + 2] = b1, b2, b3
            J[:, o + 2, o], J[:, o + 2, o + 1], J[:, o + 2, o + 2] = a1, a2, a3
        if s.T:                       # output core, flux by the trapezoid rule
            ps = s.psi + .5*s.T*(v[:, 6] + s.vq); i[:, 6], d = s.core(ps); J[:, 6, 6] = d*.5*s.T
        else: i[:, 6] = 0
        return i, J
    def core(s, ps):
        P = s.p; a = ps/P['psis']; n = P['nsat']; w = np.abs(a)**n
        return ps/P['L2']*(1 + w), (1 + (n + 1)*w)/P['L2']
    def step(s, e):
        """e: source voltage (B,), returns the output voltage at the load"""
        src = np.tile(s.src, (s.B, 1)); en = s.p['N1']*e
        jc = s.gc*s.vc + s.ic; src += jc @ s.Mc
        # R-C series branches: i = (v - vc)/z ; the first one hangs on the source
        ec = s.vcrc + s.hrc*s.irc                              # capacitor voltage carried over
        src += (ec/s.zrc) @ s.Mrc; src[:, ix['p']] += en/s.zrc[0]
        jl = (s.vrl + s.lrl*s.irl)/s.zrl; src -= jl @ s.Mrl
        p = src @ s.A.T; v = s.v
        for it in range(60):
            i, J = s.dev(v); r = p + i @ s.K.T - v
            dv = np.linalg.solve(s.K[None] @ J - np.eye(7)[None], -r[..., None])[..., 0]
            lim = 20/np.maximum(20, np.abs(dv).max(1)); v = v + dv*lim[:, None]
            if np.abs(dv).max() < 1e-7: break
        s.imax = max(s.imax, it); s.v = v; i, _ = s.dev(v); x = (src + i @ s.Ni.T) @ s.H.T; s.x = x
        vc = x @ s.Mc.T; s.ic = s.gc*(vc - s.vc) - s.ic; s.vc = vc
        vr = x @ s.Mrc.T; vr[:, 0] += en; irc = (vr - ec)/s.zrc; s.vcrc = ec + s.hrc*irc; s.irc = irc
        vl = x @ s.Mrl.T; s.irl = vl/s.zrl + jl; s.vrl = vl
        s.psi = s.psi + .5*s.T*(v[:, 6] + s.vq); s.vq = v[:, 6]; s.i = i
        P = s.p; return x[:, ix['q']]/P['N2']*P['RL']/(P['RL'] + P['Rcs'])
    def ac(s, f, **o):
        """small-signal gain source -> load at the rest point"""
        P = {**s.p, **o}; G, st = s.lin(1.); G = G.astype(complex); w = 2j*np.pi*f; n = P['N1']
        def stc(a, b, g):
            for i, j in ((a, b), (b, a)):
                if i not in (0, 'IN'):
                    G[ix[i], ix[i]] += g
                    if j not in (0, 'IN'): G[ix[i], ix[j]] -= g
        for a, b, c in s.cap: stc(a, b, w*c)
        for a, b, r, c in s.rc: stc(a, b, 1/(r + 1/(w*c)))
        for a, b, r, l in s.rl: stc(a, b, 1/(r + w*l))
        G[ix['q'], ix['q']] += 1/(w*P['L2'])
        T = s.T; s.T = 0; _, J = s.dev(s.v[:1]); s.T = T
        G -= s.Ni @ J[0] @ s.Nv
        b = np.zeros(len(NN), complex); r0, c0 = s.rc[0][2:]; b[ix['p']] = n/(r0 + 1/(w*c0))
        x = np.linalg.solve(G, b); s.xac = x; return x[ix['q']]/P['N2']*P['RL']/(P['RL'] + P['Rcs'])
    def run(s, e, probe=()):
        """e (B, n) -> output (B, n), and the named node voltages"""
        n = e.shape[1]; out = np.empty(e.shape); pr = {q: np.empty(e.shape) for q in probe}
        for k in range(n):
            out[:, k] = s.step(e[:, k])
            for q in probe: pr[q][:, k] = s.x[:, ix[q]] if q in ix else s.psi
        return (out, pr) if probe else out

# ================================================================ the small model, for the module (document, section 6)
FULL = 4.357                    # volts at the V72 output for 1.0 in the module, Drive 0: peak of a +12 dBu sine
GAIN = 52.18                    # source to load at 1 kHz, small signal: 34.35 dB
NT1, NE1, NIM, NFX = 64, 64, 32, 40
def _solve(f, x):
    x = np.array(x, float)
    for _ in range(300):
        r = f(x); J = np.empty((len(r), len(x)))
        for k in range(len(x)):
            h = 1e-6*max(1, abs(x[k])); y = x.copy(); y[k] += h; J[:, k] = (f(y) - r)/h
        d = np.linalg.solve(J, -r); m = np.abs(d).max(); x += d*min(1, 10/m if m else 1)
        if m < 1e-9: return x
    raise RuntimeError('no solution')
def second_tube(xoc, E, zp, rs, i0, B35, vk1):
    """V2 at rest of its slow nodes: grid fed from xoc through rs, plate from E - zp (ia - i0). Returns ia, k2, grid voltage"""
    def dev(z):
        a = lambda v: np.array([v]); k2, s2, x, p2 = z
        t = tube2(a(x - k2), a(s2 - k2), a(p2 - k2)); return t[0][0], t[1][0], grid(a(x - k2), P0['gsh'])[0][0]
    def f(z):
        k2, s2, x, p2 = z; ia, is_, ig = dev(z)
        return np.array([(ia + is_ + ig)*1e3 + (s2 - k2)/R23*1e3 - k2/R22*1e3 - (k2 - vk1)/R19*1e3, (B35 - s2)/R24*1e3 - is_*1e3 - (s2 - k2)/R23*1e3,
                         (xoc - x)/rs*1e3 - ig*1e3, E - zp*(ia - i0) - p2])
    z = _solve(f, [3, 180, min(xoc, 3), max(E, 50)]); return dev(z)[0], z[0], z[2]
def design(fs, **kw):
    """constants of the small model at the rate fs (88.2 kHz in the module)"""
    a = V72(fs, 1, **kw); P = a.p; T = 1/fs; x = dict(zip(NN, map(float, a.x0))); c = {}; n = P['N1']
    # input network, all seen from the secondary
    C = C30/n/n; Lm = P['Lp1']*n*n; c['Hc'] = T/(2*C); c['Ga'] = 1/(n*n*(P['Rs'] + P['Rcu1']) + c['Hc']); c['Gl'] = T/(2*Lm)
    rr = P['Rcu2'] + R11; S = c['Ga'] + c['Gl'] + 1/rr; c['Kj'] = R11/rr/S; c['Ka'] = c['Kj']*c['Ga']
    c['Zg'] = 1/(1/(P['Rcu2'] + 1/(c['Ga'] + c['Gl'])) + 1/R11); c['Rg2'] = P['Rcu2']; c['Gg2'] = 1/R11
    # first tube and the feedback node
    mu, h, d, b, G = T1; kap = 1 + 1/mu; c['Mu'] = 1/mu; c['H'] = h; c['Rk'] = 1/(1/R12 + 1/(R18 + R20) + 1/R19); c['Kf'] = kap*c['Rk']; c['Tot'] = TOT1
    c['Gf'] = 1/(R18 + R20); c['G19'] = 1/R19; c['G16'] = 1/R16; c['R16'] = R16; c['F21'] = R21/(R21 + R16); c['G21'] = 1/R21
    # output network, deviations from rest
    zl = P['Rch'] + 2*P['Lch']/T; c['Gch'] = 1/zl; c['Rl'] = 2*P['Lch']/T - P['Rch']; c['Ho'] = T/(2*C33); c['Lo'] = P['L2']; c['Ht'] = T/2
    c['Zq'] = 1/(1/a.RL2 + T/2/P['L2']); c['Go'] = 1/(P['Rcp'] + c['Ho'] + c['Zq']); c['Zp'] = zp = 1/(1/(1.015*(R18 + R20)) + c['Gch'] + c['Go']); c['Psi'] = 1/P['psis']
    c['P20'] = x['p2']; c['I20'] = i20 = float(a.i0[5]); c['K20'] = x['k2']; c['Out'] = P['RL']/(P['RL'] + P['Rcs'])/P['N2']
    v2 = lambda X, E, rs=R16, B=0.: second_tube(X, E, zp, rs, i20, x['B35'] + B, x['k1'])
    u, w = v2(.1, x['p2'], 1.), v2(-.1, x['p2'], 1.); c['Xm'] = xm = .2/(u[0] - w[0]); c['Kk'] = (u[1] - w[1])/(u[0] - w[0])
    c['Bi'] = (v2(35., x['p2'], B=5.)[0] - v2(35., x['p2'], B=-5.)[0])/10
    # V1: space current against its drive e, cathode resistor included; and the inverse, for the plate current that is asked for
    ee = np.linspace(-5, 16, 21001); I = space((1e9, 0., d, b, G), ee, 0.)[0]; eo = ee + c['Kf']*TOT1*I
    c['E0'], c['Es'] = -3., NT1/16.; t1 = np.interp(c['E0'] + np.arange(NT1 + 1)/c['Es'], eo, I)
    W = x['B34'] - x['k1']; q = W - 2.8 - R16*I; Ia = (W - .5*(q + np.sqrt(q*q + 11.2*W)))/R16
    c['Is'] = NE1/1e-3; e1 = np.interp(np.maximum(np.arange(NE1 + 1)/c['Is'], 2e-7), Ia, eo)
    i1 = (x['B34'] - x['p1'] + x['g2'])/R16; rE = (np.interp(i1 + 1e-6, Ia, eo) - np.interp(i1 - 1e-6, Ia, eo))/2e-6
    c['Den'] = 1/(zp*c['Gf'] - c['Kk']/R19 + rE*xm*(1/R16 + 1/R21)/c['Kf'])
    # V2: the most it can give against E (grid clamped by its own current), and what it gives for an available grid voltage
    c['M0'], c['Ms'] = 60., NIM/480.; r = [v2(35., E) for E in c['M0'] + np.arange(NIM + 1)/c['Ms']]; im = .975*np.array([v[0] for v in r])
    c['Xc1'], c['Xc0'] = np.polyfit(np.array([v[0] for v in r]) - i20, [v[2] for v in r], 1)
    c['F0'], c['Fs'] = -12., NFX/20.; fx = np.array([v2(X, 420.)[0] for X in c['F0'] + np.arange(NFX + 1)/c['Fs']])
    c['Wl'], c['Wu'] = .5e-3, .8e-3
    c['Vg0'] = .2612 - .5125 - P['gsh']; c['Gk'] = 1/(.5125*1184.3)
    c['T31'], c['T32'], c['T34'], c['T35'] = T/C31, T/C32, T/C34, T/C35; c['Gs'] = 1/R15; c['G2s'] = 1/R15 + 1/R14
    c['G34'] = 1/R13 + 1/R15; c['J34'] = x['B35']/R13 + x['s1']/R15; c['G13'] = 1/R13; c['B340'] = x['B34']
    rest = dict(ec=0., jl=0., v32=x['p1'] - x['g2'], s1=x['s1'], jc=0., e3=0., psi=0., jm=0., b34=x['B34'], b35=0., b38=0.)
    c = {k: float(v) for k, v in c.items()}; J = x['p2']*c['Gf'] + x['k2']*c['G19']       # make the rest point exact with the tables
    for _ in range(400):
        ev = rest['s1']*c['Mu'] + h - c['Kf']*J; i1 = lut(t1, (ev - c['E0'])*c['Es']); k1 = c['Rk']*(TOT1*i1 + J); W = rest['b34'] - k1; q = W - 2.8 - R16*i1
        p1 = k1 + .5*(q + (q*q + 11.2*W)**.5); ia = (rest['b34'] - p1)/R16
        rest['s1'] += .3*((rest['b34']*c['Gs'] - max(TOT1*i1 - ia, 0.))/c['G2s'] - rest['s1']); rest['b34'] += .3*((c['J34'] - ia)/c['G34'] - rest['b34'])
    rest['v32'] = p1; c['B340'] = rest['b34']; c['J0'] = float((rest['s1']*c['Mu'] + h - lut(e1, (rest['b34'] - p1)/R16*c['Is']))/c['Kf'] - x['p2']*c['Gf'])
    rest = {k: float(v) for k, v in rest.items()}; return c, dict(T1=t1, E1=e1, IM=im, FX=fx), rest

def lut(t, u, slope=False):
    n = len(t) - 1; u = min(max(u, 0.), n - .001); i = int(u); d = t[i + 1] - t[i]; return (t[i] + (u - i)*d, d) if slope else t[i] + (u - i)*d
def knee(d, w): return 0. if d <= -w else d if d >= w else (d + w)*(d + w)/(4*w)

class Small:
    """one channel; run(e): e = source volts at the rate fs, returns load volts"""
    def __init__(s, fs=88200., **kw):
        s.fs = fs; s.c, t, s.rest = design(fs, **kw); s.t = {k: v.tolist() for k, v in t.items()}; s.kw = kw
    def run(s, e, probe=None):
        import types; c = types.SimpleNamespace(**s.c); q = types.SimpleNamespace(**s.rest); T1t, E1t, IMt, FXt = (s.t[k] for k in ('T1', 'E1', 'IM', 'FX')); out = np.empty(len(e))
        for n, v in enumerate(e):
            # 1. input transformer and the 1 uF, grid of V1 open
            a = 10*float(v) - q.ec; vg = c.Ka*a - c.Kj*q.jl
            # 2. output network: open plate voltage E for this sample
            w = q.psi*c.Psi; w *= w; w *= w; ix = q.psi/c.Lo*w*w*w                       # core knee: |psi/psi_s|^12
            jq = q.jm + ix; E = c.P20 + c.Zp*(q.jc + c.Gch*q.b35 + (q.e3 - c.Zq*jq)*c.Go)
            # 3. the plate current the feedback asks for
            av = q.b34 - q.v32; y = vg + q.s1*c.Mu + c.H
            I = c.I20 + (E*c.Gf + c.J0 - (y - lut(E1t, av*c.G16*c.Is))/c.Kf)*c.Den
            # 4. what V2 can give
            im = lut(IMt, (E - c.M0)*c.Ms) + c.Bi*q.b35; fa = lut(FXt, (av*c.F21 + .0232*q.b35 - c.F0)*c.Fs); im = min(im, fa)
            I = knee(im - knee(im - I, c.Wu), c.Wl)
            dI = I - c.I20; dp = E - c.P20 - c.Zp*dI; k2 = c.K20 + c.Kk*dI
            # 5. V1 with the plate voltage V2 really has
            J = (c.P20 + dp)*c.Gf + k2*c.G19; ev = y - c.Kf*J; i1, sl = lut(T1t, (ev - c.E0)*c.Es, True); k1 = c.Rk*(c.Tot*i1 + J); ig = 0.
            if vg - k1 > c.Vg0:                                                          # its grid conducts: two tangent steps
                for _ in range(2):
                    z = c.Zg + c.Rk - c.Rk*c.Tot*sl*c.Es*(c.Zg + c.Kf); ov = vg - k1 - c.Vg0 + (z - c.Zg)*ig
                    r = 2*ov/(1 + (1 + ov*z*c.Gk)**.5) if ov > 0 else 0.; g = r*r*c.Gk*.25 if r < 1.025 else (ov - .5125)/(1184.3 + z)
                    ev -= (c.Zg + c.Kf)*(g - ig); ig = g; i1, sl = lut(T1t, (ev - c.E0)*c.Es, True); k1 = c.Rk*(c.Tot*i1 + J + ig)
            W = q.b34 - k1; r = W - 2.8 - c.R16*i1; p1 = k1 + .5*(r + (r*r + 11.2*W)**.5)
            # 6. coupling capacitor, grid current of V2
            xg = (p1 - q.v32)*c.F21; xc = c.Xc0 + c.Xc1*dI
            i32 = xg*c.G21 if xg <= xc else xc*c.G21 + (xg - xc)*c.G16; q.v32 += c.T32*i32
            # 7. screen of V1 and the supplies
            ia1 = (q.b34 - p1)*c.G16; is1 = max(c.Tot*i1 - ia1, 0.)
            q.s1 += c.T31*(q.b34*c.Gs - q.s1*c.G2s - is1)/(1 + c.T31*(c.G2s + 1.5*is1*c.Mu))
            q.b34 += c.T34*(c.J34 + q.b35*c.G13 - q.b34*c.G34 - ia1 - i32)
            # 8. capacitors and coils of the output
            io = (dp - q.e3 + c.Zq*jq)*c.Go; vq = c.Zq*(io - jq); q.e3 += 2*c.Ho*io
            vl = q.b35 - dp; il = vl*c.Gch + q.jc; q.jc = (vl + c.Rl*il)*c.Gch
            q.psi = q.jm*c.Lo + c.Ht*vq; q.jm = (q.psi + c.Ht*vq)/c.Lo
            ir = (q.b38 - q.b35)/R25
            q.b35 += c.T35*(ir - il - q.b35*c.G13 + (q.b34 - c.B340)*c.G13 - .17*dI); q.b38 += .5*c.T35*(-ir - q.b38/6e3)
            # 9. capacitor and coil of the input
            vs = vg - c.Zg*ig; vp = vs + c.Rg2*(vs*c.Gg2 + ig); q.ec += 2*c.Hc*c.Ga*(a - vp); q.jl += 2*c.Gl*vp
            out[n] = vq*c.Out
            if probe is not None: probe.append((xg if xg <= xc else xc, q.v32, q.s1, k1, c.P20 + dp))
        return out

# ================================================================ reference numbers
DBU = .7746
def db(x): return 20*np.log10(np.maximum(np.abs(x), 1e-12))
def drive_db(d): return 30*d
def makeup_db(D): return -D/(1 + (D/24.)**3)**(1/3.)
def source(xpeak_db): return FULL/GAIN*10**(np.asarray(xpeak_db, float)/20)      # source peak volts for a level in dB over module 1.0 at Drive 0
def sine(f, lev, fs, dur=.3):
    per = int(round(fs/f)); n = int(dur*fs)//per*per; t = np.arange(n)/fs; return per, source(lev)*np.sin(2*np.pi*np.arange(n)/per)*np.minimum(1, t/.01)
def harmonics(y, per, fs, avg=.06):
    m = max(1, int(avg*fs)//per); Y = np.abs(np.fft.rfft(y[-m*per:]))/(m*per)*2; return Y[m*np.arange(1, 7)]
def row(h): return '%7.2f dBu  THD %8.3f %%  H2 %5.0f  H3 %5.0f  H4 %5.0f  H5 %5.0f' % ((db(h[0]/2**.5/DBU), 100*(h[1:]**2).sum()**.5/h[0]) + tuple(db(h[1:5]/h[0])))
LEV = (-6, 0, 5, 6, 9, 15, 21, 30)                                              # dB over 1.0 at Drive 0; +12 = dBu at the output if it were linear
def job(a):
    kind, f = a; fs = 88200.
    if kind == 'full':
        X = []; 
        for l in LEV: per, e = sine(f, l, fs); X.append(e)
        o = V72(fs, len(LEV)).run(np.array(X)); return kind, f, [harmonics(y, per, fs) for y in o]
    if kind == 'small':
        s = Small(fs); r = []
        for l in LEV: per, e = sine(f, l, fs); r.append(harmonics(s.run(e), per, fs))
        return kind, f, r
    if kind.startswith('hat'):
        X, W, h = hats(f, fs); o = V72(fs, len(X)).run(np.array(X)) if kind == 'hatfull' else np.array([Small(fs).run(e) for e in X]); return kind, f, hatgain(o, W, h, f)
    if kind.startswith('burst'):
        n = int(.45*fs); t = np.arange(n)/fs; b = source(f)*np.sin(2*np.pi*1050*t)*(t < .1); p = source(-35)*np.sin(2*np.pi*2100*t); X = [b + p, b - p]
        o = V72(fs, 2).run(np.array(X)) if kind == 'burstfull' else np.array([Small(fs).run(e) for e in X]); z = (o[0] - o[1])*np.exp(-2j*np.pi*2100*t); m = 84
        g = db(np.abs(np.convolve(z, np.ones(m)/m, 'same'))/(source(-35)*GAIN)); dead = np.flatnonzero(g[int(.1*fs):-200] < -6); k = int(.1*fs)
        return kind, f, (1e3*dead.max()/fs if len(dead) else 0., np.abs(.5*(o[0] + o[1])[k + 441:]).max())
def ring(f, tau, fs, n, a): t = np.arange(n)/fs; y = np.sin(2*np.pi*f*t)*np.exp(-t/tau)*(1 - np.exp(-t/.0004)); return a*y/np.abs(y).max()
HT = (.02, .04, .06, .08, .1, .125, .15)
def hats(D, fs):
    n = int(.2*fs); w = int(.02*fs); k = np.zeros(n); i = int(.01*fs); k[i:] = ring(71.6, .0356, fs, n - i, 1.); h = ring(6300., .0015, fs, w, 10**(-30/20.)); X = []
    for a in HT:
        for sg in (1, -1): y = k.copy(); j = i + int(a*fs); y[j:j + w] += sg*h; X.append(y*source(D))
    return X, w, h
def hatgain(o, w, h, D):
    r = []; fs = 88200.
    for j, a in enumerate(HT): i = int(.01*fs) + int(a*fs); d = .5*(o[2*j] - o[2*j + 1])[i:i + w]; r.append(db((d**2).sum()**.5/(h**2).sum()**.5/FULL) - D)
    return r

def main(quick):
    a = V72(176400.); g0 = abs(a.ac(1000.)); P = a.p
    print('REST POINT, volts: ' + '  '.join('%s %.1f' % (n, a.x0[i]) for n, i in ix.items() if n not in ('p', 'g1', 'g2', 'q')))
    print('  V1 plate %.3f mA, screen %.3f mA; V2 plate %.2f mA, screen %.2f mA' % tuple(1e3*a.i0[[2, 1, 5, 4]]))
    print('GAIN at 1 kHz %.2f dB into 300 ohm, %.2f dB into 10k; output impedance %.1f ohm' % (db(g0), db(V72(176400., RL=10e3).ac(1000.)), 300*(abs(V72(176400., RL=1e6).ac(1000.))/g0 - 1)))
    F = (10, 20, 27, 30, 40, 50, 60, 71.6, 100, 200, 1000, 5000, 10000, 15000, 20000); s = Small(88200.)
    imp = np.zeros(88200); imp[0] = 1e-3; Y = np.fft.rfft(s.run(imp))/1e-3
    print('RESPONSE, dB re 1 kHz   Hz ' + ' '.join('%6g' % f for f in F)); print('   full circuit            ' + ' '.join('%6.2f' % db(a.ac(f)/g0) for f in F))
    print('   small model, at rest its output is %.1e V' % np.abs(s.run(np.zeros(20000))).max()); print('   small model, 88.2 kHz   ' + ' '.join('%6.2f' % db(Y[int(round(f))]/Y[1000]) for f in F) + '   gain %.2f dB' % db(Y[1000]))
    loop(a, g0); extras(a, g0)
    if quick: return
    from multiprocessing import Pool
    jobs = [(k, f) for k in ('full', 'small') for f in (50., 100., 1050., 5040.)] + [(k, D) for k in ('hatfull', 'hatsmall') for D in (9., 21., 30.)] + [(k, L) for k in ('burstfull', 'burstsmall') for L in (11., 25.)]
    with Pool() as p: r = {(k, f): v for k, f, v in p.map(job, jobs, chunksize=1)}
    print('STEADY SINES, 0.3 s with 10 ms fade-in, last 60 ms. Level = dB over module 1.0 at Drive 0 (0 = +12 dBu)')
    for f in (50., 100., 1050., 5040.):
        for j, l in enumerate(LEV): print('  %5g Hz %+3d dB  full %s\n                small%s' % (f, l, row(r['full', f][j]), row(r['small', f][j])))
    print('HAT AFTER A KICK: kick 71.6 Hz, 36 ms ring, 0 dBFS; hat 6.3 kHz, -30 dBFS, starting this many ms after it: ' + ' '.join('%6g' % (1e3*t) for t in HT))
    for D in (9., 21., 30.):
        for k in ('hatfull', 'hatsmall'): print('  drive %+3d dB  %-9s gain of the hat, dB  ' % (D, k[3:]) + ' '.join('%6.1f' % v for v in r[k, D]))
    print('GATED BURST, 1050 Hz, 100 ms, then silence: time until a small tone is back within 6 dB, and largest output after 5 ms')
    for L in (11., 25.): print('  %+d dB: full %.0f ms, %.1f V   small %.0f ms, %.1f V' % ((L,) + r['burstfull', L] + r['burstsmall', L]))
    print('DRIVE   knob ' + ' '.join('%6.2f' % d for d in (0, .1, .2, .3, .4, .5, .6, .8, 1))); print('  input dB   ' + ' '.join('%6.1f' % drive_db(d) for d in (0, .1, .2, .3, .4, .5, .6, .8, 1)))
    print('  make-up dB ' + ' '.join('%6.1f' % makeup_db(drive_db(d)) for d in (0, .1, .2, .3, .4, .5, .6, .8, 1)))
def loop(a, g0):
    """feedback opened: R18 + R20, C39, C40 and R19 go to ground at both ends, so the loads stay"""
    F = (20, 50, 100, 1000, 5000, 10000, 20000); r = {}
    for nm, cut in (('all feedback open', (('p2', 'k1'), ('k1', 'k2'))), ('R19 alone open', (('k1', 'k2'),))):
        res, cap = a.res, a.cap
        def opened(l): return [q for z in l for q in ([(z[0], 0, z[2]), (z[1], 0, z[2])] if (z[0], z[1]) in cut else [z])]
        a.res, a.cap = opened(res), opened(cap); r[nm] = [db(a.ac(f)/1.) for f in F]; a.res, a.cap = res, cap
    print('LOOP                 Hz ' + ' '.join('%6g' % f for f in F)); print('  closed, dB            ' + ' '.join('%6.1f' % db(a.ac(f)) for f in F))
    for nm in r: print('  %-20s  ' % nm + ' '.join('%6.1f' % v for v in r[nm]))
def extras(a, g0):
    P = a.p; k = 1.38e-23*293; BW = 15000.; gg = g0/P['N1']                         # grid to load, about
    rs = 1/(1/(100*(P['Rs'] + P['Rcu1']) + P['Rcu2']) + 1/R11); nt = (4*k*rs*BW)**.5*gg; nv = 2e-6/1.5*gg
    print('NOISE at the load, 15 kHz: source and grid resistors %.0f uV, tube about %.0f uV: %.0f dB re +12 dBu' % (nt*1e6, nv*1e6, db((nt*nt + nv*nv)**.5/3.09)))
    x = 0; i = a.x0; I = (i[ix['B36']] - i[ix['B37']])/R26; rip = I/(100*C36)/2/3**.5
    # hum: current source at C36
    b = rip*1.; w = 2j*np.pi*100; h = 1.
    for r, c in ((R26, C37), (R27, C38), (R25, C35)): h = h/(1 + w*r*c)
    print('HUM: ripple %.1f V rms at the first capacitor, %.1f mV after R25 (100 Hz)' % (rip, abs(h)*rip*1e3))
    print('OUTPUT CORE: peak flux at +17 dBu and 50 Hz %.0f %% of saturation; a clipped 170 V square reaches it at %.0f Hz' % (100*5.5*2**.5*11.2/(2*np.pi*50)/P['psis'], 170/4/P['psis']))
    print('INPUT CORE: at +17 dBu out, 50 Hz: %.1f mT with 740 turns and 1.6 cm2 (assumed)' % (1e3*5.5*2**.5/g0/(2*np.pi*50*740*1.6e-4)))
def tables():
    c, t, r = design(88200.)
    print('/* V72, 88.2 kHz: volts, amperes, seconds */'); print('/* constants */ ' + ', '.join('%s = %.7g' % kv for kv in c.items())); print('/* rest state */ ' + ', '.join('%s = %.7g' % kv for kv in r.items()))
    for k, v in t.items(): print('static const float %s[%d] = {%s};' % (k, len(v), ', '.join('%.5gf' % (q if abs(q) > 1e-9 else 0) if '.' in '%.5g' % q or 'e' in '%.5g' % q else '%.1ff' % q for q in v)))
if __name__ == '__main__':
    if 'tables' in sys.argv: tables()
    else: main('quick' in sys.argv)
