"""drummer1-logic_sim.py: the 16 rhythms, the counter, the clock and the trigger lines of the Elka Drummer One (1969), rebuilt from its drawing (boards DR1 + DR2). Filliformes, MIT.
    python drummer1-logic_sim.py                 all rhythms as tables, checks, side effects of two buttons
    python drummer1-logic_sim.py json            writes drummer1_rhythms.json beside this file
    python drummer1-logic_sim.py press Rock Samba
    python drummer1-logic_sim.py feed D          Polka and Tango with the other possible feed (see P below)
  circuit part, needs gcc (csim.py), in the audit container:  bash tools/circuits/run.sh "drummer1-logic_sim.py clock" "drummer1-logic_sim.py counter" "drummer1-logic_sim.py trigger" "drummer1-logic_sim.py threshold" "drummer1-logic_sim.py supply"
Everything above the line "logic" is raw reading: page, column, row. Change one entry and run again to test another reading."""
import sys, os, json, math

INSTR = ["Bass", "Conga", "Tom 1", "Tom 2", "Claves", "Snare", "Short cymbal", "Long cymbal", "Cow bell"]
# ---------------------------------------------------------------- raw reading
# 1. Decode matrix, page 2, diodes 1D to 64D: for each row, top to bottom, the four flip-flop collectors its diodes go to.
#    H G = flip-flop 1 left, right; F E = flip-flop 2; D C = flip-flop 3; B A = flip-flop 4. The row is high when all four are high.
DECODE = ["BDFH", "BDFG", "BDEH", "BDEG", "BCFH", "BCFG", "BCEH", "BCEG", "ADFH", "ADFG", "ADEH", "ADEG", "ACFH", "ACFG", "ACEH", "ACEG"]
# 2. Second matrix: vertical lines from left to right (page 2: M1 to M13, page 3: M12 to M31, two lines on both pages), rows that carry a diode (anode on the row, cathode on the line).
MATRIX = {"M1": [1, 9, 11], "M2": [5, 8, 9, 11, 14, 16], "M3": [1, 7, 9], "M4": [5, 11], "M5": [1, 15], "M6": [7], "M7": [1, 3, 4, 5, 7, 9, 15], "M8": [4, 12], "M9": [1, 4, 5, 9, 12, 13],
          "M10": list(range(1, 17)), "M11": [1, 4, 7, 11, 14], "M12": [1, 5, 11], "M13": [7, 9], "M14": [13, 15], "M15": [1, 9, 13], "M16": [1, 5, 9], "M17": [1, 4, 7, 11, 13], "M18": [1, 4, 7, 9, 12, 15],
          "M19": [7, 15], "M20": [6, 8, 14, 16], "M21": [1, 9, 13, 15], "M22": [3, 7, 11, 13], "M23": [1, 13], "M24": [4, 5, 9, 11, 15], "M25": [4], "M26": [5, 13, 16], "M27": [5, 13],
          "M28": [3, 4, 7, 8, 11, 12, 15], "M29": [15], "M30": [5, 9], "M31": [1]}
