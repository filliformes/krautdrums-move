# Maestro Echoplex EP-3: from the drawing to a model (Delay Type "Tape")

Reference program: `tools/circuits/ep3_sim.py` (`quick` = small signal only). Every number marked [sim] is printed by it.
Tags: [read] on a document, [derived] computed from it, [sim] from the program, [claimed] said by a third party, [unsure].

## 1. Sources

| Document | What it gave |
|---|---|
| `ep3_12961-28591.pdf`, 1 page (27 of the owner/service manual), serials 12961 to 28591 | the whole circuit, DC voltages, alignment notes |
| Cleaner copy of the same page, and page 26 (serials 9451 to 12960), music-electronics-forum.com | every hard-to-read value confirmed; the **audio path is identical** in both ranges, only the solenoid supply differs |
| Nortronics, *Master File of Catalogued Tape Heads*, pp. 16 and 17 (bitsavers) | the heads. Code 4R: 50 mH, 70 ohm, gap 0.5 mil, bias 0.70 mA, record current 75 uA for a level 12 dB under tape saturation. Code 2K: 800 mH, 400 ohm, gap 0.1 mil, 3.6 mV at that level, 10 kHz / 1 kHz = +1 dB at 7.5 ips |
| AES paper 7649 (Arnardottir, Abel, Smith 2008), public abstract only | tape at about 8 ips, moving record head [claimed] |
| Norlin EP-3/EP-4 manual listing (lost-manuals.com) | wow and flutter under 0.15 % [claimed] |
| in2guitar.com, merrenaudio.com, Seymour Duncan forum (BlakeC27) | user behaviour; the "+6.4 dB at 9.5 kHz" simulation |

The drawing gives **no part numbers** for resistors and capacitors: they are named here by their place.
The head codes agree with the drawing to the ohm (70 and 395 ohm DC), and the drawn bias (37 Vpp) into 50 mH gives 0.69 mA at 60 kHz: the catalogue's 0.70. So the level scale of the tape is not a guess.

## 2. Facts

