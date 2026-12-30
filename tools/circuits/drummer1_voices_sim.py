"""drummer1_voices_sim.py: the sound board DR3 and output DR5 of the Elka Drummer One (1969), from the drawing (Filliformes, MIT).
Values read on the scans of pages 5 to 10; docs/circuits/drummer1-voices.md has the inventory.
    python drummer1_voices_sim.py poles        pitch and ring time of each voice against its trim pot (small signal)
    python drummer1_voices_sim.py hit NAME     transient of one voice from a trigger (large signal)
Run it with tools/circuits/run.sh (numpy and gcc in the audit container); csim.c is the solver.
"""
import sys, os, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from csim import Circuit, VT, crossings

TJ = dict(Is=2e-14, bf=float(os.environ.get('TJ_BF', 50)), br=3.0, bv=7.5)   # TJ 102: gain unknown, see the doc
BVEBO = float(os.environ.get('BVEBO', 7.5))   # base-emitter breakdown of small planar transistors (data sheet minimum 5 V, typical 7 to 8) [assumed]
BC = dict(Is=2e-14, bf=300.0, br=4.0, bv=BVEBO)          # BC108B / BC208B, data book: hFE 200 to 450 at 2 mA  [assumed]
GE = dict(Is=1.0e-6, n=1.25)                    # SFD 182, 1N54A: germanium point contact, about 0.27 V at 1 mA [assumed]

# name: supply R, decoupling, monostable C, strike C and R, tone network, trim law
#   ca = collector to A, cb = A to B, cc = B to base; ra1 = A to strike node, ra2 = strike node to ground, rb, rb1 (rail), rb2 (ground), rc
V = {
 "bass":   dict(rs=2.2e3, cs=250e-6, mono=.10e-6, kc=.068e-6, kr=22e3, ca=.22e-6, cb=.22e-6, cc=.22e-6, ra1=3.3e3, ra2=470.,  rb=5.6e3, rb1=100e3, rb2=6.8e3, rc=3.3e3, trim="rheostat", co=.22e-6, ro=0.),
 "conga":  dict(rs=5.6e3, cs=250e-6, mono=.10e-6, kc=.22e-6,  kr=0.,   ca=.15e-6, cb=.068e-6, cc=.10e-6, ra1=3.3e3, ra2=2.2e3, rb=5.6e3, rb1=120e3, rb2=15e3, rc=3.3e3, trim="bypass", cby=100e-6, co=.22e-6, ro=100e3),
 "tom1":   dict(rs=5.6e3, cs=250e-6, mono=.010e-6, kc=.010e-6, kr=82e3, ca=.068e-6, cb=.047e-6, cc=.10e-6, ra1=330., ra2=2.2e3, rb=5.6e3, rb1=120e3, rb2=15e3, rc=1e3, trim="bypass", cby=100e-6, co=.033e-6, ro=100e3),
 "tom2":   dict(rs=5.6e3, cs=250e-6, mono=.010e-6, kc=8.2e-9, kr=68e3, ca=.10e-6, cb=.047e-6, cc=.027e-6, ra1=330., ra2=2.2e3, rb=6.8e3, rb1=120e3, rb2=15e3, rc=1e3, trim="bypass", cby=100e-6, co=.22e-6, ro=100e3),
 "claves": dict(load=4250., cx=.010e-6, rbx=4.7e3, rs=3.9e3, cs=500e-6, mono=.010e-6, kc=.010e-6, kr=4.7e3, ca=.010e-6, cb=6.8e-9, cc=.010e-6, ra1=1e3, ra2=2.2e3, rb=4.7e3, rb1=56e3, rb2=22e3, rc=3.9e3, trim="bypass", cby=10e-6, re=3.9e3, co=None, ro=0.),
 "snare":  dict(load=2189., rs=680., cs=250e-6, mono=.22e-6, kc=.010e-6, kr=0., ca=.033e-6, cb=.015e-6, cc=.022e-6, ra1=3.3e3, ra2=6.8e3, rb=6.8e3, rb1=120e3, rb2=15e3, rc=3.3e3, trim="bypass", cby=100e-6, co=.033e-6, ro=27e3),
}
POT = 470.0
# the values above are the drawing's. The recorded machine (docs/circuits/drummer1-recordings.md): its network capacitors against the printed ones, from the pitch, and its trim positions, from the ring
TOL = dict(bass=1.070, conga=1.076, tom1=1.209, tom2=1.094, claves=1.103, snare=1.147); TRIM = dict(bass=.65535, conga=.77433, tom1=.95878, tom2=.93503, claves=.81554, snare=.80773)
for _n, _p in V.items():
    for _k in ("ca", "cb", "cc", "cx"):
        if _k in _p: _p[_k] *= TOL[_n]