# eight more lines (pages 3 and 4) end on terminals for an external "solo rhythmer" and touch no rhythm switch
SOLO = {"S1": [3, 4, 5, 7, 11], "S2": [1], "S3": [13, 14, 15, 16], "S4": [1, 2, 3, 4, 9, 10, 11, 12], "S5": [5, 6, 7, 8, 13, 14, 15, 16], "S6": [1, 2, 3, 4, 5, 7], "S7": [13, 14, 15, 16], "S8": [9, 10, 11, 12]}
# 3. Lines taken straight from a flip-flop collector through 33 nF. "+" = the collector rises, "-" = it falls. D and F have a diode in series at the source, which keeps the rise only.
TAPS = {"D": ("D", "+"), "E": ("E", "+-"), "F": ("F", "+"), "Hb": ("H", "+")}
# 4. Loose diodes between the matrix and the switches (anode, cathode), pages 2 to 4. M29 is the line of the Tango contact.
DIODES = [("SR", "CLAVES"), ("SR", "SNARE"), ("E", "M8"), ("Hb", "Ha"), ("D", "SA"), ("D", "Dd"), ("Hb", "Hc"), ("Hc", "M25"), ("F", "M28"), ("P", "M28"), ("P", "M29"), ("WZ", "SHORT"), ("WZ", "SNARE")]
# 5. Switches: (page, column of contacts 1 or 2, changeover 1 to 3 from the top, line on the lower contact, line on the middle contact). The upper contact is never wired.
SWITCH = {
 "R & Blues":  [(2, 1, 1, "M1", "BASS"), (2, 1, 2, "M2", "SNARE"), (2, 2, 2, "Ha", "SHORT")],
 "Shake":      [(2, 1, 1, "M3", "BASS"), (2, 2, 1, "M4", "CLAVES"), (2, 1, 2, "M4", "SNARE"), (2, 2, 2, "Ha", "SHORT")],
 "Slow Rock":  [(2, 1, 1, "M5", "BASS"), (2, 2, 1, "SKIP2", "SKIP1"), (2, 1, 2, "M6", "SR"), (2, 2, 2, "M7", "SHORT")],
 "Rock":       [(2, 2, 1, "F", "BASS"), (2, 1, 2, "M8", "SNARE"), (2, 2, 2, "Hb", "SHORT")],
 "Bossa-Nova": [(2, 1, 1, "M9", "BASS"), (2, 2, 1, "M11", "CLAVES"), (2, 1, 2, "M10", "SHORT"), (2, 2, 2, None, "TOM2")],       # lower contact drawn open
 "Mambo":      [(3, 1, 1, "M12", "CLAVES"), (3, 2, 1, "SA", "BASS"), (3, 2, 2, "Hb", "SHORT"), (3, 1, 3, "M13", "TOM1"), (3, 2, 3, "M14", "TOM2")],
 "Samba":      [(3, 1, 1, "M15", "CLAVES"), (3, 2, 1, "SA", "BASS"), (3, 2, 2, "Hb", "SHORT"), (3, 1, 3, "M14", "TOM1"), (3, 2, 3, "M16", "TOM2")],
 "Rumba":      [(3, 1, 1, "M17", "CLAVES"), (3, 1, 2, "M18", "CONGA"), (3, 2, 2, "M10", "SHORT"), (3, 1, 3, "M19", "TOM1"), (3, 2, 3, "M20", "TOM2")],
 "Cha-Cha":    [(3, 1, 1, "E", "COW"), (3, 2, 1, "Dd", "BASS"), (3, 1, 2, "Hc", "SHORT"), (3, 1, 3, "M21", "TOM1"), (3, 2, 3, "M6", "TOM2")],
 "Beguine":    [(3, 1, 1, "M22", "CLAVES"), (3, 2, 1, "M15", "BASS"), (3, 2, 2, "M25", "SHORT"), (3, 1, 3, "M23", "TOM1"), (3, 2, 3, "M24", "TOM2")],
 "Slow":       [(3, 2, 1, "Dd", "BASS"), (3, 1, 2, "Dd", "LONG"), (3, 2, 2, "M26", "SHORT")],
 "Swing":      [(3, 1, 1, "Dd", "LONG"), (3, 2, 1, "F", "BASS"), (3, 1, 2, "M27", "SNARE"), (3, 2, 2, "M26", "SHORT")],
 "Paso Doble": [(3, 2, 1, "F", "BASS"), (3, 1, 2, "M28", "SNARE")],
 "Polka":      [(3, 1, 1, "M27", "CLAVES"), (3, 1, 2, "E", "SNARE"), (3, 2, 1, "P", "BASS"), (3, 2, 2, "P", "LONG")],
 "Tango":      [(4, 1, 2, "M29", "SNARE"), (4, 2, 1, "M29", "BASS"), (4, 2, 2, "M15", "LONG")],
 "Waltz":      [(4, 1, 1, "SKIP2", "SKIP1"), (4, 1, 2, "M31", "LONG"), (4, 2, 1, "M31", "BASS"), (4, 2, 2, "M30", "WZ")]}
