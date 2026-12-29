"""sync_check.py: where the rhythms fall against the host's beat, by the sound of one drum at a time.   bash module.sh < sync_check.py"""
from kdhost import *
LV = ("bass", "conga", "tom1", "tom2", "claves", "snare", "cowbell", "cymbals")
def play(drum, rhythms, mode, bpm=120.0, beats=16, late=None):
    """onsets in beats after Start. mode Sync: 24 clocks a beat, each sent before the block it falls in"""
    s = Kd(bpm=bpm, tempo_mode=mode, tempo=bpm, drift=0, all_decay=0, **{"lvl_" + n: float(n == drum) for n in LV})
    for i, r in enumerate(rhythms): s.set("rhythm_%d" % (i + 1), r)
    s.render(60); pulse = FS * 60 / bpm / 24; o = []; k = 0; s.midi(0xFA)
    for b in range(int(beats * 24 * pulse / N)):
        if late and b * N >= late[0] * 24 * pulse: s.set("rhythm_8", late[1]); late = None
        while k * pulse < (b + 1) * N: s.midi(0xF8); k += 1
        o.append(s.render(1)[:, 0])
    y = np.abs(np.concatenate(o)); w = 220; e = y[:len(y) // w * w].reshape(-1, w).max(1); e2 = np.maximum(np.maximum(np.r_[0, e[:-1]], np.r_[0, 0, e[:-2]]), np.r_[0, 0, 0, e[:-3]])
    on = np.where((e > 0.12 * e.max()) & (e > 2.0 * e2))[0]; on = on[np.r_[True, np.diff(on) > 4]]; return on * w / (24 * pulse)
def grid(t, div): return sorted(set(int(round(x * div)) for x in t)), max(abs(t * div - np.round(t * div))) / div if len(t) else 9
ok = True
def line(name, t, div, want):
    global ok; g, err = grid(t, div); good = g == want and err < 0.03; ok &= good; print("%-58s %s, worst %.3f beat %s" % (name, "as wanted" if g == want else "GOT %s WANT %s" % (g[:14], want[:14]), err, "ok" if good else "WRONG"))
B = 16
for mode in ("Sync", "Free"):
    for bpm in (120.0, 87.0): line("%s %d: Slow Rock claves on beats 2 and 4 of each bar" % (mode, bpm), play("claves", ["Slow Rock"], mode, bpm), 6, [12 * c + 6 for c in range(B // 2)])
    line("%s 60: Slow Rock bass on 1, 3 and the pick-up" % mode, play("bass", ["Slow Rock"], mode, 60.0), 6, sorted([12 * c for c in range(B // 2)] + [12 * c + 10 for c in range(B // 2)]))
    line("%s: with Rock, Slow Rock keeps its place" % mode, play("claves", ["Rock", "Slow Rock"], mode), 6, [12 * c + 6 for c in range(B // 2)])
    line("%s: Bossa-Nova claves alone" % mode, play("claves", ["Bossa-Nova"], mode), 4, sorted(16 * c + s for c in range(B // 4) for s in (0, 3, 6, 10, 13)))
    line("%s: Waltz bass every 3 beats" % mode, play("bass", ["Waltz"], mode), 4, list(range(0, 4 * B, 12)))
    line("%s: Slow Rock pressed at beat 5.4 falls in place" % mode, play("claves", ["Off"], mode, late=(5.4, "Slow Rock")), 6, [12 * c + 6 for c in range(3, B // 2)])
print("rhythms against the beat: %s" % ("ALL OK" if ok else "FAULT"))