def tone(c, p, x, pre=""):
    """the one-transistor phase-shift stage; x = trim position 0..1 (0 = most emitter resistance in the signal path)"""
    n = lambda s: pre + s
    c.c(n("C"), n("A"), p["ca"]); c.c(n("A"), n("B"), p["cb"]); c.c(n("B2") if "cx" in p else n("B"), n("b"), p["cc"])
    if "cx" in p: c.c(n("B"), n("B2"), p["cx"]); c.r(n("B2"), "0", p["rbx"])        # the claves have a fourth section, half of it lost between pages 8 and 9
    c.r(n("A"), n("K"), p["ra1"]); c.r(n("K"), "0", p["ra2"]); c.r(n("B"), "0", p["rb"])
    c.r("rail", n("b"), p["rb1"]); c.r(n("b"), "0", p["rb2"]); c.r("rail", n("C"), p["rc"]); c.q(n("C"), n("b"), n("e"), **BC)
    if p["trim"] == "rheostat": c.r(n("e"), "0", max(POT * (1 - x), 1.0))
    else:                                        # wiper grounded for signals through the big capacitor
        c.r(n("e"), n("w"), max(POT * (1 - x), 1.0)); c.r(n("w"), n("g"), max(POT * x, 1.0))
        c.c(n("w"), "0", p["cby"])
        c.r(n("g"), "0", p.get("re", 1.0))
    if p["co"]: c.c(n("C"), n("o"), p["co"]); c.r(n("o"), "0", p["ro"] + 40e3)   # the volume pot and what hangs on it
    else: c.r(n("C"), n("d"), 120e3); c.c(n("d"), "0", .033e-6)

def supply(c, p, mono=True):
    c.v("vcc", 24.0); c.r("vcc", "rail", p["rs"]); c.c("rail", "0", p["cs"])
    if mono: c.r("rail", "0", 8.2e3 / 1.0)       # Q1 of the resting monostable is saturated: 8.2k to ground

def settle(c, probes, big=30.0):
    """operating point: backward Euler with huge steps"""
    c.run(4e-4, 2e-5, probes, trap=False); c.run(.02, 2e-3, probes, trap=False); c.run(20, 1.0, probes, trap=False); _, y = c.run(10 * big, big, probes, trap=False); return y[-1]

def poles(c):
    """eigenvalues of the linearised circuit at the present state"""
    N = len(c.nodes) - 1; G = np.zeros((N + 1, N + 1)); K = np.zeros((N + 1, N + 1)); x = c.x
    def g(M, a, b, y): M[a, a] += y; M[b, b] += y; M[a, b] -= y; M[b, a] -= y
    for a, b, ohm in c.R: g(G, a, b, 1 / ohm)
    for q in c.C: g(K, q[0], q[1], q[2])
    for a, k, Is, nvt in c.D: g(G, a, k, Is / nvt * math.exp((x[a] - x[k]) / nvt) + 1e-12)
    for col, b, e, sg, Is, bf, br, _ in c.Q:
        gm = Is / VT * math.exp(min((x[b] - x[e]) / VT, 80)); gr = Is / VT * math.exp(min((x[b] - x[col]) / VT, 80))
        G[col, b] += gm - gr * (1 + 1 / br); G[col, e] -= gm; G[col, col] += gr * (1 + 1 / br)
        G[b, b] += gm / bf + gr / br; G[b, e] -= gm / bf; G[b, col] -= gr / br
        G[e, b] -= gm * (1 + 1 / bf) - gr; G[e, e] += gm * (1 + 1 / bf); G[e, col] -= gr
    keep = [i for i in range(N) if i not in [a for a, _ in c.V]]
    mu = np.linalg.eigvals(np.linalg.solve(G[np.ix_(keep, keep)], K[np.ix_(keep, keep)]))   # G v = -s K v: s = -1 / mu, nodes without capacitor give mu = 0
    mu = mu[np.abs(mu) > 1e-8]; w = -1.0 / mu; return w

