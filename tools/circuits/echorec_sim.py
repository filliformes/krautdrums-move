#!/usr/bin/env python3
"""echorec_sim.py: the Binson Echorec 2 (T7E, seven tubes) from the drawings, as a reference for the C model.

    python -I echorec_sim.py            all reference numbers (some minutes)
    python -I echorec_sim.py quick      small-signal part only

Uses the nodal solver of ep3_sim.py (same folder). Values are read from the nine circuit drawings on effectrode.com; tube laws, and
what each assumption rests on, are in docs/circuits/echorec.md. Filliformes, MIT.
"""
import sys, os, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ep3_sim import Net, db, harm, Bq, Half, Model, hp, sh, lp, bq, mul, H, unit, table, FS

# ---------------------------------------------------------------- tubes: cathode current and grid current, with derivatives
def grid(vg):
    a = 0.431e-6 * np.exp(np.minimum(vg + 0.431, 0.431) / 0.211); d = np.where(vg < 0, a / 0.211, 0.0)      # contact current: fits the two plate voltages of the grid-leak stages
    K, R, Vt = 0.5125, 1184.0, 0.261; w = vg - Vt + K                                                        # conduction (Cohen 2010 form)
    i = np.where(w <= 0, 0, np.where(w < 2 * K, w * w / (4 * K * R), (vg - Vt) / R)); g = np.where(w <= 0, 0, np.where(w < 2 * K, w / (2 * K * R), 1 / R)); return a + i, d + g
def ax7(vg, va):                                     # 12AX7: G u^2/(u + b)
    e = va / 102.85 + vg + 0.3537; r = np.sqrt(e * e + 0.4549**2); u = 0.5 * (e + r); D = u + 2.9164; G = 5.0016e-3
    i = G * u * u / D; d = G * u * (u + 2 * 2.9164) / D**2 * u / r; return (i, d, d / 102.85 + 1e-9), grid(vg)
def au7(vg, va):                                     # 12AU7: Koren, mu 21.5, Ex 1.3, Kg1 1180, Kp 84, Kvb 300
    v = np.maximum(va, 0.0); q = np.sqrt(300 + v * v); z = 84 * (1 / 21.5 + vg / q); s = 1 / (1 + np.exp(-np.clip(z, -60, 60))); l = np.where(z > 50, z, np.log1p(np.exp(np.minimum(z, 50))))
    E = v / 84 * l; i = 2 / 1180 * np.maximum(E, 1e-12)**1.3; dE = 1.3 * i / np.maximum(E, 1e-12)
    return (i, dE * v / 84 * s * 84 / q, dE * (l / 84 + v / 84 * s * 84 * (-vg * v / q**3)) + 1e-9), grid(vg)

# ---------------------------------------------------------------- the circuit
RECH = dict(L=0.3, R=400.0, Rc=56e3); HEAD = dict(L=0.9, R=600.0, Rc=169e3)      # Photovox AC102 and DA101; core loss assumed, same scale as for the EP-3
SET = dict(vin=0.69, t2=0.9, t4=0.124, t5=5e3)                                   # trimmers that give the levels printed on the drawings (t5 in ohm)
def pot(R, p): return max(R * (1 - p), 1.0), max(R * p, 1.0)
def tube(n, p, g, k, law, cgp=1.7e-12, cgk=2.3e-12): n.t(p, g, k, law); n.c(g, p, cgp); n.c(g, k, cgk)

