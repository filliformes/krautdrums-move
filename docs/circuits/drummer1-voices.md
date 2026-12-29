# Elka Drummer One (1969): sound board and output

Source: the factory drawing of 2 March 1969, `DrummerOne_Schematics_1969.pdf`, 11 scanned pages. Pages 5 to 9: board DR3 (all drums). Page 9: board DR5 (output). Page 10: volume, supply.
Read part by part on enlarged tiles, then simulated whole (`tools/circuits/csim.c`, `drummer1_voices_sim.py`, `drummer1_cowbell_sim.py`). The module's code is `src/dsp/kd_stage.h` and
`src/dsp/kd_drummer1.h`; `tools/circuits/drummer1_check.py` compares the two. Rhythms and clock: `drummer1-logic.md`.
Tags: [read] on the drawing, [sim] from the simulation, [derived] calculated, [assumed] a data-sheet type value, [choice] ours, [unsure] open.

**Corrected on 2026-12-29 after an independent second reading** (`drummer1-independent.md`), all eight points built into the code:
the claves have **four** sections and sound at **2295 Hz** (half a section was lost between two scans; this page first said three and 1260 Hz); their second transistor runs on 11.1 V; the cow bell's oscillators are at 1178 and 293 Hz, the low one
3.4 dB softer; the bell's gate rests at 14.2 V through 47k and 33k; snare and cymbals share **17.0 V**; an open snare gate takes a quarter of the noise from the cymbals; the noise is clipped a second time between its two high-passes, which gives it
9 to 16 dB more body under 600 Hz. The tables below carry the corrected values.

## What the machine really is

The first version of KrautDrums said "bridged-T resonators". **The drawing shows none.** Every tuned drum is a one-transistor **phase-shift oscillator**: three capacitors and three resistors from collector back to base.
A 470 ohm trim pot in the emitter sets the gain just under the point where it would sing by itself. So:
- the **length** of a drum is that trim pot, nothing else. All six cross into oscillation inside the pot's range [sim]: that is how the technician found the setting;
- the pitch falls a little when the ring gets longer (bass 55.3 to 52.2 Hz) [sim];
- a loud hit starts sharp and glides down, because the transistor's mean gain is lower at large swings: snare 347 to 332 Hz, conga 99.5 to 97.9 Hz [sim]. No envelope makes that glide;
- snare and cymbals **do** have noise: one transistor in breakdown feeds all three;
- the cymbals have no tone at all: the 4074 and 3461 Hz of the first version are not on the drawing;
- the cow bell is two oscillators that never stop, 1178 and 293 Hz [sim], behind a gate;
- one output transistor with a gain of 75 mixes everything, and bends on a full kit.

## Tuned drums [read]

| | Bass | Conga | Tom 1 | Tom 2 | Claves | Snare tone |
|---|---|---|---|---|---|---|
| Supply resistor, reservoir | 2.2k, 250 µF | 5.6k, 250 µF | 5.6k, 250 µF | 5.6k, 250 µF | 3.9k, 500 µF | 680, 250 µF |
| Trigger in | 47 nF, 33k, diode | same | same | same | same | 47 nF, 6.8k |
| Monostable: loads, base, coupling | 8.2k, 33k, 0.10 µF | 0.10 µF | 10 nF | 10 nF | 10 nF | 0.22 µF |
| Monostable: base divider | 33k, 15k, 1 nF | same | same | same | same | same |
| Strike | 68 nF, 22k | 0.22 µF | 10 nF, 82k | 8.2 nF, 68k | 10 nF, 4.7k | 10 nF from the other collector |
| Strike diodes | one from ground, one SFD 182 in series | same | same | same | same | same |
| C collector to A | 0.22 µF | 0.15 µF | 68 nF | 0.10 µF | 10 nF | 33 nF |
| C A to B, C B to base | 0.22, 0.22 µF | 68 nF, 0.10 µF | 47 nF, 0.10 µF | 47, 27 nF | 6.8 nF; then 10 nF, 4.7k to ground, 10 nF | 15, 22 nF |
| R at A (strike node between them) | 3.3k + 470 | 3.3k + 2.2k | 330 + 2.2k | 330 + 2.2k | 1k + 2.2k | 3.3k + 6.8k |
| R at B | 5.6k | 5.6k | 5.6k | 6.8k | 4.7k | 6.8k |
| Base bias | 100k, 6.8k | 120k, 15k | 120k, 15k | 120k, 15k | 56k, 22k | 120k, 15k |
| Collector load | 3.3k | 3.3k | 1k | 1k | 3.9k | 3.3k |
| Trim pot 470 | in series | wiper to 100 µF | 100 µF | 100 µF | 10 µF, then 3.9k | 100 µF |
| Output | 0.22 µF | 0.22 µF, 100k | 33 nF, 100k | 0.22 µF, 100k | 120k, 33 nF into a second transistor (330k, 22k, 3.9k), 47 nF, 100k | 33 nF, 27k, 100k |
| Mixing resistor after the 50k pot | 82k | 470k | 220k | 220k | 8 M as it reads; 3 M in the code (doubt 4) | 150k |
| Pitch [sim] | 55 Hz | 97 Hz | 235 Hz | 290 Hz | 2295 Hz | 319 to 347 Hz |

