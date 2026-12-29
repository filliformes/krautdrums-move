# MXR Phase 90: the `Phaser` knob

Reference script: `tools/circuits/phase90_sim.py` (numpy, 2 to 3 minutes). Numbers marked [sim] are printed by it, except those marked scratch (extra runs, not kept).
Tags: [read] on a drawing or in a paper, [derived] computed here, [sim] simulated, [claimed] an author's statement, [assumed] chosen by us, [unsure] open.

**In one paragraph.** Four all-pass stages, each a 47 nF capacitor against a JFET used as a variable resistor. The gate voltage moves the break frequency in a straight line in hertz, so the notches move with the shape of the
LFO: two exponential arcs, close to a triangle, never a sine and never at rest. The JFETs are not linear: at guitar level they add 3 % of second harmonic, more when the notches are low. Dry and wet are added in phase and
there is one knob, Speed. Unmatched JFETs, blamed for many bad units, move the notches by under 2 %.

## 1. Sources and revision

| Document | What was used |
|---|---|
| Giampiccolo et al., DAFx24 (on disk, p. 3-6) | the **1974 "script" version**: stage and mixer values, a measured JFET law, its LFO test signal |
| Eichas et al., DAFx-14 (on disk, p. 3-5) | the full diagram (Fig. 4, no values), a **measured unit**: notch path at minimum and maximum speed (Fig. 7, 8), spectrum at 1 V (Fig. 6) |
| generalguitargadgets.com, project "MXR Phase 90 script logo", diagram and parts list (2015) | all values, LFO included. R15 marked "not used in the script version" |
| madbeanpedals.com, NomNom 2020, diagram p. 16, voltages p. 14 | the same values drawn independently, a resistor for the feedback switch, DC voltages of a working unit |
| Central Semiconductor, 2N5949-2N5953 data sheet (R1, 2018) | limits of the 2N5952 |
| Kiiski et al., DAFx-16, and the notes in the /analog skill | Speed law of a clone; checks |

No factory drawing is on disk; electrosmash.com's page no longer answers. The part numbers below are those of the first web diagram.

**Revision followed: the script version, without the feedback resistor.** It is the pedal of the krautrock years, its two deep notches move freely, and it has no resonant peak. The later "block" version adds R15 from the
output of stage 4 to the inverting input of stage 2; section 5.4 gives it as an option.

## 2. Facts

| Fact | Value | Tag |
|---|---|---|
| Stage | R 10k / 10k around the op-amp, C 47 nF from the input to the + input, 24k and the JFET from there to 5.1 V | [read] |
| The resistor across the JFET | **24k** in the 1974 paper, 22k in both web diagrams: the lowest break frequency is 141 or 154 Hz | [read], [unsure] |
| Stage law | out = 2x - in, x = in high-passed at the break frequency: -90 degrees there | [derived] |
| Notches of the sum | 0.4142 and 2.4142 times the break frequency | [derived] |
| JFET | i = K (vo x - x²/2), vo = gate voltage above pinch-off, x = drain voltage, also for negative x; constant above x = vo | [read], [derived] |
| Break frequency | (K vo + 1/24k) / (2 pi 47 nF): **linear in the gate voltage** | [derived] |
| LFO | op-amp with hysteresis (R25 470k, R23 150k: 24 % of the output), C7 15 µF charged through R20 4.7k and Speed 500k reverse log | [read] |
| Voltage on C7 | 4.32 to 5.83 V at slow speed | [sim], with a 741 swinging 1.9 to 8.1 V [assumed] |
| Shape | two exponential arcs, up 51 % of the time; the slope at the end of each arc is 0.60 of the slope at its start | [derived] |
| Gate network | R18 3.9M from C7, R17 1M from the trimmer: 0.204 of the LFO reaches the gates, **0.305 Vpp**. The paper's test signal has 0.30 | [derived], [read] |
| Gate capacitor C10 47 nF | with 796k: a 4.3 Hz low-pass on the sweep. At high speed the travel shrinks: 0.231 Vpp at 3.8 Hz, 0.138 at 10 Hz | [sim] |
| Speed range | 0.13 to 10 Hz from the values; C8 and R19 slow the change-over and hold the top at 10 Hz instead of 14 | [sim] |
| Same, measured | about 0.18 to 4.6 Hz on Eichas' unit; 0.07 to 3.8 Hz on Kiiski's clone | [read] on figures |
| Sweep, measured | upper notch from 0.6 to 3.3 kHz at slow speed | [read] on Fig. 8 |
| JFET that joins the two | K = 1.08 mA/V² (for instance 5 mA and -3.0 V; the 2N5952 sheet allows 4 to 8 mA and -1.3 to -3.5 V) with vo from 0.030 to 0.336 V | [derived] |
| Mixer | dry and wet through R24, R27 150k into the base of Q5 (PNP), R26 150k back, R28 56k. Each input passes at -0.8 dB, output **inverted**, both signals alike | [sim] |
| So the wet is not inverted against the dry | at the lowest and highest frequencies they add: +5.2 dB, notches between | [derived] |
| Q5 at rest | base 0.58 V under the rail, collector 1.23 V under the base (a working clone: 0.53 and 1.11) | [sim], [read] |
| Q5 clips | near 1.7 V out: 1 V in. At 0.1 V: H2 -58 dB | [sim] |
| Input high-pass | C1 10 nF with 480k: 33.2 Hz, on dry and wet | [derived] |
| Output high-pass | C9 47 nF with R29 150k: 22.6 Hz. Together -1.2 dB at 72 Hz, -2.4 dB at 50 Hz | [derived] |
| Measured spectrum, 1 kHz at 1 V | -6, -17, -22, -31, -37 dB (Fig. 6); this model at vo 0.06 to 0.08 V: about -6, -13, -27, -32, -40 | [read], [sim, scratch] |