| Fact | Value | Tag |
|---|---|---|
| Supply | 22 V zener (1N4748); 21.2 V for Q3 and the FET | [read] |
| Bias points | all 13 simulated voltages within the drawing's 20 %, ten of them within 10 % | [sim] |
| "16 V" at Q4's emitter | misprint for 1.6 V (2.2k, 0.73 mA) | [derived] |
| Transistors | TIS98, current gain 170 (fits Q4's base voltage); TIS58 FET, Idss 4 mA assumed, pinch-off then 1.55 V | [derived], [unsure] |
| Tape speed; head travel | 8 ips = 203 mm/s; 12 to 122 mm for 60 to 600 ms | [claimed], [derived] |
| Bias | between 59 and 125 kHz (18 mH trap with 90 to 400 pF); push-pull oscillator | [derived] |
| Erase | AC, 135 Vpp = 48 V rms, above the 40 V the catalogue asks for 56 dB of erase | [read] |
| Tape loss at 8 ips | effective coating 19.0 um, spacing 2.05 um, gap 2.9 um: reproduces both catalogue ratios (+1 dB at 7.5, -9 dB at 3.75 ips) | [derived] |
| Magnetisation | `tanh(i / 331 uA peak)`; 12 dB under saturation = 106 uA peak; 3 % third harmonic at 199 uA | [derived] |
| Alignment note 7, "20 dB output for -20 dB input" | reads as a **gain** of 20 dB: the circuit gives 19.0 dB with Echo Volume full and the record trimmer at maximum, 15.5 at minimum | [sim], [unsure] |

## 3. Inventory

**Model**: computed in the recipe. **Lumped**: inside a named constant. **None**: with the number.

| Place | Parts | Job | Verdict |
|---|---|---|---|
| Input | 47 nF, 100k, 100 pF, 1M | 3 Hz high-pass, 16 kHz low-pass with the FET | lumped: `REC_A`, `DRY` |
| Q5 TIS58 | 22k drain, 3.3k source (no bypass), 0.1 uF out | gain 9.9 dB, inverting | lumped in `REC_A`, `DRY`; its distortion: none for the echo (H2 -57 dB at -12 dBFS), -38 dB at 0 dBFS on the dry |
| Record trimmer | 500k, 47k, 2 nF from the **top** of the trimmer | treble goes round the trimmer; it only sets the bass | lumped, trimmer at maximum |
| Echo return | 100 pF, 1.5 nF, 470k | 236 Hz high-pass in the loop | model: `wiper()` |
| Q3 TIS98 | 0.1 uF, 47k, 470k collector to base, 22k, 1k + 100 uF | mixing point of about 2.5k; clips at +5.3 / -11.6 V | lumped: `REC_A/B`, `AMP` |
| Terminal 25, 68k | meter tap, open on this drawing | | none: not connected |
| Pre-emphasis | 0.1 uF, 2 nF + 22k, 4.7M, 0.33 uF + 10k | +10 dB shelf from 3.6 kHz; bass lift under 48 Hz | lumped: `REC_A/B` |
| Q4 TIS98 | 10k, 2.2k, 3 nF + 18 mH + 3.3k | current source for the head; extra lift near 21 kHz | lumped: `REC_A/B`; cut-off and saturation: model, `AMP` |
| 1 uF, 18 mH trap, 90-400 pF | bias trap | in series with 10k and the head: 0.3 dB at 10 kHz | lumped |
| 470 pF, 220k trimmer | bias feed | 34k at 10 kHz across a 3k head | lumped |
| Record head 50 mH, 70 ohm | | | lumped: level scale |
| Tape | | curve and loss | model |
| Echo head 800 mH, 395 ohm | with 60 pF of lead and 150k of core loss, both assumed | resonance 23 kHz, damped | lumped: `PLAY` |
| Q1, Q2 TIS98 | 1 uF, 470k, 22k, 10k + 35 uF, 1k + 100 uF, 100, 3.3k + 100 uF, 10k, 3 nF + 18k | playback EQ: 54 us and about 50 Hz, close to NAB; 55 dB at 1 kHz | lumped: `PLAY`; **output ceiling +7.55 / -10.5 V: model, `CLIP`** |
| 20 nF, 220k SOS trimmer | 84 Hz high-pass, in the loop too | | model: `LINE` |
| Echo Sustain 500k | loading by 470k and 100 pF | | model: `wiper()` |
| Echo Volume 500k (wiper to ground), 220k, 4 x 100k, 470 pF | passive mixer, 5.6 kHz roll-off of the echo at the output only | | lumped: `WET`, `DRY`; the way back through it: model, `LEAK` |
| Sound-on-sound head and switch | second head, fixed return trimmer, erase off | another mode (2-minute loop) | none: outside the module |
| Q6, Q7 2N3053, T2, 12k x 2, 22 x 2, 10 nF x 3, 3 nF, 270, 2 nF | bias and erase oscillator | constant, above 59 kHz | none in audio; it is the reason the curve has no hysteresis |
| Erase head | | | none: 56 dB, and what is left comes back after 2 minutes |
| D1, D2, 1k, 100, 3 x 500 uF, 1k + 35 uF, 10k + 35 uF | supply | | none: 35 uF against 22k is -48 dB of crosstalk at 50 Hz |
| D3, solenoid, 500 uF, T1, F1, S1, 680 and lamp, foot-switch jacks | pinch roller, mains, recording lamp (31 mA), echo off, playback only | | none: cannot act on a running echo |
| Motor, belt, flywheel, capstan, pinch roller | | speed | model: § 5 transport |

## 4. Stage map

Levels for 1.0 = **0.22 V peak at the input jack** (section 6). dB at 1 kHz [sim].

| Stage | Gain | Corners | Nonlinearity starts at |
|---|---|---|---|
| FET | 9.9 dB, 6.9 at 5 kHz, 2.3 at 10 kHz (the 2 nF loads it) | input network about 16 kHz | about 1.9 V peak at the jack: never here |
| Q3 | 18.7 dB at 1 kHz, 27 at 5 kHz, 32 at 10 kHz | 47k with 2 nF: 1.7 kHz | 0.2 V at the jack at 1 kHz, 0.1 V at 5 to 10 kHz |
| Q4 to head | 3.70 mA per V at the jack at 1 kHz, 10.6 at 5 kHz, 16.8 at 10 kHz | high-pass 63 Hz, shelf 1.47 / 9.2 kHz | 0.7 to 1.0 mA in the head, 7 to 9 dB **above** tape saturation |
| Tape | 48 V per A at 1 kHz, then +4.3 dB at 5 kHz, +1.8 at 10, -1.3 at 15 | | 0.33 mA |
| Q1, Q2 | 54.6 dB at 1 kHz, 73.9 at 100 Hz, 46.3 at 10 kHz | | 7.55 V up, 10.5 V down: **reached 3 dB before the tape's own maximum** (11 V) |
| Line to output | -18.4 dB at 1 kHz, -24.6 at 10 kHz | 84 Hz, 5.6 kHz | |

**Loop.** Gain by position of Echo Sustain (linear track assumed), dB at 200 Hz / 1 k / 5 k / 10 k [sim]:

| 0 | 0.1 | 0.2 | 0.35 | 0.5 | 1.0 |
|---|---|---|---|---|---|
| -13.7 / -13.7 / -10.3 / -11.9 | -9.2 / -6.9 / -5.5 / -7.1 | -5.8 / -3.6 / -2.8 / -4.1 | -2.5 / -0.4 / -0.1 / -1.4 | -0.1 / 2.0 / 2.0 / 0.7 | 5.8 / 9.1 / 8.9 / 8.6 |

- **Runaway starts at 35 % of the turn** and is held by the tape curve and Q2's ceiling, not by the control.
- The loop is flat within 1.5 dB from 300 Hz to 10 kHz: repeats lose **bass** (three high-passes, 236, 84 and 46 Hz), hardly any treble. "Bright repeats" is right; the present low-pass in the loop is not.
- **At Sustain 0 there is still a second echo, 14 dB down**: the echo returns to the record amplifier through the three 100k resistors of the output mixer.

**The 9.5 kHz question.** No stage of the drawing lifts 9.5 kHz at the output. The dry path **falls**: -4.4 dB at 5 kHz, -10.8 at 10 kHz (150 pF of cable; -8.9 with none), because the 2 nF of the record trimmer
hangs on the FET's 22k drain and ends in Q3's low-impedance base. The first echo is a wide hump, +3.0 dB at 5 kHz and +0.4 at 10 kHz against 1 kHz. The forum simulation says it removed the "delay circuitry", so that load
was gone; it was made from page 26, whose audio path is the same as ours. **Remove the +4 dB peak.**

**Sliding head.** Moving the record head at speed x' changes the pitch **that is being recorded** by 1/(1 + x'/v). It is heard one delay later, and what is already on the tape is not touched. Moving 300 to 500 ms
in 0.4 s: ratio 0.667, first heard 300 ms after the hand moves [sim]. Towards a shorter delay the pitch rises without limit as the hand nears tape speed (the known "boom").

