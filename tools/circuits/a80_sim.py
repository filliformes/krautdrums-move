#!/usr/bin/env python3
"""a80_sim.py: reference numbers for the Studer A80 VU Mk II tape stage of KrautDrums (docs/circuits/a80.md).
Run alone:  python -I tools/circuits/a80_sim.py            needs numpy only, about one minute
  part 1  the drawn circuits, solved by nodal analysis (record preamp, record driver + head, playback equaliser)
  part 2  the tape: published figures of Studio Master 468 against the magnetisation curve used in the recipe
  part 3  the recipe itself, sample by sample at 44.1 kHz: the acceptance numbers for the C code
Levels: "dB re 320" = dB above a 1 kHz sine of 320 nWb/m rms. Curve unit: the peak of that sine = 1.0. Author: Filliformes. MIT."""
import math
import numpy as np
np.set_printoptions(linewidth=170, precision=2, suppress=True)


def db(x): return 20*np.log10(np.abs(x) + 1e-30)


# ---------------------------------------------------------------- part 1: circuits
class Net:
    """AC nodal solver: R, C, L, voltage source, ideal op-amp, ideal transformer"""
    def __init__(s): s.e = []; s.n = {'0': -1}
    def N(s, a): return s.n.setdefault(a, len(s.n) - 1)
    def add(s, k, a, b, v, c='0', d='0'): s.e.append((k, s.N(a), s.N(b), v, s.N(c), s.N(d))); return s
    def R(s, a, b, v): return s.add('R', a, b, v)
    def C(s, a, b, v): return s.add('C', a, b, v)
    def L(s, a, b, v): return s.add('L', a, b, v)
    def V(s, a, b='0'): return s.add('V', a, b, 1.)
    def OA(s, p, m, o): return s.add('O', p, m, 0, o)
    def T(s, a, b, c, d, n): return s.add('T', a, b, n, c, d)

    def g(s, f, node):
        n = len(s.n) - 1; m = sum(e[0] in 'VOT' for e in s.e); w = 2j*np.pi*f
        A = np.zeros((n + m, n + m), complex); z = np.zeros(n + m, complex); q = n

        def st(i, j, v):
            if i >= 0 and j >= 0: A[i, j] += v
        for k, a, b, v, c, d in s.e:
            if k in 'RCL':
                y = 1/v if k == 'R' else w*v if k == 'C' else 1/(w*v)
                st(a, a, y); st(b, b, y); st(a, b, -y); st(b, a, -y); continue
            if k == 'V': st(a, q, 1); st(b, q, -1); st(q, a, 1); st(q, b, -1); z[q] = v
            if k == 'O': st(c, q, 1); st(q, a, 1); st(q, b, -1)
            if k == 'T': st(c, q, 1); st(d, q, -1); st(a, q, -v); st(b, q, v); st(q, c, 1); st(q, d, -1); st(q, a, -v); st(q, b, v)
            q += 1
        return np.linalg.solve(A, z)[s.n[node]]


def record_preamp(hf=0., std='CCIR', c_nab=.3e-6):
    """1.080.802, 15 ips path of card .867. hf = 0..5000 ohm: position of the HIGH FREQ EQUAL trimmer (5 k, derived)"""
    n = Net().V('in').C('in', 'p', 3.3e-6).R('p', '0', 47e3).OA('p', 'm', 'o1').R('o1', 'm', 15e3).R('m', 'k', 3.3e3).C('k', '0', 47e-6)
    n.C('o1', 'x', 47e-6).R('x', 'a', 1.5e3).C('a', '0', 2.47e-9).L('a', 'b', 8.2e-3).C('a', 'b', 2.2e-9).C('b', '0', 2.47e-9).R('b', '0', 1.5e3)
    n.OA('b', 'e', 'e').C('e', 'eq', 47e-6).R('eq', '0', 47e3)
    if std == 'CCIR': n.R('eq', 'j', 30e3).R('q', 'r', 16e3)
    else: n.R('eq', 't', 12e3).R('t', 'j', 18e3).C('t', 'u', 2.2e-9).R('u', '0', 15.82e3).C('q', 'v', c_nab).R('v', 'r', 16e3).R('v', '0', 21.18e3)
    n.R('j', 'jj', 3.3e3).C('jj', 'i', 47e-6).OA('0', 'i', 'o2').R('o2', 'i', 1e6).C('o2', 'q', 47e-6).R('q', '0', 47e3)
    return n.R('r', 'w', max(5e3 - hf, 1e-3)).R('w', 'j', max(hf, 1e-3) + 180).R('w', 'y', 180).C('y', '0', 10e-9)


