# Elka Drummer One: independent reading of the sound board

29 December 2026. A second reader took boards DR3 and DR5 from the scans alone, then read `kd_stage.h` and `kd_drummer1.h`, then `drummer1-voices.md`. This page holds only what the first reading
missed or got wrong, with the calculation. Simulations: `csim.c`, own netlists, backward Euler, steps of 1 to 5 µs. Transistors as in the first reading (gain 300, breakdown 7 to 7.5 V) unless said.
Line numbers: `src/dsp/kd_drummer1.h`.

## 1. Claves: four RC sections, not three

The two labels on pages 8 and 9 belong to two different capacitors.

- The strip lost between the scans is about 25 px (2 mm). The 47k of the cow bell gives it: its left edge is the last column of page 8, its right edge is at column 4 of page 9, and a resistor body is 27 px wide.
- Page 8, left to right: dot A (1k + 2.2k), capacitor **6,8 nF**, dot B with **4,7k** at x = 2525, a wire going on to the right, and the start of a new label, "0,", at x = 2534.
- Page 9: the end of that label, "10µF", a capacitor, a dot with **4,7k** at x = 71, a capacitor **0,010 µF**, the base dot (56k, 22k).
- With the 25 px gap the dots stand at 114, 121 and 116 px from each other, and "0," + "10µF" makes "0,010µF" at its normal width of 100 px.
- If both pages showed the same capacitor, the collector capacitor drawn right above it on page 9 would also be on page 8. The wire there is unbroken.

Network: collector, 10 nF, A (1k + 2.2k), 6.8 nF, B (4.7k), 10 nF, B2 (4.7k), 10 nF, base.

| | three sections (code) | four sections (drawing) |
|---|---|---|
| Pitch at a 9 ms ring | 1260 Hz | **2294 Hz** (+1038 cents) |
| Pitch for a gain of 150, 450 | 1363, 1222 Hz | 2429, 2245 Hz |
| Trim for 9, 18, 36, 72, 144 ms (stage 2 on the rail) | | .85254, .85604, .85779, .85866, .85910 |

The other five tone stages give the code's own pitches in this reading (97.1, 234.6, 289.6, 318.8 Hz, and 1260 Hz for the three-section claves).

## 2. Claves, second transistor: its supply

Line 118 feeds it from a fixed 13.0 V. That is the rail without this transistor's own current. It hangs on the same 3.9k: the rail settles at **11.1 V**, and because its bias is a stiff
330k / 22k divider its current falls from 2.3 mA to 0.9 mA (collector 4.2 V in the code, 7.7 V in the circuit).

Whole voice, four sections, at the pot, from the peak in 5 ms steps, dB re 1 V:

| ms | 0 | 5 | 10 | 15 | 20 | 25 | 30 |
|---|---|---|---|---|---|---|---|
| own 13 V | 5.3 | -5.6 | -12.6 | -19.5 | -25.8 | -32.7 | -39.0 |
| shared rail | 4.2 | -9.0 | -15.9 | -23.7 | -30.9 | -38.5 | -45.9 |

The body is 3.4 dB lower at 5 ms and 6.9 dB lower at 30 ms; -40 dB comes at 23.1 ms instead of 26.6. The clipping turns over: +1.00 / -1.62 V instead of +1.83 / -1.34 V.

## 3. Cow bell, low oscillator: 293 Hz, not 272, and 10.8 V, not 16

`drummer1_cowbell_sim.py osc2` measures from 0.20 to 0.23 s after power-up. The 1k and 250 µF rail is then at 12.0 V; it settles at 17.4 V. Same netlist, same breakdown (7.5 V):

| settled for | rail | pitch | high |
|---|---|---|---|
| 0.2 s | 12.04 V | 271.6 Hz | 77 % |
| 0.6 s | 16.79 V | 289.8 Hz | 78 % |
| 1.2 s | 17.36 V | **293.4 Hz** | 79 % |

