# EMS Synthi A / VCS3 filter: the `Cutoff` and `Reso` knobs

Reference script: `tools/circuits/synthi_sim.py` (numpy, scipy; 5 minutes, or `--quick`). Numbers marked [sim] come from its netlist: the script prints the bias, the control law, the responses, the sines and the oscillation;
the solver, aliasing and stability figures and the oscillation thresholds came from extra runs that are not kept.
Tags: [read] on the page, [derived] computed here, [sim] simulated, [claimed] a maker's or author's statement, [assumed] chosen by us, [unsure] open.

**In one paragraph.** Four equal capacitors between two strings of diodes, 24 dB per octave in the end but 15 to 18 dB in the first two octaves. The first capacitor is **not** halved. The two strings carry
40 % and 60 % of the current, so the filter makes **second harmonic** first, at any resonance; a voltage pencilled on the drawing confirms it. Bass is never distorted by the ladder: it passes clean until the
output transistor stops at -4.9 V and +8.6 V. A 100 µF capacitor in the feedback re-centres the ladder in some tens of ms, which is a slow bias movement on loud sounds. With Response at 0 the real filter
already has some of the feedback it needs to sing, 10 to 30 % depending on its JFET; we take 20 %, KrautDrums' default `Reso` of 0.20. The recipe is a four-state solver with a closed-form step, delay-free, checked against a simulation of the whole board:
10 transistors, 14 diodes and the JFET.

## 1. Sources and revision

| Document | Page (of the PDF) | What |
|---|---|---|
| EMS service manual, Synthi A / VCS3 / DK / KS, `reference/ems-synthi-aks-service-manual-481665.pdf` | **49** | filter board B with values and **pencilled DC voltages** (at 250 Hz, Avo on the 25 V range). The drawing followed |
| same | 24, 73 | the same circuit, two other prints. Differences: C37 is 80 µF on p. 73 and on the layout, C54 is called C31X |
| same | 64 | component layout of board B: every value below was read there a second time, no contradiction except C37 |
| same | 50 | filter alignment: oscillation level, range, noise |
| same | 38, 39 | specifications |
| same | 36, 49, 57 | transistor types: "all 2N5172 now BC169C" |
| `samplesynth-move/docs/filter-research.md` (house, MIT) | - | earlier VCS3 model after Fontana and Civolani 2008, Zambon and Fontana 2011. Those two papers could not be opened today (site timed out). `ladders-modulation-arp.md` holds nothing on the VCS3 |

Revision: the later production of the same drawing (BC169C transistors, R288 fitted). All three prints show **four** 0.1 µF capacitors. A "three-pole early VCS3" is not in this manual.

## 2. Facts