def main_pole(w):
    o = w[np.imag(w) > 2 * math.pi * 15]; return o[np.argmax(o.real)] if len(o) else None

def cmd_poles():
    for name, p in V.items():
        print(name)
        for x in (0, .2, .4, .5, .6, .7, .8, .9, 1.0):
            c = Circuit(); supply(c, p); tone(c, p, x); r = settle(c, ["rail", "C", "b", "e"]); w = main_pole(poles(c))
            if w is None: print("  trim %.2f  no ringing  (rail %.1f, C %.1f, e %.2f V)" % (x, r[0], r[1], r[3])); continue
            print("  trim %.2f  %7.1f Hz  Q %6.2f  tau %7.1f ms   rail %.1f  C %.1f  e %.2f V" % (x, w.imag / 2 / math.pi, abs(w) / (-2 * w.real), -1000 / w.real, r[0], r[1], r[3]))

TAU = dict(bass=11.3, conga=21.6, tom1=8.0, tom2=9.3, claves=1.8, snare=11.3)     # ms, the recorded machine; the drawing only gives the pot

def tau_of(name, x):
    p = V[name]; c = Circuit(); c.v("vcc", 24.0); c.r("vcc", "rail", p["rs"]); c.c("rail", "0", p["cs"]); c.r("rail", "0", p.get("load", 6568.0))        # everything else that hangs on this supply, at rest
    tone(c, p, x); settle(c, ["C"]); w = main_pole(poles(c)); return (1e9 if w is None else (-1000 / w.real if w.real < 0 else 1e9)), (w.imag / 2 / math.pi if w is not None else 0)

def cmd_trims(name):
    r = []; f = []
    for m in (1, 2, 4, 8, 16):
        lo, hi = 0.3, 1.0
        for _ in range(20):
            mid = (lo + hi) / 2; t, _f = tau_of(name, mid)
            if t > m * TAU[name]: hi = mid
            else: lo = mid
        r.append(lo); f.append(tau_of(name, lo)[1])
    print("%-7s tau0 %.0f ms  trim {%s}  pitch %s" % (name, TAU[name], ", ".join("%.5f" % v for v in r), " ".join("%.1f" % v for v in f)))

def trigger(level=15.0, t0=0.2e-3, rise=20e-6, width=20e-3):
    """what a matrix row does: a step up, held for the step's length"""
    return lambda t: 0.0 if t < t0 else level * min(1.0, (t - t0) / rise) if t < t0 + width else 0.0

def full(name, x, level=15.0, retrig=None):
    """whole voice: monostable Q1 Q2, strike network, tone stage. Returns the circuit, settled, trigger at t = 0.2 ms"""
    p = V[name]; c = Circuit(); supply(c, p, mono=False); st = {"on": False, "t0": 0.0}
    f = trigger(level); c.v("trig", lambda t: f(t - st["t0"]) if st["on"] else 0.0)
    c.r("rail", "c1", 8.2e3); c.r("rail", "b1", 33e3); c.r("rail", "c2", 8.2e3); c.r("c1", "b2", 33e3); c.r("b2", "0", 15e3); c.c("b2", "0", 1e-9)
    c.c("c2", "b1", p["mono"]); c.q("c1", "b1", "0", **BC); c.q("c2", "b2", "0", **BC)
    if name == "snare": c.c("trig", "t1", .047e-6); c.r("t1", "b2", 6.8e3); src = "c1"
    else: c.c("trig", "t1", .047e-6); c.r("t1", "t2", 33e3); c.d("t2", "b2", **GE); src = "c2"
    c.c(src, "s1", p["kc"]); c.r("s1", "D", max(p["kr"], 1.0)); c.d("0", "D", **GE); c.d("D", "K", **GE)
    if "load" in p: c.r("rail", "0", 1 / (1 / p["load"] - 1 / 6568.0))
    tone(c, p, x); settle(c, ["C"]); st["on"] = True; st["t0"] = c.t; return c, st

