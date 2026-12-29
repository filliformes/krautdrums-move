# Binson Echorec 2 (T7E): from the drawings to a model (Delay Type "Magnetic")

Reference program: `tools/circuits/echorec_sim.py` (`quick` = small signal only; needs `ep3_sim.py` beside it). Numbers marked [sim] are printed by it.
Tags: [read], [derived], [sim], [claimed], [unsure], [calibrated] = a constant chosen so that a documented fact comes out.
The tape core (half-bands, table, ADAA, servo, position ring) is the one of `ep3.md` § 5: only the differences are written here.

## 1. Sources and which machine

| Document | What it gave |
|---|---|
| effectrode.com, "Binson Echorec Schematic": nine drawings (input buffer, input mixer, record amplifier and bias oscillator, playback amplifier, switching, tone and volume, output mixer, eye, supply) | the circuit, with **DC voltages and 1 kHz levels printed on it** |
| Same site: memory system, head specifications, bias inductor, head adjustment, trim-pots, block diagram (January 2010) | drum, heads, erase, wire |
| Original Binson manual, scan on the same site, p. 7 (Echorec II) | 47 kohm in and out, "maximum signal to fully load is 10 mV", knob positions; cleaning page: a healthy machine self-oscillates with Length of Swell at 8 or 9 |

**The drawings are the T7E**, Echorec 2, six knobs, seven tubes (five 12AX7, one 12AU7, one EM81). They are redrawn, **no year and no serial number** is given; the text calls tube Echorecs a product of the late 1950s to the 1970s and
says every variant differs a little. This is the model to follow. The B2/Baby and Export are four-knob machines, not drawn there; the T5E is the older one with wide-gap heads (5 kHz).

| Fact | Value | Tag |
|---|---|---|
| Medium | about 100 turns of 0.1 mm magnetic stainless **steel wire** on a drum, milled flat; no tape, no loop, no splice | [read] |
| Drum | 119.4 mm, 71 rpm = **1.183 Hz**, 444 to 457 mm/s (17.5 to 18 ips), under 0.5 to 1.4 kg of steel | [read] |
| Heads | four playback heads 34 mm apart, the first 34 mm after the record head: 74.4, 148.8, 223.2, 297.6 ms at 457 mm/s, or 32 degrees each | [read], [derived] |
| Playback head DA101 | 900 mH, 600 ohm, gap 5 um, track 2.5 mm | [read] |
| Record head AC102 | 300 mH, 400 ohm, gap 10 um | [read] |
| Bias | 50 to 60 kHz, 0.6 mA in the head | [read] |
| Erase | **permanent magnets**: one strong Alnico rod, then two weaker ones of alternate polarity that bring the wire back to neutral | [read] |
| Motor | shaded pole, 2 poles, 50 Hz: a little under 3000 rpm; rubber idler against the drum's **edge** | [read] |
| Upper limit of the echo | 10 to 12 kHz | [claimed] |
| Head switch | 12 positions: 1, 2, 3, 4, 1+2, 2+3, 3+4, 1+3, 2+4, 1+2+3, 2+3+4, all | [read] |

**Check of the reading** [sim]: 1 mV in, input control at 0.69, T2 0.9, T4 0.124, T5 5k.

| Point | mixer | record grid | record plate | playback plate | tone line |
|---|---|---|---|---|---|
| printed, mV | 800 | 200 | 1000 | 500 | 500 |
| simulated | 718 | 200 | 1108 | 497 | 627 |

With these same settings the loop gain crosses 1 between **Length of Swell 0.82** (2 to 5 kHz) **and 0.88** (1 kHz), the manual's "8 or 9". Playback plate and trimmers are set by the printed levels, the crossing is not: it is the test.

## 2. Inventory