At 12 V the bases hardly reach breakdown; at 17.4 V they do, and the period shortens. Breakdown 6, 7, 8 V, none: 314, 299, 287, 275 Hz. So +134 cents at 7.5 V, never under +21 cents.
The collector swings from 6.55 to 17.34 V, 10.8 V. Line 255 swings from 0 to 16 V: **3.4 dB too loud** against the high oscillator.

## 4. Cow bell, high oscillator: 1178 Hz, not 1149

Line 135 leaves out the mixing network on the collector (10 µF, 100k, 100k trimmer, about 185k across the 10k). With it: 1178.3 Hz, without it: 1149.4 Hz. **+43 cents**.

## 5. Cow bell gate: 47k missing in the rest bias

Line 146 ties the emitter to 24 V through 33k. On the drawing it is 47k + 33k, with the 1 µF and the diode at the joint: node X rests at 18.2 V, not 24 V.
Emitter at rest: 16.6 V in the code, **14.15 V** on the drawing, with the base at 14.4 V. The machine's gate rests just at cut-off, the code's 2.5 V beyond it.
So the code's bell stops dead: flat for 35 ms, then -40 dB at 39 ms. With the drawn bias the same recovery ends as a tail (section 9).

## 6. One supply for snare and cymbals: 17.0 V

680 ohms and 250 µF feed three monostables (three times 6.57k), the snare tone stage (2.4 mA) and three gates. Operating point: **17.0 V**.
The code uses 19.8 V for the snare tone (one monostable, line 107) and 18.56 V for the gates (line 126; "about 8 mA", which leaves out the tone stage).

- Snare tone: strike node 3.99 V against 3.42 V, second cycle 2.03 against 1.74 V. The code is **1.3 dB too loud**.
- Short cymbal: -10, -20, -30 dB at 54, 68, 79 ms with 18.56 V, at **49, 63, 71 ms** with the real rail.
- Snare noise: the code is 0.6 dB louder, same length within 1 ms.

## 7. The snare pulls the noise away from the cymbals

All three gates hang on one noise line, whose source is 4.7k + 3.3k under a 10k trimmer, about 4.4k. While the snare's gate conducts, its base puts 330 ohms, 33 nF and a saturated junction on it.
The code gives every gate its own copy of the noise (line 286). Level of a cymbal hit together with the snare, against the same cymbal alone:

| noise on the line, in band | short, 13 to 30 ms | 30 to 50 | 50 to 80 | long, 13 to 30 ms | 50 to 80 |
|---|---|---|---|---|---|
| 150 mV | -4.2 dB | -3.0 | -3.5 | -3.9 dB | -1.3 |
| 285 mV | -2.5 | -2.0 | -2.7 | -2.4 | -0.9 |
| 550 mV | -1.3 | -1.1 | -1.7 | -0.8 | -0.3 |

The code's own noise is 350 mV. Factor for the noise fed to the cymbals while the snare gate is open: about 0.75, back to 1 as the snare's reservoir fills.

## 8. Noise source: the first amplifier is saturated at rest

120k and 8.2k from 15.5 V give 107 µA into the base; the 4.7k needs 11 µA. Collector at rest: **0.08 V**. The stage ignores the source until its negative peaks take away about 95 µA.
Then its output jumps toward the rail, and the second amplifier (gain about 10, collector at 5.8 V, 4 V above its emitter) clips again, **after** the first two high-passes. Clipping there puts low frequencies back.
The code clips once, gently, before both high-passes. Density against the 2.4 to 4.8 kHz band, dB:

| | 300 to 600 | 600 to 1200 | 1200 to 2400 | 9600 to 18000 |
|---|---|---|---|---|
| code | -25 | -14 | -5 | +3 |
| circuit, source 30 mV to 1 V behind 1k | -9 to -14 | -4 to -9 | 0 to -4 | -6 to +5 |
| circuit, 100 mV to 1 V behind 10k | -10 to -16 | -5 to -10 | -1 to -4 | -7 to +3 |

So the machine's hiss has 9 to 16 dB more below 600 Hz and 5 to 10 dB more from 600 to 1200 Hz. A source below the threshold (30 mV behind 10k) gives almost nothing: the circuit needs a loud junction.
The level of the junction is unknown, hence the ranges. The sign and rough size do not depend on it.