# --- noise voices: monostable C, charge path (r1 + diode across r2), reservoir, input network, output network
# drawn: mono .22, 1, 2.5 uF, ce 5, 10, 25 uF, no leak. mono, ce, bf and leak are those that give the fades of the recorded machine
G = {
 "snare_n": dict(rs=680., mono=.69e-6, r1=470., r2=10e3, ce=5.2e-6, bf=290., leak=None, rin=3.8e3, cin=.033e-6, cbe=None, rbu=100e3, rbd=33e3, rc=8.2e3, c1=1e-9, trig=(.047e-6, 6.8e3, False)),
 "short":   dict(rs=680., mono=.2e-6, r1=1e3, r2=180., ce=10e-6, bf=107., leak=25e3, rin=82e3, cin=1e-9, cbe=1e-9, rbu=330e3, rbd=33e3, rc=8.2e3, c1=1e-9, c2=33e-12, trig=(.22e-6, 33e3, True)),
 "long":    dict(rs=680., mono=.805e-6, r1=470., r2=82e3, ce=30e-6, bf=114., leak=None, rin=82e3, cin=1e-9, cbe=1e-9, rbu=330e3, rbd=33e3, rc=8.2e3, c1=1e-9, c2=33e-12, trig=(.022e-6, 33e3, True)),
}

def noise_source(rms, seconds, h, seed=1):
    """noise at the 10k trimmer: white, two 2.4 kHz high-passes (3.9 nF into 12k + 4.7k; 3.9 nF into 4.7k + 13k)"""
    n = np.random.default_rng(seed).standard_normal(int(seconds * 44100) + 8)          # made at 44.1 kHz, so that every step size hears the same noise
    k = np.arange(int(seconds / h) + 8) * h * 44100; n = np.interp(k, np.arange(len(n)), n)
    for fc in (2.4e3, 2.3e3):
        a = math.exp(-2 * math.pi * fc * h); o = np.empty_like(n); z = y = 0.0
        for i, v in enumerate(n): y = a * (y + v - z); z = v; o[i] = y
        n = o
    return n * rms / n.std()

def gate(name, rms=0.7, secs=0.5, h=1 / 352800, level=15.0, seed=1):        # backward Euler: the monostable switches hard, the trapezoidal rule rings there and can flip it back
    g = G[name]; c = Circuit(); st = {"on": False, "t0": 0.0}; f = trigger(level); ns = noise_source(rms, secs + .01, h, seed)
    c.v("rail", 17.0)                              # three monostables, the snare tone stage and three gates on one 680 ohm [independent reading]
    c.v("trig", lambda t: f(t - st["t0"]) if st["on"] else 0.0)
    c.v("nz", lambda t: ns[int((t - st["t0"]) / h)] if st["on"] else 0.0)
    c.r("rail", "c1", 8.2e3); c.r("rail", "b1", 33e3); c.r("rail", "c2", 8.2e3); c.r("c1", "b2", 33e3); c.r("b2", "0", 15e3); c.c("b2", "0", 1e-9)
    c.c("c2", "b1", g["mono"]); c.q("c1", "b1", "0", **BC); c.q("c2", "b2", "0", **BC)
    ct, rt, dio = g["trig"]; c.c("trig", "t1", ct)
    if dio: c.r("t1", "t2", rt); c.d("t2", "b2", **GE); c.d("0", "t2", **GE)
    else: c.r("t1", "b2", rt)
    c.r("c2", "m", g["r1"]); c.r("m", "E", g["r2"]); c.d("E", "m", **GE); c.c("E", "0", g["ce"])
    c.r("nz", "n1", g["rin"]); c.c("n1", "B", g["cin"]); c.r("rail", "B", g["rbu"]); c.r("B", "E", g["rbd"])
    if g["cbe"]: c.c("B", "E", g["cbe"])
    if g["leak"]: c.r("E", "0", g["leak"])
    c.q("C", "B", "E", **dict(BC if name == "snare_n" else TJ, bf=g["bf"])); c.r("rail", "C", g["rc"])
    if name == "snare_n": c.c("C", "o", g["c1"]); c.r("o", "0", 47e3 + 27e3)
    else: c.c("C", "p", g["c1"]); c.r("p", "0", 47e3); c.c("p", "o", g["c2"]); c.r("o", "0", 50e3)
    settle(c, ["C"]); st["on"] = True; st["t0"] = c.t
    t, y = c.run(secs, h, ["c2", "E", "B", "C", "o"], trap=False); return t - st["t0"], y

