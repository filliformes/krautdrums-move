# KrautDrums: design specification

A 16-voice drum machine for Ableton Move, modelled on the Elka Drummer One (1969) and the studio around it.

| | |
|---|---|
| Module ID | `krautdrums` |
| Name, abbreviation | KrautDrums, KD |
| Author | Filliformes |
| Licence | MIT |
| Type | Schwung sound generator, `plugin_api_v2_t`, C |
| Audio | 44100 Hz, 128 frames, stereo int16 |

## 1. Tags used here

| Tag | Meaning |
|---|---|
| schematic | modelled from a circuit drawing or service manual of the machine |
| published | modelled from papers, data sheets, published curves or public clone diagrams |
| ours | our choice, no source |

Details, sources and acceptance numbers are in `docs/circuits/`. This page does not repeat them.

## 2. Two engines

The menu entry `Engine` (General page, menu only) picks `1969` (default) or `Old`.

- `Old` is the whole previous instrument (`kd_classic.c`): version 0.1.1 with 13 repairs. `engine_check.py` holds it to that build, sample by sample.
- A saved state with no engine field opens on `Old`.
- A switch takes two blocks: one engine fades out, the other fades in on the same rhythm step.
- Clock and rhythm pads go to both engines. Drum pads go to the one that plays.
- The rest of this page describes `1969`.

## 3. Signal chain

```
drums + output transistor -> V72 -> A80 -> HPF, Body, Air -> Synthi filter      (mono)
  -> two Phase 90 (stereo from here) -> EMT 156
  -> echo: EP-3 | Echorec | RE-201 -> reverb: EMT 140 | BX 20 | chamber
  -> M.Volume x 0.63 -> soft limiter -> out
```

- The factor 0.63 matches the loudness of `Old` over the 16 rhythms (ours).
- Echoes are mono machines: they take (L+R)/2. Delay Mix is a crossfade.
- Reverbs take mono and give stereo. Reverb Mix is a crossfade.
- One echo and one reverb run at a time. None runs at Mix 0. A change of type fades the wet signal first.
- Knobs are smoothed with a 10 ms time constant. Delay Time is not: the machines have their own inertia.

## 4. The machines

| Stage | Gives | Basis | Page | Code |
|---|---|---|---|---|
| Drum board DR3, output DR5 | the drums, the mix bus, a gain of 75 that bends | schematic | `drummer1-voices.md`, `drummer1-independent.md`, `drummer1-recordings.md` | `kd_drummer1.h`, `kd_stage.h` |
| Clock, counter, diode matrix | the 16 rhythms and their combinations | schematic | `drummer1-logic.md` | `kd_rhythm.h` |
| Telefunken V72 | clean up to its rating, then coil and bias effects | schematic | `v72.md` | `kd_v72.h` |
| Studer A80 | tape curve, treble that saturates first, head bump | schematic, data sheets | `a80.md` | `kd_tape.h` |
| EMS Synthi filter | unequal diode ladder, output transistor | schematic | `synthi.md` | `kd_synthi.h` |
| MXR Phase 90 | four JFET all-pass stages per side | published (two DAFx papers, public diagrams; no factory drawing) | `phase90.md` | `kd_phase90.h` |
| EMT 156 | feedback compressor and limiter, release that follows the material | schematic | `emt156.md` | `kd_emt156.h` |
| Echoplex EP-3 | tape echo with a moving record head | schematic | `ep3.md` | `kd_ep3.h`, `kd_echo.h` |
| Binson Echorec 2 | steel band drum, four heads, tubes | schematic (redrawn), data | `echorec.md` | `kd_echorec.h` |
| Roland RE-201 | three heads, slow motor, runaway | schematic | `re201.md` | `kd_re201.h` |
| EMT 140 | plate: highs arrive first, damping as a tone control | published curves and plate physics; amplifiers from the schematic | `emt140.md` | `kd_plate.h`, `kd_fdn.h` |
| AKG BX 20 | dented spring heard as the difference of its two ends | schematic, patents | `bx20.md` | `kd_bx20.h` |
| Echo chamber | 60.9 m3 hard room, one loudspeaker, two microphones | published rules; the room is ours | `chamber.md` | `kd_chamber.h` |