## Noise drums [read]

Source: TJ 102, base to ground, emitter pulled up by 1 M: its base-emitter junction breaks down and hisses. 3.9 nF, first amplifier (120k, 8.2k, 4.7k), 3.9 nF, second (120k, 15k, 4.7k, 470), 3.9 nF, 3.3k, 10k trimmer.
Supply 1k, 250 µF. The three 3.9 nF capacitors and their loads make the noise rise from 2.4 kHz up [derived].

| | Snare | Short cymbal | Long cymbal |
|---|---|---|---|
| Trigger | with the tone | 0.22 µF, 33k, two diodes | 22 nF, 33k, two diodes |
| Monostable capacitor, time | 0.22 µF, 2.9 ms [sim] | 1 µF, 13 ms | 2.5 µF, 34 ms |
| Reservoir: emptied through, filled through | 470 and diode; 8.2k + 470 + 10k | 1k and diode; 8.2k + 1k + 180 | 470 and diode; 8.2k + 470 + 82k |
| Reservoir | 5 µF | 10 µF | 25 µF |
| Noise in | 330, 33 nF | 82k, 1 nF, 1 nF to the emitter | same |
| Bias | 100k, 33k to the emitter | 330k, 33k | 330k, 33k |
| Out | 8.2k, 1 nF, 47k into the snare's joint | 8.2k, 1 nF, 47k, **33 pF** into the pot | same |
| Mixing resistor | shared | 68k | 150k |

The gate transistor charges its own reservoir while it conducts, so the noise closes itself: the end is a curve down to silence, not an exponential. The 33 pF into 50k rises 6 dB per octave over the whole audible range.

## Cow bell [read]

- Oscillator 1: phase-shift, 3.9 nF, 3.9 nF, 0.10 µF, 10k, 10k, 27k / 4.7k, 10k load, 2.2k with 1 µF. 1178 Hz with the mixing network on it, ±9.6 V, second harmonic -16 dB [sim].
- Oscillator 2: multivibrator, 22k with 47 nF and 22k with 0.22 µF, 2.2k loads, 1k with 10 µF. 293 Hz once its supply has settled at 17.4 V, high for 79 % of the cycle, 10.8 V high, soft rise (2.2k x 47 nF) [sim].
- Mix: 10 µF, 100k, 100k trimmer, 100k, 10 µF; and 10 µF, 100k, 100k to ground, 100k.
- Gate: base 33k and 22k, emitter 33k from node X and 22k with 1 µF, half supply from 4.7k and 4.7k, collector 47k, 180 pF, 15k, 100k into the pot, mixing 220k.
- Trigger: 1k, 10 nF; 15k, 2.2k, 2.2k, 33k, 100k, 56k, 68 nF, 1 µF, 47k, two diodes. See doubt 1.

## Output DR5 [read]

1 µF in, 1 M bias, follower with 5.6k; 10 µF; 120k and 4.7k; 3.3k over **27 ohms**; 0.22 µF; 47k volume; 82k to the low output jack. Supply 1k, 250 µF.
Gain 75. Second harmonic -31 dB at 30 mV on the bus, -24 at 60, -16 at 120, hard limit near 10 V [sim]. A bass drum with its pot open gives about 45 mV.

## Verdict per part