def record_driver():
    """1.080.801, audio path: gain -1.2, 10 ohm // 0.68 uF, 1:25, head 10 mH (10 ohm winding assumed), 3.3 ohm sense. v(s)/10 = head current"""
    return (Net().V('in').C('in', 'a', 10e-6).R('a', 'i', 15e3).OA('0', 'i', 'o').R('o', 'i', 18e3).R('o', 'p', 10).C('o', 'p', .68e-6)
            .T('p', 'c', 'h', '0', 25.).C('c', 'r', 2.2e-3).R('r', '0', 3.3).L('h', 't', 2.2e-3).C('t', '0', 1.5e-9).L('h', 's', 10e-3).R('s', '0', 10.))


def play_eq(R, r5=220., r2=120.):
    """1.080.805, first op-amp: gain = 1 + Z/120, Z = (R + 10 nF + 220) beside 1 M. Output node 'o'"""
    return Net().V('in').OA('in', 'm', 'o').R('o', 'm', 1e6).C('m', 'k', 100e-6).R('k', '0', r2).C('o', 'b', 47e-6).R('b', 'c', R).C('c', 'd', 10e-9).R('d', 'k', r5)


def part1():
    F = np.array([20, 30, 40, 60, 100, 1000, 3000, 5000, 8000, 10000, 12500, 15000, 16000, 18000, 20000.]); i1 = 5

    def rel(net, nd): r = np.array([db(net.g(f, nd)) for f in F]); return r - r[i1]
    print('1. CIRCUITS (dB re 1 kHz)\n   Hz                       ', F.astype(int))
    print('   record preamp, trimmer min', rel(record_preamp(0), 'q')); print('   trimmer at 850 ohm        ', rel(record_preamp(850), 'q'))
    print('   trimmer max               ', rel(record_preamp(5000), 'q')); drv = rel(record_driver(), 's'); print('   driver -> head current    ', drv)
    d = rel(record_preamp(0, 'NAB'), 'q') - rel(record_preamp(0), 'q'); w = 2*np.pi*F
    s = 10*np.log10((1 + (w*35e-6)**2)/(1 + (w*50e-6)**2)*(1 + 1/(w*3180e-6)**2)); print('   NAB - CCIR, circuit       ', d); print('   NAB - CCIR, standard      ', s - s[i1])
    for nm, R, t in (('CCIR 15', 1/(1/4.7e3 + 1/10e3), 35), ('NAB 15', 4.7e3, 50), ('CCIR 7.5', 1/(1/8.45e3 + 1/33e3), 70)):
        g = np.array([db(play_eq(R).g(f, 'o')) for f in F]); r = 10*np.log10((1 + (w*t*1e-6)**2)/w**2); e = (g - g[i1]) - (r - r[i1])
        print('   playback %-8s tau %.1f us, error to the ideal %d us integrator' % (nm, (R + 340)*1e-2, t), e)
    # Studio Master 468, recommended bias, constant current, NAB playback: S10-S1 = +1.0, S16-S1 = -0.8 dB (read off the chart)
    need = [-1.0 + 2.51, .8 + 2.74]
    print('   record boost needed for a flat CCIR 38 cm/s response at 10 / 16 kHz: +%.1f / +%.1f dB; the driver alone gives +%.2f / +%.2f' % (need[0], need[1], drv[9], drv[12]))
    k = 2*np.pi*np.array([1e3, 1e4, 1.6e4])/.381e6; th = db((1 - np.exp(-k*14.5))/(k*14.5)); gp = db(np.sinc(k*3.6/2/np.pi))
    print('   loss at 38 cm/s, 1 / 10 / 16 kHz: thickness 14.5 um', th, ' gap 3.6 um', gp, ' wavelength um', 2*np.pi/k)