| Fact | Value | Tag |
|---|---|---|
| Ladder | per side D16-D13, one diode between capacitors, then D12-D10, three in series, to Q23's emitter at 7.5 V | [read] |
| Capacitors C33-C36 | 0.1 µF each, all equal, across the two sides | [read] twice |
| Slope one octave steps above the ring frequency | 15.0, 18.0, 21.5 dB per octave, then 24. The sheet says "18 dB/octave" (p. 38) | [sim] |
| Denominator, s in units of w0 = I/(4 n Vt C) | s^4 + 6.333 s^3 + 11.667 s^2 + 6 s + 1/3; poles -0.063, -0.734, -2.09, -3.44 | [derived] |
| Oscillation | loop gain 29.47 (k = 9.822), at 0.9733 w0; with the 40/60 bias 0.955 to 0.966 w0 | [derived], [sim] |
| Diodes 1N4148 | Is 2.52 nA, n 1.752. The pencilled 7.5 to 4.75 V over 7 diodes at 15 µA is 0.393 V each: the same law gives 0.393 | [derived] |
| Bias imbalance | Q22 and Q25 bases 11 to 12 mV apart, because Q30 needs only 0.61 mA in R99 for an output near 0 V while its pair has 2.04 mA. Collectors: 4.96 / 4.82 V simulated, **4.75 / 4.6 V pencilled** | [sim], [read] |
| Input | R84 8.2k and R85 2.2k: 0.1966 of the voltage at PB24 reaches Q22 | [derived] |
| Input pair | current = tanh(v / 51.7 mV) | [derived] |
| Amplifier Q27-Q31 | 74.5 from the ladder to Q31's emitter | [sim] |
| Feedback | R88 22k, R87 100k, C37 100 µF, Q26 as a resistor to ground: b = 0.82 Rf/(Rf + 18.0k) | [derived] |
| Q26 | 2N5163 selected for 2.5 to 3.5 V pinch-off (p. 49). Maker's limits are far wider: up to 8 V, up to 500 ohm | [read], [claimed] |
| Response control | gate from 0 to -4.5 V. Rf = 337/(1 - 1.5 Response/10): 337, 480, 843, 1350, 1930 ohm at 0, 2, 4, 5, 5.5, then open | [derived], with 3.0 V and 337 ohm [assumed]: a first estimate from "only above 5" gave 375 ohm (share 0.22); 337 was then chosen so that Response 0 is Reso 0.20 |
| Oscillation starts | Rf 1840 to 1990 ohm (100 Hz to 10 kHz): Response 5.4. The manual: "only above 5" | [sim], [read] |
| Feedback beyond that | up to 10 times the threshold, output still 1.9 Vpp | [sim] |
| Level of the oscillation, Response full | 1.87 Vpp simulated, "about 1.5 V p.p" in the manual | [sim], [read] |
| What limits it | the input pair: beyond the threshold it switches the whole tail current, and the ladder turns that square wave into a near sine (H2 -21, H3 -38 dB) | [sim] |
| Pitch while singing | under the small-signal ring: 40 cents at 1.1 times the threshold, 65 to 80 at 1.5 times, 120 at full | [sim] |
| Frequency control | 0.202 V per octave at PB30, more negative = higher. The manual: 0.2 | [sim], [read] |
| Range | dial 0: 12 Hz (R288 sets this floor), 5: 261 Hz, 9: 11.6 kHz, 10: 29 kHz. The manual: "roughly 10 Hz to 12 kHz" (p. 50), "5 Hz to 10 kHz" (p. 38) | [sim], [read] |
| Ceiling with a control voltage added | 45 kHz, set by R86 1.5k (5.5 mA) | [sim] |
| Control smoothing | C31 10 µF with R74-R77: 8.8 ms. The module's knob smoothing is 10 ms | [derived] |
| Output limits | -4.86 V (Q31 stops conducting, R102 cannot pull further), +8.55 V (Q30, Q31 saturate), from the rest point | [sim] |
| Levels around it | oscillators 2 to 3 Vpp, noise 3 Vpp, line input 1.8 Vpp | [read] p. 38 |
| Noise at the output | under 5 mVpp allowed; 65 µV rms computed with the filter open, -97 dBFS in our units | [read], [derived] |

**Bass loss.** The passband is A/(1 + loop): there is no compensation in the machine, as in any ladder. From Response 0 (share 0.20) to the threshold the bass falls 12.9 dB; today's code loses 9 dB from Reso 0.20 to 1.
**In the module the bass is given back** since 2026-12-30 [choice]: the input rises by (1 + 25.8 r) / 6.1 above Reso 0.20. Measured: within 0.2 dB at 60 Hz from Cutoff 1000 up, 0.6 dB at 300, also while the knob moves.
Before the input pair and not after the filter: both hold the bass, but at Reso 1 the singing then comes out 4 to 7 dB up instead of 17 to 19, because the ladder limits it by itself.

**The ladder and the input pair cancel in the bass.** The pair is a tanh, the three top diodes are its inverse. Well under the cutoff the ladder is a plain gain of 5.26, whatever the level. The distortion
lives where the capacitors take the current: around and above the ring frequency.

## 3. Inventory

Verdicts: **model** (section 5), **lumped** (inside a constant), **none** with the number.

