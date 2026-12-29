# Live echo chamber: from published rules to a model

Reverb Mode "Chamber". Reference and prototype: `tools/circuits/chamber_sim.py` (run alone: 30 s; it uses the network of `emt140_sim.py`). Filliformes, 2026-12-29.
Tags: [read], [derived], [sim], [claimed], [fit], [choice], [unsure].

## 1. What is known, and what is not

No document describes the rooms that the module names:
- **Conny Plank's studio** (Wolperath): no open page mentions an echo chamber there, or its size. The building is gone.
- **Meistersaal** (Hansa 2, Berlin): it is a concert hall, about 3,000 m3 with an average decay of 1.5 s (Emil Berliner Studios, its present users) [read]. On the records it was used as a room with microphones at several distances, not as a chamber fed by a loudspeaker.

So this is **a chamber built by the published rules of the time**, not a portrait of one room [choice]:

| Fact | Value | Source, tag |
|---|---|---|
| Volume | at least 2,000 cubic feet (57 m3); Capitol's about 2,000; RCA's rule: over 1,000 | RE/P special on reverberation (ProSoundWeb); Sound on Sound on Capitol; Rettinger 1957, abstract [read] |
| Walls | varnished plaster or lacquered concrete, no two parallel, absorption 0.03 | RE/P, Sound on Sound [read] |
| Decay | about 3.5 s at 500 Hz, 1.25 s at most at 10 kHz; Capitol up to 5 s | RE/P, Sound on Sound [read] |
| Loudspeaker, microphones | loudspeaker in a corner; two microphones a little off centre | RE/P [read] |
| Send filter | EMI's RS 106 ahead of the chamber: cut below about 600 Hz and above 10 kHz | Waves on the Abbey Road chamber [claimed]; slope disputed between sources |
| Check | 57 m3 and 0.03 give 3.3 s by Sabine's formula; the room below needs 0.029 for 3.5 s | [derived]: the published numbers agree with each other |

Missing: Rettinger's paper itself (AES, paid); any measured response; decay below 500 Hz of a real chamber.

## 2. The room used

5.5 x 4.1 x 2.7 m: 60.9 m3, 96.9 m2, mean free path 2.51 m (7.3 ms). Loudspeaker at (0.55, 0.50, 0.90), microphones at (3.90, 1.45, 1.40) and (3.20, 3.05, 1.60) [choice].
Direct sound after 10.2 and 10.9 ms, 4.4 dB down because the loudspeaker faces the corner; then 23 reflections within 10 ms.
Decay: 1/T = 1/Tw + air. Walls Tw the same at all frequencies [choice]; air 0.09 dB/m at 10 kHz, growing as f^1.8, set so that 3.5 s walls give the published 1.25 s at 10 kHz (a damp cellar).

**How it differs from the plate and the spring**: no dispersion, 10 ms of silence, then separate reflections, and a density that grows with the square of time: 0.1 at 10 ms, 0.4 at 24, 0.9 at 54, 1 from 70 ms [sim]. That slow filling is what makes it sound like a place.

Electronics: loudspeaker 60 Hz to 10 kHz, 12 dB per octave at both ends [choice]. Some studios drove it hard; no figure is published, so the recipe is linear. **1.0 = the loudspeaker's nominal level**; there is no circuit voltage to respect.

## 3. The knobs

| Knob | Real control | Law |
|---|---|---|
| Reverb Dcy | absorbent hung in the room | Tw = 5^k seconds, 1 to 5; 0.55 gives 2.4 s |
| Reverb Tone | the send high-pass | 60 x 10^Tone Hz: 60 (loudspeaker alone), 190 at 0.5, 600 at 1 (RS 106) |
| Reverb Mix | send and return | as today |

Worth a menu entry: "Chamber Pre" (tape delay before the chamber, common practice; 0 to 125 ms), "Chamber Hall" (a second table for a 3,000 m3 hall of 1.5 s, the Meistersaal: longer first reflections, same network).

## 4. The recipe

**The network, matrix and line lengths are those of the plate** (`emt140.md`, section 5): one engine, two tables. Rate 44,100 Hz. States 0.

When a knob moves: Tw = 5^Decay; for each line of L samples, q = L/44100: gain c = 10^(-3 q/Tw); pole p from the plate's formula with GH = -30.87 dB/s (h = 10^(3.087 q) - 1, u = h/1.7090; constant, does not depend on Decay). No shelves: skip the biquad.

Each sample:
1. x = input through a 12 dB high-pass at 60 x 10^Tone Hz, then a 12 dB low-pass at 10 kHz (bilinear, Q 0.7071).
2. Early part: 24 taps per side on one ring of x (1,024 samples), delays and gains:

| Side | Delays (samples) | Gains |
|---|---|---|
| L | 452 502 537 579 589 599 628 638 656 691 708 741 773 803 853 860 881 881 887 901 908 914 927 940 | .1706 .2520 .2360 .2153 .2152 .2113 .1986 .1955 .1903 .1778 .1762 .1658 .1614 .1530 .1484 .1429 .1416 .1416 .1364 .1385 .1354 .1386 .1325 .1328 |
| R | 481 572 577 590 602 654 666 670 681 692 694 738 759 761 767 773 783 807 830 833 840 854 864 877 | .1603 .2215 .2196 .2147 .2103 .1907 .1874 .1862 .1832 .1802 .1825 .1666 .1642 .1614 .1626 .1613 .1594 .1545 .1480 .1476 .1463 .1439 .1422 .1402 |

3. d = S(149, 0.6) S(331, 0.6) S(523, 0.6) of x delayed by 450 samples.
4. Network as for the plate: u_j = one-pole(c_j x oldest sample), w = H u, line j receives w_j + BI_j d.
   - left taps 41 263 402 577 131 713 611 97 521 35 794 310 452 223 178 692, signs + - + + - + - - + + - + - - + -
   - right taps 331 129 65 502 677 456 90 214 757 385 138 583 613 289 741 47, signs + + - + + - - + - + + - - + - -
   - wl, wr = half the signed sum.