# 6. Bus -> instrument. All series diodes at the entry of DR3 (page 4) let a rise through, the cow bell's is turned round and lets a fall through; the short cymbal has none.
BUS = {"BASS": ("Bass", "+"), "CONGA": ("Conga", "+"), "TOM1": ("Tom 1", "+"), "TOM2": ("Tom 2", "+"), "CLAVES": ("Claves", "+"), "SNARE": ("Snare", "+"), "SHORT": ("Short cymbal", "+"), "LONG": ("Long cymbal", "+"), "COW": ("Cow bell", "-")}
# 7. The one hole in the drawing: line P (Polka's bass and long cymbal contacts, one diode to Paso Doble's snare line, one diode to Tango's line) has NO source.
#    F = quarter notes (steps 1 5 9 13) makes Polka and Tango whole; D = steps 1 9 is the second candidate; None = exactly as drawn.
P_FEED = "F"
# ---------------------------------------------------------------- logic
def sequence(twelve):
    """rows that go high at each step. Twelve-step link (100 nF + 22k from collector A into the base of flip-flop 3): row 9 lives 160 us, then row 13 takes its place [sim: counter]"""
    return [[r] for r in range(1, 9)] + [[9, 13], [14], [15], [16]] if twelve else [[r] for r in range(1, 17)]
def tap_steps(col, sign, seq):
    out = []; prev = col in DECODE[seq[-1][-1] - 1]
    for i, rows in enumerate(seq):
        for r in rows:
            now = col in DECODE[r - 1]
            if now != prev and ("+" if now else "-") == sign: out.append(i + 1)
            prev = now
    return out
def play(pressed, feed="default"):
    """{instrument: steps}, number of steps, for any set of buttons: every pulse is followed through wires, closed contacts and diodes"""
    feed = P_FEED if feed == "default" else feed
    wires = {}
    def join(a, b): wires.setdefault(a, set()).add(b); wires.setdefault(b, set()).add(a)
    for n in pressed:
        for _, _, _, a, b in SWITCH[n]:
            if a: join(a, b)
    if feed: join("P", feed)
    twelve = "SKIP2" in wires; seq = sequence(twelve); hits = {i: set() for i in INSTR}
    def reach(start, sign):
        seen, todo = {start}, [start]
        while todo:
            x = todo.pop()
            nxt = set(wires.get(x, ())) | {b if sign == "+" else a for a, b in DIODES if (a if sign == "+" else b) == x}       # a rise goes anode to cathode, a fall the other way
            for y in nxt - seen: seen.add(y); todo.append(y)
        return seen
    for line, rows in MATRIX.items():
        st = {i + 1 for i, rr in enumerate(seq) for r in rr if r in rows}
        for x in reach(line, "+"):
            if x in BUS and BUS[x][1] == "+": hits[BUS[x][0]] |= st
    for line, (col, signs) in TAPS.items():
        for s in signs:
            for x in reach(line, s):
                if x in BUS and BUS[x][1] == s: hits[BUS[x][0]] |= set(tap_steps(col, s, seq))
    return {k: sorted(v) for k, v in hits.items()}, len(seq)

ORDER = ["Waltz", "Tango", "Polka", "Paso Doble", "Swing", "Slow", "Beguine", "Cha-Cha", "Rumba", "Samba", "Mambo", "Bossa-Nova", "Rock", "Slow Rock", "Shake", "R & Blues"]      # order of the module
CONF = {n: 0.97 for n in ORDER}; CONF.update({"Polka": 0.6, "Tango": 0.7, "Bossa-Nova": 0.9, "Slow Rock": 0.95, "Waltz": 0.97})
LINE_CONF = {"Polka": {"Bass": 0.65, "Long cymbal": 0.6}, "Tango": {"Bass": 0.7, "Snare": 0.7}, "Bossa-Nova": {"Tom 2": 0.7}}
def table(n, h, N):
    print("%s, %d steps" % (n, N))
    for i in INSTR:
        if h[i]: print("  %-13s %s   %s" % (i, "".join(("|" if k % 4 == 0 else "") + ("x" if k + 1 in h[i] else ".") for k in range(N)), " ".join(map(str, h[i]))))