| Tube, place | Parts | Verdict |
|---|---|---|
| 4A input (12AX7) | 47k, 47 nF, 1M, cathode to ground, 100k from 160 V, 47 nF | lumped: `GIN`; gain 35.0 dB flat to 20 kHz, H2 -59 dB at -6 dBFS |
| Input control 0M5 | | model: level scale |
| 5A, 5B input mixer (12AX7) | common 47k from 220 V, 560 ohm each, 10 nF, 1M, 47 nF | lumped: `REC`; H2 -54 dB at -6 dBFS |
| Swell path | T2 0M25, Length of Swell 0M25, 47k foot, 10 nF, **470 pF** at the grid of 5B | model: `swell()` |
| 6A record amplifier (12AU7) | 330k with 150 pF, 120k, 560k with 10 nF, 1.5k with 22 nF, 47k, 47 nF, 27k to the head | lumped: `REC`: +8 dB shelf under 160 Hz, treble lift from 3 kHz; H2 model: `AMP.b` |
| 6B oscillator (12AU7) | tapped coil (217 turns), 2 x 1 nF, 4.7k, 120k, 10 nF, 100 pF trimmer | none: constant, five times above the band. The trimmer's 100 pF loads the head: lumped |
| Record head | | lumped |
| Drum, wire | | model: curve, loss, speed |
| 1A, 1B, 2A, 2B playback (12AX7), one per head | head with **220 pF**, 2.2 nF, **10M grid leak, cathode to ground**, 47k from 160 V, 330 pF, 22 nF with T5 (10k), 10 nF, T4 (0M5) | head resonance and loss: model `READ`; EQ: `EQ`; **the grid-leak curve: model, `C2`** |
| Head switch | heads in parallel through their own trimmers | model: mean of the heads, `LOADN` |
| Selector | Echo (return grounded), Repeat, Swell (output from all four through 330k each) | model for the first two; Swell: option, § 5 |
| 330k into 3A | with the tube's input capacitance | lumped: `OUT` |
| 3A (12AX7) | 1.5k with 22 nF, 47k from 220 V, 22 nF, tone 1M with 2.2 nF and 47k, volume 0M5 | lumped: `OUT`, three tone positions; H2 1 dB on top of the playback tube's |
| 4B output follower | T1 1M, 330k, 470k, 47k, 10 nF, 1M, 1.5k, 47k, 270 nF, 47k | lumped: `OUT`; H2 under -50 dB. "150 V" printed at its cathode cannot be: supply 160 V, 31 V simulated |
| 3B and EM81 eye | T3 ("0.5K", must be 0.5M), 100k, 1k, 22 nF, OA81, 470k, 100 nF, 1M | none: after the split; its load is in `REC`. ("9 V" at the cathode = 0.9 V) |
| Supply | 2 H, 4 x 47 uF, 4.7k, 10k, B250C75 | none: 47 uF against 47k is -57 dB of crosstalk at 50 Hz. Hum is real but undocumented |
| Magnets, motor, idler | | speed: model; erase: § 7 |

## 3. Stage map

Levels for 1.0 = **16 mV peak at the input jack** (§ 6), 1 kHz [sim].

| Stage | Gain | Corners | Nonlinearity |
|---|---|---|---|
| 4A | 55 | | none to speak of: a mV-level stage |
| 5A to the head | 40.2 uA per mV at the jack | high-pass 79 Hz, +1.4 dB at 100 Hz, +5.6 at 5 kHz, +9.1 at 10 kHz | H2 -42 dB at -6 dBFS, -36 at 0; **H3 is that of the wire** |
| Wire | 1000 V per A [derived from the printed 500 mV]: **26 dB more than tape** | loss -3.9 dB at 2 kHz, -35 at 10 kHz against 1 kHz, see below | `tanh(i/284 uA peak)`; the 1 mV test sits 16 dB under saturation, the manual's 10 mV 4 dB past it |
| Head and 220 pF | +8 dB at 10 kHz, then -12 dB/oct | **resonance near 10 kHz**: this is the "10 to 12 kHz limit" | |
| Playback tube | 12.4 at 1 kHz (T5 5k), 34 at 100 Hz | falling from 240 Hz, flat from 1.45 kHz | biased by its own grid current at -0.79 V: `y = g + 0.42 g^2`. H2 -47 dB at 30 mV, -37 at 100 mV, **-26 at 300 mV** of head signal |
| 3A, tone, volume | | see `OUT` | |

- **The second harmonic of an Echorec is made after the drum, by the playback tubes, not by the record stages.** It grows in step with the level and never clips.
- Loop gain by Length of Swell, dB at 200 Hz / 1 k / 5 k / 10 k: 0: -16.9 / -15.0 / -14.6 / -21.1; 0.3: -9.0 / -7.2 / -8.6 / -16.7; 0.6: -4.8 / -3.1 / -4.4 / -12.6; 0.85: -2.2 / -0.3 / -0.3 / -7.3; 1.0: -0.7 / 1.2 / 2.5 / -2.6.
  So repeats lose the last octave (470 pF, resonance) and the bass, and **0 on the knob is still a second echo at -15 dB** (47k foot); only the Echo position of the selector gives one echo.