5. ol = 0.1105 (early L + 1.60 wl); or = 0.1105 (early R + 1.60 wr).

Stable for every knob (every line gain below 1, orthogonal matrix). Flush denormals to zero.
**Cost** per sample: send 18, taps 96, all-passes 12, line filters 64, matrix 64, input and taps 48, mix 4: **about 306**. Memory 228 kB.
Family: images for the first 21 ms (that is where a room can be recognised), network after. A longer image part costs 4 operations per arrival and brings nothing once the density reaches 1.

## 5. Proof and acceptance numbers [sim]

Room = 177,600 image sources with walls 2 % out of parallel, 3.5 s. Impulse, no send filter, above 120 Hz.

| # | Measure | Room | Recipe | Tolerance for the C code |
|---|---|---|---|---|
| 1 | First arrival L / R | 10.2 / 10.9 ms | 10.2 / 10.9 | 1 sample |
| 2 | Echo density at 10 / 24 / 39 / 54 / 84 ms | 0.10 0.43 0.57 0.92 1.00 | 0.11 0.43 0.62 0.80 1.01 | 0.1 |
| 3 | Energy 100 to 350 ms over the first 21 ms | 6.9 dB | 6.8 dB | 0.5 dB |
| 4 | 2 % / 10 % of the energy at 1 kHz | 16 / 30 ms | 19 / 34 ms | 2 ms |
| 5 | 50 % of the energy (of the first 0.4 s) at 1k / 4k | 133 / 109 ms | 113 / 82 ms | 5 ms |
| 6 | Tail spectrum spread, 0.4-1.6 / 1.6-6.4 kHz | 5.0 / 5.4 dB | 5.0 / 5.4 dB | below 6.3 dB |
| 7 | Left-right correlation, octaves 250 Hz to 8 kHz | within 0.02 | within 0.15 | below 0.2 |
| 8 | Decay, Tw = 1, at 125 500 2k 4k 8k 10k | 1.00 1.00 0.97 0.91 0.74 0.66 | 1.05 1.03 0.99 0.87 0.74 0.69 s | 6 % |
| 9 | Decay, Tw = 3.5, same | 3.50 3.47 3.18 2.60 1.59 1.25 | 3.46 3.44 3.12 2.49 1.51 1.28 s | 6 % |
| 10 | Decay, Tw = 5, same | 5.00 4.94 4.38 3.35 1.84 1.40 | 4.94 4.93 4.24 3.13 1.73 1.44 s | 6 % |
| 11 | Pink-noise response, Tone 0, Tw 3.5, at 50 125 250 500 1k 2k 4k 8k | - | -8.7 -2.2 -3.3 -3.4 -3.0 -3.8 -4.1 -6.9 dB | 1 dB |
| 12 | Same, Tone 0.5 | - | -26.9 -10.2 -4.5 -3.5 -3.0 -3.8 -4.1 -6.9 dB | 1 dB |
| 13 | Same, Tone 1 | - | -46.9 -29.4 -18.4 -8.2 -3.5 -3.8 -4.1 -6.9 dB | 1 dB |
| 14 | Peak of the impulse response, default knobs | - | 0.032 | 5 % |

Rows 8 to 10: the first figure is the wanted decay, not a run of the room. Row 5 is the weakest match: the recipe puts its energy 15 to 25 % earlier in the middle of the tail.

## 6. Inventory

| Part of the chamber | Verdict |
|---|---|
| Send amplifier, RS 106 type filter | **model**, Tone and the 10 kHz low-pass |
| Loudspeaker: band | **model**, 60 Hz |
| Loudspeaker: direction | lumped: direct sound -4.4 dB; the rest of its pattern is not known |
| Loudspeaker: distortion | none: no figure published [unsure] |
| Walls: position | **model**, 24 arrivals per side, then statistics |
| Walls: absorption | **model**, Decay; the early gains keep 0.985 per bounce. At Tw = 1 s a third bounce would be 1 dB weaker: left out |
| Walls: absorption against frequency | none: flat below the air loss [choice] |
| Air | **model**, one pole per line |
| Microphones | **model** as two positions; response lumped as flat |
| Room noise | none: not published |

## 7. Uncertain
1. The room is typical, not a portrait. Size and positions are choices; the decay, volume and absorption are published.
2. Slope of the send filter: 12 dB per octave taken; one source says 24, another says passive, which would be gentler.
3. Modes: a room of this size has 0.2 modes per Hz at 100 Hz and 19 at 1 kHz; the network has 1.24 everywhere. In the bass the real room is lumpier; higher up it is denser, but over 1 s windows the recipe's tail spreads by 6.2 dB even at 5 s (dense field 5.6),
   and no line stands out more than in the modal plate [sim].
4. Humidity: a dry room would give 0.8 s at 10 kHz instead of 1.25.

## 8. What the current code does wrong (`reverb_process_chamber`)
1. Mono: the same signal on both sides. A chamber has two microphones.
2. Decay at 5 kHz is 0.18 to 0.19 s whatever the knob, and 0.35 s at most at 2 kHz; the real figures are near 2.3 and 3.2 s for 3.5 s walls. It is dark, not "brighter".
3. Six reflections spread over 51 ms, then four combs: the density is still 0.4 at 54 ms, against 0.9 in the room; single echoes are heard.
4. The four combs repeat every 25 to 31 ms: tail spectrum spread 9 to 12 dB (dense field 5.6), a metallic ring.
5. No send filter, no loudspeaker, no air: Tone moves a loop damping instead.
