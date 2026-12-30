# Drummer One: the model against two recorded machines

The drawing does not give the trim positions, and it gives nominal values. Two public videos of real machines give the rest. Only numbers are kept here: no sound, no picture.

| | Machine 1 | Machine 2 |
|---|---|---|
| Source | "Elka Electronics Drummer One [factory sound bank]", 4:31 | Hainbach, "The Drum Machine That Shaped Krautrock", 2:05 to 3:53 |
| Sound | direct, no effect, AAC 128 kb/s | direct in that part, knobs moving |
| Knobs | all nine at full after 0:45 | unknown |
| Content | the 16 rhythms one by one, with captions | loose combinations |
| Used for | every value below | second opinion on pitch and ring |

Method: the machine's clock is followed step by step, each drum is cut on the steps where it plays alone or nearly, all its hits are averaged (they repeat within 1 per 1000), and the model plays the same rhythms and is cut and measured the same way.
`tools/circuits/drummer1_recording_check.py` holds the numbers and compares. [measured] unless another tag is given.

## What the recordings confirm

- **The rhythms.** 656 of 672 step checks agree with the diode matrix, and so do the 12-step counts of Waltz and Slow Rock. The 16 others are drums that machine 1 does not play: bass in Tango, Swing and Cha-Cha, long cymbal in Polka, short cymbal on step 16 of Swing.
  The toms of Beguine and Cha-Cha are missing too. Nothing plays where the drawing has nothing. Tired switch contacts are likely, not proved.
- **Line P** is on the four beats: Polka has four bass drums a bar.
- **The tuned drums.** With the trim turned until the ring is right, the pitch comes along by itself: see the table.
- **The cow bell**, whose trigger had to be guessed: same ratio of its two oscillators (4.02), sidebands within 1 to 3 dB, length within 10 ms.
- **The claves' mixing resistor** is 3 M rather than 8 M: 3 M leaves 1 dB to explain, 8 M would leave 10.

## Tuned drums

| | Machine 1 | Machine 2 | Drawn values at machine 1's ring | Capacitors x | Trim |
|---|---|---|---|---|---|
| Bass | 63.2 Hz, 11.2 ms | 57.4 Hz, 20.9 ms | 67 Hz | 1.070 | 0.655 |
| Conga | 95.3 Hz, 19.8 ms | 84 Hz, 148 ms | 102 Hz | 1.076 | 0.774 |
| Tom 1 | 209.7 Hz, 7.1 ms | 263 Hz, 1.6 ms | 251 Hz | 1.209 | 0.959 |
| Tom 2 | 279.3 Hz, 8.7 ms | 330 Hz, 2.5 ms | 304 Hz | 1.094 | 0.935 |
| Claves | 2149 Hz, 1.4 ms | 2307 Hz, 2.9 ms | 2361 Hz | 1.103 | 0.816 |
| Snare tone | 298 Hz, 11.6 ms | | 340 Hz | 1.147 | 0.808 |
| Cow bell | 1065 and 265 Hz | 1137 and 234 Hz | 1178 and 293 Hz | 1.106 | |

Ring = time constant. Machine 2's toms and claves are within 4 % of the drawn values, its bass and conga 8 and 15 % low. The two machines differ by up to 7 times in ring: the trims were set by hand. The module takes machine 1.
"Capacitors x" multiplies the network capacitors of a stage: it is what the pitch asks for, not a reading of parts.

**Trim law.** The ring doubles when the distance to the point where the stage sings by itself is halved. That point, found in the module's own code, moves a little with the size of the capacitors, so it is stored with its slope (`sing`, `slope`). `drummer1_check.py ring` measures every voice.

## Noise drums

The noise of both machines is plain: kurtosis 0 on the open gate, and 17 dB less at 2 to 3.5 kHz than at 6 to 9 kHz. So neither amplifier clips, as the simulation of the drawing had suggested. The module's noise is now white noise through the two high-passes.

| | Snare | Short cymbal | Long cymbal |
|---|---|---|---|
| Down 10 dB after | 60 ms | 25 ms | 110 ms |
| Monostable, drawn and fitted | 2.8, 8.8 ms | 12.8, 5.8 ms | 32, 10.3 ms |
| Reservoir, drawn and fitted | 5, 5.2 µF | 10, 10 µF | 25, 30 µF |
| Transistor gain, assumed before and fitted | 300, 290 | 50, 107 | 50, 114 |
| Other | noise 0.44 V | **a load of 25k on the reservoir** | |
| Fade against the machine | 1.3 dB rms | 1.8 dB, repeats 0.8 dB | 1.8 dB |

- The 25k is not on the drawing. Without it the gate shuts far too abruptly (5.9 dB). Four searches from different starts ended at 24 to 25k with the drawn parts. A leaking capacitor would do it; nothing proves it.
- **Test repeats, not only single hits.** One value of 18k in place of the drawn 180 ohms fitted the single hit as well, and was wrong: hits on 16 steps in a row then pile up, while the machine plays them all alike.

## Balance

Against the bass drum, all pots at full, loudest 10 ms, dB:

| | Conga | Tom 1 | Tom 2 | Claves | Snare tone | Snare noise | Short | Long | Cow bell |
|---|---|---|---|---|---|---|---|---|---|
| Machine 1 | -1.7 | -3.1 | -5.0 | -20.9 | +1.6 | -11.0 | -10.3 | -10.7 | -16.8 |
| Correction to the circuit | +2 | +7 | +9 | +1 | -3 | -16 | -14 | -9 | +4 |

The correction is what `KD_BALANCE` and `KD_SNARE_HISS` do, with the module's knobs where they stand by default. **Not explained:** the toms strike 7 to 9 dB harder than the drawn strike network gives, and the noise is 9 to 16 dB weaker than 0.44 V at the gates gives.
Claves and cow bell are quiet on the machine. Their knobs have a wider law, so that the top is 13 and 11 dB louder than the default [choice].

## All Decay

100 to the power of the knob: at 0 the machine's ring, at 1 a hundred times that. At 0.43 the drums are about as long as in the version before the recordings; at 0.44 the conga rings like machine 2's.
- The gate reservoirs grow by the same factor to the power 0.44 [choice].
- The snare's tone stops at 4 times its ring. Nearer its singing point a full hit keeps it going for ever: the circuit does that too [sim: held at 25 times], a drum module must not.
- A closed gate leaks a little hiss, about 65 dB down. It fades out in the module, which is silent between hits [choice].

## Distance

Mean difference of band levels, each step lined up, nine rhythms: machine 1 against its own next bar **1.4 dB**; the module before **10.1 dB**, now **2.8 dB** (2.3 to 3.4).

## Limits

- One machine sets the default. Its capacitors are 50 years old. AAC removes the sound above 16 kHz and may smooth the fades by some milliseconds.
- Absolute level, and so how hard the output transistor bends, cannot be read from a video.
- The long cymbal's first 10 ms and the short cymbal between 60 and 100 ms are 2 to 4 dB off.