The phaser pair is ours: the machine is mono. HPF (Butterworth), Body (low shelf 80 Hz) and Air (high shelf 6 kHz) are ours too, and so is the output limiter.

## 5. Knobs and machine controls

Page order (asked for by the author): Kraut, Rhythms, FX, Attitude, Echo, Studio, General. Rows below are in knob order.

### Kraut page

The eight knobs are the machine's 50k level pots, with the loading of one pot by the others (schematic). Bass drives Bass 1 and 2, Conga both congas, Tom 2 drives Tom 2 and Tom 3, Claves both claves, Snare both snares, Cow Bell both bells, Cymbals all three cymbals. Tom 1 is alone.

With the knobs at their defaults, the kit has the balance of a recorded machine with all its pots at full (`drummer1-recordings.md`). Claves and Cow Bell are quiet there, so their knobs reach 13 and 11 dB higher at the top (ours).

### Rhythms page

Eight slots, see section 7.

### FX page

| Knob | Range | Machine control |
|---|---|---|
| Delay Mix | 0 to 1 | echo volume, as a crossfade (ours) |
| Delay Time | 10 ms to 1 s; synced 1/64 to 1/1, at most 4.09 s | EP-3 slider, Echorec motor, RE-201 Repeat Rate |
| Delay Fdbk | 0 to 1 | EP-3 Echo Sustain, Echorec Length of Swell, RE-201 Intensity |
| Delay Type | Tape, Magnetic, Space | EP-3, Echorec, RE-201 |
| Reverb Mix | 0 to 1 | return level, as a crossfade (ours) |
| Reverb Dcy | 0 to 1 | EMT 140 damping plate; BX 20 decay remote; chamber absorbent |
| Reverb Tone | 0 to 1 | EMT 140 bass cut switch; BX 20 capacitors C31 and C5; chamber send high-pass 60 to 600 Hz |
| Reverb Mode | Plate, Spring, Chamber | EMT 140, BX 20, chamber |

- EP-3 sustain law: 0.39 x knob up to 0.9, then a steeper line to 1.0 (ours).
- Echorec: at 0 one single echo; above, repeat mode.
- Delay Time is the time of the last selected head on the Echorec and RE-201.
- Beyond what a machine can do, the tape or drum path is stretched (ours). See each page.

### Attitude page

| Knob | Range | Machine control |
|---|---|---|
| Drive | 0 to 1 | level into the V72, 0 to +30 dB, with make-up so loudness holds (ours) |
| HPF | 30 to 500 Hz | none |
| Body, Air | -6 to +6 dB | none |
| Cutoff | 100 to 15000 | Synthi frequency dial. Above 8000 it rises faster, to fully open (ours) |
| Reso | 0 to 1 | Synthi Response. 0.20 is Response 0. Below, resonance keeps falling (ours). It sings from 0.95. The machine loses 13 dB of everything under the cutoff over the knob: the input makes up for it (ours) |
| Phaser | 0 to 1 | dry/phased amount and speed 0.05 to 0.6 Hz (ours; the pedal has speed only) |
| All Decay | 0 to 1 | trim pots of the drums (section 8) |

### Echo page

| Param | Values (default first where listed) | Machine control |
|---|---|---|
| Motor | Real, Quick | Real: the motor or slider glides. Quick: a new time lands within 30 ms (ours) |
| RE Heads | 1+2+3, 3, 2, 1, 2+3, 1+2, 1+3 | RE-201 mode switch, head sets only |
| RE Bass, RE Treble | 0 to 1, default 0.5 | RE-201 tone controls |
| Drum Heads | 1, 2, 3, 4, 1+2, 2+3, 3+4, 1+3, 2+4, 1+2+3, 2+3+4, All (default 4) | Echorec head switch |
| Drum Tone | Low, Mid, High (default Mid) | Echorec tone switch |
| EP Body | 0 to 1, default 1 | EP-3 record trimmer |
| Delay Sync | Free, Synced | none: Delay Time as a division of the tempo |

The EP-3's input stage is always on the dry path when Delay Type is Tape and Delay Mix is above 0. It fades in with the machine. The part that differs left and right takes the same loss of highs, so the phaser stays stereo (ours: the machine is mono).

