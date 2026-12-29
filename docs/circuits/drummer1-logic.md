# Elka Drummer One (1969): clock, counter, rhythm matrix, switches, supply (boards DR1, DR2, AL.C)

What this page gives: the 16 rhythms as the machine's own wiring plays them, and what the logic does to time, level and combinations of buttons.
Companions: `tools/circuits/drummer1-logic_sim.py` (all raw connections as lists, rebuilds everything), `tools/circuits/drummer1_rhythms.json` (the patterns).
The sound board DR3 is another page. Tags: [read] on the drawing, [derived] calculated, [sim] simulated, [claimed] said by others, [unsure].

## 1. Sources

- Elka schematic diagram for Drummer One, dated 2-3-1969, 11 scanned pages. DR1 + DR2: pages 2, 3, 4 (one long drawing). Entries of DR3: pages 4 to 8. Supply AL.C: pages 9 to 11. Page 11 also has the general notes:
  resistors 10 %, transistors BC 108 b, diodes 1 to 64 SFD 182, the others 1N 54 A, unless marked.
- The rhythm names above the switches are typed on the scan by a later hand, not drawn by Elka [claimed]. They run in the reverse order of the front panel (R & Blues at the left, Waltz at the right). The wiring agrees with every name that can be tested:
  the only two rhythms with a 12-step count are Slow Rock and Waltz, Rumba has the 3-2 son clave, Bossa Nova the bossa clave, Cha-Cha the "4 and 1".
- Owners' remarks on open pages: matrixsynth.com, 2 Dec 2023 (one pattern only uses the conga and one only the cow bell: the netlist says the same); 17 Dec 2021 and 22 Jan 2023 (two units side by side: **some patterns differ from one unit to the other**,
  boards differ, a trimmer in the supply changes the pitch and brightness of all sounds); 26 Nov 2015 (all rhythms can be mixed). No page with step data was found, and no recording was analysed.

**How it was read.** Decode and rhythm diodes: template matching on the scans (64 + 115 + 40 diodes found on the grid, scores 0.72 to 0.95, everything else on the grid under 0.50), then checked one by one by eye on overlays: no difference.
Lines that appear on two pages (M12, M13, M14 and three solo lines) agree. Switch wiring: followed by eye on enlarged tiles, then every wire was checked for ink along its whole path, every dot and every filled contact was found by a disc detector
and had to lie on one net (one dot, seen on pages 2 and 3, sits where M10 and H run 11 scan pixels apart; enlarged, it is on M10), and every long stroke in the area had to belong to a net. Nothing was left over, except the hole described in section 5.

## 2. Facts