| Part | Job | Verdict |
|---|---|---|
| R84 8k2, R85 2k2 | input divider | lumped in XG (0.1966) |
| C32 16 µF, R82 150k, R83 27k | input coupling and bias | none: high-pass at 0.4 Hz, -0.002 dB at 20 Hz |
| Q22, Q25 | input pair | model: tanh t0. Base current: model, coefficient `sc` (4 to 7 % at 10 kHz, 15 to 22 % at 40 kHz) |
| Q24, R86 1k5 | tail current | lumped in g; ceiling 45 kHz |
| R288 1M | stops latch-up | none above 100 Hz: 1.2 µA, a 10 Hz floor |
| D13-D16, D20-D23 | rungs | model: tanh t1, t2, t3; D16 and D23 in series with a current source: none |
| D10-D12, D17-D19 | load of the ladder | model: tanh t4 of a third of the voltage |
| C33-C36 0.1 µF | the four poles | model: y0..y3 |
| Q23, R79 4k7, R80 1k, R81 8k2 | 7.5 V supply of the ladder | none: common to both sides |
| Q27, Q28, R92-R95, R93X 10k | first differential stage | lumped in the gain 74.5. Base current 0.4 µA: 8 % of the ladder current at 100 Hz, the response there moves by 0.7 dB; nothing above 300 Hz |
| Q29, Q30, R96-R99, R97 470 | second stage | lumped in 74.5; its imbalance: model, EB; its upper limit: model, clip |
| Q31, R101 470, R102 2k7 | output follower | model: clip, lower limit |
| R88 22k, R87 100k | feedback | lumped in k |
| C37 100 µF | keeps full feedback at DC | **model**: state w. Without it the loud-signal bias is wrong by 1 V |
| Q26 2N5163 | resonance control | model: k, plus its curvature cg, cx |
| R91 1k8, R100 68k, C38 47 nF, R89, R90 220k | feed 2.6 % of the output to the gate, to straighten Q26 | model: cg with its 31 Hz high-pass (state gl). It over-corrects: H2 -40 dB instead of -64 at full level |
| C39 16 µF, VR1 5k log | output coupling, level | model: 2.0 Hz high-pass; level: output gain |
| VR3, R75 82k, R74 47k, PR6, R76 10k, R77 1k, Q20, Q21, R78 1k8 | frequency summer and antilog | lumped in the cutoff law |
| C54 10 nF | steadies Q20 and Q21 | none: control path only, 9 kHz |
| C31 10 µF | control smoothing | none: the knob smoothing does it (10 against 8.8 ms) |
| VR2 | Response | lumped in the share law |
| C40, +12 / -9 V regulators (p. 40-42) | supply | none: the board draws a constant 17 mA, regulated |
| Capacitances and series resistance of the diodes (4 pF, 0.57 ohm) | - | none: 3 % on the ring frequency at 40 kHz, 0.1 % at 1 kHz |
| Leak of the common signal through the ladder | - | none: floor 83 dB under the passband |
| Temperature | - | none: 10 to 20 cents per degree, a panel control |
| Rest of board B (envelope shaper, ring modulator, input amplifiers), boards A, C, keyboards, sequencer | other modules | out of scope |

## 4. Stage map

| Stage | Gain | Corner | Where it bends |
|---|---|---|---|
| R84/R85 | 0.1966 | 0.4 Hz | - |
| Q22/Q25 minus feedback | tanh | - | 52 mV, that is 0.26 V at PB24 with no feedback |
| Ladder | 5.26 at DC | the cutoff | each rung at 91 mV, the load at 272 mV |
| Q27-Q31 | 74.5 | none under 500 kHz | -4.86 and +8.55 V |
| Whole filter, Response 0 | 10.9 (20.75 dB) | high-pass 2.0 Hz and 4 Hz | asymmetric clip from 0.45 V at PB24 |

**Level: 1.0 in the module = 0.35 V peak at PB24** (0.7 Vpp, an oscillator turned to a quarter of its 3 Vpp). At the default knobs a signal of 1.0 gives 3.8 V at Q31: clean, 2 dB under the clip. Tutti above 1.25 clip on the
lower half first, as the machine does with an oscillator at full level.

## 5. Recipe