- Several heads: they are averaged, equal within 1 dB by the trimmers, not louder with distance.
- First echo, tone in the middle: flat within 3 dB from 150 Hz to 10 kHz, -7 dB at 12 kHz, -24 at 15, -5 at 100 Hz, -16 at 50 Hz.

**Loss of the band** [calibrated]: `exp(-2 pi f d/v)` with d = 28 um, coating 10 um, gap 5.75 um: -3.9 dB at 2 kHz, -15.7 at 5, -35 at 10 kHz, against 1 kHz and before the head's resonance and the +6 dB/oct of a head. It is chosen so that with T5 in the middle
the echo is flat and ends at 10 to 12 kHz. It is ten times the spacing of a tape: a solid steel band demagnetises itself at short wavelengths (its magnetisation is high for its coercivity). The strong EQ is there to undo it.

**Eccentricity.** Heads and band sit on one rigid wheel: a mark needs exactly 32 degrees per head whatever the run-out. A run-out acts only by the idler, which holds the *edge* speed: the drum then turns faster and slower once per turn.
Line at **1.183 Hz**, depth e/r. The heard pitch error at head n is `2 sin(pi f T_n)` times that: 0.55, 1.05, 1.48, 1.79 for heads 1 to 4. The far head wobbles three times more than the near one: the opposite of "same wobble in ms for all heads".

## 4. The recipe

Same notation and core as `ep3.md` § 5. The head signal is computed **before** the delay line, once for all heads.

| Chain | Sections | Gain at 1 kHz |
|---|---|---|
| `REC` grid volts of the mixer to head current / 284 uA | hp(79.4) sh(183.4, 79.38) bq(6073, 0.3544, 9274, 0.6164) | 3.928 |
| `READ` magnetisation to grid volts of a playback tube (with the droop of the 2x curve) | hp(27.3) hp(1029) bq(15830, 0.4799, 10530, 1.66) bq(24660, 0.008826, 4672, 0.6656) | 0.2837 |
| `EQ` playback tube, T5 at 5k, T4 | hp(30.66) sh(1446, 243.6) lp(19030) | 1.265 |
| `OUT` tone 0.5 (default) | hp(37.28) sh(2448, 1113) sh(2448, 6834) | 0.977 |
| `OUT` tone 0 (bassi) | hp(32.63) sh(13730, 10050) sh(4547, 2045) | 1.049 |
| `OUT` tone 1 (acuti) | hp(97.45) sh(3942, 11940) sh(18820, 11940) | 0.736 |

A frequency above 0.499 fs is held there. Each chain is two or three biquads.

**Per block**
```
Rs = 250e3*(1-0.9)*0.9 = 22.5k;  Rw = 1/( 1/(Rs + 250e3*(1-sw) + 1) + 1/(250e3*sw + 47e3) )
gs = 0.9*(250e3*sw + 47e3)/(297e3 + Rs);   WL: k = 8.63e-5*min(1/(2 pi Rw 508e-12), 60e3), as lp()
speed s (1 = 71 rpm): s += (target - s)*(1 - exp(-128/(0.25*fs)))          drum inertia
pos += 128*s*(1+v);   Q[b] = pos                                            one ring; one read index j per head
for each selected head h:  find r where Q = pos - T_h*fs, as in ep3.md; straight line across the block
extra loss when s < 1: two equal lp() at fc = 1800*s/(1-s) Hz on y before the delay line (within 2 dB up to 5 kHz); none when s >= 1
```
**Per sample**
```
a = 0;  for each selected head { g = hermite4(buf, r_h);  a += g + 0.42*g*g }
a *= {1, 1.097, 1.135, 1.154}[N-1]/N;   S = EQ(a)                            volts at the head switch
x = REC( x_in*0.016*36.0 + (repeat ? gs*WL(S) : 0) )
(p,q) = halfband_up(x);  y = READ( halfband_down(curve(p), curve(q)) );  buf[w++] = y
wet = OUT(S);   out = (1-mix)*dry + mix*0.0218*wet/0.016
```
- `curve` as in `ep3.md` with `b = 0.02`, clamps at -6 and +6 (never reached under +12 dBFS), scale 284 uA inside `REC`.
- `0.42*g*g` needs no antialiasing: `g` ends at 12 kHz.
- **Initial state** 0; ring filled with past positions at the present speed. **No solver**: the loop holds a delay. Guard as in `ep3.md`.
- **Cost** [derived]: EQ 18, `REC` 18, `READ` 27, half-bands 38, curves 46, `OUT` 18, swell 6, heads 18 each: **about 190 with one head, 245 with four, 2 divisions**, per sample and channel.

