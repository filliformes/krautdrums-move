"""echo_check.py: the echoes inside the module: times, change of machine, waking up.   bash module.sh < echo_check.py"""
from kdhost import *
import multiprocessing as mp
def onsets(y, thr=.05):
    e = np.array([abs(y[i:i + 88]).max() for i in range(0, len(y) - 88, 88)]); m = e.max(); o = []
    for i in range(8, len(e)):
        if e[i] > thr * m and e[i] > 3 * e[i - 8:i - 1].max() and (not o or i - o[-1] > 25): o.append(i)
    return [round(i * 88 / 44.1) for i in o]
def one(j):
    ty, t, sync, bpm = j; s = Kd(drift=0, delay_type=ty, delay_mix=1.0, delay_time=t, delay_fb=.3, limiter="Off", tempo_mode="Free", tempo=bpm, delay_sync=sync); s.pad(4); y = s.render(500)[:, 0]
    want = 10 * 100 ** t if sync == "Free" else None; return "%-9s %-6s knob %.2f %3d BPM: %s ms%s" % (ty, sync, t, bpm, onsets(y)[:6], "" if want is None else "   (knob says %.0f)" % want)
def change(_):
    s = Kd(tempo_mode="Free", rhythm_1="Rock", delay_mix=.6, delay_fb=.6, drift=0, limiter="Off"); b = []; ref = s.render(400)[:, 0]
    for k in range(9): s.set("delay_type", ("Tape", "Magnetic", "Space")[k % 3]); b.append(s.render(60))
    y = np.concatenate(b)[:, 0]; s.set("rhythm_1", "Off"); s.set("delay_fb", 0); s.render(2000); t = abs(s.render(100)).max(); s.set("delay_mix", 0); s.render(50); s.set("delay_mix", .6); z = abs(s.render(400)).max()
    return "changing the machine every 0.17 s: largest second difference %.3f, without %.3f; after a stop %.1e, waking from Mix 0 in silence %.1e" % (abs(np.diff(y, 2)).max(), abs(np.diff(ref, 2)).max(), t, z)
J = [(ty, t, "Free", 120) for ty in ("Tape", "Magnetic", "Space") for t in (.35, .75)] + [(ty, t, "Synced", b) for ty in ("Tape", "Magnetic", "Space") for t, b in ((.9, 90), (.5, 120))]
with mp.get_context("fork").Pool(6, maxtasksperchild=1) as p: r = p.map_async(one, J, 1); c = p.apply_async(change, (0,)); print("\n".join(r.get())); print(c.get())
