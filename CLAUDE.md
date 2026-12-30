# KrautDrums: context for Claude Code

A drum machine for Ableton Move (Schwung sound generator, `plugin_api_v2_t`, C, MIT, public repo). Author name anywhere public: **Filliformes**.

## Two engines
- **1969** (default): every machine modelled from its schematic. One header per machine in `src/dsp/`, one page in `docs/circuits/` (sources, every part with a verdict, recipe, acceptance numbers, doubts), one check in `tools/circuits/`.
- **Old**: the instrument before that, whole, in `src/dsp/kd_classic.c`. **Never edit it**: `tools/circuits/engine_check.py` proves it bit-identical to the original build. Sets saved before the switch open on Old.
- `Engine` is in the General menu. `krautdrums.c` is the shell: parameters, menus, state (42 fields, then 14 machine options; the 8th, once EP Preamp, is a fixed 1: keep its place), pads, clock, order of the chain, switch.

## Chain of the 1969 engine
drums (`kd_drummer1.h` on the solver `kd_stage.h`; rhythms `kd_rhythm.h`) -> V72 (`kd_v72.h`, Drive) -> A80 (`kd_tape.h`, Tape) -> HPF, Body, Air -> Synthi filter (`kd_synthi.h`) -> two Phase 90 (`kd_phase90.h`), stereo from here ->
EMT 156 (`kd_emt156.h`, Bus Comp) -> EP-3 / Echorec / RE-201 (`kd_ep3.h`, `kd_echorec.h`, `kd_re201.h`, shared `kd_echo.h`) -> plate / spring / chamber (`kd_plate.h`, `kd_bx20.h`, `kd_chamber.h`, shared `kd_fdn.h`) -> volume x `OUT_1969` -> limiter.
Mono up to the phaser. Only one echo and one reverb run, none when its Mix is 0. Level: 1.0 = 8 V at the drum machine's output transistor.

## The drums in five lines
Tuned drums are one-transistor phase-shift oscillators just under oscillation: the trim pot is the length, and All Decay moves it. Snare and cymbals gate one shared noise source. The cow bell is two oscillators that never stop. Drift scales the capacitors of a voice at each hit.
`kd_stage.h` turns a parts list into matrices (nodal DK, trapezoidal, Ebers-Moll) on the audio thread: no allocation. States are deviations from the rest point. `bias` 1 = find the rest point, 2 = only capacitors changed.
Pitch, ring, balance, noise and fades follow a recorded machine (`docs/circuits/drummer1-recordings.md`): `tol`, `sing`, `d1` in `KD_TONES`, `KD_GATES`, `KD_BALANCE`. A trim beyond `sing` never stops ringing.
Ours, not Elka's: velocity, the seven extra drums, All Decay, Drift, Density, and Slow Rock's own count (six steps a beat, `slow_rock_step`) so that it fits a 4/4 set.

## Checks
Docker container `kd-lab`, started by the scripts, stops by itself after 6 h (`bash tools/circuits/run.sh stop`).
- one machine: `bash tools/circuits/run.sh "v72_check.py"` (also a80, synthi, phase90, emt156, ep3, echorec, re201, `reverb_check.py plate|chamber|bx20`, `drummer1_check.py tone 0..5|gate 0..2|ring|bell|kit|colour`, `drummer1_rhythm_check.py`, `drummer1_recording_check.py`)
- whole module: `bash tools/circuits/module.sh < tools/circuits/X.py` with engine_check, menu_check, kit_check, balance_check, knob_check, echo_check, preamp_check, sync_check, decay_check, reverb_in_module
- `bash tools/circuits/fuzz.sh 20` (AddressSanitizer, UBSan)
engine_check needs `/tmp/old.so` in the container: `git show 1d9dd17:src/dsp/krautdrums.c`, gcc `-O2 -shared -fPIC -ffast-math`.
After any change to a machine: its check, then engine_check and menu_check.

## Rules
- No allocation, lock, file or printf in `render_block`. The host sets flush-to-zero.
- `-ffast-math` is on: no `isnan`; test bits, or refuse the text at the door (`holds_nan`).
- A new parameter goes in: `MACHINE_OPTS` or its own field, `set_param`, `get_param`, both ends of the state (append only), `CHAIN_PARAMS_JSON`, `UI_HIERARCHY_JSON`, `KNOB_MAP_PAGE`, `src/module.json`. `menu_check.py` compares them all.
- `get_param` returns -1 for an unknown key. The API struct has 8 fields, `get_error` = NULL. Output file name: `dsp.so`.
- Never commit schematics or manuals (`reference/` is ignored): values, page numbers and own words only. GPL code is read, never copied.
- Files on the Move belong to `ableton:users`; path `modules/sound_generators/krautdrums/`; never `/tmp` there.

## Build, deploy, release
`./scripts/build.sh` (Docker, ARM64, compiles `krautdrums.c` and `kd_classic.c`), `./scripts/install.sh`. Release with `/move-schwung-release` only when asked; the tag must equal `version` in `src/module.json`; CI writes `release.json`.
The exciter constants of the Old engine come from Mutable Instruments Plaits (MIT): keep that notice.
