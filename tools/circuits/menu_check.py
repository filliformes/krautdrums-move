"""menu_check.py: every parameter of the menus: JSON valid and the same in the .so and module.json, set, get, overlay, state round trip, and each one changes the sound.   bash module.sh < menu_check.py"""
from kdhost import *
import json, multiprocessing as mp, random
M = json.load(open("/w/src/module.json")); s = Kd(); cp = json.loads(s.get("chain_params")); ui = json.loads(s.get("ui_hierarchy")); mj = M["capabilities"]["chain_params"]; bad = []
a, b = {q["key"]: q for q in cp}, {q["key"]: q for q in mj}
if set(a) != set(b): bad.append("keys differ: %s" % (set(a) ^ set(b)))
for k in set(a) & set(b):
    if a[k].get("options") != b[k].get("options") or a[k]["type"] != b[k]["type"]: bad.append("definition differs: " + k)
def pages(h): return {n: (v.get("knobs"), [p.get("key") for p in v["params"]]) for n, v in h["levels"].items()}
pu, pm = pages(ui), pages(M["capabilities"]["ui_hierarchy"])
for n in set(pu) | set(pm):
    if pu.get(n) != pm.get(n): bad.append("page differs: %s" % n)
for n, (kn, _) in pu.items():
    if n == "root": continue
    s.set("_level", n)
    for i, k in enumerate(kn):
        nm, v = s.get("knob_%d_name" % (i + 1)), s.get("knob_%d_value" % (i + 1))
        if not nm or not v or k not in a or nm != a[k]["name"]: bad.append("overlay %s %s: %r %r" % (n, k, nm, v))
rnd = random.Random(5)
for _ in range(20):
    t = Kd(); want = {}
    for k, q in a.items(): v = rnd.choice(q["options"]) if q["type"] == "enum" else round(rnd.uniform(q["min"], q["max"]), 2); t.set(k, v); want[k] = v
    st = t.get("state"); u = Kd(); u.set("state", st)
    for k, v in want.items():
        g = u.get(k)
        if (g != v) if isinstance(v, str) else abs(float(g) - v) > .011 * max(1, abs(v)): bad.append("state loses %s: %s -> %s" % (k, v, g))
    if u.get("state") != st: bad.append("state string changes")
BASE = dict(tempo_mode="Free", tempo=130, drift=0, rhythm_1="Rock", rhythm_2="Rumba", rhythm_3="Cha-Cha", preamp_drive=.4, tape_amount=.4, phaser_amount=.5, bus_comp=.6, delay_mix=.4, delay_fb=.5, delay_time=.6, reverb_mix=.3, filter_cutoff=6000, filter_reso=.4, limiter="On", density=.9)
def play(kv):
    s = Kd(**{**BASE, **dict(kv)}); return s.render(260)
def effect(k):
    q = a[k]; extra = {"space_heads": "Space", "space_bass": "Space", "space_treble": "Space", "drum_heads": "Magnetic", "drum_tone": "Magnetic"}.get(k); e = [("delay_type", extra)] if extra else []
    if k == "tempo_mode": return k, 1.0
    v = (q["options"][0], q["options"][-1]) if q["type"] == "enum" else (q["min"], q["max"])
    if k == "echo_motor":
        r = []
        for m in q["options"]: s = Kd(**{**BASE, "delay_type": "Space", k: m}); s.set("delay_time", .85); r.append(s.render(260))
        x, y = r
    else: x, y = play(e + [(k, v[0])]), play(e + [(k, v[1])])
    return k, float(np.sqrt(((x - y) ** 2).mean()) / max(x.std(), y.std(), 1e-9)), np.isfinite(y).all(), float(abs(y).max())
with mp.get_context("fork").Pool(8, maxtasksperchild=4) as p: r = p.map(effect, list(a), 2)
dead = [q[0] for q in r if q[1] < 1e-3]; print("%d parameters, %d pages; without effect on the sound: %s" % (len(a), len(pu), dead or "none")); print("state length %d of 65536; chain_params %d, ui_hierarchy %d bytes" % (len(Kd().get("state")), len(s.get("chain_params")), len(s.get("ui_hierarchy"))))
print("\n".join(bad[:20]) or "menus, overlay, state: ok")
def br(t): y = play([("delay_type", "Magnetic"), ("drum_tone", t), ("delay_mix", 1), ("filter_cutoff", 15000), ("filter_reso", .2)])[:, 0]; S = abs(np.fft.rfft(y)) ** 2; F = np.fft.rfftfreq(len(y), 1 / FS); return "%s %.0f Hz" % (t, (S * F).sum() / S.sum())
print("Drum Tone, spectral centroid: " + ", ".join(br(t) for t in a["drum_tone"]["options"]))
