"""reverb_in_module.py: the reverbs inside the module: loudness against the mix knob, change of mode, width, decay to silence; and both engines side by side.   bash module.sh < reverb_in_module.py"""
from kdhost import *
import multiprocessing as mp
B = dict(tempo_mode="Free", tempo=120, rhythm_1="Rock", rhythm_2="Rumba", drift=0, limiter="Off")
def lev(j):
    ty, m = j; s = Kd(**B, reverb_type=ty, reverb_mix=m); s.render(700); y = s.render(1000); c = np.corrcoef(y[:, 0], y[:, 1])[0, 1]; return db(y.std()), db(abs(y).max()), c
def tail(ty):
    s = Kd(drift=0, reverb_type=ty, reverb_mix=1.0, limiter="Off"); s.pad(5); y = s.render(3000)[:, 0]; e = np.array([y[i:i + 2205].std() for i in range(0, len(y) - 2205, 2205)]); k = e.argmax(); t = [next((i - k) * .05 for i in range(k, len(e)) if e[i] < e[k] * 10 ** (-d / 20)) if (e[k:] < e[k] * 10 ** (-d / 20)).any() else 9 for d in (20, 40, 60)]
    return "%-8s snare tail: -20 dB %.2f s, -40 %.2f, -60 %.2f; after 8 s %.0f dBFS" % (ty, *t, db(e[-10:].max()))
def change(_):
    s = Kd(**B, reverb_mix=.5); r = s.render(400)[:, 0]; o = []
    for k in range(9): s.set("reverb_type", ("Spring", "Chamber", "Plate")[k % 3]); o.append(s.render(60))
    y = np.concatenate(o)[:, 0]; return "changing the mode every 0.17 s: largest second difference %.3f, without %.3f" % (abs(np.diff(y, 2)).max(), abs(np.diff(r, 2)).max())
T = ("Plate", "Spring", "Chamber"); M = (0, .25, .5, 1.0)
with mp.get_context("fork").Pool(6, maxtasksperchild=1) as p:
    a = p.map_async(lev, [(t, m) for t in T for m in M], 1); b = p.map_async(tail, T, 1); c = p.apply_async(change, (0,)); a = a.get()
    for i, t in enumerate(T): print("%-8s Reverb Mix %s: rms %s  peak %s  left-right correlation %s" % (t, "/".join("%g" % m for m in M), " ".join("%.1f" % x[0] for x in a[4 * i:4 * i + 4]), " ".join("%.1f" % x[1] for x in a[4 * i:4 * i + 4]), " ".join("%.2f" % x[2] for x in a[4 * i:4 * i + 4])))
    print("\n".join(b.get())); print(c.get())
