"""drummer1_cowbell_sim.py: cow bell (two free-running oscillators, gate) and output amplifier DR5 of the Elka Drummer One, from the drawing (Filliformes, MIT).
    python drummer1_cowbell_sim.py osc1 | osc2 | hit | amp
"""
import sys, os, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drummer1_voices_sim import Circuit, BC, GE, settle, crossings, trigger

FLIP = int(os.environ.get('FLIP', 0)); R56 = float(os.environ.get('R56', 56e3)); RX = float(os.environ.get('RX', 47e3))   # diode at the resting transistor: 0 as drawn, 1 reversed, 2 none, 3 silicon; emitter link as drawn 56k
OSC1, OSC2, DUTY2 = 1149.5, 247.0, 0.2       # replaced by the numbers osc1 and osc2 print

def osc1(c):          # phase-shift sine: 3.9 nF, 3.9 nF, 0.10 uF; rail through 1k, 250 uF
    c.r("vcc", "r1", 1e3); c.c("r1", "0", 250e-6)
    c.c("C1", "A1", 3.9e-9); c.c("A1", "B1", 3.9e-9); c.c("B1", "b1", .10e-6)
    c.r("A1", "0", 10e3); c.r("B1", "0", 10e3); c.r("r1", "b1", 27e3); c.r("b1", "0", 4.7e3)
    c.r("r1", "C1", 10e3); c.q("C1", "b1", "e1", **BC); c.r("e1", "0", 2.2e3); c.c("e1", "0", 1e-6)

def osc2(c):          # multivibrator: 22k with 47 nF and 0.22 uF, common emitter 1k with 10 uF
    c.r("vcc", "r2", 1e3); c.c("r2", "0", 250e-6)
    c.r("r2", "b2", 22e3); c.r("r2", "C2", 2.2e3); c.r("r2", "C3", 2.2e3); c.r("r2", "b3", 22e3)
    c.c("C2", "b3", 47e-9); c.c("C3", "b2", .22e-6); c.q("C2", "b2", "e2", **BC); c.q("C3", "b3", "e2", **BC)
    c.r("e2", "0", 1e3); c.c("e2", "0", 10e-6)
    for n in ("b2", "b3", "C2", "C3"): c.c(n, "0", 200e-12)          # junctions and wiring: without them the flip has no speed limit

def mixnet(c, trim=0.5):
    c.c("C1", "m1", 10e-6); c.r("m1", "m2", 100e3); c.r("m2", "w1", 100e3 * (1 - trim) + 1); c.r("w1", "0", 100e3 * trim + 1); c.r("w1", "m3", 100e3); c.c("m3", "S", 10e-6)
    c.c("C2", "m4", 10e-6); c.r("m4", "m5", 100e3); c.r("m5", "0", 100e3); c.r("m5", "S", 100e3)

def gate(c, trig):
    c.v("trig", trig)
    c.r("trig", "tr", 1e3); c.c("tr", "E1", .010e-6)                                    # trigger into the emitter of the resting transistor
    c.r("vcc", "ba", 15e3); {0: lambda: c.d("ba", "E1", **GE), 1: lambda: c.d("E1", "ba", **GE), 2: lambda: None, 3: lambda: c.d("ba", "E1")}[FLIP](); c.r("vcc", "ca", 2.2e3); c.q("ca", "ba", "E1", **BC); c.r("E1", "0", 2.2e3)
    c.r("ca", "bb", 33e3); c.r("bb", "0", 100e3); c.r("vcc", "cb", 2.2e3); c.q("cb", "bb", "E2", **BC); c.r("E1", "E2", R56); c.c("E2", "0", .068e-6)
    c.r("vcc", "X", RX); c.d("X", "cb", **GE); c.c("X", "ba", 1e-6)
    for n in ("ba", "bb", "ca", "cb"): c.c(n, "0", 50e-12)
    c.r("vcc", "r3", 1e3); c.c("r3", "0", 250e-6); c.r("r3", "M", 4.7e3); c.r("M", "0", 4.7e3)
    c.r("r3", "S", 33e3); c.r("S", "M", 22e3); c.r("X", "e", 33e3); c.r("e", "M", 22e3); c.c("e", "M", 1e-6)
    c.r("r3", "col", 47e3); c.q("col", "S", "e", **BC); c.c("col", "o", 180e-12); c.r("o", "0", 15e3); c.r("o", "p", 100e3); c.r("p", "0", 50e3)

def kick(c, node, volts=0.05):
    c.x[c.nodes[node]] += volts
    for q in c.C:
        if c.nodes[node] in (q[0], q[1]): q[3] += volts * (1 if q[0] == c.nodes[node] else -1)

def power(t): return 24.0 * min(1.0, t / 0.02)        # start from power-up: a multivibrator has a false rest state

