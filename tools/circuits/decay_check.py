"""decay_check.py: All Decay on the nine drums of the machine, in the whole module: length, peak, silence after.   bash module.sh < decay_check.py"""
from kdhost import *
import multiprocessing as mp
NM = ("bass", "conga", "tom1", "tom2", "claves", "snare", "short", "long", "bell"); K = (0, .1, .25, .43, .7, 1)
def T(y, d): e = np.sqrt(np.convolve(y ** 2, np.ones(220) / 220, "same")); p = e.argmax(); return (p + np.argmax(np.r_[e[p:], 0] < e[p] * 10 ** (-d / 20))) / 44.1
def one(j): v, k = j; s = Kd(drift=0, all_decay=k); s.render(60); s.pad(v); y = s.render(1700)[:, 0]; s.render(4200); return T(y, 20), db(abs(y).max()), db(abs(s.render(200)).max())
with mp.get_context("fork").Pool(8, maxtasksperchild=4) as p: r = p.map(one, [(v, k) for v in range(9) for k in K], 1)
bad = 0; print("All Decay            " + " ".join("%12.2f" % k for k in K) + "    left after 17 s, dB")
for v in range(9):
    q = r[v * len(K):(v + 1) * len(K)]; up = q[-1][1] - q[0][1]; ok = max(x[2] for x in q) < -80 and up < 12 and all(b[0] >= a[0] * .97 for a, b in zip(q, q[1:])); bad += not ok
    print("%-7s ms to -20 / peak " % NM[v] + " ".join("%6.0f/%5.1f" % x[:2] for x in q) + "    %.0f %s" % (max(x[2] for x in q), "ok" if ok else "WRONG"))
def sing(v):                                              # full Drift, soft and hard hits close together: every drum must still end
    s = Kd(drift=1, all_decay=1); s.render(60)
    for k in range(24): s.pad(v, 40 + 87 * (k % 2)); s.render(12 + 9 * (k % 5))
    s.render(6200); return db(abs(s.render(200)).max())
with mp.get_context("fork").Pool(8, maxtasksperchild=2) as p: w = p.map(sing, range(16), 1)
loud = [i for i, x in enumerate(w) if x > -80]; bad += len(loud); print("after 24 hits with full Drift and full All Decay, 18 s later: loudest %.0f dB%s" % (max(w), "" if not loud else ", voices still sounding: %s" % loud))
print("All Decay: %s" % ("ALL OK" if not bad else "FAULT"))