## 3. Inventory

| Part | Job | Verdict |
|---|---|---|
| R1 10k, C1 10 nF, R2 470k, IC1 | input | model: 33.2 Hz high-pass; the buffer: none |
| R7-R14 10k | gain -1 / +1 of each stage | none for the notch place; their 5 % tolerance limits the depth: model as `wet = 0.485` instead of 0.5 (floor -36 dB) [assumed] |
| C2-C5 47 nF | the four poles | model: z[0..3] |
| R3-R6 24k | lowest break | model: G5 |
| Q1-Q4 2N5952 | sweep and distortion | model: Newton step of section 5.2 |
| their mismatch | matched by hand to about 10 mV | none: +10, -7, +4, -8 mV move the notches by 2 % at the bottom, 0.1 % at the top; depth unchanged |
| R15 22k | feedback, block version only | option, section 5.4 |
| R24, R26, R27 150k, R28 56k, Q5 | mixer | lumped: 0.5 and 0.5. H2 at 1.0 is -58 dB, 20 to 35 dB under the JFETs' when notches are low; inversion left out |
| C9, R29, R30 | output | model: 22.6 Hz high-pass |
| IC6, R19-R21, R23, R25, C7 | LFO | model: `wave`, rate |
| C8 10 nF | slows the LFO's change-over | lumped in the rate; no effect on the arcs under 1 Hz |
| R17 1M, R18 3.9M, R22 250k trimmer | gate bias and level | lumped in 0.030 and 0.306 V |
| C10 47 nF | gate low-pass | model: 37.4 ms pole on the wave |
| D2 5.1 V zener, R16 10k, C6 10 µF | reference | none: it carries only the currents of the stages |
| D1, D3, R31, switch, jacks | power, light, bypass | none: no signal; the switch is the knob at 0 |
| 741 op-amps | - | none: closed-loop bandwidth 500 kHz, slew 0.5 V/µs, enough for 1 V at 20 kHz |

## 4. Stage map

input high-pass 33 Hz -> buffer -> stage 1 -> 2 -> 3 -> 4 -> (dry + wet) x 0.92, inverted -> high-pass 23 Hz. The bend is **inside** each stage, on the drain voltage x: it starts when x is no longer small beside 2 vo, that is 60 mV at the
bottom of the sweep and 670 mV at the top. So distortion breathes with the sweep: H2 of a 1 kHz tone at 0.1 V goes -23, -34, -38 dB from bottom to top.

**Level: 1.0 in the module = 0.10 V peak at the pedal's input**, the level of a guitar pickup. After the Synthi filter the default mix sits near 0.5, that is 50 mV.

## 5. Recipe

Runs at 44.1 kHz. Two channels, each with its own states, from the same mono input. States per channel, zero at rest: `z[4]`, `x[4]`, `hi`, `ho`. Shared: phase `p`; per channel the gate voltage `vg` and its ramp.

### 5.1 Per block

```
p += rate * frames / 44100   (wrap to 0..1);   right channel: p + 0.25
wave(p): q = p/0.51 if p < 0.51 else (p-0.51)/0.49;   y = q*(1.252 - 0.252*q);   p < 0.51 ? y : 1 - y
vg += (1 - exp(-frames/(44100*0.0374))) * (wave(p) - vg)        C10; 0.0747 for 128 frames
vo_end = 0.030 + 0.306 * vg;    ramp vo linearly over the block
```

At creation set `vg = wave(p)`. `vo` is a gate voltage: ramping it is ramping the notches in hertz, with no tan() at all.