def checks():
    ok = []
    def c(name, good): ok.append(good); print(("ok    " if good else "FAIL  ") + name)
    c("64 decode diodes, every row has its own code", sum(map(len, DECODE)) == 64 and len(set(DECODE)) == 16)
    cnt = [sum(v << k for k, v in enumerate((("H" not in d), ("F" not in d), ("D" not in d), ("B" not in d)))) for d in DECODE]
    c("rows 1 to 16 are the counts 0 to 15 in order (flip-flop 1 = lowest bit)", cnt == list(range(16)))
    c("115 diodes on 31 switched lines, 40 on 8 solo lines: %d, %d" % (sum(map(len, MATRIX.values())), sum(map(len, SOLO.values()))), (len(MATRIX), len(SOLO)) == (31, 8))
    used = {a for v in SWITCH.values() for *_, a, _ in v}; c("every matrix line reaches a switch", all(m in used for m in MATRIX))
    P = {n: play([n]) for n in ORDER}
    c("bass on step 1 wherever the bass plays", all(1 in h["Bass"] for h, _ in P.values() if h["Bass"])); c("something sounds on step 1 in every rhythm", all(any(1 in v for v in h.values()) for h, _ in P.values()))
    c("only Waltz and Slow Rock have 12 steps", sorted(n for n in P if P[n][1] == 12) == ["Slow Rock", "Waltz"])
    c("Waltz: bass 1, snare 5 9 (three beats of four steps)", P["Waltz"][0]["Bass"] == [1] and P["Waltz"][0]["Snare"] == [5, 9])
    c("Rumba claves 1 4 7 11 13 (3-2 son clave), Bossa Nova claves 1 4 7 11 14", P["Rumba"][0]["Claves"] == [1, 4, 7, 11, 13] and P["Bossa-Nova"][0]["Claves"] == [1, 4, 7, 11, 14])
    c("conga in one rhythm only, cow bell in one rhythm only (an owner says the same)", sum(bool(h["Conga"]) for h, _ in P.values()) == 1 == sum(bool(h["Cow bell"]) for h, _ in P.values()))
    print("%d/%d" % (sum(ok), len(ok))); return all(ok)
def pairs():
    print("two buttons: hits that are in neither rhythm alone (both on the 12- or 16-step count that the pair runs on)")
    for i, a in enumerate(ORDER):
        for b in ORDER[i + 1:]:
            h, N = play([a, b]); tw = N == 12; seq = sequence(tw); ha, hb = {}, {}
            for n, H in ((a, ha), (b, hb)):                       # the rhythm alone, forced on the same count
                q = play([n])[0]
                for k in INSTR: H[k] = set(q[k])
                if tw and play([n])[1] == 16: H.update({k: {s for s, rr in enumerate(seq, 1) if any(r in q[k] for r in rr)} for k in INSTR})
            ex = {k: sorted(set(h[k]) - ha[k] - hb[k]) for k in INSTR}; ex = {k: v for k, v in ex.items() if v}
            if ex: print("  %-10s + %-10s %s" % (a, b, "; ".join("%s %s" % (k, " ".join(map(str, v))) for k, v in ex.items())))
def write_json():
    out = {}
    for n in ORDER:
        h, N = play([n]); alt = {}
        for f, name in (("D", "P fed by D"), (None, "exactly as drawn, P without a source")):
            g = play([n], f)[0]
            if g != h: alt[name] = {k: [int(s + 1 in g[k]) for s in range(N)] for k in INSTR if g[k] != h[k]}
        e = {"steps": N, "steps_per_beat": 6 if n == "Slow Rock" else 4, "lines": {k: [int(s + 1 in h[k]) for s in range(N)] for k in INSTR}, "confidence": CONF[n]}
        if n in LINE_CONF: e["line_confidence"] = LINE_CONF[n]
        if alt: e["alternatives"] = alt
        out[n] = e
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "drummer1_rhythms.json")
    s = json.dumps(out, indent=1); 
    import re; s = re.sub(r"\[\s+([01,\s]+?)\s+\]", lambda m: "[" + re.sub(r"\s+", "", m.group(1)) + "]", s)
    assert json.loads(s) == out
    with open(p, "w", newline="\n") as f: f.write(s + "\n")
    print("written", p)

# ---------------------------------------------------------------- circuits (csim.py). Assumed devices: BC108b beta 290, emitter-base breakdown 7.5 V; 1N54A germanium, about 7 uA at -10 V
BJ = dict(Is=2e-14, bf=290.0, bv=6.5); GE = dict(Is=2e-6, n=1.6)              # csim's breakdown has a soft knee: 6.5 holds the base at -7.5 V
def _C():
    from csim import Circuit; return Circuit()