One channel. **In today's chain everything before the phaser is mono (`att_l = att_r = mix`): run the filter once and copy it**, unless an earlier stage becomes stereo.

States, all zero at rest: `y[4]` (capacitors, as the distance from rest), `w`, `gl`, `dc`, and 4 x 3 resampler cells of two values. Storing the distance from rest matters in float32: with absolute
values a 100 Hz cutoff loses its small signals.

### 5.1 Per block

```
F  = fc                       (Cutoff in Hz, fc <= 8000)       ring frequency
     8000 * 5^((fc-8000)/7000)                (fc > 8000)      15000 -> 40000 Hz
r  = max(0.1975, 0.9875 * Reso)                                share of the oscillation threshold
k  = 9.8218 * r
b  = k / 107;  Rf = 18033 * b / (1 - b)                        ohms of Q26
x  = pi * F / 88200;   g = min(tan(x), 1.105 * x) / 0.9337     (tan only for F < 43000)
sc = 1 / (1 + 2.26e-9 * F * (1630 + 18033 Rf / (18033 + Rf)))
Rq = clamp(Rf, 337, 2600);  q = 6.75 * 18033/(18033+Rq) * Rq/1011
cg = 0.0258 * q;   cx = 0.41 * Rq/(Rq+18033) * q
wc = 1 / (44100 * (18033 + Rf) * 100e-6);   kd = 107 - k
Go = 0.994 ;  for Reso < 0.2: Go = 0.994 * (1 + 17.8 * Reso) / 4.56      (corrected by measurement: holds the loudness; the first law, 1.774 / (1 + 3.87 * Reso), did not)
```

Constants from parts: 9.8218 = threshold of section 2; 107 = 74.5 x 1.752 x 0.82; 0.9337 = 0.97333 x (1 - 0.202^2); 2.26e-9 = 1.17e-7 A/Hz / (2 x 500 x 2 Vt); 6.75 V = 74.5 x 2 n Vt, the output volts per unit of y;
1011 = 3 V x 337 ohm. `1.105 x` instead of `tan` above 15 kHz keeps the default response within 0.1 dB up to 16 kHz; with the usual tan it would be 1 to 3 dB off.

### 5.2 Per sample

```
e = 1 + cg*gl;   K = k*e;   C2 = (cx - cg)/e
u = in * 1.3303 - w                                            0.35 V * 0.1966 / 51.7 mV
a = A(u);  b = B(u)                                            2x up: two all-pass chains
v1 = core(a);  v2 = core(b)
o = 0.5 * (B'(v1) + A'(v2))                                    2x down
w  += wc * (kd*v2 - w)                                         C37
gl += 0.004388 * (v2 - gl)                                     C38, 30.8 Hz
dc += 2.835e-4 * (o - dc)                                      C39, 1.99 Hz
out = Go * (o - dc)
```

All-pass cell: `y = c*(x - y1) + x1`. A: 0.0628249251, 0.4243985502, 0.7818857566. B: 0.2238163974, 0.6165594354, 0.9274844554 (house set, 78 dB, flat to 20 kHz). Each of the four chains has its own cells.

### 5.3 core(X): one step of 1/88200 s

`T(v)` = tanh and slope from one division: v clamped to ±3, `q = 1/(3+v²)`, `t = v(27+v²)q/9`, `d = ((9-v²)q/3)²`. Use the same T everywhere: the bass cancellation of section 2 then stays exact.
`S(v)` = the output clip and its slope: limits -0.73 and +1.27, quadratic knees of half-width 0.10 and 0.06. EB = -0.205.

