"""engine_check.py: the Engine switch. `Old` against the original build sample by sample, switching while playing, state round trip.   bash module.sh < engine_check.py"""
from kdhost import *
import multiprocessing as mp
PATCH = {"default": {}, "dub": dict(delay_mix=.5, delay_fb=.8, delay_type="Space", reverb_mix=.4, reverb_type="Spring", drift=.6), "driven": dict(preamp_drive=.9, tape_amount=.8, filter_cutoff=2500, filter_reso=.6, phaser_amount=.5, bus_comp=.7, all_decay=.4), "plate": dict(reverb_mix=.6, reverb_tone=.9, delay_mix=.3, delay_type="Magnetic", delay_sync="Synced", eq_body=3, eq_air=-2)}
def play(j):
    so, eng, p = j; s = Kd(so=so)
    if eng: s.set("engine", "Old"); s.render(120)              # switch, then let the emptying of the other engine finish
    else: s.render(119)                                      # the first block after the switch still belongs to the other engine: same number of random draws
    for k, v in PATCH[p].items(): s.set(k, v)
    s.set("rhythm_1", "Rock"); s.set("rhythm_2", "Waltz"); s.set("tempo", 133); s.midi(0xFA); out = []
    for b in range(700):
        if b % 6 == 0: s.midi(0xF8)
        if b % 97 == 5: s.pad(b % 16, 30 + b % 90)
        if b == 300: s.set("lvl_bass", .3); s.midi(0x90, 36 + 16 + 3, 100)
        out.append(s.render(1))
    return np.concatenate(out)
def switch(_):
    s = Kd(tempo_mode="Free", tempo=120, rhythm_1="Rock", delay_mix=.4, delay_fb=.6, reverb_mix=.3); a = []; pk = []
    for k in range(12): s.set("engine", "Old" if k % 2 == 0 else "1969"); a.append(s.render(173))
    y = np.concatenate(a)[:, 0]; d = np.abs(np.diff(y, 2)); 
    s = Kd(delay_mix=.5, delay_fb=.9); s.pad(0); s.render(200); s.set("engine", "Old"); s.render(400); s.set("engine", "1969"); s.render(4); tail = abs(s.render(300)).max()
    s.set("engine", "Old"); s.pad(1); s.render(100); s.set("engine", "1969"); s.render(200); s.set("engine", "Old"); s.render(4); tail2 = abs(s.render(300)).max()
    return db(y.std()), d.max(), np.isfinite(y).all(), db(tail), db(tail2)
def oldset(so):
    """a set of v0.1.1 with a rhythm, loaded and played from the first sample"""
    a = Kd(so="/tmp/old.so"); [a.set(k, v) for k, v in dict(rhythm_1="Tango", tempo_mode="Free", tempo=101, delay_mix=.3, reverb_mix=.2, tape_amount=.5).items()]; v = a.get("state")
    s = Kd(so=so); s.set("state", v); s.pad(2); return s.render(700)
def state(_):
    s = Kd(engine="Old", rhythm_3="Samba", tempo=99); v = s.get("state"); t = Kd(); t.set("state", v); u = Kd(); u.set("state", " ".join(v.split()[:41])); w = Kd(); w.set("state", " ".join(v.split()[:32])); x = Kd(engine="Old"); x.set("state", Kd().get("state"))
    return v == t.get("state"), t.get("engine"), u.get("engine") + ", 32-field set on " + w.get("engine") + ", new instance on " + Kd().get("engine") + ", new set over an old one on " + x.get("engine"), len(v.split()), "engine" in s.get("chain_params"), '"engine"' in s.get("ui_hierarchy"), s.get("nonsense")
if __name__ == "__main__":
    J = [(so, e, p) for p in PATCH for so, e in (("/tmp/old.so", 0), ("/tmp/mod.so", 1))]
    with mp.get_context("fork").Pool(8, maxtasksperchild=1) as P:
        R = P.map_async(play, J, 1); S = P.apply_async(switch, (0,)); T = P.apply_async(state, (0,)); R = R.get(); O = P.map(oldset, ["/tmp/old.so", "/tmp/mod.so"]); print("a v0.1.1 set, from its first sample: largest difference %d" % round(abs(O[0] - O[1]).max() * 32768))
        for i, p in enumerate(PATCH): a, b = R[2 * i], R[2 * i + 1]; print("Old against the original build, %-8s largest difference %d of 32768, rms %.1f dBFS" % (p, round(abs(a - b).max() * 32768), db(a.std())))
        print("switching every 0.5 s: rms %.1f dBFS, largest second difference %.3f, finite %s; echo left after coming back %.0f and %.0f dBFS" % S.get()); print("state: round trip %s, engine %s; 41-field set opens on %s; fields %d; in chain_params %s, in menus %s; unknown key %s" % T.get())