**Speed errors.** Only the total (< 0.15 %) is documented. Lines to use, 0.11 % rms together [unsure]; see section 5.

## 5. The recipe

Common form, one core for all delay types. Per channel, 44.1 kHz. `hp(f)`, `lp(f)`: first-order, bilinear, `k = tan(pi f/fs)`. `sh(z,p)`: one zero, one pole, gain 1 at 0 Hz. `bq(fz,Qz,fp,Qp)`: pair of zeros over pair
of poles, bilinear. All fixed: compute once at init, then scale the chain so that its gain at 1 kHz is the value given.

| Chain | Sections | Gain at 1 kHz |
|---|---|---|
| `REC_A` jack volts to `x` = head current / 331 uA | hp(63.3) sh(1473, 9181) | 11.17 |
| `REC_B` echo line volts to `x` | hp(45.8) sh(3433, 18935) sh(13278, 6543) lp(18935) | 0.3157 |
| `PLAY` magnetisation to volts at Q2 (tape loss, head, EQ, and the droop of the 2x curve) | bq(0, -, 30.16, 1.679) hp(38.8) sh(1069, 731) bq(9891.5, 0.366, 6637.2, 0.374) | 8.707 |
| `LINE` Q2 to echo line | hp(84.1) | 0.9957 |
| `WET` echo line to output jack | sh(14989, 5570) | 0.1199 |
| `DRY` jack to jack (option) | hp(26.6) sh(18287, 3665) | 0.964 |