```
m = y                                    (4 values: the mid-step guess)
repeat at most 2 times:
  (v,dv) = S(m3)
  (t0,d0) = T(EB + sc*(X - K*v*(1 + C2*v)))
  (t1,d1) = T(EB + m0-m1)   (t2,d2) = T(EB + m1-m2)   (t3,d3) = T(EB + m2-m3)   (t4,d4) = T(EB + m3/3)
  r1..r4 = y - m + g*(t0-t1, t1-t2, t2-t3, t3-t4)
  a1 = g d1;  a2 = g d2;  a3 = g d3;  af = g d0 sc K dv (1 + 2 C2 v)
  q4 = 1/(1 + a3 + g d4/3);        p4 = a3 q4;  b4 = r4 q4
  q3 = 1/(1 + a2 + a3(1-p4));      p3 = a2 q3;  b3 = (r3 + a3 b4) q3
  q2 = 1/(1 + a1 + a2(1-p3));      p2 = a1 q2;  b2 = (r2 + a2 b3) q2
  c3 = p3 b2 + b3;  c4 = p4 c3 + b4
  x1 = (r1 + a1 b2 - af c4) / (1 + a1(1-p2) + af p4 p3 p2)
  x2 = p2 x1 + b2;  x3 = p3 x2 + b3;  x4 = p4 x3 + b4;   m += x
  stop if |x1| + |x4| < 0.01
y = 2m - y;   return S(m3)
```

- Order: midpoint rule (the same as trapezoidal on a linear circuit), Newton from the last state, tridiagonal elimination with the feedback as a corner term. No unit delay.
- **Never singular**: the p are between 0 and 1, a and af are never negative, so the four denominators are at least 1. The states are bounded because T reaches exactly ±1. 3840 blocks of 32 samples with random F 20 Hz to 40 kHz, r 0 to 1.3,
  level up to 20: largest state 8.4, no overflow [sim]. Keep a cheap guard: if `!(|y0| < 100)`, clear the states.
- One step against two: with one step only, the error on drum-like material is -41 to -65 dB with the filter open and -37 to -40 dB at 8 kHz, Reso 0.9. With the stop rule: -67 dB or better (-78 to -107 in most cases), 1.2 to 1.6 steps on average.
- 2x against 1x: 4187 Hz at level 1.5, F 4000, Reso 0.6: folded products -40 dB at 1x, -97 dB at 2x. At level 3 into the clip with the filter open: -30 and -42 dB.
- **Cost**: 160 operations per step, 9 of them divisions. Per sample: about 460 on average, 715 at worst, for one mono run, so 230 per channel. This is above the 150 aimed at for a colour stage. SampleSynth's VCS3 engine, same shape
  with one step, measured 71 µs per block on the Move; expect 80 to 90 µs on average and 140 at worst, 3 to 5 % of a core [derived]. t1 to t4 fit one NEON vector (one `vdivq` instead of four divisions).

### 5.4 The two knobs

**Cutoff** is the ring frequency, as on the EMS dial (set with the filter singing). At low resonance the -3 dB point is at **0.66 of it**; today's code puts it near 0.9. So a saved set with Cutoff under 8000 gets
darker by about half an octave. *For the author to choose:* the true dial, or `F = fc * (1.4 - 0.4 r)`, which keeps today's brightness at low Reso and today's pitch at high Reso.

**Cutoff at its maximum (15000, the default).** The real knob ends between 12 and 29 kHz, and a control voltage pushes the board to 45 kHz. Taking 15000 as "opened by a control voltage", F = 40 kHz, gives a filter that does what the open machine does
and stays close to the saved sets: against today's default the difference is under 0.7 dB up to 8 kHz and under 0.9 dB up to 16 kHz (today's has a small rise of 1.3 dB at 10 to 12 kHz that comes from its unit delay). Do not bypass
the filter at maximum: its clip and its second harmonic (-40 dB at level 1.0) belong to the sound.

**Reso.** Response at 0 is taken as r = 0.1975, today's Reso 0.20 (section 7, point 1). Below 0.20 the machine has nothing left; the recipe holds the filter there and only keeps today's level law. Up to 1.0 the share is today's (0.9875 at the end), so no saved set starts
to whistle. *For the author to choose:* let the last 5 % run to r = 1.3. It then sings, about 1.3 Vpp, -20 dBFS peak.

**Level.** Go keeps today's bass level at the default (-4.9 dB). It then falls 12.9 dB to the end of the knob, 4 dB more than today. (Without the compensation of section 2.)

## 6. Acceptance numbers for the C code