# ---------------------------------------------------------------- part 2: the magnetisation curve
X0 = 7.8439                                   # curve is flat beyond 7.84 times the peak of 320 nWb/m
A3, A5 = -.00446901*X0**2, -7.13301e-5*X0**4  # normalised to w = x/X0
A7 = -(1 + 3*A3 + 5*A5)/7; YM = 1 + A3 + A5 + A7


def curve(w): c = np.clip(w, -1, 1); q = c*c; return c*(1 + q*(A3 + q*(A5 + q*A7)))
def mag(x): return X0*curve(np.asarray(x)/X0)


T = 2*np.pi*(np.arange(4096) + .5)/4096


def fund(L, f=mag):
    y = f(10**(L/20)*np.sin(T)); return [2/4096*np.dot(y, np.sin(k*T)) for k in (1, 3, 5, 7)]


IO1 = [(8, 7.96), (10, 9.82), (12, 11.57), (14, 13.03), (16, 14.1), (18, 14.97)]                                  # 1 kHz, 38 cm/s
THD = [(0, .12), (4.12, .28), (8.5, 1.), (10.14, 1.5), (10.72, 2), (11.42, 2.5), (12, 3.), (12.64, 4), (13.29, 5.1), (13.7, 6), (14.39, 8), (14.66, 9)]
IO10 = [(8, 6.95), (10, 8.57), (12, 9.97), (14, 10.98), (16, 11.7), (18, 12.04)]
IO16 = [(8, 6.6), (10, 7.77), (12, 8.43), (14, 8.64), (16, 8.37), (18, 7.69)]
def emph(f, f0): return math.sqrt(1 + (f/f0)**2)


def twin(P):
    """rms level at which two close tones give 4.7 % side bands, behind an emphasis of P dB"""
    n = np.arange(8192)/8192; lo, hi = -10., 20.
    for _ in range(40):
        L = (lo + hi)/2; x = 10**((L + P)/20)/math.sqrt(2)*(np.sin(2*np.pi*200*n) + np.sin(2*np.pi*204*n)); Y = np.abs(np.fft.rfft(mag(x)))/4096
        if (Y[196] + Y[208])/(Y[200] + Y[204]) > .047: hi = L
        else: lo = L
    return db(math.hypot(Y[200], Y[204])) - P


def part2():
    print('\n2. TAPE (Studio Master 468, the later PEM 468, 38 cm/s, recommended bias)')
    print('   curve: w %+.5f w^3 %+.5f w^5 %+.5f w^7, w = x/%.4f, top %.5f = %.0f nWb/m peak (sheet saturation flux: 1990)' % (A3, A5, A7, X0, YM, YM*X0*320*math.sqrt(2)))
    print('   1 kHz output, model - data dB', np.array([db(fund(a)[0]) - b for a, b in IO1]))
    L = np.arange(-2, 24, .1)

    def h3err(f):
        o = np.array([fund(l, f) for l in L]); return np.array([db(np.interp(a, db(o[:, 0]), np.abs(o[:, 1]/o[:, 0])*100)/b) for a, b in THD])
    print('   3rd harmonic, model/data dB  ', h3err(mag), ' at output', [a for a, _ in THD])
    S = min((sum((db(fund(a, lambda x: S*np.tanh(x/S))[0]) - b)**2 for a, b in IO1), S) for S in np.arange(4, 9, .05))[1]
    print('   the same with the best tanh  ', h3err(lambda x: S*np.tanh(x/S)))
    for f, D in ((1e4, IO10), (1.6e4, IO16)):
        P = db(emph(f, 7790)); print('   %5d Hz (NAB, one zero at 7.79 kHz: %.1f dB) model - data' % (f, P), np.array([db(fund(a + P)[0]) - P - b for a, b in D]))
    print('   HELD OUT, twin tone at 4.7 %% side bands: 10 kHz %.1f dB (sheet 7.5), 16 kHz %.1f dB (sheet 4.0)' % (twin(db(emph(1e4, 7790))), twin(db(emph(1.6e4, 7790)))))