**Transport lines** (Hz, peak cents, phase): 1.183, 1.45, reference (0.05 mm of run-out); 2.367, 0.5, locked to it at any fixed angle (oval edge); 2.61, 1.0, free (idler of 55 mm); 47.5, 0.35, free (motor). 0.076 % rms of drum speed.
Only the frequencies are derived from the drawings of the drive; depths are assumed [unsure], the site's own yardstick is a 0.05 % turntable. No random part: nothing slips on a healthy drum.

## 5. Delay Time on a machine whose time is fixed

| Option | What the knob does | What one hears |
|---|---|---|
| **A. Motor (proposed for Free and Synced)** | sets the drum speed so that the last selected head lands on the asked time: `s = T_h/T_asked`, held between 0.33 and 2 (head 4: 150 to 900 ms); past that, T_h is stretched instead | everything on the drum slides in pitch, 0.25 s to settle [assumed], and slow speeds get dark: -19 dB at 5 kHz and -8 at 2 kHz at half speed |
| B. Heads | steps through the 12 switch positions at 71 rpm | the true machine: no slide, rhythms of 74 ms; ignores tempo |
| C. As now | four taps at quarters of the asked time, constant tone | no machine does it; keep for old presets |

With A, keep the head choice as its own menu entry (12 positions, default 4). The machine's 1:2:3:4 spacing then gives quarter-of-the-beat patterns in sync.

## 6. Knobs and levels

- **1.0 = 16 mV peak** with the input control at 0.69. The manual's 10 mV rms full load is then -1 dBFS; -6 dBFS puts 0.32 mA peak in the head, 1.1 times the knee: the same working point as the EP-3 model.
- **Delay Fdbk** = Length of Swell, straight: fb 0 = Echo position (one echo), else Repeat with `sw = fb`. The default 0.35 loses 6.5 dB per turn; runaway from 0.83 with one head, about 0.75 with all four, held by the wire's curve.
- **Delay Mix**: module crossfade. The dry path (4A, then resistors) is flat and clean: nothing to model on it. In the machine it stays at full level and the Echo Volume only adds.
- **The knobs cannot reach**: head switch, tone, Swell mode. **Worth a menu entry**: *Heads* (12 positions), it is the machine; *Echo Tone* (three `OUT` sets, or two).
  *Swell mode* later: output = mean of the four heads through 330k, return from the switch; which of the two outputs of T4 it uses is not drawn.

## 7. Acceptance numbers for the C code

One head, no wobble, speed 1, tone 0.5; `wet` in volts over jack volts; small signal 0.5 mV peak (-30 dBFS).