### Studio page

| Param | Values (default first) | Machine control |
|---|---|---|
| Comp Rel | Auto, Fast, Medium, Slow | EMT 156 AUTO or manual release |
| Comp Mode | Both, Limiter, Comp | EMT 156 push buttons |
| Ph Speed | 0 = the Phaser knob sets it; else 0.05 to 4.6 Hz | Phase 90 speed |
| Ph Type | Script, Block | Phase 90 without or with the feedback resistor |
| Ph Pair | Locked, Free | Locked: one LFO, a quarter cycle apart. Free: right side 5 % faster (ours) |
| Tape Spd | 38 cm/s, 76 cm/s | A80 speed |
| Bus Comp | 0 to 1 | EMT 156 gain, ratio, rotation point and threshold together; 0 is bypass |
| Tape | 0 to 1 | A80 record level, 0 to +24 dB, playback turned down as much |

### General page

| Param | Range | Default |
|---|---|---|
| Tempo | 60 to 200 BPM | 120 |
| Tempo Mode | Free, Sync | Sync |
| Drift | 0 to 1 | 0.15 |
| Limiter | Off, On | On |
| M.Volume | 0 to 1 | 0.85 |
| Density | 0 to 1 | 1 |
| Engine | 1969, Old (menu only) | 1969 |

## 6. Drums

The tuned drums are **not** bridged-T resonators. Each is a one-transistor phase-shift oscillator held just under oscillation by a 470 ohm emitter trim pot (schematic).

| # | Voice | Pitch | What makes the length | Made from |
|---|---|---|---|---|
| 0 | Bass drum | 63 Hz | trim pot, ring 11 ms | machine |
| 1 | Conga | 95 Hz | trim pot, 20 ms | machine |
| 2 | Tom 1 | 210 Hz | trim pot, 7 ms | machine |
| 3 | Tom 2 | 279 Hz | trim pot, 9 ms | machine |
| 4 | Claves | 2150 Hz | trim pot, 1.4 ms; a second transistor clips | machine |
| 5 | Snare | 298 Hz + noise | tone: trim pot, 12 ms; noise: gate reservoir | machine |
| 6 | Short cymbal | noise | gate reservoir 10 µF | machine |
| 7 | Long cymbal | noise | gate reservoir 25 µF | machine |
| 8 | Cow bell | 1065 and 265 Hz | gate that closes after the trigger | machine |
| 9 | Bass drum 2 | about 54 Hz | as bass drum | bass, capacitors x 1.19 |
| 10 | Tom 3 | about 575 Hz | as Tom 2 | Tom 2, x 0.484 |
| 11 | Conga 2 | about 139 Hz | as conga | conga, x 0.685 |
| 12 | Claves 2 | about 2710 Hz | as claves | claves, x 0.789 |
| 13 | Snare 2 | about 330 Hz + noise | as snare | tone x 0.877, gate reservoir x 0.8 |
| 14 | Middle cymbal | noise | shorter gate | long cymbal, gate reservoir x 0.42 |
| 15 | Cow Bell 2 | about 1271 and 316 Hz | as cow bell | both oscillators x 0.838 |

- Voices 9 to 15 are ours. Their pitches are the machine pitch divided by the capacitor factor.
- Pitches and rings are those of a recorded machine: the drawing gives nominal parts and no trim positions. See `drummer1-recordings.md`.
- A loud hit starts sharp and glides down. This comes out of the transistor model, not from an envelope.
- One noise transistor and two amplifiers feed the snare and both cymbals. While the snare gate conducts, it takes a quarter of the noise from the cymbals. The noise level is ours.
- A gate transistor charges its own reservoir, so the noise closes itself.
- All drums meet at one output transistor. It is why a full kit bends.
- The machine has one loudness. Pad velocity scales the strike over about 10 dB (ours).
- The 3 ms wait of the real trigger before the strike is left out, to avoid latency.

## 7. Rhythms

The patterns come from the diode matrix (schematic). Step data: `drummer1-logic.md`.