# ---------------------------------------------------------------- part 3: the recipe, as the C code must do it
FS = 44100.
E = (2.129422, -.964999, .164423)     # record emphasis, CCIR 38 cm/s: b0, b1, a1
D = (.519000, .019887, -.461113)      # its inverse, times the inverse of the ADAA droop
E1K = 1.0165                          # gain of E at 1 kHz: levels are defined at 1 kHz
HA, HB = (.0628249251, .4243985502, .7818857566), (.2238163974, .6165594354, .9274844554)


def svf(fc, k): g = math.tan(math.pi*fc/FS); return g, g + k, 1/(1 + g*(g + k))


# head bump, 38 cm/s: a resonant high-pass, then a bell. State-variable form on purpose: a direct-form biquad this low is only good to -55 dB in float32
PA = 10**(.68/40); HP = svf(25.6, 1/1.08); PK = svf(63.2, 1/(1.30*PA)); PM = (PA*PA - 1)/(1.30*PA)


def dd(u, v):
    """mean of the curve between u and v (first-order ADAA), in units of X0. No division unless the tape is beyond saturation"""
    cu = min(1., max(-1., u)); cv = min(1., max(-1., v)); s = cu + cv; p = cu*cu; q = cv*cv; r = p + q; t = p*q; r2 = r*r
    y = s*(.5 + .25*A3*r + A5/6*(r2 - t) + .125*A7*r*(r2 - 2*t))
    if cu == u and cv == v: return y
    d = v - u
    if abs(d) < 1e-3: return float(curve(.5*(u + v)))
    return ((cv - cu)*y + YM*((abs(v) - abs(cv)) - (abs(u) - abs(cu))))/d


def tape(x, knob, bump=True):
    gi = 10**(24*knob/20)/X0/E1K; go = 1/gi
    ex = ey = dx = dy = w1 = 0.; za = [0.]*4; zb = [0.]*4; ya = [0.]*4; yb = [0.]*4; s1 = s2 = p1 = p2 = 0.; out = np.empty(len(x))

    def ap(c, z, v):
        for i in range(3): y = c[i]*(v - z[i + 1]) + z[i]; z[i] = v; v = y
        z[3] = v; return v
    for n, xn in enumerate(x):
        xn = float(xn)*gi; e = E[0]*xn + E[1]*ex - E[2]*ey; ex = xn; ey = e
        a = ap(HA, za, e); b = ap(HB, zb, e); m0 = dd(w1, a); m1 = dd(a, b); w1 = b
        y = .5*(ap(HA, ya, m1) + ap(HB, yb, m0)); o = D[0]*y + D[1]*dx - D[2]*dy; dx = y; dy = o; o *= go
        if bump:
            h = (o - HP[1]*s1 - s2)*HP[2]; w = HP[0]*h; b = w + s1; s1 = w + b; w = HP[0]*b; b = w + s2; s2 = w + b; o = h
            h = (o - PK[1]*p1 - p2)*PK[2]; w = PK[0]*h; b = w + p1; p1 = w + b; o += PM*b; w = PK[0]*b; b = w + p2; p2 = w + b
        out[n] = o
    return out