| Fact | Value | Source | Tag |
|---|---|---|---|
| Clock | two-transistor multivibrator: collectors 2.7k, base resistors 8.2k + 8.2k from a common 100k rheostat ("speed control"), 2 x 2.5 uF 16 V, on +24 V | p. 2 | [read] |
| Step length | 125 ms at 100k, 90 at 50k, 58 at 25k, 34 at 10k, 11 at 0 | script `clock` | [sim] |
| Counter | five bistables (4.7k, 18k // 22 nF, 4.7k to a common point, 180 ohm in the emitters), driven through 3.9 nF, change on the **fall** of the previous right-hand collector | p. 2, 3 | [read] [sim] |
| Decoder | 16 rows, each pulled up by 4.7k, 64 diodes 1D to 64D to the collectors of bistables 1 to 4. Row 1 (top) = count 0 = step 1, row 16 = step 16, in order | p. 2 | [read] [sim] |
| Row level | 3.4 V low, 16.5 V high: the 180 ohm resistor that feeds the 4.7k loses 7.5 V, 41 mA | script `counter` | [sim] |
| Rhythm matrix | each row through 68 nF, 115 diodes on 31 lines that go to the switches, 40 more on 8 lines to terminals for an external "solo rhythmer" | p. 2 to 4 | [read] |
| Direct lines | collectors H, F, E, D through 33 nF: eighths, beats, off-beats, half bars | p. 2 | [read] |
| Twelve-step link | right collector of bistable 4, 100 nF, a contact of Waltz or Slow Rock, 22k, left base of bistable 3 | p. 2 to 4 | [read] |
| Bistable 5 | driven from the left collector of bistable 2 (33 nF + 3.9 nF); feeds **only the two lamps** | p. 2, 3 | [read] |
| Reset | a switch to ground pulls the left collectors of all five bistables low through diodes | p. 2, 3 | [read] |
| Switches | 2 columns of 2 changeovers per button, 2 x 3 on Mambo, Samba, Rumba, Cha-Cha, Beguine. Upper (rest) contacts are never wired: a button only **adds** connections | p. 2 to 4 | [read] |
| Velocity | none: every instrument starts from a one-shot that fires or does not | p. 5 to 8 | [read] [sim] |

## 3. Lines and buses

Step order proof: the rows are the counts 0 to 15 in binary, bistable 1 lowest; the simulation of the five bistables steps down the rows 1, 2, 3 ... 16, 1; and Rumba's claves read 1 4 7 11 13 in that order.

| Line | Steps (rows) with a diode | Goes to |
|---|---|---|
| M1 | 1 9 11 | R & Blues (bass) |
| M2 | 5 8 9 11 14 16 | R & Blues (snare) |
| M3 | 1 7 9 | Shake (bass) |
| M4 | 5 11 | Shake (claves), Shake (snare) |
| M5 | 1 15 | Slow Rock (bass) |
| M6 | 7 | Slow Rock (sr), Cha-Cha (tom2) |
| M7 | 1 3 4 5 7 9 15 | Slow Rock (short) |
| M8 | 4 12 | Rock (snare) |
| M9 | 1 4 5 9 12 13 | Bossa-Nova (bass) |
| M10 | all 16 | Bossa-Nova (short), Rumba (short) |
| M11 | 1 4 7 11 14 | Bossa-Nova (claves) |
| M12 | 1 5 11 | Mambo (claves) |
| M13 | 7 9 | Mambo (tom1) |
| M14 | 13 15 | Mambo (tom2), Samba (tom1) |
| M15 | 1 9 13 | Samba (claves), Beguine (bass), Tango (long) |
| M16 | 1 5 9 | Samba (tom2) |
| M17 | 1 4 7 11 13 | Rumba (claves) |
| M18 | 1 4 7 9 12 15 | Rumba (conga) |
| M19 | 7 15 | Rumba (tom1) |
| M20 | 6 8 14 16 | Rumba (tom2) |
| M21 | 1 9 13 15 | Cha-Cha (tom1) |
| M22 | 3 7 11 13 | Beguine (claves) |
| M23 | 1 13 | Beguine (tom1) |
| M24 | 4 5 9 11 15 | Beguine (tom2) |
| M25 | 4 | Beguine (short) |
| M26 | 5 13 16 | Slow (short), Swing (short) |
| M27 | 5 13 | Swing (snare), Polka (claves) |
| M28 | 3 4 7 8 11 12 15 | Paso Doble (snare) |
| M29 | 15 | Tango (snare), Tango (bass) |
| M30 | 5 9 | Waltz (wz) |
| M31 | 1 | Waltz (long), Waltz (bass) |

Direct lines (positive pulse when the collector rises, negative when it falls):

| Line | From | Pulses at steps | Goes to |
|---|---|---|---|
| H | bistable 1, left, BA 181 // 1M, 33 nF | 1 3 5 7 9 11 13 15 | short cymbal of R & Blues, Shake, Rock, Mambo, Samba, Cha-Cha, Beguine; two more diode // 1M pairs keep Cha-Cha and Beguine apart |
| F | bistable 2, left, 33 nF, diode | 1 5 9 13 | bass of Rock, Swing, Paso Doble; Paso Doble snare through a diode |
| E | bistable 2, right, 33 nF, **no diode** | rises 3 7 11 15, **falls 1 5 9 13** | snare of Polka, of Rock (diode); cow bell of Cha-Cha, which uses the **falls** |
| D | bistable 3, left, 33 nF, diode | 1 9 | bass of Mambo and Samba (diode); second diode, then bass of Cha-Cha and Slow, long cymbal of Slow and Swing |

Names in brackets are the buses below; "sr" and "wz" are the points in front of the two pairs of diodes described next.

Loose diodes: Slow Rock's snare contact feeds the claves and snare buses through one diode each; Waltz's line M30 feeds the short cymbal and snare buses the same way.

| Bus (page 4, right edge) | Entry of DR3 | Voice, pot |
|---|---|---|
| bass | diode, 47 nF, 33k, diode | voice 1, "Bass-drum" |
| conga | 47 nF, 33k, diode | voice 2, "Conga" |
| tom 1 / tom 2 | 47 nF, 33k, diode | voices 3 / 4 |
| claves | diode, 47 nF, 33k, diode | voice 5 |
| snare | diode, 47 nF, 6.8k | voice 6, "Snare-drum" |
| short cymbal | no diode, 0.22 uF, 33k, clamp diode, diode | voice 7 |
| long cymbal | diode, 22 nF, 33k, clamp diode, diode | voice 8 |
| cow bell | diode **turned round**, 1k, 10 nF into the emitter of the first transistor | gate of the cow bell |

**For the cow bell model: its trigger is negative.** The series diode on page 4 is drawn the other way from its four neighbours, so only the falls of E pass: 13 V downwards on the line [sim], then 1k + 10 nF, on steps 1 5 9 13.
The choice of line confirms it: F already rises on those steps, so E was taken because this gate wants a fall, and E is the one direct line without a diode at its source [read] [derived].
Pages 5 to 8: the trigger node goes to the emitter of the gate's first transistor and, through a diode, to its base. How the gate answers a negative pulse belongs to the DR3 page.

## 4. The sixteen rhythms

One character per step, groups of four. All hits are equal. "Confidence" is about this drawing; section 1 says that real units differ.

**Waltz**, 12 steps. Three beats of four steps. Confidence 0.97.

```
Bass         x... .... ....
Snare        .... x... x...
Short cymbal .... x... x...
Long cymbal  x... .... ....
```

**Tango**, 16 steps. Bass and snare need line P (section 5). Confidence: long cymbal 0.97, bass and snare 0.7. With P on D: `x... .... x... ..x.`

```
Bass         x... x... x... x.x.
Snare        x... x... x... x.x.
Long cymbal  x... .... x... x...
```

**Polka**, 16 steps. Bass and long cymbal need line P (section 5). Confidence: snare and claves 0.97, bass 0.65, long cymbal 0.6. With P on D: `x... .... x... ....`

```
Bass         x... x... x... x...
Claves       .... x... .... x...
Snare        ..x. ..x. ..x. ..x.
Long cymbal  x... x... x... x...
```

**Paso Doble**, 16 steps. Confidence 0.97. Line P also has a diode into this snare line; with either feed it changes nothing.

```
Bass         x... x... x... x...
Snare        x.xx x.xx x.xx x.x.
```

**Swing**, 16 steps. Confidence 0.97.

```
Bass         x... x... x... x...
Snare        .... x... .... x...
Short cymbal .... x... .... x..x
Long cymbal  x... .... x... ....
```

**Slow**, 16 steps. Confidence 0.97.

```
Bass         x... .... x... ....
Short cymbal .... x... .... x..x
Long cymbal  x... .... x... ....
```

**Beguine**, 16 steps. Confidence 0.97.

```
Bass         x... .... x... x...
Tom 1        x... .... .... x...
Tom 2        ...x x... x.x. ..x.
Claves       ..x. ..x. ..x. x...
Short cymbal x.xx x.x. x.x. x.x.
```

**Cha-Cha**, 16 steps. Confidence 0.97. The only rhythm with the cow bell. Tom 1 on 13, 15, 1 is the "4 and 1".

```
Bass         x... .... x... ....
Tom 1        x... .... x... x.x.
Tom 2        .... ..x. .... ....
Short cymbal x.x. x.x. x.x. x.x.
Cow bell     x... x... x... x...
```

**Rumba**, 16 steps. Confidence 0.97. The only rhythm with the conga. No bass drum.

```
Conga        x..x ..x. x..x ..x.
Tom 1        .... ..x. .... ..x.
Tom 2        .... .x.x .... .x.x
Claves       x..x ..x. ..x. x...
Short cymbal xxxx xxxx xxxx xxxx
```

**Samba**, 16 steps. Confidence 0.97.

```
Bass         x... .... x... ....
Tom 1        .... .... .... x.x.
Tom 2        x... x... x... ....
Claves       x... .... x... x...
Short cymbal x.x. x.x. x.x. x.x.
```

**Mambo**, 16 steps. Confidence 0.97.

```
Bass         x... .... x... ....
Tom 1        .... ..x. x... ....
Tom 2        .... .... .... x.x.
Claves       x... x... ..x. ....
Short cymbal x.x. x.x. x.x. x.x.
```

**Bossa-Nova**, 16 steps. Confidence 0.97; 0.7 for the silence of tom 2: its middle contact is wired to the tom 2 bus, its lower contact is drawn open.

```
Bass         x..x x... x..x x...
Claves       x..x ..x. ..x. .x..
Short cymbal xxxx xxxx xxxx xxxx
```

**Rock**, 16 steps. Confidence 0.97. Counted at two steps a beat this is bass on 1 and 3, snare on 2 and 4 with an extra snare on "2 and".

```
Bass         x... x... x... x...
Snare        ..xx ..x. ..xx ..x.
Short cymbal x.x. x.x. x.x. x.x.
```

**Slow Rock**, 12 steps. Two beats of six steps (12/8). Confidence 0.95.

```
Bass         x... .... ..x.
Claves       .... ..x. ....
Snare        .... ..x. ....
Short cymbal x.xx x.x. x.x.
```

**Shake**, 16 steps. Confidence 0.97. The claves double the snare.

```
Bass         x... ..x. x... ....
Claves       .... x... ..x. ....
Snare        .... x... ..x. ....
Short cymbal x.x. x.x. x.x. x.x.
```

**R & Blues**, 16 steps. Confidence 0.97.

```
Bass         x... .... x.x. ....
Snare        .... x..x x.x. .x.x
Short cymbal x.x. x.x. x.x. x.x.
```

## 5. The hole in the drawing: Polka and Tango

The contacts for Polka's bass drum and long cymbal are joined (call it line P). From P one diode goes **to** Paso Doble's snare line and one **to** Tango's line M29. Both point away from P, no matrix line, no flip-flop line and no dot reaches it. As drawn, Polka has no bass
and Tango's bass and snare play step 15 only. That cannot be what the machine does, so a connection is missing on the paper.

| Feed of P | Polka | Tango | For | Against |
|---|---|---|---|---|
| **F, beats 1 5 9 13** (used here, about 70 %) | bass and long cymbal on every beat, snare on every off-beat | bass and snare 1 5 9 13 15 | the standard polka and the standard "1 2 3 4 and" tango; M29 holds only the 15, so the four beats must come from P | F already has its own diode to Paso Doble's line, so a second one would be useless; a long cymbal on every beat |
| D, half bars 1 9 (about 25 %) | bass and long cymbal 1 9, claves 5 13 between them, snare off-beats | bass and snare 1 9 15 | Slow and Swing feed the long cymbal from D; the claves on 5 13 would then fill the gaps | Tango stays silent for two beats; the diode to Paso Doble is useless here too |
| something else (about 5 %) | | | one unit with other wiring | nothing on the drawing points to it |

What decides: any recording of Polka or Tango. Count the bass drum hits: four a bar is F, two is D.

## 6. The twelve-step count (Waltz, Slow Rock)

When bistable 4 turns over at step 9 its right collector rises. Through 100 nF and 22k this rise switches bistable 3 back. The counter jumps from row 9 to row 13 [sim]: **row 9 is high for 160 us, then row 13 stays high for the rest of the step**.
The count is rows 1 to 8, (9 then 13), 14, 15, 16. So step 9 plays the diodes of row 9 **and** of row 13, step 10 plays row 14, 11 plays 15, 12 plays 16; rows 10, 11, 12 are never reached. 160 us is enough to fire the one-shots (8 V on the bus for a
threshold of 3 V) [sim]. The designers put their diodes accordingly: Waltz uses 1 5 9, Slow Rock 1 3 4 5 7 9 and 15.

## 7. Several buttons at once

Contacts only add wires, so the rhythms add up. Three things happen that a plain "or" does not give [derived, script]:

1. **With Waltz or Slow Rock pressed the whole machine counts twelve.** A 16-step rhythm pressed with them loses rows 10, 11, 12 and plays 9 and 13 together. There is no 12 against 16.
2. **Shared lines tie buses together.** A line that serves two instruments joins their buses, and then each gets the other's hits. Shake (claves with snare), Polka, Slow and Waltz (bass with long cymbal), Tango (bass with snare) do this to whatever is
   pressed with them: Slow + Rock puts the long cymbal on every beat, Waltz + Rock on 1 5 9, Rock + Shake doubles the whole snare line on the claves, Samba + Mambo mixes their tom 1 and tom 2 lines on M14. 46 of the 120 pairs have such extra hits; the script lists them (without the cases where a rhythm only repeats its own hit).
3. Never a cancellation: nothing is lost, and hits stay equal. Eight instruments on one row still leave more than 4 V on the bus for a threshold of 3 V [derived].

## 8. Clock and tempo

One step = one full period (bistable 1 changes only on the fall of one collector). **The symmetry of the clock therefore does not matter: there is no swing**, whatever the two capacitors are [derived].

Formula, within 10 % of the simulation: Vn = 0.65 + 23.35 * 8.2k / (8.2k + Rp); T = 2 * C * (8.2k + 8.2k // Rp) * ln((Vn + 7.5) / (Vn - 0.6)). The 7.5 V is the emitter-base breakdown of the BC 108 b, which cuts the 24 V negative swing short.
It is an assumption: 5 V is guaranteed, 7 to 9 is usual.

| Rhythm | Steps per beat | Slowest, as drawn | Slowest, capacitors + 50 % | Half travel (50k) |
|---|---|---|---|---|
| all 16-step rhythms and Waltz | 4 | 120 BPM | 79 BPM | 168 BPM |
| Slow Rock | 6 (dotted beat) | 80 BPM | 53 BPM | 112 BPM |
| Rock, if counted with the snare on 2 and 4 | 2 | 240 BPM | 158 BPM | 335 BPM |

The module gives every rhythm 4 steps per beat and Slow Rock 6, also when they play together: Slow Rock then has its own count, so that both fit the host's bar. The machine has one counter for all, so there Slow Rock shortens the others to 12 steps and shares their wires. [choice]

Electrolytics of 1969 were sold with tolerances like -10 / +50 %, so real machines should be slower than the nominal 120. The fast end (11 ms a step) is far beyond music. With breakdown at 6 or 9 V: 137 or 108 BPM. With the supply trimmed from 22 to 26 V: 114 to 125 BPM.

## 9. Start, stop, lamps

- **Reset closed** = stop: row 16 is held, the clock keeps running, nothing sounds. The moment it closes, row 16 rises: rhythms with a diode there give one stray hit (R & Blues snare, Tom 2 of Rumba, short cymbal of Bossa Nova, Rumba, Slow and Swing), and
  Rock and Polka give a stray snare if E was low [derived].
- **Reset opened** = start: the first hit is step 1, at the next fall of the free-running clock, so 0 to one step late.
- **Lamps** L1, L2 (6 V 0.3 W, emitter followers, 330 ohm, 54 mA, one always lit): they change on steps 3 7 11 15, not on the beat, because bistable 5 follows the fall of F. In Waltz and Slow Rock three changes per count, so the lamps swap roles every bar [sim].
  They show the tempo, they do not act on the sound.

## 10. Trigger pulses at DR3

| Source | Peak on the bus | Shape |
|---|---|---|
| a row, one instrument | 13.8 V (15.3 after a hit two steps before at 34 ms a step) | rise under 5 us, then a fall over 1 to 2 ms as 68 nF and the entry capacitor share the charge |
| a row, three instruments | 8.4 V | same |
| row 9 in the 12-step count | 8.0 V | 160 us |
| F, D | 15 V | 33 nF source |
| E | 10.9 V up, 13 V down | no diode |
| H | 14.3 V at 126 ms a step, 11.5 at 34, 7.2 at 12 | the 1M across the BA 181 recharges the 33 nF between eighths |

Thresholds of the one-shots: bass 2.8, toms 2.9, snare 1.1, short cymbal 2.9, long cymbal 3.1 V [sim]. So all hits fire and all are equal, simulated at 126 and 34 ms a step (119 and 440 BPM). Only at the useless fast end does one get lost: at 12 ms a step the short cymbal's one-shot, 19 ms long, swallows every second hit. The 1M // diode pairs do **not** make weaker hits: they only refill capacitors. The one trace of the trigger that
remains is the length of the bass one-shot, 1.93 to 2.20 ms with the size of the trigger [sim]. The row capacitors have no resistor to ground: they recover through the reverse leakage of the 1N 54 A diodes (about 7 uA at 10 V assumed).

## 11. Supply (AL.C)

Bridge PG 120, 2000 uF, series 2N 4922 driven by a BC 108 b, error amplifier BC 108 b against a 9.1 V zener TZ 109, divider 1k + 1k trimmer + 1k with 25 uF across the upper half, 50 uF at the output. Trimmer range about 15 to 29 V in theory [derived].
Load of DR1 + DR2 about 130 mA (rows 41, lamps 54, bistables 27, clock 9), nearly constant. Output resistance 14 milliohm: 30 mA more load moves the rail by 0.2 mV at once and 0.4 mV later. 0.75 V of ripple on the reservoir leaves 7 mV at 100 Hz [sim].
**The 24 V does not droop when many instruments fire.** Local droops can only come from the series resistors of DR3 (680 ohm and up).

## 12. Inventory

The drawing numbers only the diodes 1D to 64D; other parts are counted by group.

| Parts | Job | Verdict |
|---|---|---|
| 100k speed control, 2 x 8.2k, 2 x 2.7k, 2 x 2.5 uF, 2 BC 108 b | clock | model: step length (section 8) |
| 4 bistables: 8 BC 108 b, 8 x 4.7k, 8 x 18k, 8 x 22 nF, 12 x 4.7k, 4 x 180 ohm, 4 x 3.9 nF | count | model: a counter. The rows rise 40 to 52 us after the clock's fall [sim], against a threshold of 2 ms: no delay to model |
| 5th bistable, 33 nF, 2 lamp drivers, 2 x 5.6k, 2 x 330 ohm, L1, L2 | lamps | none: 54 mA steady, 0.4 mV on the rail |
| 5 reset diodes, reset switch | start, stop | model: section 9 |
| 100 nF, 22k | twelve-step link | model: section 6 |
| 64 SFD 182, 16 x 4.7k, 180 ohm 1/2 W | decoder | model: row = step |
| 16 x 68 nF, 115 diodes | rhythm matrix | model: the JSON file |
| 40 diodes, 8 terminals | solo rhythmer (external) | none: no switch touches them. Bar halves and quarters, one line 3 4 5 7 11, one line 1 2 3 4 5 7, one line 1 |
| 4 x 33 nF, 2 diodes, BA 181, 3 x 1M, 2 diodes | direct lines H F E D | model: in the JSON file |
| 13 loose diodes at the switches (two of them are the 1M pairs just counted) | keep lines apart | model: only for button combinations |
| 16 push buttons, 62 wired changeovers | rhythm choice | model |
| 5 series diodes at the DR3 entries | polarity of the trigger | model: cow bell negative, others positive |
| AL.C: 2N 4922, 2 BC 108 b, TZ 109, 6 resistors, trimmer, 3 capacitors, bridge, transformer 009 | 24 V | none: 0.4 mV droop, 7 mV hum before each voice's own filter |

## 13. Recipe for the module

State: `step` (0 to 15), `twelve` (0 or 1), `running`. No audio-rate work: cost is one table lookup per step.

1. Pattern: 9 masks of 16 bits per rhythm, bit k = **row** k + 1 (for Waltz and Slow Rock convert the JSON back with step 11 = row 15 and so on, or keep them as 12 steps when they play alone). All hits use one velocity.
2. `twelve` = Waltz or Slow Rock is pressed. Row list: 0..15, or 0 1 2 3 4 5 6 7 {8, 12} 13 14 15.
3. At each step: for every pressed rhythm, trigger the instruments whose mask has the row (or one of the two rows of step 9).
   A direct line that rises at row 9 (F, D, H) counts as a diode on row 9; the falls and rises of E in the 12-step count are 1 5 9 and 3 7 11.
4. Optional, "real wiring" of button combinations: run `play()` of the script's method once when the buttons change (39 lines and taps, 13 diodes, 9 buses: a flood fill on a graph of about 50 nodes) and store 9 masks. Outside the audio callback, or in it: under 5000 simple operations, only on a button change.
5. Step length: from the host, or the clock of section 8 as a "speed" knob. Steps per beat: 4; 6 for Slow Rock alone.
6. Start: first step at once. The real 0 to 1 step of delay is a flaw nobody will want.
7. Density stays a module feature: at 1.0 it must let **every** hit through, also with several rhythms.

Level: 1.0 = one fired one-shot. There is nothing between 0 and 1.

What the real machine does that the module's knobs cannot reach: the wiring of point 4. Worth a menu entry: "Combine: Clean / Wired", because the tied buses are what makes stacked rhythms on this machine sound busier than their sum.

## 14. Acceptance numbers

| # | Test | Value | Tolerance |
|---|---|---|---|
| 1 | each of the 16 rhythms alone, 2 cycles, list of (step, instrument) | equal to the JSON file | exact |
| 2 | total hits per cycle, all rhythms | 264 | exact |
| 3 | cycle length | 12 steps for Waltz and Slow Rock, 16 for the others | exact |
| 4 | Waltz + Rock | 12 steps; bass 1 5 9; snare 3 4 5 7 9 11; short cymbal 1 3 5 7 9 11 | exact |
| 5 | Waltz + Rumba, claves | 1 4 7 9 (rows 1 4 7 13; row 11 is skipped) | exact |
| 6 | wired mode, Slow + Rock, long cymbal | 1 5 9 13 | exact |
| 7 | wired mode, Rock + Shake, claves | 3 4 5 7 11 12 15 | exact |
| 8 | wired mode, Samba + Mambo, tom 1 | 1 5 7 9 13 15 | exact |
| 9 | level of any hit against any other hit of the same instrument, voice at rest | 0 dB | 0.1 dB |
| 10 | density 1.0, four rhythms pressed, 100 cycles | no hit missing | exact |
| 11 | distance between steps at a fixed tempo | constant, no swing | 1 sample |
| 12 | "speed" law if used: 100k, 50k, 25k, 10k | 125, 90, 58, 34 ms per step | 10 % |
| 13 | Slow Rock alone at 80 BPM (dotted beat) | 125 ms per step | 1 sample |
| 14 | start | step 1 sounds first | exact |

## 15. What is uncertain

1. Feed of line P: Polka bass and long cymbal, Tango bass and snare (section 5). 70 / 25 / 5 %.
2. Bossa Nova's tom 2 contact: wired in the middle, open below. Silent as drawn; 30 % that a wire was forgotten, and no line is left over that could tell which steps.
3. Units differ. This is the drawing of 2 March 1969; another unit may carry other patterns. Size unknown.
4. Slowest tempo: 79 to 137 BPM between the assumptions on capacitors and breakdown. The letter in "100 KA" (law of the control) is not explained on the drawing.
5. Rhythm names come from the typed labels. Certain for Waltz, Rumba, Bossa Nova, Cha-Cha; strong for Slow Rock, Rock, Tango, Polka, Paso Doble; not testable from the wiring for Samba against Mambo, Slow against Swing, Shake against R & Blues.
6. Leakage of the germanium diodes: values assumed. It only matters above 400 BPM.

## 16. What the current code does wrong

1. The patterns are invented: of the machine's 264 hits the module plays 133, misses 131, and adds 149 that the machine does not have. Of its 60 lines that carry hits, 10 are the same as the machine's.
2. Velocities 50 to 110: the machine has one level.
3. Waltz or Slow Rock with a 16-step rhythm runs 12 against 16; the machine puts everything on twelve steps.
4. Density divides by the square root of the number of rhythms, so stacked rhythms lose hits at random even at 1.0. The machine never drops one.
5. Conga in six rhythms and cow bell in two (one each on the machine); the long cymbal, which carries the downbeat of Waltz, Tango, Polka, Slow and Swing, plays in two rhythms; Slow Rock runs at four steps a beat instead of six.