Made by the circuit simulation. In module units: input 1.0 = full scale, output of `filter()` before anything else. Small signals: level 0.05, dB of gain. Tolerance ±0.5 dB; ±1.3 dB within a quarter octave of the resonance and for Cutoff 100 and 300; ±3 dB under -40 dB (the 2x bilinear rule).

| Cutoff | Reso | 50 | 200 | 500 | 1000 | 2000 | 4000 | 6000 | 8000 | 10000 | 12000 | 16000 Hz |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 15000 | 0.20 | -5.0 | -4.9 | -4.9 | -4.9 | -4.9 | -4.8 | -4.7 | -4.6 | -4.5 | -4.5 | -4.9 |
| 15000 | 0.50 | -12.0 | -12.0 | -12.0 | -12.0 | -11.9 | -11.8 | -11.7 | -11.4 | -11.1 | -10.6 | -9.5 |
| 12000 | 0.20 | -4.8 | -4.8 | -4.8 | -4.8 | -4.7 | -4.4 | -4.1 | -4.3 | -5.4 | -7.4 | -12.1 |
| 8000 | 0.20 | -4.8 | -4.7 | -4.7 | -4.5 | -4.1 | -4.9 | -10.4 | -16.0 | -20.6 | -24.5 | -31.0 |
| 4000 | 0.20 | -4.7 | -4.7 | -4.5 | -4.0 | -4.8 | -15.8 | -24.4 | -30.9 | -36.3 | -41.0 | -48.9 |
| 4000 | 0.80 | -15.8 | -15.7 | -15.6 | -15.1 | -12.8 | -5.4 | -22.4 | -30.3 | -36.1 | -41.0 | -49.0 |
| 1000 | 0.20 | -4.6 | -4.1 | -4.6 | -15.8 | -30.9 | -48.9 | -61.2 | under -70 | under -70 | under -70 | under -70 |
| 1000 | 0.80 | -15.7 | -15.3 | -12.8 | -5.0 | -30.2 | -49.0 | -61.2 | under -70 | under -70 | under -70 | under -70 |
| 300 | 0.50 | -11.4 | -4.2 | -26.1 | -43.9 | -64.8 | under -70 | under -70 | under -70 | under -70 | under -70 | under -70 |
| 100 | 0.20 | -4.3 | -31.1 | -55.8 | under -70 | under -70 | under -70 | under -70 | under -70 | under -70 | under -70 | under -70 |

Sines, window 14 to 24 ms after the start. Gain in dB, harmonics in dB under the fundamental. Tolerance: gain ±0.4, H2 and H3 ±2 dB where they are above -50 (lines marked * ±4), ±5 below; bias ±0.01. The line at Reso 0.96, level 0.1 sits on the resonance: gain ±1.2.
Bias, highest and lowest are taken before the 2 Hz high-pass (`Go * o`), because that is where the ladder's slow movement shows.

| Cutoff | Reso | Tone | Level | Gain | H2 | H3 | Bias | Highest | Lowest |
|---|---|---|---|---|---|---|---|---|---|
| 15000 | 0.20 | 1000 Hz | 0.1 | -5.0 | -61 | under -90 | -0.000 | 0.056 | -0.056 |
| 15000 | 0.20 | 1000 Hz | 0.5 | -5.0 | -46 | -74 | 0.000 | 0.283 | -0.280 |
| 15000 | 0.20 | 1000 Hz | 1.0 | -5.0 | -40 | -61 | 0.001 | 0.568 | -0.555 |
| 15000 | 0.20 | 1000 Hz | 1.5 | -5.2 | -28 | -32 | 0.012 | 0.857 | -0.722 |
| 15000 | 0.20 | 1000 Hz | 2.0 | -6.1 | -17 | -22 | 0.054 | 1.137 | -0.720 |
| 15000 | 0.20 | 5000 Hz * | 1.0 | -4.9 | -36 | -41 | 0.007 | 0.577 | -0.567 |
| 1000 | 0.20 | 1000 Hz | 0.1 | -15.9 | -43 | -76 | 0.000 | 0.016 | -0.016 |
| 1000 | 0.20 | 1000 Hz | 1.0 | -20.2 | -26 | -44 | 0.056 | 0.158 | -0.050 |
| 1000 | 0.20 | 1000 Hz | 2.0 | -24.7 | -24 | -39 | 0.144 | 0.269 | 0.012 |
| 1000 | 0.20 | 100 Hz * | 1.0 | -4.6 | -35 | -43 | -0.009 | 0.582 | -0.598 |
| 1000 | 0.96 | 1000 Hz | 0.1 | -4.2 | -30 | -54 | 0.004 | 0.066 | -0.059 |
| 1000 | 0.96 | 1000 Hz | 1.0 | -19.1 | -24 | -42 | 0.040 | 0.149 | -0.075 |
| 4000 | 0.61 | 1000 Hz | 1.0 | -12.7 | -35 | -37 | 0.001 | 0.233 | -0.239 |
| 4000 | 0.61 | 4000 Hz | 1.0 | -19.4 | -25 | -43 | 0.041 | 0.147 | -0.071 |