### 5.2 Per sample, per channel

```
KN = K / (2*C*fs) = 0.260530      G5 = 1/(24k * 2*C*fs) = 0.0100514      (K 1.08e-3, C 47e-9)
u = in * 0.10;   hi += 0.0047302*(u - hi);  u -= hi              33.2 Hz
i = u
for k in 0..3:
    m = min(x[k], vo)
    x1 = x[k] + ( i + z[k] - x[k]*(1+G5) - KN*m*(vo - m/2) ) / ( 1 + G5 + KN*(vo - m) )
    z[k] = -( 2*(i - x1) + z[k] );   x[k] = x1;   i = 2*x1 - i
y = 0.5*u + 0.485*i;   ho += 0.0032200*(y - ho);   y -= ho       22.6 Hz
out = in + w * (10*y - in)
```

- One Newton step from the last sample. The denominator is at least 1.01: nothing to guard. The curve is a parabola, so one step is nearly exact.
- **No oversampling**: against the circuit solved at 352.8 kHz, gain within 0.25 dB up to 3 kHz (outside a notch) and 0.5 dB at 8 kHz, H2 within 1.2 dB up to 3 kHz [sim]. The bilinear rule puts the upper notch 1.8 % low at the top of the
  sweep. A tone above 11 kHz at full level folds its second harmonic back at about -35 dB; drums have little there.
- With `x` left out (KN*vo as a plain conductance) it is a linear phaser, 40 operations cheaper, without the warmth.
- **Cost**: 95 operations per sample per channel, 4 of them divisions. NEON does both channels at once.

### 5.3 One knob for a machine that has only Speed

The real unit is either off or fully on. What the knob does today, and what to keep:

| | The machine | Proposal |
|---|---|---|
| Knob at 0 | bypass switch | bypass, as today |
| Rate | 0.13 to 10 Hz by its values, 0.18 to 4.6 measured | keep today's `0.05 * 12^knob`, 0.05 to 0.6 Hz. From 0.4 up it lies inside the machine's range. The full range belongs to a menu entry |
| Sweep width | always full, narrower only at high speed | always full: 251 to 1370 Hz of break. Today's width grows with the knob |
| Depth | always 100 % (equal resistors) | **artistic choice, kept**: `w = knob`. The notches deepen as the knob rises; the real pedal is w = 1 |
| Left and right | mono | **artistic choice, kept**: the same LFO, a quarter period apart |

A pair of two real pedals would not stay a quarter period apart: C7 is an electrolytic of ±20 %, so the two speeds differ by several percent and the image turns through every phase relation in some twenty sweeps. As an option:
right rate = 1.05 x left rate, own phase.

Sound against today at knob 1: the lower notch goes from 21-414 Hz to 104-567 Hz, the upper from 121-2414 to 606-3307 Hz, and the sweep no longer stops for 30 % of the cycle. The level stays (peaks at 0 dB). The real pedal is 5.2 dB louder where
the two signals add; that gain is left out.

### 5.4 Option: the block version

Feedback resistor 22k (kf = 10/22; one clone uses 27k and warns of distortion below it). Write each stage as `x = a i + b`, with `a = 1/D` and `b = x[k] + (z[k] - x[k](1+G5) - KN m (vo - m/2))/D`, D the denominator above; then
`P = 2a - 1`, `Q = 2b` and `out = P i + Q`. Delay-free:

```
i1 = P0*u + Q0
i2 = ( ((2+kf)*a1 - 1)*i1 + (2+kf)*b1 - kf*(P3*Q2 + Q3) ) / ( 1 + kf*P2*P3 )
i3 = P2*i2 + Q2;     wet = P3*i3 + Q3;     then update z and x of the four stages with their i
```

P2*P3 is between -1 and 1, so the denominator is at least 0.55. Checked against the circuit: within 0.15 dB up to 5 kHz, H2 within 0.1 dB at 1 kHz [sim, scratch]. It adds a peak of +4.3 dB between the notches and takes 1.4 dB off the bass at 50 Hz.

## 6. Acceptance numbers for the C code

From the circuit simulation. Test with a fixed `vo` (a test hook), `w = 1`, wet 0.5 instead of 0.485, high-passes off unless said. Gains in dB re the input.

Small signal, level 0.01. Tolerance ±0.3 dB; ±1 dB within 15 % of a notch; ±0.6 above 6 kHz.