def front(vin=SET['vin'], swell=0.0, t2=SET['t2']):
    """input jack ('in') and delayed line ('dl') to the record head current ('rec')"""
    n = Net(); n.v('b1', 'b280', '0', 280.0); n.v('b2', 'b220', '0', 220.0); n.v('b3', 'b160', '0', 160.0); n.v('in', 'jack', '0'); n.v('dl', 'dl', '0')
    n.r('jack', '0', 47e3); n.c('jack', 'g4', 47e-9); n.r('g4', '0', 1e6); tube(n, 'p4', 'g4', '0', ax7); n.r('b160', 'p4', 100e3); n.c('p4', 'dry', 47e-9)
    n.r('dry', '0', 1e6); a, b = pot(500e3, vin); n.r('dry', 'w', a); n.r('w', '0', b); n.c('w', 'g5a', 10e-9); n.r('g5a', '0', 1e6); tube(n, 'p5', 'g5a', 'k5a', ax7); n.r('k5a', '0', 560.0)
    a, b = pot(250e3, t2); n.r('dl', 's', a); n.r('s', '0', b); a, b = pot(250e3, swell); n.r('s', 'q', a); n.r('q', 'q0', b); n.r('q0', '0', 47e3)
    n.c('q', 'g5b', 10e-9); n.c('g5b', '0', 470e-12); n.r('g5b', '0', 1e6); tube(n, 'p5', 'g5b', 'k5b', ax7); n.r('k5b', '0', 560.0)
    n.r('b220', 'p5', 47e3); n.c('p5', 'r', 47e-9); n.r('r', '0', 500e3); n.r('r', 'g6', 330e3); n.c('r', 'g6', 150e-12); n.r('g6', 'y', 120e3); n.r('y', '0', 560e3); n.c('y', '0', 10e-9)
    tube(n, 'p6', 'g6', 'k6', au7, 1.5e-12, 1.8e-12); n.r('k6', '0', 1.5e3); n.c('k6', '0', 22e-9); n.r('b280', 'p6', 47e3); n.c('p6', 'z', 47e-9); n.r('z', 'h', 27e3)
    n.l('h', '0', RECH['L'], RECH['R'], 'rec'); n.r('h', '0', RECH['Rc']); n.c('h', '0', 100e-12)
    n.r('b220', 'p3b', 100e3); tube(n, 'p3b', 'g3b', 'k3b', ax7); n.r('k3b', '0', 1e3); n.r('g3b', '0', 1e6)    # eye amplifier, for its bias point only
    return n
def play(t4=SET['t4'], t5=SET['t5'], vol=1.0, tone=0.5):
    """one playback head ('hd') to the head switch ('S'), the tone line ('W') and the output jack ('out')"""
    n = Net(); n.v('b2', 'b220', '0', 220.0); n.v('b3', 'b160', '0', 160.0); n.v('hd', 'emf', '0'); n.l('emf', 'h', HEAD['L'], HEAD['R'], 'pb'); n.r('emf', 'h', HEAD['Rc'])
    n.c('h', '0', 220e-12); n.c('h', 'g1', 2.2e-9); n.r('g1', '0', 10e6); tube(n, 'p1', 'g1', '0', ax7); n.r('b160', 'p1', 47e3); n.c('p1', '0', 330e-12); n.c('p1', 'e', 22e-9); n.r('e', '0', max(t5, 1.0))
    n.c('p1', 'o1', 10e-9); a, b = pot(500e3, t4); n.r('o1', 'S', a); n.r('S', '0', b); n.r('S', '0', 250e3); n.r('S', 'g3', 330e3)
    tube(n, 'p3', 'g3', 'k3', ax7); n.r('k3', '0', 1.5e3); n.c('k3', '0', 22e-9); n.r('b220', 'p3', 47e3); n.c('p3', 'W', 22e-9)
    a, b = pot(1e6, tone); n.r('W', 'j', a); n.r('j', '0', b); n.c('W', 'j', 2.2e-9); n.r('j', '0', 47e3); a, b = pot(500e3, vol); n.r('W', 'v', a); n.r('v', '0', b)
    n.r('v', 'mix', 470e3); n.r('mix', '0', 47e3); n.r('mix', '0', 330e3 + 60e3); n.c('mix', 'g4b', 10e-9); n.r('g4b', 'tap', 1e6); tube(n, 'b160', 'g4b', 'k4b', ax7); n.r('k4b', 'tap', 1.5e3); n.r('tap', '0', 47e3)
    n.c('k4b', 'out', 270e-9); n.r('out', '0', 47e3); n.r('out', '0', 1e6); return n