| Other | Value | Tolerance |
|---|---|---|
| High-pass at the default knobs (Cutoff 15000, Reso 0.20), 20 / 10 / 5 / 2 Hz against 100 Hz | -0.2 / -0.9 / -2.9 / -10.3 dB | 0.3 dB |
| Clip at the default knobs, 100 Hz sine of level 3 | about -0.72 and +1.26 before the 2 Hz high-pass | 0.03 |
| r forced to 1.5, F 261, a click at the input | sings at 249.5 Hz (circuit), 253.8 (recipe); 0.22 peak to peak | 40 cents, 0.02 |
| r forced to 1.5, F 8000 | 7695 Hz (circuit), 7846 (recipe); 0.21 peak to peak | 40 cents, 0.02 |
| Reso 1.0, Cutoff 1000, silence after a click of 20 samples at 1.0 | under -80 dBFS after 1 s: it rings, it does not sing | - |

## 7. What is uncertain

1. **Q26** (pinch-off 3.0 V, 337 ohm): moves the minimum resonance (share 0.10 to 0.30) and the point where the Response dial sings (4.7 to 6). Not the sound at a given share.
2. **Top of the dial**: 29 kHz computed, 10 to 12 kHz in the manual. The dial's own resistance or the loss in the transistors at 4 mA may explain it. Only the claim "15000 = 40 kHz" depends on it, and that is a choice.
3. **BC169C gain 500** [assumed]; the C group is sold as 420 to 800 [claimed]. At the default knobs `sc` then lies between 0.83 and 0.90 instead of 0.85: under 0.4 dB in the treble.
4. Diode exponent 1.752 here, 1.836 in Zambon and Fontana: output level +5 %, nothing else.
5. The 40/60 imbalance follows from 5 % resistors R92-R99: a real unit may be at 35/65 or 45/55, H2 ±3 dB (an estimate, not simulated).
6. The recipe's H2 is up to 4 dB low for tones a decade under the cutoff at full level (-39 against -35 dB).
7. Patch-pin resistors and the source impedance of the EMS oscillators are not on the filter drawing; they only move the volts that 1.0 stands for.

## 8. What the present code does wrong

1. Four equal, separate one-poles: -12 dB at the cutoff and 24 dB per octave at once. The machine's rungs load each other: a long shoulder, 15 dB in the first octave.
2. The feedback is one sample late, so the code needs a cap on Reso above 12.5 kHz: at the default Cutoff everything above Reso 0.6 is the same setting.
3. Its two tanh are symmetric and act on every frequency. The machine is clean in the bass and makes mostly even harmonics near the cutoff.
4. No bias movement, no asymmetric clip, no high-pass.
5. The comment promises asymmetric conduction and a prewarped `g`; neither is in the code.

## 9. Extra controls worth a menu entry

- **Filter Drive** (the oscillator level pots of the machine): input up, output down by the same amount. Most of the EMS sound is an input at 3 Vpp, 12 dB above our 1.0.
- **Sing** on/off: the end of Reso reaches r = 1.3.
