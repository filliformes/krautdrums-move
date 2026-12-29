"""kit_check.py: the whole module: level of every pad, a rhythm, CPU on this machine.   bash module.sh < kit_check.py"""
from kdhost import *
import time, multiprocessing as mp
P = {"default": {}, "tape 0": dict(tape_amount=0), "tape 1": dict(tape_amount=1), "phaser 1": dict(phaser_amount=1), "all on": dict(preamp_drive=.6, tape_amount=.6, phaser_amount=.6, bus_comp=.5, delay_mix=.4, reverb_mix=.4, filter_cutoff=5000, filter_reso=.5)}
def one(n):
    s = Kd(drift=0, **P[n]); l = []
    for v in range(9): s.pad(v); l.append(db(abs(s.render(180)).max()))
    s = Kd(tempo_mode="Free", tempo=120, rhythm_1="Rock", rhythm_2="Rumba", **P[n]); y = s.render(500); t = []
    for _ in range(600): a = time.perf_counter(); s.api.render(s.i, s.buf, N); t.append(time.perf_counter() - a)
    return "%-8s pads dBFS %s | two rhythms peak %.2f rms %.1f dBFS dc %.5f | %.0f us, p99 %.0f" % (n, " ".join("%.0f" % x for x in l), abs(y).max(), db(y.std()), y.mean(), 1e6 * np.median(t), 1e6 * np.sort(t)[-6])
with mp.get_context("fork").Pool(5) as q: print("\n".join(q.map(one, P)))