def ge(c, a, k, leak=1.5e6): c.d(a, k, **GE); c.r(a, k, leak)
def falls(t, v, lv):
    import numpy as np; i = np.where((v[:-1] > lv) & (v[1:] <= lv))[0] + 1; return t[i]
def clock(pot, cap=2.5e-6, bv=6.5, vcc=24.0, T=0.8, h=2e-6):
    import numpy as np
    c = _C(); q = dict(BJ, bv=bv); c.v("V", vcc); c.r("V", "c1", 2.7e3); c.r("V", "c2", 2.7e3); c.r("V", "N", pot + 1); c.r("N", "b1", 8.2e3); c.r("N", "b2", 8.2e3); c.c("c1", "b2", cap); c.c("c2", "b1", cap)
    c.q("c1", "b1", "0", **q); c.q("c2", "b2", "0", **q); c.c("c1", "0", 2e-9); c.c("c2", "0", 2e-9); c.c("b1", "0", 2e-10); c.c("b2", "0", 2e-10); c.C[1][3] = 23.0       # an uneven start: both on is a dead state
    t, y = c.run(T, h, ["c1", "c2", "b2"], trap=False); f = falls(t, y[:, 1], 12.0); return (1e3 * float(np.mean(np.diff(f)[-2:])), y) if len(f) > 3 else (float("nan"), y)
def cmd_clock():
    print("clock period (one step) against the speed control, 2 x 2.5 uF, 24 V")
    for pot in (0, 5e3, 10e3, 25e3, 50e3, 100e3): p = clock(pot)[0]; print("  %6.0f ohm: %6.1f ms per step, %5.0f BPM at 4 steps a beat" % (pot, p, 15000 / p))
    for kw in (dict(cap=3.75e-6), dict(bv=5.0), dict(bv=8.0), dict(vcc=22.0), dict(vcc=26.0)): p = clock(100e3, **kw)[0]; print("  100k with %-16s %6.1f ms, %4.0f BPM" % (" ".join("%s=%g" % q for q in kw.items()), p, 15000 / p))
def counter(P=20e-3, steps=17, twelve=False, h=4e-6, trst=10e-3):
    c = _C(); c.v("V", 24.0); t0 = trst + 3e-3
    def ck(t):
        if t < t0: return 24.0
        u = (t - t0) % P; return 0.1 if u < P / 2 else 24.0 * (1 - math.exp(-(u - P / 2) / 6.75e-3))
    c.v("ck", ck); c.v("rst", lambda t: 0.1 if t < trst else 24.0)
    for k in range(1, 6):
        L, R, bl, br, e, j = ("%s%d" % (s, k) for s in ("L", "R", "bl", "br", "e", "j"))
        for a, b, o in (("V", L, 4.7e3), ("V", R, 4.7e3), (L, br, 18e3), (R, bl, 18e3), (bl, j, 4.7e3), (br, j, 4.7e3), (j, "0", 4.7e3), (e, "0", 180.0)): c.r(a, b, o)
        c.c(L, br, 22e-9); c.c(R, bl, 22e-9); c.c(L, "0", 3e-10); c.c(R, "0", 3e-10); c.q(L, bl, e, **BJ); c.q(R, br, e, **BJ); c.d(L, "rst")
        c.c("ck" if k == 1 else "R%d" % (k - 1) if k < 5 else "L2", j, 3.9e-9 if k < 5 else 1 / (1 / 33e-9 + 1 / 3.9e-9))
    if twelve: c.c("R4", "x", 100e-9); c.r("x", "bl3", 22e3)
    c.r("V", "VR", 180.0); col = dict(H="L1", G="R1", F="L2", E="R2", D="L3", C="R3", B="L4", A="R4")
    for i, s in enumerate(DECODE):
        c.r("VR", "w%d" % i, 4.7e3)
        for q in s: c.d("w%d" % i, col[q])
    t, y = c.run(t0 + P * steps, h, ["w%d" % i for i in range(16)] + ["L5", "R4", "VR"], trap=False); return t - t0, y