| vo, V | break Hz | 50 | 100 | 200 | 400 | 800 | 1600 | 3200 | 6400 | 12800 Hz |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.030 | 251 | -3.0 | -25.5 | -0.9 | -4.1 | -9.2 | -1.8 | -0.4 | -0.1 | 0.0 |
| 0.183 | 810 | -0.3 | -1.1 | -4.9 | -11.7 | 0.0 | -10.5 | -5.2 | -1.2 | -0.3 |
| 0.336 | 1370 | -0.1 | -0.4 | -1.6 | -7.5 | -5.7 | -0.4 | below -25 | -3.6 | -0.8 |

Sines, harmonics in dB re the **input**. Tolerance: gain ±0.3, H2 and H3 ±1.5 dB.

| vo | Tone | Level | Gain | H2 | H3 |
|---|---|---|---|---|---|
| 0.030 | 300 Hz | 0.1 | -0.6 | -42.7 | - |
| 0.030 | 300 Hz | 1.0 | -1.4 | -28.8 | -45.8 |
| 0.030 | 1000 Hz | 0.1 | -5.1 | -38.5 | -72.9 |
| 0.030 | 1000 Hz | 1.0 | -4.4 | -23.1 | -40.8 |
| 0.030 | 1000 Hz | 3.0 | -5.7 | -20.3 | -35.3 |
| 0.183 | 1000 Hz | 0.1 | -0.8 | -53.4 | - |
| 0.183 | 1000 Hz | 1.0 | -1.1 | -33.6 | -71.9 |
| 0.183 | 3000 Hz | 1.0 | -5.6 | -28.5 | -52.6 |
| 0.183 | 3000 Hz | 3.0 | -3.2 | -20.0 | -36.4 |
| 0.336 | 1000 Hz | 0.1 | -1.8 | -58.0 | - |
| 0.336 | 1000 Hz | 1.0 | -1.7 | -37.9 | -67.7 |
| 0.336 | 1000 Hz | 3.0 | -1.2 | -27.5 | -48.1 |

| Other | Value | Tolerance |
|---|---|---|
| Notches at the bottom and top of the sweep, rate 0.1 Hz | 104 and 606 Hz; 567 and 3307 Hz | 3 % |
| Wave at p = 0, 0.1275, 0.255, 0.51, 0.6325, 0.755 | 0, 0.297, 0.563, 1, 0.703, 0.437 | 0.01 |
| Gate travel at 0.6 Hz against 0.05 Hz | 0.95 (circuit 0.98) | 0.02 |
| High-passes, w = 1, a tone far from the notches (vo 0.336), 20 / 50 / 72 / 100 Hz | -9.3 / -2.4 / -1.2 / -0.7 dB, plus the table above | 0.2 dB |
| Knob at 0 | output = input, bit for bit | exact |

**Two lines the C code misses, on purpose** (2026-12-29): the third harmonic at 3 kHz with vo 0.183 comes out at -50.9 and -34.2 dB instead of -52.6 and -36.4. The circuit numbers are right; at 44.1 kHz even an exact solution gives -54.4 and -38.0.
Running at 2x would bring them within 1 dB for twice the cost. Under -50 dB at the module's level it is not heard, so the stage stays at 1x.

## 7. What is uncertain

1. **Width of the sweep.** With the drawn LFO and the JFET of the 2024 paper (2.63 mA/V²) the top would be 3.0 kHz of break, upper notch 7.2 kHz. The recipe follows the one measured unit: 1.37 and 3.3 kHz. Every pedal was trimmed and selected; a factor
   of two between units is normal. K is the one number to turn by ear (0.8 to 2.6 mA/V²).
2. 24k or 22k: the bottom of the sweep moves by 5 %.
3. Top speed: 10 Hz by the values, 4.6 Hz measured. Not reached by the knob.
4. The 741's output limits (1.9 and 8.1 V) are assumed: ±0.5 V changes the travel by ±8 %. The 2024 paper gives its LFO a 65 % duty cycle; the values give 51 %, and Eichas saw a falling side only "a little longer".
5. The bottom of the sweep (30 mV above pinch-off) is a trimmer setting. Lower gives more distortion there and a rest at 104 Hz.
6. No drawing by MXR itself was seen.

## 8. What the present code does wrong

1. A sine in hertz with a floor at 50 Hz: the sweep stands still for 30 % of each cycle at full knob.
2. Its range is low: the lower notch falls to 21 Hz, where drums have nothing to cancel.
3. No JFET: perfectly linear, so none of the pedal's warmth, and no change of the notches with level.
4. The coefficient jumps once per block, 344 times per second, instead of moving.
5. No high-passes; the pedal takes 1.2 dB off a 72 Hz kick.

## 9. Extra controls worth a menu entry

- **Phaser Speed**, 0.13 to 4.6 Hz (to 10 with the drawn values): the machine's only knob; separate from depth.
- **Phaser type**: Script / Block (section 5.4).