| Parts | Verdict |
|---|---|
| All capacitors, resistors and the transistor of the six tone stages, supply resistor and reservoir, the claves' second transistor | **model**: `kd_build_tone`, `kd_build_claves2` |
| Strike capacitor, resistor, collector load, monostable coupling capacitor, strike diodes | **model**: `kd_strike`, `kd_clamp` |
| Monostable transistors, base dividers, 1 nF, trigger network | **lumped**: hold times and the charge left in the strike capacitor. The 3 ms wait before the strike is left out on purpose: it would only be latency |
| Gate transistors, reservoirs, diodes, bias, input and output capacitors | **model**: `kd_build_gate`, two sets of matrices (emptying, filling) |
| Noise transistor and two amplifiers | **lumped**: `kd_noise`: only the negative peaks pass the first amplifier, which rests saturated; high-pass, second clip, high-pass; trimmer = `noise_level` |
| Cow bell oscillator 1, gate, mix network | **model**; oscillator 2 **lumped**: its measured wave |
| Nine 50k pots, nine mixing resistors, input of the follower | **model**: `kd_drums_levels`, including the loading of one pot by the others |
| Follower | **none**: 2.1 mA against 0.05 mA of signal, distortion under -80 dB [derived] |
| Output transistor, its three capacitors, 27 ohms | **model**: `kd_build_out` |
| Volume pot, jacks, 82k | **none**: a level after the last transistor; the module's M.Volume |
| 250 µF reservoirs of the noise, cow bell and output sections | **none**: ripple under 25 mV on 14 V [sim] |
| 24 V regulator | **none** for the sound: see `drummer1-logic.md` |

## The module against the circuit [sim]

| | Circuit | C code |
|---|---|---|
| Bass, second and fourth cycle | 55.2 Hz 0.188 V, 55.1 Hz 0.111 V | 55.3 Hz 0.191 V, 55.2 Hz 0.121 V |
| Conga, first and fourth | 97.0 Hz 1.71 V, 98.1 Hz 1.05 V | 97.4 Hz 1.61 V, 97.8 Hz 1.01 V |
| Tom 1, second and eighth | 241.3 Hz 0.464 V, 238.1 Hz 0.242 V | 238.9 Hz 0.447 V, 235.8 Hz 0.223 V |
| Snare tone, 2nd and 8th cycle, on 19.8 V (before the supply was corrected) | 349.7 Hz 2.50 V, 342.7 Hz 1.76 V | 343.0 Hz 2.00 V, 339.2 Hz 1.60 V |
| Snare noise at 10, 40, 100, 200 ms | 2.68, 2.34, 0.59, 0.071 V | 3.06, 2.28, 0.56, 0.062 V |
| Long cymbal reservoir at 40, 150, 450 ms | 2.29, 7.33, 11.96 V | 2.73, 7.61, 12.00 V |
| Output gain, H2 at 60 and 120 mV | 71.9, -24.4 dB; 66.6, -16.9 dB | 73.2, -24.2 dB; 67.0, -16.4 dB |

## Open doubts

1. **The cow bell's trigger does not work as drawn.** The diode at the first transistor takes its base current, so the monostable has no rest state. A search of 11 300 altered circuits leaves one wiring that works: the first transistor's emitter to
   ground, with 0.68 µF instead of 0.068 at the second (or 56 ohms instead of 56k). The code follows that envelope within 3 dB (20 ms open, then a tail), and lets the drawn bias leak die away after the hit. A photo of the board would settle it.
2. Factory position of the trim pots: not on the drawing. Ring times are by ear [choice]: 75, 75, 85, 70, 9 and 30 ms time constant.
3. Gain of the TJ 102 (no data sheet found): 50. At 300 the long cymbal would swell instead of strike; from 30 to 100 it behaves, 3 to 6 dB apart in the tail [sim].
4. The cymbals' output capacitor is printed 0,033 nF; 33 nF would be 17 dB louder and darker. The claves' mixing resistor reads 8 M; 3 M is possible (+8.5 dB).
5. Breakdown voltage of the transistors (7.5 V assumed) sets the monostable times within about 20 %.
6. Level of the noise at its trimmer: 0.25 V [choice].

## What is ours, not Elka's

Bass 2, Tom 3, Conga 2, Claves 2, Snare 2, Mid cymbal and Cow Bell 2 are the same circuits with all capacitors scaled. Velocity scales the strike over 10 dB: the machine has one loudness.
All Decay moves the trim pot: 16 times the ring just below oscillation. Drift is a small change of all capacitors.