- 16 rhythms in pad order: Waltz, Tango, Polka, Paso Doble, Swing, Slow, Beguine, Cha-Cha, Rumba, Samba, Mambo, Bossa-Nova, Rock, Slow Rock, Shake, R & Blues.
- Right pads (notes 52 to 67) toggle them into 8 slots. Left pads (36 to 51) play the drums.
- Waltz closes the 12-step link. Then the other rhythms count 12 too: steps 10 to 12 of a 16-step rhythm are lost, and step 9 plays rows 9 and 13.
- Slow Rock closes the same link on the machine. Here it has its own count (ours): 12 steps at six a beat, so two beats, twice in a 4/4 bar, snare on 2 and 4. The others keep four steps a beat and their full count. Both are read from one clock and meet on every beat. The price: Slow Rock shares no wires with the others.
- Combined buttons share wires through closed contacts and diodes, so they can add hits. Apart from the 12-step case above, no hit is lost.
- All rhythm hits are equally loud. There is no swing.
- One step is a sixteenth note, 6 MIDI clock pulses in Sync. A step of Slow Rock is a sixth of a beat, 4 pulses.

## 8. All Decay, Drift, Density

**All Decay** (ours, acting on real parts). It moves each trim pot closer to oscillation: 1 to 100 times the machine's ring, as 100 to the power of the knob. The snare's tone stops at 4 times. On snare and cymbals it also scales the gate reservoir, by the same factor to the power 0.44. The cow bell does not change. Sounding drums are retuned a few per block.

**Drift** (ours). Drift scales the capacitors of a voice, so the pitch moves.

- On every hit: a random offset, 25 cents x knob x a normal-like number (about 14 cents rms at 1).
- A slow random wander of the whole machine, about 3 cents. At Drift 0 both stop: every hit has the same pitch.

**Density** (ours). The chance that a rhythm hit is played. At 1 every hit plays. Pads are not affected.

## 9. Known doubts

| Doubt | What the code does |
|---|---|
| The cow bell trigger does not work as drawn | first transistor's emitter to ground and 0.68 µF at the second, the one wiring found that works (56 ohms for 56k would also). The bias leak fades after the hit (ours) |
| Some drums of five rhythms do not sound on the recorded machine | played, as drawn |
| Trim positions differ from machine to machine, up to 7 times in ring | one recorded machine |
| The short cymbal needs a 25k load that is not on the drawing | in the code; cause unknown |
| The toms strike 7 to 9 dB harder than the drawn parts give | a level factor |
| Claves mixing resistor reads 8 M, could be 3 M | 3 M, which the recording supports |
| Cymbal output capacitor is printed 0,033 nF | 33 pF |
| Gain of the noise transistor, breakdown voltages | assumed values |
| Bossa-Nova tom 2 contact | silent, as drawn |
| Units differed from one another | this is the drawing of 2 March 1969 |

A photo of a board would settle the cow bell's trigger. Its sound matches the recordings.

## 10. Tests (`tools/circuits`)

| Files | What they do |
|---|---|
| `*_sim.py`, `csim.c` | reference simulations of the circuits |
| `*_check.py` | compare the C code with the references, and test the module |
| `drummer1_check.py`, `drummer1_rhythm_check.py` | drums and rhythms against the circuit |
| `drummer1_recording_check.py`, `decay_check.py` | drums against a recorded machine; All Decay over its range |
| `engine_check.py` | `Old` against the original build sample by sample, switching, state |
| `menu_check.py`, `knob_check.py`, `balance_check.py`, `kit_check.py` | menus, loudness, CPU on the test machine |
| `run.sh`, `module.sh`, `kdhost.py` | run them in a Docker container (image `analog-audit`) |
| `sync_check.py` | where the rhythms fall against the host's beat |
| `fuzz.sh`, `fuzz.c` | the whole module under AddressSanitizer and UBSan |

## 11. Module rules

- No allocation, logging or locks in `render_block`.
- Files on the Move belong to `ableton:users`. Never write to `/tmp` on the device.
- `ui_hierarchy` and `chain_params` are returned by `get_param` and also listed in `module.json`. Keep them equal.
- `get_param` returns -1 for unknown keys.
- The git tag must match `version` in `module.json`.