def cmd_counter():
    import numpy as np
    for tw, n in ((False, 17), (True, 14)):
        t, y = counter(steps=n, twelve=tw); print("%s, step: rows that go high (us above 12 V); lamp" % ("twelve-step link closed" if tw else "sixteen steps"))
        for k in range(-1, n):
            m = (t >= k * 20e-3) & (t < (k + 1) * 20e-3 - 1e-5); w = [(i + 1, 4 * int((y[m, i] > 12).sum())) for i in range(16)]; print("  %2d: %s   L%d" % (k + 1, ", ".join("row %d (%s)" % (r, "stays" if u > 15000 or k < 0 else u) for r, u in w if u > 40), 1 if y[m, 16][-1] > 12 else 2))
        print("  row levels %.1f to %.1f V, row supply behind 180 ohm %.1f V" % (np.percentile(y[:, 0], 5), y[:, 0].max(), np.median(y[:, 18])))
SHOT = {"bass": (47e-9, 33e3, 1, .10e-6), "tom": (47e-9, 33e3, 1, .010e-6), "snare": (47e-9, 6.8e3, 0, .22e-6), "short": (.22e-6, 33e3, 2, 1e-6), "long": (.022e-6, 33e3, 2, 2.5e-6)}   # entry C, entry R, diodes, timing C
def oneshot(c, k, trig, vs=16.0):
    C, R, dio, ct = SHOT[k]; q = dict(BJ, bf=80.0) if dio == 2 else BJ; n = lambda s: k + s; c.v("S" + k, vs)
    for a, b, o in (("S" + k, n("c1"), 8.2e3), ("S" + k, n("b1"), 33e3), ("S" + k, n("c2"), 8.2e3), (n("c1"), n("b2"), 33e3), (n("b2"), "0", 15e3)): c.r(a, b, o)
    c.c(n("c2"), n("b1"), ct); c.c(n("b2"), "0", 1e-9); c.q(n("c1"), n("b1"), "0", **q); c.q(n("c2"), n("b2"), "0", **q); c.c(n("c1"), "0", 1e-10); c.c(n("c2"), "0", 1e-10); c.c(trig, n("t1"), C)
    if not dio: c.r(n("t1"), n("b2"), R); return
    c.r(n("t1"), n("t2"), R); ge(c, n("t2"), n("b2"))
    if dio == 2: ge(c, "0", n("t2"))
def rows(c, rs, P, line, period=16, width=None, hi=16.5, lo=3.5):
    for r in rs:
        c.v("e%d" % r, lambda t, r=r: lo if t < .02 else hi if r - 1 <= ((t - .02) / P) % period < r - 1 + (1 if width is None else width / P) else lo); c.r("e%d" % r, "w%d" % r, 4.7e3); c.c("w%d" % r, "p%d" % r, 68e-9); ge(c, "p%d" % r, line)
def tap(c, P, on, period, lo=2.8, hi=19.8): c.v("eT", lambda t: lo if t < .02 or int((t - .02) / P) % period not in on else hi); c.r("eT", "fT", 4e3)
def shots(name, c, P, n, kinds, bus, h=5e-6):
    t, y = c.run(.02 + n * P, h, [bus] + [k + "c2" for k in kinds], trap=False); t = t - .02; pk = [y[(t >= i * P + 1e-4) & (t < (i + 1) * P - 1e-4), 0].max() for i in range(n)]
    print("%s, %g ms a step: bus peak %.1f to %.1f V on its hits" % (name, 1e3 * P, min(p for p in pk if p > .7 * max(pk)), max(pk)))
    import numpy as np
    for i, k in enumerate(kinds):
        v = y[:, i + 1]; f = falls(t, v, 8.0); up = t[np.where((v[:-1] < 8) & (v[1:] >= 8))[0]]; w = [1e3 * (up[up > q][0] - q) for q in f if (up > q).any()]
        print("    %-6s fires on steps %s; one-shot %.2f to %.2f ms" % (k, " ".join(str(int(round(q / P)) + 1) for q in f if q < n * P - 1e-3), min(w), max(w)))