def cmd_osc(which, h=1 / 192000, secs=0.10):
    c = Circuit(); c.v("vcc", power); (osc1 if which == 1 else osc2)(c); n = "C%d" % (1 if which == 1 else 2)
    if which == 1: c.V[0][1] = 24.0; settle(c, [n]); kick(c, n, 0.5); c.run(secs, h, [n]); t, y = c.run(0.03, h, [n])
    else: c.run(.2, 1 / 200e3, [n], trap=False); t, y = c.run(0.03, 1 / 400e3, [n], trap=False)
    o = y[:, 0]; z = crossings(t, o - o.mean())
    f = 1 / np.diff(z).mean(); k = np.arange(len(o)); H = [abs(np.sum((o - o.mean()) * np.exp(-2j * np.pi * f * m * t)) * 2 / len(o)) for m in (1, 2, 3, 4, 5)]
    print("oscillator %d: %.1f Hz, collector %.2f to %.2f V, high for %.0f %% of the cycle, harmonics 1-5 V: %s" % (which, f, o.min(), o.max(), 100 * np.mean(o > (o.min() + o.max()) / 2), " ".join("%.3f" % a for a in H)))

def cmd_hit(h=1 / 96000, secs=0.12, which=(1, 1)):
    st = {"on": False, "t0": 0.0}; f = trigger(float(os.environ.get('TRIG', 15))); c = Circuit(); c.v("vcc", 24.0)
    # the two oscillators as sources with the shapes and source resistances found by osc1 and osc2 (they do not feel the 100k network)
    c.v("C1", lambda t: 11.2 + 9.6 * math.sin(2 * math.pi * OSC1 * t) + 1.53 * math.sin(4 * math.pi * OSC1 * t)); c.v("C2", lambda t: 19.0 if (t * OSC2) % 1 < DUTY2 else 3.0)
    mixnet(c); gate(c, lambda t: f(t - st["t0"]) if st["on"] else 0.0)
    settle(c, ["X"], big=1.0); st["on"] = True; st["t0"] = c.t
    t, y = c.run(secs, h, ["X", "e", "S", "col", "p", "cb", "E1", "ba", "E2"]); t = t - st["t0"]; o = y[:, 4]; k = 480
    print("ms: X, emitter e, cb, E1, ba, E2"); print("  " + "  ".join("%.1f:%s" % (1e3 * t[i], "/".join("%.1f" % v for v in (y[i, 0], y[i, 1], *y[i, 5:]))) for i in [int(m * 1e-3 / h) for m in (0, .3, 1, 3, 6, 10, 15, 20.1, 25, 40, 80)]))
    print("cow bell: X from %.2f down to %.2f V, emitter from %.2f to %.2f V, base mean %.2f" % (y[0, 0], y[:, 0].min(), y[0, 1], y[:, 1].min(), y[:, 2].mean()))
    r = np.array([o[i:i + k].std() for i in range(0, len(o) - k, k)]); print("  output rms per 5 ms, max %.1f mV: " % (1e3 * r.max()) + " ".join("%d:%.0f" % (5 * i, 20 * math.log10(v / r.max() + 1e-9)) for i, v in enumerate(r) if i % 2 == 0))
    w = o[960:960 + 4800] * np.hanning(4800); s = np.abs(np.fft.rfft(w)); F = np.fft.rfftfreq(4800, 1 / 96000); pk = [i for i in range(2, len(s) - 2) if s[i] == s[i - 2:i + 3].max() and s[i] > .03 * s.max()]
    print("  lines Hz:dB " + " ".join("%.0f:%.0f" % (F[i], 20 * math.log10(s[i] / s.max())) for i in sorted(pk, key=lambda i: -s[i])[:22]))

def cmd_amp(h=1 / 96000):
    for mv in (2, 10, 30, 60, 120, 240):
        c = Circuit(); c.v("vcc", 24.0); on = {"t": None}; c.v("in", lambda t: 0.0 if on["t"] is None else 1e-3 * mv * math.sin(2 * math.pi * 1000 * (t - on["t"])))
        c.r("in", "j", 17.8e3); c.c("j", "B", 1e-6); c.r("vcc", "R", 1e3); c.c("R", "0", 250e-6); c.r("R", "B", 1e6); c.q("R", "B", "E", **BC); c.r("E", "0", 5.6e3)
        c.c("E", "b", 10e-6); c.r("R", "b", 120e3); c.r("b", "0", 4.7e3); c.r("R", "C", 3.3e3); c.q("C", "b", "e", **BC); c.r("e", "0", 27.0); c.c("C", "o", .22e-6); c.r("o", "0", 47e3)
        q = settle(c, ["R", "E", "C", "e"]); on["t"] = c.t; c.run(.03, h, ["o"]); t, y = c.run(.01, h, ["o", "C"]); o = y[:, 0]
        H = [abs(np.sum((o - o.mean()) * np.exp(-2j * np.pi * 1000 * m * t)) * 2 / len(o)) for m in range(1, 6)]
        print("bus %4d mV: out %.2f V (gain %.1f), H2 %.1f H3 %.1f H4 %.1f dB, collector %.2f to %.2f (rest R %.1f E %.1f C %.2f e %.3f)" % (mv, H[0], H[0] / mv * 1e3, *[20 * math.log10(x / H[0] + 1e-9) for x in H[1:4]], y[:, 1].min(), y[:, 1].max(), *q))

if __name__ == "__main__":
    a = sys.argv[1]; {"osc1": lambda: cmd_osc(1), "osc2": lambda: cmd_osc(2), "hit": cmd_hit, "amp": cmd_amp}[a]()