# ---------------------------------------------------------------- the steel band
V = 457.0; I0 = 284e-6; EMF1K = 1000.0               # mm/s; peak head current at tanh(1); volts per ampere at 1 kHz, from the printed 500 mV
HEADS = (0.0744, 0.1488, 0.2232, 0.2976)             # seconds: 34 mm apart
def loss(f, v=V, delta=10.0, d=28.0, g=5.75): k = 2 * np.pi * np.asarray(f, float) / (v * 1e3); kd = np.maximum(k * delta, 1e-9); return np.exp(-k * d) * (1 - np.exp(-kd)) / kd * np.sinc(k * g / 2 / np.pi)
def band(f, v=V): f = np.asarray(f, float); return 1j * f / 1e3 * EMF1K * loss(f, v) / loss(1e3)

def chain(f0, levels, fs=44100 * 4, tone=0.5):       # first echo of a steady sine, every stage from the circuit; peak volts at the jack
    T = max(0.035, 14 / f0) + 0.012; t = np.arange(int(T * fs)) / fs; r = 0.5 - 0.5 * np.cos(np.pi * np.minimum(1, t / 0.008)); lv = np.array(levels)[:, None]; n = front(); n.dc(5.0)
    i, = n.tran(lv * np.sin(2 * np.pi * f0 * t) * r, 1 / fs, 'in', [('L', 'rec')], step=20.0); P = int(round(fs / f0)); m = np.tanh(i[:, -P:] / I0) * I0
    M = np.fft.rfft(m, axis=1); fk = np.arange(M.shape[1]) * fs / P; Hh = np.zeros(len(fk), complex); Hh[1:] = band(fk[1:]); Hh[fk > 40e3] = 0; e = np.fft.irfft(M * Hh, P, axis=1)
    e = np.tile(e, (1, int(np.ceil(len(t) / P))))[:, :len(t)] * r; q = play(tone=tone); q.dc(5.0); o, = q.tran(e, 1 / fs, 'hd', ['out'], step=20.0); return harm(i, f0, fs), harm(o, f0, fs)

# ---------------------------------------------------------------- the discrete model, 44.1 kHz
VFS = 0.016                                          # volts at the input jack for a digital 1.0
GIN = 141.4 / 3.928                                  # input jack volts in units of the swell tube's grid volts
REC = unit([mul(hp(79.4), sh(183.4, 79.38)), bq(6073.0, 0.3544, 9274.0, 0.6164)], 3.928)                             # grid volts of the mixer tube -> head current / I0
READ = unit([mul(hp(27.3), hp(1029.0)), bq(15830.0, 0.4799, 10530.0, 1.66), bq(24660.0, 0.008826, 4672.0, 0.6656)], 0.2837)   # magnetisation -> grid volts of a playback tube
EQ = unit([mul(hp(30.66), sh(1446.0, 243.6)), lp(19030.0)], 1.265)              # playback tube, trimmer T5 at 5k, level trimmer -> head switch
OUT = {0.0: unit([hp(32.63), mul(sh(13730.0, 10050.0), sh(4547.0, 2045.0))], 1.049), 0.5: unit([hp(37.28), mul(sh(2448.0, 1113.0), sh(2448.0, 6834.0))], 0.977), 1.0: unit([hp(97.45), mul(sh(3942.0, 11940.0), sh(18820.0, 11940.0))], 0.736)}
AMP = dict(b=0.02, ln=6.0, lp=6.0, fc=30.0); C2 = 0.42; LOADN = (1.0, 1.0, 1.097, 1.135, 1.154)
def swell(s, t2=SET['t2']):                          # per block: gain and pole of the Length of Swell control into 508 pF
    Rs = 250e3 * (1 - t2) * t2; Rw = 1 / (1 / (Rs + 250e3 * (1 - s) + 1) + 1 / (250e3 * s + 47e3)); k = 8.63e-5 * min(1 / (2 * math.pi * Rw * 508e-12), 60e3)
    return t2 * (250e3 * s + 47e3) / (297e3 + Rs), [k / (1 + k), k / (1 + k), 0, (k - 1) / (1 + k), 0]
