"""balance_check.py: loudness of every pad (K-weighted, loudest 100 ms) and of the 16 rhythms, both engines.   bash module.sh < balance_check.py"""
from kdhost import *
import multiprocessing as mp
def kf(x):
    F = np.fft.rfftfreq(len(x), 1 / FS); w = 2j * np.pi * np.maximum(F, 1e-3); w0 = 2 * np.pi * 1681.97; G = 10 ** (3.99984 / 20); w1 = 2 * np.pi * 38.135
    return np.fft.irfft(np.fft.rfft(x) * (G * w * w + G ** .4996667 * w0 / .7072 * w + w0 * w0) / (w * w + w0 / .7072 * w + w0 * w0) * w * w / (w * w + w1 / .5003 * w + w1 * w1), len(x))
R = ["Waltz", "Tango", "Polka", "Paso Doble", "Swing", "Slow", "Beguine", "Cha-Cha", "Rumba", "Samba", "Mambo", "Bossa-Nova", "Rock", "Slow Rock", "Shake", "R & Blues"]
P = ["bass", "conga", "tom1", "tom2", "claves", "snare", "short", "long", "bell", "bass2", "tom3", "conga2", "claves2", "snare2", "midcym", "bell2"]
def rhythm(j): r, e = j; s = Kd(tempo_mode="Free", tempo=120, rhythm_1=r); s.set("engine", e); s.render(60); y = s.render(1000)[:, 0]; return -.691 + db(kf(y).std()), db(abs(y).max())
def pads(j): v, e = j; s = Kd(drift=0); s.set("engine", e); s.render(60); s.pad(v); y = kf(s.render(140)[:, 0]); return -.691 + db(max(y[i:i + 4410].std() for i in range(0, 8000, 441)))
with mp.get_context("fork").Pool(8, maxtasksperchild=4) as p: a = p.map(rhythm, [(r, e) for r in R for e in ("Old", "1969")], 1); b = p.map(pads, [(v, e) for v in range(16) for e in ("Old", "1969")], 2)
print("pad     " + " ".join("%7s" % n for n in P)); print("Old     " + " ".join("%7.1f" % b[2 * i] for i in range(16))); print("1969    " + " ".join("%7.1f" % b[2 * i + 1] for i in range(16)))
o, n = np.array(a[0::2]), np.array(a[1::2]); print("rhythms: Old %.1f LUFS (peak %.1f), 1969 %.1f (peak %.1f); 1969 minus Old %+.1f dB, from %+.1f to %+.1f" % (o[:, 0].mean(), o[:, 1].max(), n[:, 0].mean(), n[:, 1].max(), (n - o)[:, 0].mean(), (n - o)[:, 0].min(), (n - o)[:, 0].max()))