def tone(f, amp, knob, n=8820, skip=4410, bump=True):
    f = round(f*(n - skip)/FS)*FS/(n - skip); y = tape(amp*np.sin(2*np.pi*f*np.arange(n)/FS), knob, bump)[skip:]; m = len(y)
    return np.fft.rfft(y)/m*2, round(f*m/FS), f


def part3():
    print('\n3. RECIPE, 44.1 kHz (acceptance numbers)')
    F = [20, 30, 40, 60, 80, 100, 200, 1000, 5000, 10000, 15000, 18000]; r = []
    for f in F: S, k, _ = tone(f, 1e-3, .25, 44100 + 8820, 8820); r.append(db(S[k]/1e-3))
    print('   small signal, knob .25, Hz', F, '\n      dB', np.array(r))
    print('   1.0 full scale = +6 dB re 320 at knob 0.25. Below, "in" is the sine level re 320 nWb/m, head bump off')
    for f in (100, 1000, 5000):
        for L in (0, 6, 12, 18):
            S, k, fr = tone(f, 10**((L - 18)/20), .75, bump=False); a = abs(S[k]); h = [db(S[k*j]/a) if k*j < len(S) else -999 for j in (2, 3, 5)]
            print('   %5d Hz in %+3d dB: out %+6.2f dB  H2 %7.1f  H3 %6.1f  H5 %6.1f dB' % (fr, L, db(a) + 18, *h))
    for f in (10000, 16000):
        o = []
        for L in (0, 6, 12, 18): S, k, _ = tone(f, 10**((L - 18)/20), .75, bump=False); o.append(db(S[k]) + 18)
        print('   %5d Hz, in 0 6 12 18 dB: out' % f, np.array(o))
    for f, kn, am in ((5000, .25, 1.), (9000, .25, 1.), (9000, .5, 1.), (3000, 1., 1.), (9000, 1., .25), (9000, 1., 1.)):
        S, k, fr = tone(f, am, kn, bump=False); M = np.abs(S)/abs(S[k]); keep = np.zeros(len(M), bool)
        for j in range(1, int(FS/2/fr) + 1): keep[max(0, k*j - 1):k*j + 2] = True
        M[keep] = 0; M[0] = 0; print('   aliasing, %d Hz at %.0f dBFS, knob %.2f: worst %.1f dB, sum %.1f dB re the tone' % (fr, db(am), kn, db(M.max()), db(math.sqrt((M**2).sum()))))
    t = np.arange(22050)/FS; nz = np.random.default_rng(1).standard_normal(22050)
    kick = .9*np.sin(2*np.pi*71.6*t + 2*np.exp(-t/.004))*np.exp(-t/.08); hat = np.diff(nz, prepend=0)*np.exp(-t/.03); hat *= .7/np.abs(hat).max()
    kick, hat = (np.r_[np.zeros(64), x] for x in (kick, hat))     # silence first: the onset must be inside the measured window

    def rms(x): return math.sqrt(np.mean(x[:8820]**2))
    def hi(x): return math.sqrt(np.mean((np.diff(x[:8820]))**2))
    for nm, x in (('kick', kick), ('hat', hat), ('both', kick + hat)):
        for kn in (0, .25, .5, .75, 1.):
            y = tape(x, kn); print('   %-5s knob %.2f: peak %+.1f dB, rms %+.1f dB, treble (first difference) %+.1f dB' % (nm, kn, db(np.abs(y).max()/np.abs(x).max()), db(rms(y)/rms(x)), db(hi(y)/hi(x))))
    y = tape(np.r_[np.zeros(10), 1e-3, np.zeros(200)], .25, False)
    print('   impulse peak at sample +%d' % (np.argmax(np.abs(y)) - 10), ' mean of the last 0.1 s of a kick at knob 1: %.1e' % abs(np.mean(tape(kick, 1.)[-4410:])))


if __name__ == '__main__': part1(); part2(); part3()