Multiply pairs of first-order sections into biquads: 1 + 2 + 3 + 1 + 1 sections.

**Per block** (smooth the knobs first)
```
Rw  = max(500e3*sus*(1-sus), 1)                    wiper resistance
gs  = sus*470e3/(470e3+Rw)
WH  = hp(235.6*470e3/(470e3+Rw))                   the 1.5 nF
WL  : k = 8.63e-5*min((Rw+470e3)/(2 pi 100e-12 Rw 470e3), 60e3), as lp() with that k      the 100 pF, matched at 10 kHz
v   = sum of lines (speed error, below)
pos += 128*(1+v)                                   double: tape position in samples
X   += clamp(target_delay*fs - X, -0.75*128, +3*128)    after a 60 ms one-pole on the target: hand on the slider
Q[b] = pos + X;  b++                               ring of 2048 doubles: tape position at which this block reaches the head
while (Q[j+1] <= pos) j++;   r1 = (j + (pos-Q[j])/(Q[j+1]-Q[j]))*128      read time, in samples since start
read position runs in a straight line from the last r1 to this r1 over the 128 samples
```
The two clamps keep Q rising, so the head can neither play backwards nor pass itself: pitch stays between 1/4 and 4. Fixed heads use the same code with a constant X, one `j` per head.

**Per sample**, x_in in digital units
```
m   = hermite4(buf, r);  r += step
c   = PLAY(m)
e   = c > 7.55 ? c-7.55 : c < -10.5 ? c+10.5 : 0           ceiling of Q2, antialiased on the cut part only:
E   = 0.5*e*e;  d = c - c1;  c2 = c - (|d|>1e-3 ? (E-E1)/d : 0.5*(e+e1));  c1=c; E1=E; e1=e
line = LINE(c2);  wet = WET(line)                          volts
x   = REC_A(x_in*0.22 + 0.018*wet) + REC_B(WL(WH(line*gs)))
(a,b) = halfband_up(x);  a = curve(a);  b = curve(b);  buf[w++] = halfband_down(a,b)
out = (1-mix)*dry + mix*0.094*wet/0.22
curve(x):  u = x + 0.009*x*x - s;   k = clamp(u,-2.17,+2.98);   s += 0.002135*k            30 Hz bias servo = the coupling capacitors
           d = u - u1;  y = |d|>1e-2 ? (F(u)-F1)/d : T((u+u1)/2);   u1=u; F1=F(u)
```
- `T(u) = tanh(clamp(u, -2.17, 2.98))`, `F` its integral. Table of 513 points over -8..8, `F` and `T` in **double**, cubic Hermite for `F` with `T` as slope; beyond, `F` is a straight line. `tanh` and `log` only at init.
- Half-band: 3 + 3 first-order allpasses in z^-2, A 0.0628249251, 0.4243985502, 0.7818857566; B 0.2238163974, 0.6165594354, 0.9274844554. Up: a = A(x), b = B(x). Down: y = (A(a) + previous B(b))/2.
- `0.094` makes a 1 kHz echo as loud as the dry at -12 dBFS. The real ratio is +21 dB (section 6).
- No solver: every loop contains the delay. Guard: if `buf` input is not finite, write 0 and clear the filter states. Keep the denormal offset of the module on filter inputs.
- **Initial state**: everything 0, `F1 = F(0)`, Q filled with `X + 128*k` for negative blocks so that `j` is valid at once.
- Latency of the half-bands: subtract 3 samples from X.
- **2x or 1x?** Inharmonic energy after the playback filters, dB [sim]:

| Tone | -12 dBFS: 1x plain / 1x / 2x / 4x with ADAA | -6 dBFS | 0 dBFS |
|---|---|---|---|
| 1.2 kHz | under -180 | under -180 | -79 / -90 / -112 / -132 |
| 4.2 kHz | -55 / -65 / -152 / - | -34 / -44 / -88 / -110 | -22 / -33 / -63 / -103 |
| 7.9 kHz | -23 / -47 / -66 / -104 | -15 / -35 / -47 / -88 | -11 / -30 / -38 / -65 |