## 9. Cow bell trigger

**As drawn it cannot work, and nothing is hidden in the seam.** Both edges of the 47k are visible, so a second resistor or a capacitor in that column would show too. Node X joins the 47k, the diode, the 1 µF and the 33k.
The fault is the diode from the base of Q1 to its emitter, in parallel with the base junction: it takes the base current, Q1 is almost off at rest (emitter 3.5 to 4.2 V, collector 23 V), and the monostable has no stable state to leave.
Falling edge, 13 V: node X dips to 11 V and is back in 0.1 ms. Output with both oscillators running: 0 dB above the rest level.

**The search.** Trigger, monostable and gate were simulated with every terminal moved to every other node, for both edges; then with every such move combined with every value multiplied by 1/1000, 1/10, 10 or 1000
(11 300 circuits); then with every pair of value errors. Condition: silent at rest, more than 60 µA in the gate after 0.5 ms, closed again before 95 ms.
Circuits of the paired searches that the solver could not finish were skipped, not counted. A 10 µF trigger capacitor passes for trivial reasons and is left out (the pulse itself is then the envelope).

- One change alone: only **Q1's emitter to ground** turns the monostable over. The 2.2k then belongs to the trigger node, with the diode and the 56k: the usual circuit, a negative pulse through a diode into the base of the transistor that rests on.
  With all values as printed the bell is weak: 8 to 10 dB above the rest level, over in 50 ms.
- That change plus one value gives a bell, in two ways: **0.68 µF** instead of 0.068 µF at Q2's emitter, or **56 ohms** instead of 56k. They sound the same within 2 dB. No other wiring passes except a few with a ten times larger trigger capacitor, closed in 9 ms.

Q1's emitter to ground and 0.68 µF, both oscillators running, rms at the pot in 5 ms windows, dBV:

| ms | 0 | 5 | 10 | 15 | 20 | 25 | 30 | 40 | 50 | 60 | 75 | 95 | rest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| this reading | -35 | -34 | -32 | -32 | -32 | -36 | -39 | -41 | -44 | -45 | -48 | -50 | -53 |
| code | -74 | -34 | -34 | -33 | -36 | -34 | -36 | -74 | -83 | -82 | -81 | -83 | -82 |

Unchanged for 10, 13 and 15 V of trigger, for germanium and silicon diodes, and for a second hit after 200 ms. At rest the oscillators leak through the gate 21 dB under the hit: that is the drawn bias.
What this proves: one wiring makes the drawn parts work as a negative-triggered monostable. What it does not prove: that Elka's board is wired so, or which of the two values is misprinted. A photo of the board would.

## 10. Checked and right

- All values of bass, conga, tom 1, tom 2 and snare tone, their trim pot wiring, bypass capacitors, supplies (except section 6), strike networks and diodes, output capacitors and resistors.
- Strike delay 2.6 ms, monostable times 2.8, 12.8 and 31.9 ms with a 7 V breakdown (calculated; code 2.8, 12, 31).
- Snare joint: 0.822 x 0.333 = 0.274 at 319 Hz (code 0.274), noise arm 0.116 (code 0.117). Above 2 kHz the code's tone arm is up to 2.7 dB too bright, where the tone has little left.
- Gates: input networks, bias, reservoirs, diode paths. The two high-passes of the noise: 2.41 and 2.27 kHz (code 2.4 and 2.3).
- Mixing resistors, loading of the pots, follower, output transistor with 27 ohms, its supply.
- Cow bell mixing network and output filter (180 pF, 15k, 100k).

## 11. Open

- Cymbal output capacitor: printed "0,033 nF" three times, taken as 33 pF. Everywhere else the drafter writes "0,033" with µF, and small values in pF (180 pF, 3900 pF). With 33 nF both cymbals would be 17 dB louder and much darker.
  The 68k mixing resistor, the smallest of all, speaks for a weak source, so for 33 pF. Undecided.
- Claves mixing resistor: read as 8 M; 3 M is possible (+8.5 dB).