def cmd_gate(name, rms, secs):
    t, y = gate(name, rms, secs); lo = t[y[:, 0] < 1.0]
    print("%s, noise %.2f V rms: monostable %.2f to %.2f ms; reservoir from %.2f down to %.2f V, end %.2f" % (name, rms, 1e3 * lo[0], 1e3 * lo[-1], y[0, 1], y[:, 1].min(), y[-1, 1]))
    o = y[:, 4]; k = 480
    print("  output rms per 5 ms (dB re peak window):"); r = np.array([o[i:i + k].std() for i in range(0, len(o) - k, k)]); q = 20 * np.log10(r / r.max() + 1e-9)
    print("  max %.1f mV rms; " % (1e3 * r.max()) + " ".join("%d:%.0f" % (5 * i, v) for i, v in enumerate(q) if i < 8 or i % max(1, len(q) // 16) == 0))
    s = np.abs(np.fft.rfft(o[960:960 + 9600] * np.hanning(9600))) ** 2; F = np.fft.rfftfreq(9600, 1 / 96000)
    print("  spectrum per octave: " + " ".join("%d:%.0f" % (f, 10 * math.log10(s[(F > f / 1.41) & (F < f * 1.41)].sum() / s.sum())) for f in (250, 500, 1000, 2000, 4000, 8000, 16000)))
    print("  emitter reservoir ms:V " + " ".join("%d:%.1f" % (1e3 * t[i], y[i, 1]) for i in range(0, len(t), len(t) // 14)))

def cycles(t, y):
    """period and height of each cycle: list of (ms, Hz, positive peak, negative peak)"""
    y = y - np.mean(y[-len(y) // 4:]); z = crossings(t, y); out = []
    for a, b in zip(z[:-1], z[1:]):
        w = (t >= a) & (t < b); out.append((1000 * (a + b) / 2, 1 / (b - a), y[w].max(), y[w].min()))
    return out

def cmd_hit(name, x, secs=0.35, h=1 / 96000, level=15.0):
    c, st = full(name, x, level); t0 = c.t
    out = "o" if V[name]["co"] else "C"
    t, y = c.run(secs, h, ["c2", "K", "A", "b", "C", "rail", out]); t = t - t0
    q2 = y[:, 0]; lo = t[q2 < 1.0]; print("%s trim %.3f: monostable low from %.2f to %.2f ms, rail %.2f V (dip %.0f mV)" % (name, x, 1e3 * lo[0], 1e3 * lo[-1], y[0, 5], 1e3 * (y[0, 5] - y[:, 5].min())))
    print("  strike node K: peak %.2f V, lowest %.2f V; collector from %.2f to %.2f V (rest %.2f)" % (y[:, 1].max(), y[:, 1].min(), y[:, 4].min(), y[:, 4].max(), y[-1, 4]))
    cy = cycles(t, y[:, 6]); print("  cycles ms:Hz(+V/-V) " + "  ".join("%.0f:%.1f(%.2f/%.2f)" % q for q in cy[:12]))
    return t, y

if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "poles"
    if a == "poles": cmd_poles()
    if a == "trims": cmd_trims(sys.argv[2])
    if a == "gate": cmd_gate(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]))
    if a == "hit": cmd_hit(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else 0.35)