Pre-emphasis drives the curve 9 to 13 dB harder in the treble, so hats alias first. 2x is the recommended price; if CPU is short, 1x with ADAA needs `PLAY` refitted for a droop of cos(pi f/fs) instead of cos(pi f/2fs).

**Transport lines** (frequency, peak cents, phase): slow drift, noise under 0.5 Hz, 1.0 cent rms; 2.5 Hz 1.4 and 5.0 Hz 0.5 (roller of 25 mm); 10.2 Hz 1.6 and 20.4 Hz 0.5 (capstan of 6.35 mm); 28.7 Hz 0.8 (four-pole motor);
free phases, second harmonic at any fixed phase. 1 cent = 5.78e-4 of speed. Both channels share one transport. The distance between the heads makes the comb by itself, through `pos`.

**Cost** [derived, operations per sample and channel]: read 14, `PLAY` 27, ceiling 4, `LINE` and `WET` 8, `REC_A` 11, sustain and `REC_B` 27, half-bands 38, two curves 46, rest 5: **about 180, and 2 divisions**.
Tables 8 kB, ring 16 kB.

## 6. Knobs and levels

- **1.0 = 0.22 V peak.** The manual aligns the machine at -20 dB (77.5 mV rms, 110 mV peak): that is -6 dBFS here. It puts 0.41 mA peak in the head, just past the knee, as "maximum undistorted" asks. 3 % third harmonic falls at -12 dBFS for 1 kHz, near -21 dBFS at 5 kHz.
- **Delay Time** = the slider. 60 to 600 ms is the machine; beyond, the same tape with a longer rail. A synced time is the slider moved by the clock: same slide, same pitch.
- **Delay Fdbk** = Echo Sustain, but its useful part is the first third. Proposed law: `sus = 0.39*fb` up to 0.9, then a straight line to 1.0 at the end. fb 0.35 (default) gives -5.5 dB per repeat at 1 kHz, runaway starts at 0.9.
  At fb = 0 set the 0.018 leak to 0 as well if one single echo is wanted: the machine cannot do that.