class Drum:
    """one channel; tick(input, [delay in samples per selected head], swell or None for a single echo) -> wet, digital units"""
    def __init__(s, tone=0.5): s.m = Model(0, AMP); s.r = [Bq(c) for c in REC]; s.h = [Bq(c) for c in READ]; s.e = [Bq(c) for c in EQ]; s.o = [Bq(c) for c in OUT[tone]]; s.B = np.zeros(1 << 16); s.w = 0; s.sw = -1; s.g = 0.0; s.lp = Bq([0] * 5)
    def tick(s, x, delays, sw=None):
        B = s.B; M = len(B) - 1; a = 0.0
        for D in delays:
            r = s.w - D; i = int(math.floor(r)); t = r - i; p, b, c, d = B[(i - 1) & M], B[i & M], B[(i + 1) & M], B[(i + 2) & M]
            v = b + 0.5 * t * (c - p + t * (2 * p - 5 * b + 4 * c - d + t * (3 * (b - c) + d - p))); a += v + C2 * v * v    # grid-leak tube
        a *= LOADN[len(delays)] / len(delays)
        for q in s.e: a = q(a)
        if sw != s.sw: s.sw = sw; s.g, c = swell(sw) if sw is not None else (0.0, [0] * 5); s.lp.c = c
        y = x * VFS * GIN + s.lp(a * s.g)
        for q in s.r: y = q(y)
        y = s.m.record(y)
        for q in s.h: y = q(y)
        B[s.w & M] = y; s.w += 1
        for q in s.o: a = q(a)
        return a / VFS

