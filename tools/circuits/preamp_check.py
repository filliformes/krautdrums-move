"""preamp_check.py: the Echoplex's input stage, always on with Delay Type Tape: it comes in and goes out without a click, and the phaser stays stereo.   bash module.sh < preamp_check.py"""
from kdhost import *
B = dict(tempo_mode="Free", tempo=120, drift=0, rhythm_1="Rock", rhythm_2="Rumba", phaser_amount=.8, all_decay=.5, delay_fb=0)
d2 = lambda y: abs(np.diff(y, 2, axis=0)).max(); side = lambda y: 10 * np.log10(((y[:, 0] - y[:, 1]) ** 2).mean() / ((y[:, 0] + y[:, 1]) ** 2).mean() + 1e-12); bad = 0
def say(t, ok): global bad; bad += not ok; print("%-94s %s" % (t, "ok" if ok else "WRONG"))
s = Kd(**B); a = s.render(1500); r = []; q = []
for k in range(40): s.set("delay_mix", .02 * (k % 2 == 0)); q.append(s.render(37))
q = np.concatenate(q); say("Delay Mix off and on 40 times: largest second difference %.3f, without %.3f" % (d2(q), d2(a)), d2(q) < 1.3 * d2(a))
q = []
for k in range(40): s.set("delay_mix", .3); s.set("delay_type", ("Tape", "Space", "Magnetic")[k % 3]); q.append(s.render(37))
q = np.concatenate(q); say("changing the machine 40 times: largest second difference %.3f" % d2(q), d2(q) < 1.3 * d2(a))
def play(**k): s = Kd(**{**B, **k}); s.render(200); return s.render(1400)
x, y, z = play(), play(delay_mix=.01, delay_type="Tape"), play(delay_mix=.01, delay_type="Space")
say("left against right, dB: no echo %.1f, Tape %.1f, Space %.1f" % (side(x), side(y), side(z)), abs(side(y) - side(x)) < 4)
def oct(y, f): S = abs(np.fft.rfft(y.mean(1))) ** 2; F = np.fft.rfftfreq(len(y), 1 / FS); return 10 * np.log10(S[(F > f / 1.2) & (F < f * 1.2)].sum())
g = [oct(y, f) - oct(x, f) for f in (100, 1000, 10000)]; say("Tape at Delay Mix 0.01 against no echo, at 100, 1000, 10000 Hz: %+.1f %+.1f %+.1f dB" % tuple(g), abs(g[0]) < 1.5 and abs(g[1]) < 1.5 and -13 < g[2] < -7)
print("preamp: %s" % ("ALL OK" if not bad else "FAULT"))
