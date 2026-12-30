# KrautDrums

> **A 16-voice drum machine for [Ableton Move](https://www.ableton.com/move/), modelled on the 1969 Elka Drummer One.**

The Elka Drummer One is an Italian preset rhythm box. KrautDrums puts its drum circuit on the Move, with studio machines of that time behind it.

Built for the [Schwung](https://github.com/charlesvestal/schwung) framework (plugin API v2).

---

## Two engines

The **Engine** entry on the General menu picks the instrument.

| Engine | What it is |
|---|---|
| `1969` (default) | Modelled from the schematics and documents of the machines |
| `Old` | The previous instrument (0.1.1), with its faults repaired |

A set saved before 0.2.0 opens on `Old`, so it keeps its sound, apart from the repairs listed in the [0.2.0 notes](https://github.com/filliformes/krautdrums-move/releases/tag/v0.2.0). The two engines share the pads and the controls. The Echo and Studio pages act on `1969` only.

Unless it says otherwise, this page describes `1969`.

## What is modelled

| Part | Machine | Modelled from |
|---|---|---|
| Drums, output stage, rhythms | Elka Drummer One | schematic of 1969 |
| Drive | Telefunken V72 preamp | schematic |
| Tape | Studer A80 | circuit diagrams and manuals |
| Cutoff, Reso | EMS Synthi filter | service manual |
| Phaser | MXR Phase 90 | published papers and public diagrams |
| Bus Comp | EMT 156 compressor-limiter | manual and diagram |
| Delay: Tape | Maestro Echoplex EP-3 | schematic |
| Delay: Magnetic | Binson Echorec 2 | redrawn schematics and data |
| Delay: Space | Roland RE-201 | service manual |
| Reverb: Plate | EMT 140 | published curves, papers and manual (amplifier circuit) |
| Reverb: Spring | AKG BX 20 | service manual and patents |
| Reverb: Chamber | echo chamber | published rules of the time. The room is our design |

Each machine has a page in [`docs/circuits`](docs/circuits) with its sources, what is modelled, and what is uncertain. No schematic or manual is distributed here.

A model from a document is not a recording of a real unit. Real units differ, and some values are our choice.

---

## Voices

Nine drums come from the machine. Seven more are the same circuits with other capacitor values.

| # | Voice | How it makes sound | Level knob |
|---|---|---|---|
| 0 | Bass drum | phase-shift oscillator, about 63 Hz | Bass |
| 1 | Conga | phase-shift oscillator, about 95 Hz | Conga |
| 2 | Tom 1 | phase-shift oscillator, about 210 Hz | Tom 1 |
| 3 | Tom 2 | phase-shift oscillator, about 279 Hz | Tom 2 |
| 4 | Claves | phase-shift oscillator, about 2150 Hz | Claves |
| 5 | Snare | oscillator (about 298 Hz) and noise | Snare |
| 6 | Short cymbal | noise through a gate | Cymbals |
| 7 | Long cymbal | noise through a longer gate | Cymbals |
| 8 | Cow bell | two oscillators (1065 and 265 Hz) behind a gate | Cow Bell |
| 9 | Bass drum 2 | lower bass drum | Bass |
| 10 | Tom 3 | high tom, made from Tom 2 | Tom 2 |
| 11 | Conga 2 | higher conga | Conga |
| 12 | Claves 2 | higher claves | Claves |
| 13 | Snare 2 | higher and shorter snare | Snare |
| 14 | Middle cymbal | long cymbal, shortened | Cymbals |
| 15 | Cow Bell 2 | higher cow bell | Cow Bell |

- A tuned drum is a one-transistor oscillator set just under the point where it would sing by itself. A hit makes it ring. The pitch glides a little on loud hits, as in the circuit.
- One noise source feeds the snare and both cymbals. A snare hit takes some noise away from the cymbals.
- All drums go through one output transistor, which bends on a full kit.
- Pitch, length and balance were set from a recorded machine. Its drums are short and dry. Claves and cow bell are quiet, and their knobs go far higher. See [`drummer1-recordings.md`](docs/circuits/drummer1-recordings.md).

---

## Pad layout (Move Drum Kit template)

```
ROW 4 (top):    [48][49][50][51] [64][65][66][67]
ROW 3:          [44][45][46][47] [60][61][62][63]
ROW 2:          [40][41][42][43] [56][57][58][59]
ROW 1 (bot):    [36][37][38][39] [52][53][54][55]
                    LEFT 16          RIGHT 16
                  DRUM TRIGGERS    RHYTHM TOGGLES
```

**Left pads** (notes 36 to 51) play voices 0 to 15, in the order of the table above. Velocity changes the strength of the hit over about 10 dB.

**Right pads** (notes 52 to 67) switch the 16 rhythms on and off:

```
Top row:  64=Rock      65=Slow Rock  66=Shake     67=R & Blues
Row 3:    60=Rumba     61=Samba      62=Mambo     63=Bossa-Nova
Row 2:    56=Swing     57=Slow       58=Beguine   59=Cha-Cha
Bot row:  52=Waltz     53=Tango      54=Polka     55=Paso Doble
```

A press puts the rhythm in the first free slot of the Rhythms page. A second press removes it. There are 8 slots.

## Rhythms

The 16 rhythms are the machine's own, read from its diode matrix.

- All hits are equally loud. There is no accent and no swing.
- Waltz counts 12 steps, three beats. With it on, the other rhythms count 12 steps too, as on the machine.
- Slow Rock is a 12/8 rhythm: it plays six steps a beat, so it fits a 4/4 set. The other rhythms keep their own speed beside it. On the machine, one counter drives them all.
- Rhythms played together add up. Some buttons also share wires, so a combination can have extra hits, as on the machine.
- The drawing has a gap on the Polka and Tango line. A recording of a real machine settled it: four bass drums a bar.

---

## Menus

Turn the jog wheel to choose a page. Knob popups are prefixed with **KD**.

Seven pages: Kraut, Rhythms, FX, Attitude, Echo, Studio, General.

### 1. Kraut

Eight level knobs, 0 to 1: Bass, Conga, Tom 1, Tom 2, Claves, Snare, Cow Bell, Cymbals. They work like the machine's level pots.

### 2. Rhythms

Eight slots. Each holds Off or one of the 16 rhythms.

### 3. FX

| Knob | Param | What it does |
|---|---|---|
| 1 | Delay Mix | dry to echo crossfade |
| 2 | Delay Time | 10 ms to 1 s, or 1/64 to 1/1 when synced (Delay Sync, on the Echo page) |
| 3 | Delay Fdbk | the feedback control of the chosen machine. The top runs away |
| 4 | Delay Type | Tape (Echoplex), Magnetic (Echorec), Space (RE-201) |
| 5 | Reverb Mix | dry to reverb crossfade |
| 6 | Reverb Dcy | Plate: damping plate. Spring: decay remote. Chamber: absorbent in the room |
| 7 | Reverb Tone | Plate: bass cut. Spring: capacitors the manual allows to change. Chamber: send high-pass |
| 8 | Reverb Mode | Plate (EMT 140), Spring (BX 20), Chamber |

With Delay Type on Tape, the dry sound goes through the Echoplex's input stage as soon as Delay Mix leaves 0. It is darker: 10 dB less at 10 kHz.

### 4. Attitude

The chain before the effects. It is mono up to the phaser.

| Knob | Param | What it does |
|---|---|---|
| 1 | Drive | level into the V72, 0 to +30 dB. Loudness is held |
| 2 | HPF | 30 to 500 Hz |
| 3 | Body | low shelf at 80 Hz, -6 to +6 dB |
| 4 | Air | high shelf at 6 kHz, -6 to +6 dB |
| 5 | Cutoff | Synthi filter, 100 to 15000 |
| 6 | Reso | filter resonance. 0.20 is the machine's minimum setting. The bass stays, where the machine loses it |
| 7 | Phaser | two Phase 90: mix and speed (0.05 to 0.6 Hz) |
| 8 | All Decay | 0 is the length of a real machine: short. 1 is 100 times longer |

HPF, Body and Air are plain EQ, not a model of a machine.

### 5. Echo

Controls that the echo machines have.

| Knob | Param | Values | Machine |
|---|---|---|---|
| 1 | Motor | Real (time glides), Quick (lands fast) | all three |
| 2 | RE Heads | 1+2+3, 3, 2, 1, 2+3, 1+2, 1+3 | RE-201 |
| 3, 4 | RE Bass, RE Treble | 0 to 1 | RE-201 tone, on the echo only |
| 5 | Drum Heads | 12 positions, from 1 to All | Echorec |
| 6 | Drum Tone | Low, Mid, High | Echorec |
| 7 | EP Body | 0 to 1 | EP-3 record trimmer |
| 8 | Delay Sync | Free, Synced | Delay Time follows the tempo |

### 6. Studio

| Knob | Param | Values | Machine |
|---|---|---|---|
| 1 | Comp Rel | Auto, Fast, Medium, Slow | EMT 156 |
| 2 | Comp Mode | Both, Limiter, Comp | EMT 156 |
| 3 | Ph Speed | Knob (at 0), or a fixed speed up to 4.6 Hz | Phase 90 |
| 4 | Ph Type | Script, Block | Phase 90 version |
| 5 | Ph Pair | Locked (one sweep, a quarter cycle apart), Free (two speeds) | the two Phase 90 |
| 6 | Tape Spd | 38 cm/s, 76 cm/s | A80 |
| 7 | Bus Comp | 0 is bypass. Middle is the manual's setting for popular music | EMT 156 |
| 8 | Tape | record level, 0 to +24 dB. Loudness is held | A80 |

### 7. General

| Knob | Param | Range | Default |
|---|---|---|---|
| 1 | Tempo | 60 to 200 | 120 |
| 2 | Tempo Mode | Free, Sync (MIDI clock) | Sync |
| 3 | Drift | 0 to 1: capacitors move a little on every hit | 0.15 |
| 4 | Limiter | Off, On (soft clip at the output) | On |
| 5 | M.Volume | 0 to 1 | 0.85 |
| 6 | Density | 0 to 1: chance that a rhythm hit plays | 1 |
| menu | Engine | 1969, Old | 1969 |

---

## The `Old` engine

The instrument as it was before. Its drums are resonant filters struck by a shaped pulse. Its effects and its rhythm patterns are its own. Its patterns are not the machine's.

The pulse that excites its drums follows `analog_bass_drum.h` from [Plaits](https://github.com/pichenettes/eurorack), by Émilie Gillet of Mutable Instruments (see credits).

---

## Build and install

```bash
./scripts/build.sh         # Docker ARM64 cross-compile (first run about 3 min, then cached)
./scripts/install.sh       # SCP to move.local + chown to ableton:users
```

To use another host name: `MOVE_HOST=10.0.0.5 ./scripts/install.sh`.

**After a `module.json` change**, power-cycle the Move (the chain host caches metadata at startup), then add the module to a slot again. After a `dsp.so` change only, removing and adding it again is enough.

The design is described in [`design-spec.md`](design-spec.md). The tests are in [`tools/circuits`](tools/circuits).

---

## Sources and credits

- **Elka Drummer One**: factory drawing of 2 March 1969, read part by part and simulated.
- **Studio machines**: see the sources section of each page in [`docs/circuits`](docs/circuits).
- **Plaits** (`Old` engine exciter): `analog_bass_drum.h`, Copyright (c) Émilie Gillet, Mutable Instruments, MIT License, [`pichenettes/eurorack`](https://github.com/pichenettes/eurorack).
- **`Old` engine references**: Jon Dattorro, *Effect Design Part 1* (JAES 45/9, 1997); Julian Parker, *Spring Reverb Emulation Using Dispersive Allpass Filters* (DAFx 2011); Jatin Chowdhury, [AnalogTapeModel](https://github.com/jatinchowdhury18/AnalogTapeModel) (head bump studied, no code copied).
- **Schwung** framework: [Charles Vestal](https://github.com/charlesvestal/schwung).

Author: Filliformes.

## License

MIT, see [LICENSE](LICENSE).