def main(quick=False):
    F = np.array([50, 100, 200, 500, 1000, 2000, 5000, 8000, 10000, 12000, 15000.]); print('== bias points, volts (drawing in brackets)'); d = front().dc(5.0); d.update({'_' + k: v for k, v in play().dc(5.0).items()})
    for k, w in (('p4', '80'), ('p5', '130'), ('k5a', '0.7'), ('p6', '130'), ('p3b', '120'), ('k3b', '"9"'), ('_p1', '120'), ('_p3', '170'), ('_k3', '1.4'), ('_k4b', '"150"')): print('  %-5s %7.2f  (%s)' % (k, d[k], w))
    print('== levels for 1 mV rms at the input, 1 kHz (drawing in brackets)'); n = front(); n.dc(5.0); r, g, p, i, dry = n.ac(np.array([1000.0]), 'in', ['r', 'g6', 'p6', ('L', 'rec'), 'p4']); q = play(); q.dc(5.0); p1, S, W, o, g1 = q.ac(np.array([1000.0]), 'hd', ['p1', 'S', 'W', 'out', 'g1']); e = abs(i[0]) * 1e-3 * EMF1K
    for nm, v, w in (('mixer', r, 800), ('record grid', g, 200), ('record plate', p, 1000)): print('  %-14s %6.0f mV (%d)' % (nm, abs(v[0]), w))
    print('  head current %.1f uA = %.1f dB under saturation; head EMF %.0f mV; playback plate %.0f mV (500); tone line %.0f mV (500); echo at the output jack %.0f mV' % (abs(i[0]) * 1e3, -db(abs(i[0]) * 1e-3 / (I0 / math.sqrt(2) * 1.273)), e * 1e3, e * abs(p1[0]) * 1e3, e * abs(W[0]) * 1e3, e * abs(o[0]) * 1e3))
    print('== small signal, dB'); table('Hz', F, F, '%7.0f'); A, = n.ac(F, 'in', [('L', 'rec')]); T = band(F); al = np.cos(np.pi * F / FS / 2)
    table('record current re 1 kHz', F, db(A / A[4])); table('band, EMF per ampere re 1 kHz', F, db(T / T[4])); g1, p1, S = q.ac(F, 'hd', ['g1', 'p1', 'S']); table('head into its capacitors', F, db(g1)); table('playback tube and T5, re 1 kHz', F, db(p1 / g1 / abs(p1[4] / g1[4])))
    for tone in (0.0, 0.5, 1.0):
        q = play(tone=tone); q.dc(5.0); o, S = q.ac(F, 'hd', ['out', 'S']); table('first echo, tone %.1f' % tone, F, db(A * T * o)); table('  discrete model', F, db(GIN * H(REC, F) * al * H(READ, F) * H(EQ, F) * H(OUT[tone], F)))
    for s in (0.0, 0.3, 0.6, 0.85, 1.0):
        n = front(swell=s); n.dc(5.0); b, = n.ac(F, 'dl', [('L', 'rec')]); g, l = swell(s); table('loop gain, Length of Swell %.2f' % s, F, db(b * T * S)); table('  discrete model', F, db(g * H([l], F) * H(REC, F) * al * H(READ, F) * H(EQ, F)))
    for sp in (0.5, 0.75, 1.5): table('band loss change, drum speed x%.2f' % sp, F, db(loss(F, V * sp) / loss(F)))
    if quick: return
    print('== steady sines, first echo at the output, one head, tone 0.5. Harmonics 2 to 5 in dB under the fundamental', flush=True)
    for f0 in (100, 980, 4900):
        lv = [0.002, 0.008, 0.016]; hi, ho = chain(f0, lv)
        for k, l in enumerate(lv):
            m = Drum(); N = int(max(0.09, 12 / f0) * FS); y = np.array([m.tick(l / VFS * math.sin(2 * math.pi * f0 * j / FS), [50.0]) for j in range(N)]) * VFS; hm = harm(y, f0, FS); R = lambda h: ' '.join('%6.1f' % v for v in db(h[1:] / h[0]))
            print('  %5d Hz %2.0f mV (%5.1f dBFS): head current %s | echo %.4f V %s | model %+.2f dB %s' % (f0, l * 1e3, db(l / VFS), R(hi[:, k])[:13], ho[0, k], R(ho[:, k]), db(hm[0] / ho[0, k]), R(hm)), flush=True)
    print('== discrete model, closed loop, one 1 ms click then silence, level of the 296 ms slots re the first')
    for nm, hd, s in (('head 4, single echo', HEADS[3:], None), ('head 4, swell 0.5', HEADS[3:], 0.5), ('head 4, swell 0.8', HEADS[3:], 0.8), ('head 4, swell 0.9', HEADS[3:], 0.9), ('head 4, swell 1.0', HEADS[3:], 1.0), ('heads 1-4, swell 0.8', HEADS, 0.8), ('heads 1-4, swell 1.0', HEADS, 1.0)):
        m = Drum(); N = int(6 * FS); D = [h * FS for h in hd]; y = np.array([m.tick(0.5 if k < 44 else 0.0, D, s) for k in range(N)]); z = HEADS[3]; L = [np.sqrt(np.mean(y[int((z * j - 0.23 if len(hd) > 1 else z * j - 0.02) * FS):][:int(0.27 * FS)]**2)) for j in range(1, 20)]
        print('  %-22s %s dB; slot 19 %.1f dB; peak at the end %.2f' % (nm, ' '.join('%6.1f' % v for v in db(np.array(L[1:6]) / L[0])), db(L[18] / L[0]), np.abs(y[-20000:]).max()), flush=True)

if __name__ == '__main__': main(len(sys.argv) > 1 and sys.argv[1] == 'quick')