def cmd_trigger():
    for P in (126e-3, 34e-3):
        c = _C(); rows(c, [1, 9, 11], P, "M"); ge(c, "M", "B"); oneshot(c, "bass", "B"); shots("rows 1 9 11 to the bass drum", c, P, 17, ["bass"], "M")
        c = _C(); rows(c, range(1, 9), P, "M", 8); oneshot(c, "short", "M"); shots("a row on every step to the short cymbal", c, P, 16, ["short"], "M")
        c = _C(); tap(c, P, (0,), 2); ge(c, "fT", "g", 1e6); c.c("g", "M", 33e-9); oneshot(c, "short", "M"); shots("H through BA181 // 1M and 33 nF to the short cymbal", c, P, 16, ["short"], "M")
        c = _C(); tap(c, P, (2, 3), 4); c.c("fT", "M", 33e-9); ge(c, "M", "B"); oneshot(c, "snare", "B"); shots("E, 33 nF, to the snare", c, P, 16, ["snare"], "M")
    P = 60e-3; c = _C(); rows(c, [1, 9], P, "M")
    for i, k in enumerate(("bass", "tom", "snare")): ge(c, "M", "B%d" % i); oneshot(c, k, "B%d" % i)
    shots("one row, three instruments", c, P, 16, ["bass", "tom", "snare"], "M")
    c = _C(); rows(c, [9], P, "M", 16, 160e-6)
    for i, k in enumerate(("snare", "short")): ge(c, "M", "B%d" % i); oneshot(c, k, "B%d" % i)
    shots("row 9 for 160 us only (12-step count) to snare and short cymbal", c, P, 12, ["snare", "short"], "M")
def cmd_threshold():
    print("smallest step on the bus that fires the one-shot (hits are all or nothing), V")
    for k in SHOT:
        lo, hi = 0.0, 15.0
        while hi - lo > .1:
            m = (lo + hi) / 2; c = _C(); c.v("B", lambda t: 0.0 if t < .15 else m * min(1.0, (t - .15) / 30e-6)); oneshot(c, k, "B"); t, y = c.run(.17, 1e-5, [k + "c2"], trap=False)
            if y[t > .15, 0].min() < 4.0: hi = m
            else: lo = m
        print("  %-6s %.1f" % (k, hi))
def cmd_supply():
    import numpy as np
    def run(step, ripple):
        c = _C()
        c.v("raw", lambda t: min(1.0, t / .02) * (30.0 - (ripple * ((t * 100) % 1.0) if t > .25 else 0.0))); c.v("z", lambda t: 9.1 * min(1.0, t / .02)); c.r("z", "ez", 12.0)
        c.r("raw", "k", 10e3); c.q("raw", "k", "d", **BJ); c.q("raw", "d", "o", Is=1e-13, bf=60.0); c.r("d", "0", 33e3); c.q("k", "w", "ez", **BJ); c.r("o", "ez", 1e3); c.c("k", "0", 1e-10)
        c.r("o", "t", 1e3 + 755.0); c.r("t", "0", 1e3 + 245.0); c.r("t", "w", 1.0); c.c("o", "w", 25e-6); c.c("o", "0", 50e-6); c.r("o", "0", 24.0 / .17)
        c.v("il", lambda t: 0.0 if step and t > 1.5 else 24.0 * min(1.0, t / .02)); c.r("o", "il", 24.0 / max(step, 1e-3))
        t, y = c.run(1.6 if step else .6, 2e-5, ["o"], trap=False); return t, y[:, 0]
    t, y = run(0, .75); m = (t > .4) & (t < .49); print("24 V rail %.2f V; 0.75 V of 100 Hz ripple on the reservoir gives %.1f mV peak to peak" % (y[m].mean(), 1e3 * np.ptp(y[m])))
    t, y = run(.030, 0); a = y[t < 1.4999][-1]; b = y[t > 1.5]; print("30 mA more load: %.2f mV after 1 ms, %.2f mV after 90 ms" % (1e3 * (b[50] - a), 1e3 * (b[4500] - a)))

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        for n in ORDER: table(n, *play([n]))
        print("Polka and Tango as drawn, with the feedless line P left dead:")
        for n in ("Polka", "Tango"): table(n, *play([n], None))
        good = checks(); pairs(); sys.exit(0 if good else 1)
    elif a[0] == "json": write_json()
    elif a[0] == "press": table(" + ".join(a[1:]), *play(a[1:]))
    elif a[0] == "feed":
        for n in ("Polka", "Tango", "Paso Doble"): table(n, *play([n], a[1] if a[1] != "none" else None))
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); {"clock": cmd_clock, "counter": cmd_counter, "trigger": cmd_trigger, "threshold": cmd_threshold, "supply": cmd_supply}[a[0]]()
