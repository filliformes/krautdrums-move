"""knob_check.py: loudness and peaks over a knob on two real rhythms, limiter off.   KNOB=bus_comp bash module.sh < knob_check.py   (KNOB is replaced below)"""
from kdhost import *
import multiprocessing as mp
KNOBS = ("preamp_drive", "tape_amount", "bus_comp")
def one(j):
    n, k = j; s = Kd(tempo_mode="Free", tempo=120, rhythm_1="Rock", rhythm_2="Rumba", drift=0, limiter="Off", **{n: k}); y = s.render(1000)[:, 0]; return db(y.std()), db(abs(y).max()), db(np.quantile(abs(y), .999))
K = [0, .1, .25, .4, .5, .6, .75, .9, 1]
with mp.get_context("fork").Pool(6, maxtasksperchild=1) as p: r = p.map(one, [(n, k) for n in KNOBS for k in K], 1)
print("%-14s %5s " % ("", "knob") + " ".join("%6.2f" % k for k in K))
for i, n in enumerate(KNOBS):
    for m, q in enumerate(("rms", "peak", "99.9%")): print("%-14s %5s " % (n if m == 0 else "", q) + " ".join("%6.1f" % x[m] for x in r[i * len(K):(i + 1) * len(K)]))