- **Delay Mix** stays the module's crossfade. The real control is no crossfade (1 kHz, dB, dry / echo): at 0, -1.3 / off; 0.05, -0.5 / 13.4; 0.1, -0.1 / 17.0; 0.3, 0.1 / 20.5; 0.5, -0.3 / 21.3; 0.9, -5.9 / 20.6; 1, off / 19.0. The echo is all there by a tenth of the turn.
- **The knobs cannot reach**: the record trimmer, the dry tone, the volume law, sound-on-sound.
- **Worth a menu entry**: *Echo Body* (record trimmer): lower settings thin the first echo only. At 200 Hz: -4.7 dB at 0.9, -12 at half, -16 at 0; at 1 kHz only -2 to -3 dB. *EP-3 Preamp*: `DRY` on the dry path, **always on** in the module since 2026-12-30 [the author's choice], it takes 11 dB at 10 kHz.
- The machine is mono. The present cross-feed (ping-pong) is a module choice: keep it, feed `line` of the other channel to `REC_B`.

## 7. Acceptance numbers for the C code

Small signal, 0.0055 V peak (-32 dBFS), wet only, `wet` in volts over jack volts, wobble off.

| # | Measure | Circuit [sim] | Tolerance |
|---|---|---|---|
| 1 | first echo, 1 kHz | +21.3 dB | 0.5 dB |
| 2 | first echo at 50 / 100 / 200 / 500 Hz | 12.9 / 18.4 / 20.8 / 21.3 dB | 0.5 dB |
| 3 | at 2 / 5 / 8 / 10 kHz | 22.2 / 24.3 / 23.2 / 21.7 dB | 0.7 dB |
| 4 | at 12 / 15 kHz | 20.1 / 17.5 dB | 1 dB |
| 5 | loop gain, sustain 0.35, 200 Hz / 1 / 5 / 10 kHz | -2.5 / -0.4 / -0.1 / -1.4 dB | 0.7 dB |
| 6 | loop gain, sustain 1.0, same | 5.8 / 9.1 / 8.9 / 8.6 dB | 0.7 dB |
| 7 | second echo at sustain 0, 1 kHz | -13.7 dB | 1 dB |
| 8 | 980 Hz, 0.0275 V: echo; H2, H3 | 0.313 V; -57, -45.4 dB | 0.3 dB; H2 under -50, H3 1.5 dB |
| 9 | 980 Hz, 0.11 V | 0.944 V; -54, -23.5 dB | 0.3 dB; H2 under -45, H3 1.5 dB |
| 10 | 980 Hz, 0.22 V | 1.111 V; -29.9, -16.7 dB | 0.5 dB; 2 dB, 1.5 dB |
| 11 | 100 Hz, 0.0275 / 0.11 / 0.22 V | 0.227 / 0.740 / 0.853 V; H3 -45.6 / -22.4 / -15.6 dB | 0.8 dB; H3 3 dB |
| 12 | 4.9 kHz, 0.0275 / 0.11 / 0.22 V | 0.386 / 0.607 / 0.585 V; H2 -41.8 / -22.7 / -16.9 dB | 0.8 dB; H2 6 dB when above -30 |
| 13 | slider 300 to 500 ms in 0.4 s | pitch ratio 0.667, first heard 300 ms after the move, no click | 0.5 %; 5 ms |
| 14 | runaway, sustain 1.0, after 6 s | wet peak about 1.4 V (0.59 of full scale after the 0.094) | 1.5 dB |
| 15 | sustain 0.30 dies, 0.40 grows (18 echoes of a click: -22 dB, +2.5 dB) | model | sign |
| 16 | aliasing, 4.2 kHz at -6 dBFS | -88 dB (model) | under -75 dB |
| 17 | speed error, 1 kHz through 160 ms | 0.11 % rms before the comb | 0.09 to 0.15 % |
| 18 | noise of the amplifier alone | 70 dB under its ceiling: leave out | - |

The discrete model of the program meets lines 1 to 16.

## 8. What is uncertain

1. **Top of the band.** Lead capacitance (60 pF) and core loss (150k) of the echo head are assumed: 30 to 100 pF moves 10 kHz by 1 dB, no core loss adds 3 dB at 15 kHz, in every repeat. Tape wear pulls the other way.
2. **Level scale of the tape**: catalogue heads on 3M 111/190. The machine used lubricated cartridge tape: 2 dB.
3. **Speed lines.** Roller, capstan and motor sizes are assumed, only their sum is documented. AES paper 7649 measured them: worth buying. Speed itself, 8 ips, is from its abstract.
4. **Pot tracks** are not on the drawing. Linear assumed. An audio track on Sustain would move the runaway point to about 70 % of the turn.
5. Alignment note 7 ("20 dB output"): read as a gain. If the trimmer sat lower, the first echo loses bass as given in section 6.
6. TIS58 spread (Idss 2.5 to 8 mA): 0.6 dB on both paths; its data sheet was not found. TIS98 gain 100 to 300: -1.5 to +0.9 dB on the echo, more in the treble.
7. Model against circuit: H2 under -40 dB is not tracked (up to 15 dB off), harmonics above 12 kHz are up to 10 dB too loud, H2 at 100 Hz and -6 dBFS is 8 dB low.
8. Sources and "hiss": no measured noise of a unit found.

## 9. What the present code does wrong

1. +4 dB peak at 9.5 kHz on the echo: no such stage. The echo has a broad +3 dB hump at 5 kHz, the dry falls.
2. The loop has a one-pole low-pass near 5.9 kHz (coefficient 0.55) and a gentle 85 Hz high-pass: the machine does the opposite, flat treble and three high-passes.
3. `fb_cap` 0.93 forbids runaway, the machine's best known gesture; saturation is a soft tanh in the loop only, so the first echo is clean, while the real one passes the tape first.
4. Changing Time moves the **read** position, so everything already on the tape bends at once. The slider bends only what is being recorded, and one hears it a delay later.
5. Wow 3.4 and flutter 6.9 cents peak (0.31 % rms) are twice the documented limit, at two rates only.

## Correction (2026-12-29, found while writing the C code)

The 30 Hz servo of the magnetisation curve is a high-pass that the filter tables of this page do not count, so the recipe loses bass twice: at 50 Hz it gives 11.33 dB where the circuit gives 12.9. The C code divides it out of the record corner and gives 12.66 dB. The acceptance numbers of this page are right; its filter table is not.