| # | Measure | Circuit [sim] | Tolerance |
|---|---|---|---|
| 1 | first echo, 1 kHz | +33.9 dB | 0.5 dB |
| 2 | at 50 / 100 / 200 / 500 Hz | 18.2 / 28.6 / 32.9 / 34.5 dB | 0.5 dB |
| 3 | at 2 / 5 / 8 / 10 kHz | 33.6 / 36.0 / 36.3 / 34.4 dB | 0.7 dB |
| 4 | at 12 / 15 kHz | 26.8 / 9.6 dB | 1 / 2.5 dB |
| 5 | tone 0, at 5 / 10 kHz | 31.0 / 24.2 dB | 0.7 dB |
| 6 | loop gain, swell 0.85, 200 Hz / 1 / 5 / 10 kHz | -2.2 / -0.3 / -0.3 / -7.3 dB | 0.8 dB |
| 7 | loop gain, swell 0.30, same | -9.0 / -7.2 / -8.6 / -16.7 dB | 1 dB |
| 8 | second echo at swell 0 in Repeat, 1 kHz | -15.0 dB | 1 dB |
| 9 | 980 Hz, 2 mV: echo; H2, H3 | 96.8 mV; -39.5, -46.1 dB | 0.3 dB; 1.5 dB |
| 10 | 980 Hz, 8 mV | 295 mV; -27.7, -24.3 dB | 0.5 dB; 1.5 dB |
| 11 | 980 Hz, 16 mV | 375 mV; -22.8, -17.0 dB | 1 dB; 2 dB |
| 12 | 100 Hz, 2 / 8 / 16 mV | 52.5 / 155 / 192 mV; H3 -34.2 / -13.1 / -6.6 dB | 0.6 dB; 1 dB |
| 13 | 4.9 kHz, 2 / 8 / 16 mV | 115 / 248 / 267 mV; H2 -30.3 / -21.3 / -19.5 dB | 1.1 dB; 3 dB |
| 14 | echoes of heads 1 to 4 | 74.4 / 148.8 / 223.2 / 297.6 ms, equal level | 0.5 ms, 0.3 dB |
| 15 | wobble of 1 kHz, 1.183 Hz line only | 0.8 / 1.5 / 2.1 / 2.6 cents peak at heads 1 to 4 | 10 % |
| 16 | click, head 4: swell 0.8 fades (-12 dB after 18 echoes), 1.0 grows (+5 dB) | model | sign |
| 17 | speed 1 to 0.5 | pitch of what is on the drum ends one octave down, 86 % of the way in 0.5 s | 10 % |

The discrete model of the program meets lines 1 to 13 and 16. Lines 14, 15 and 17 are derived, not simulated.

## 8. What is uncertain

1. **Top octave.** Head core loss (169k) is assumed: 100k to 400k moves 10 kHz by -3 to +4 dB. Head inductance is only given to 25 %: the resonance sits anywhere from 8.8 to 11.4 kHz. The loss of the band is calibrated with these in place, so the total (echo ends at 10 to 12 kHz) is better known than its parts.
2. **Trimmer T5** sets the brightness of each head on a real unit: -14 to +5 dB at 8 kHz over its travel.
3. **Saturation of the wire**: scaled by the ratio of bias currents to a tape head with known data: 3 dB. The manual's 10 mV "full load" agrees within 4 dB.
4. **Erase depth** is not documented. What the magnets leave comes back one turn later: a ghost **845 ms** after each echo pattern. At -40 dB it would be heard in gaps. Not modelled; a second read at 845 ms + T_h would do it.
5. The grid-current law under 0 V is fitted to the two plate voltages printed for the grid-leak stages (80 and 120 V, both met): H2 of the playback tubes 2 dB.
6. Speed line depths and motor time constant are assumed. Head bounce and band noise (rumble, hiss) are described on the site without numbers.
7. The page's text gives other pot values than its drawings (Length of Swell and tone 220k): the drawings were followed. Track laws are not drawn: linear for the swell is written, the rest assumed.
8. The drawings are a third party's redrawing: no factory sheet was available. 5B and 5A share a plate: the small change of gain each causes in the other is in the circuit program but not in the recipe.

## 9. What the present code does wrong

1. All four heads always sound, rising in level (0.55 to 1): the machine selects them and trims them equal.
2. The time is stretched with a constant tone; the drum would slide in pitch and get dark.
3. Tube colour is a tanh in the loop only: the first echo is clean. The machine: wire saturation first, then a square-law tube at each playback head, on every echo.
4. The loop low-pass (coefficient 0.32, about 2.7 kHz) is far too dark: flat to 5 kHz and -7 dB at 10 kHz in the machine. The +1.5 dB at 4 kHz is not on any drawing.
5. Feedback capped at 0.91: the maker's own test is self-oscillation at 8 or 9. The wobble runs at 0.7 Hz, equal in ms for all heads; the drum turns at 1.18 Hz and the far head moves three times more.

## Correction (2026-12-29, found while writing the C code)

The 30 Hz servo of the magnetisation curve is a high-pass that the filter tables of this page do not count, so the recipe loses bass twice: at 50 Hz it gives 17.00 dB where the circuit gives 18.2. The C code divides it out of the record corner and gives 18.33 dB. The acceptance numbers of this page are right; its filter table is not.
