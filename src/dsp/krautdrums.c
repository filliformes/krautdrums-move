/* KrautDrums: the 1969 Elka Drummer One and the studio around it, for Ableton Move (Schwung sound generator).  Filliformes, MIT.
 *
 * Two engines behind one menu entry (Engine): "1969", made from the schematics of the machines, and "Old", the instrument as it
 * was before (kd_classic.c, never changed). This file is the shell: parameters, menus, state, pads, clock, and the order of the 1969 chain:
 *
 *   drums (kd_drummer1.h, rhythms kd_rhythm.h) -> Telefunken V72 (kd_v72.h) -> Studer A80 (kd_tape.h) -> HPF, Body, Air ->
 *   EMS Synthi filter (kd_synthi.h) -> two MXR Phase 90 (kd_phase90.h), stereo from here -> EMT 156 (kd_emt156.h) ->
 *   Echoplex EP-3, Binson Echorec or Roland RE-201 (kd_ep3.h, kd_echorec.h, kd_re201.h) ->
 *   EMT 140, AKG BX20 or echo chamber (kd_plate.h, kd_bx20.h, kd_chamber.h) -> volume -> limiter
 *
 * Each machine has its page in docs/circuits (sources, every part, acceptance numbers) and its check in tools/circuits.
 * Pads: left half, notes 36 to 51, sixteen drums; right half, notes 52 to 67, sixteen rhythms that latch and combine.
 * 44100 Hz, 128 frames, stereo int16. API: plugin_api_v2_t, 8 fields, get_error = NULL.
 */
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <math.h>
#include <stdint.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846f
#endif

#define SAMPLE_RATE       44100.0f
#define BLOCK_SIZE        128
#define NUM_VOICES        16
#define NUM_RHYTHMS       16
#define RHYTHM_CYCLE      96    /* common multiple of the 12- and 16-step counts, and of the old engine's patterns */
#define ECHO_RING         196608     /* tape memory, 4.46 s: a whole note (1/1) at 60 BPM is 4 s */
#define OUT_1969          0.63f  /* brings the 1969 engine to the loudness of the old one, over the 16 rhythms */
#define NUM_RHYTHM_OPTS   17    /* Off + 16 rhythm patterns */
#define NUM_RHYTHM_SLOTS  8     /* simultaneous rhythm channels on Rhythms page */

/* Anti-denormal constant: ~1e-25 escapes ARM's denormal range (smallest normal
 * float32 is ~1.18e-38). Adding to filter states prevents 30-50× CPU stalls
 * during long decay tails. The DC offset introduced is below -500 dB → inaudible. */
#define DENORM_EPS  1.0e-25f

/* ──────────────────────────────────────────────────────────────────────────────
 * Forward declarations and small helpers
 * ────────────────────────────────────────────────────────────────────────────── */

static inline float clampf(float x, float lo, float hi) {
    return x < lo ? lo : (x > hi ? hi : x);
}

static inline float fast_tanh(float x) {
    /* Cheap rational approx, monotonic and bounded. */
    float x2 = x * x;
    return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}

/* Simple fast LCG random for analog drift — deterministic per instance */
static uint32_t rng_state = 0xC0FFEE42u;
static inline float rand_bipolar(void) {
    rng_state = rng_state * 1664525u + 1013904223u;
    return ((float)rng_state / (float)0x80000000u) - 1.0f;  /* -1 .. +1 */
}
static inline float rand_unipolar(void) {
    rng_state = rng_state * 1664525u + 1013904223u;
    return (float)rng_state / (float)0xFFFFFFFFu;  /* 0 .. +1 */
}
/* Approximate Gaussian via Central Limit Theorem (sum of 3 uniforms).
 * Output stddev ≈ 1.0, output range ≈ ±2 (clamped by sum). Cheaper than Box-Muller
 * (no logf/sqrtf), and the slight tail truncation is acoustically irrelevant.
 * Real component drift on 1969 ceramic caps is closer to Gaussian than uniform —
 * most hits cluster near nominal, occasional outliers feel like real instability. */
static inline float rand_gaussian(void) {
    float u1 = rand_bipolar();
    float u2 = rand_bipolar();
    float u3 = rand_bipolar();
    return (u1 + u2 + u3) * 0.5773502691896258f;  /* 1/sqrt(3) → unit stddev */
}

/* ──────────────────────────────────────────────────────────────────────────────
 * Biquad bandpass — the heart of every drum voice
 *   Cookbook BPF (constant 0 dB peak gain at f0).
 *   Triggered by impulse → rings at f0 with decay τ ≈ Q/(π·f0).
 * ────────────────────────────────────────────────────────────────────────────── */

typedef struct {
    float b0, b1, b2;   /* normalized */
    float a1, a2;
    float z1, z2;       /* state */
} biquad_t;

/* High-pass biquad (Audio EQ Cookbook). Q ~0.707 = Butterworth response. */
static void biquad_set_hpf(biquad_t *bq, float f0, float Q, float fs) {
    if (f0 < 20.0f) f0 = 20.0f;
    if (f0 > fs * 0.45f) f0 = fs * 0.45f;
    if (Q < 0.5f) Q = 0.5f;

    float w0    = 2.0f * M_PI * f0 / fs;
    float cos_w = cosf(w0);
    float sin_w = sinf(w0);
    float alpha = sin_w / (2.0f * Q);

    float b0 = (1.0f + cos_w) * 0.5f;
    float b1 = -(1.0f + cos_w);
    float b2 = (1.0f + cos_w) * 0.5f;
    float a0 = 1.0f + alpha;
    float a1 = -2.0f * cos_w;
    float a2 = 1.0f - alpha;

    float inv_a0 = 1.0f / a0;
    bq->b0 = b0 * inv_a0;
    bq->b1 = b1 * inv_a0;
    bq->b2 = b2 * inv_a0;
    bq->a1 = a1 * inv_a0;
    bq->a2 = a2 * inv_a0;
}

/* Low-shelf biquad (Audio EQ Cookbook). gain_db = ±N dB shelf around f0. */
static void biquad_set_lowshelf(biquad_t *bq, float f0, float gain_db, float fs) {
    if (f0 < 20.0f) f0 = 20.0f;
    if (f0 > fs * 0.45f) f0 = fs * 0.45f;

    float A     = powf(10.0f, gain_db / 40.0f);
    float w0    = 2.0f * M_PI * f0 / fs;
    float cos_w = cosf(w0);
    float sin_w = sinf(w0);
    /* S=1 for shelf slope (standard) */
    float alpha = sin_w * 0.5f * sqrtf((A + 1.0f / A) * (1.0f / 1.0f - 1.0f) + 2.0f);
    /* simplification: alpha = sin_w/2 * sqrt((A + 1/A)*(1/S - 1) + 2)  with S=1 → sqrt(2) */
    alpha = sin_w * 0.7071067811865476f;

    float two_sqrtA_alpha = 2.0f * sqrtf(A) * alpha;

    float b0 =       A * ((A + 1.0f) - (A - 1.0f) * cos_w + two_sqrtA_alpha);
    float b1 = 2.0f * A * ((A - 1.0f) - (A + 1.0f) * cos_w);
    float b2 =       A * ((A + 1.0f) - (A - 1.0f) * cos_w - two_sqrtA_alpha);
    float a0 =           ((A + 1.0f) + (A - 1.0f) * cos_w + two_sqrtA_alpha);
    float a1 = -2.0f *   ((A - 1.0f) + (A + 1.0f) * cos_w);
    float a2 =           ((A + 1.0f) + (A - 1.0f) * cos_w - two_sqrtA_alpha);

    float inv_a0 = 1.0f / a0;
    bq->b0 = b0 * inv_a0;
    bq->b1 = b1 * inv_a0;
    bq->b2 = b2 * inv_a0;
    bq->a1 = a1 * inv_a0;
    bq->a2 = a2 * inv_a0;
}

/* High-shelf biquad (Audio EQ Cookbook). gain_db = ±N dB shelf above f0. */
static void biquad_set_highshelf(biquad_t *bq, float f0, float gain_db, float fs) {
    if (f0 < 20.0f) f0 = 20.0f;
    if (f0 > fs * 0.45f) f0 = fs * 0.45f;

    float A     = powf(10.0f, gain_db / 40.0f);
    float w0    = 2.0f * M_PI * f0 / fs;
    float cos_w = cosf(w0);
    float sin_w = sinf(w0);
    float alpha = sin_w * 0.7071067811865476f;  /* S=1 */

    float two_sqrtA_alpha = 2.0f * sqrtf(A) * alpha;

    float b0 =       A * ((A + 1.0f) + (A - 1.0f) * cos_w + two_sqrtA_alpha);
    float b1 = -2.0f * A * ((A - 1.0f) + (A + 1.0f) * cos_w);
    float b2 =       A * ((A + 1.0f) + (A - 1.0f) * cos_w - two_sqrtA_alpha);
    float a0 =           ((A + 1.0f) - (A - 1.0f) * cos_w + two_sqrtA_alpha);
    float a1 =  2.0f *   ((A - 1.0f) - (A + 1.0f) * cos_w);
    float a2 =           ((A + 1.0f) - (A - 1.0f) * cos_w - two_sqrtA_alpha);

    float inv_a0 = 1.0f / a0;
    bq->b0 = b0 * inv_a0;
    bq->b1 = b1 * inv_a0;
    bq->b2 = b2 * inv_a0;
    bq->a1 = a1 * inv_a0;
    bq->a2 = a2 * inv_a0;
}

static inline float biquad_tick(biquad_t *bq, float in) {
    /* Direct Form II Transposed — numerically robust */
    float out = bq->b0 * in + bq->z1;
    bq->z1   = bq->b1 * in - bq->a1 * out + bq->z2;
    bq->z2   = bq->b2 * in - bq->a2 * out + DENORM_EPS;  /* anti-denormal */
    return out;
}

static inline void biquad_reset(biquad_t *bq) {
    bq->z1 = bq->z2 = 0.0f;
}

/* Drums: the 1969 circuit itself (kd_drummer1.h). The eight level groups are its eight knobs. */
#include "kd_drummer1.h"
#include "kd_rhythm.h"
#include "kd_v72.h"
#include "kd_tape.h"
#include "kd_synthi.h"
#include "kd_phase90.h"
#include "kd_emt156.h"
#include "kd_ep3.h"
#include "kd_echorec.h"
#include "kd_re201.h"
#include "kd_plate.h"
#include "kd_chamber.h"
#include "kd_bx20.h"
#include "kd_classic.h"
#define VOICE_GROUP_BASS    0
#define VOICE_GROUP_CONGA   1
#define VOICE_GROUP_TOM1    2
#define VOICE_GROUP_TOM2    3
#define VOICE_GROUP_CLAVES  4
#define VOICE_GROUP_SNARE   5
#define VOICE_GROUP_COWBELL 6
#define VOICE_GROUP_CYMBALS 7
#define NUM_GROUPS          8

/* ──────────────────────────────────────────────────────────────────────────────
 * Pad MIDI mapping (Move Drum Kit template)
 *
 * The Drum Kit template numbers the 32 pads as two 4×4 blocks of 16:
 *   Left  half (cols 0-3, all rows): notes 36-51 — 16 drum voice triggers
 *   Right half (cols 4-7, all rows): notes 52-67 — 16 rhythm pattern toggles
 *
 *   Right block layout (rhythms in panel order):
 *     Row 4 (top):    [Rock  ][SlowRck][Shake ][R&Blues]   notes 64-67
 *     Row 3:          [Rumba ][Samba  ][Mambo ][BossaN ]   notes 60-63
 *     Row 2:          [Swing ][Slow   ][Beguin][ChaCha ]   notes 56-59
 *     Row 1 (bot):    [Waltz ][Tango  ][Polka ][PasoD  ]   notes 52-55
 *
 * Voice triggers are momentary (one-shot). Rhythm pads are LATCHING — first
 * press activates, second press deactivates. Multiple rhythms can be active
 * simultaneously and add up through the machine's own wiring (kd_rhythm.h).
 * ────────────────────────────────────────────────────────────────────────────── */

/* Map note → voice index (0..15) if it's a left-half pad, else -1 */
static int note_to_voice_idx(int note) {
    if (note < 36 || note > 51) return -1;
    return note - 36;
}

/* Map note → rhythm index (0..15) if it's a right-half pad, else -1 */
static int note_to_rhythm_idx(int note) {
    if (note < 52 || note > 67) return -1;
    return note - 52;
}

/* The rhythms are the wiring of the machine itself: kd_rhythm.h. */

/* Controls of the machines themselves, on two extra pages (Echo, Studio). Neutral by default. n = 0: a value from 0 to 1 */
enum { MO_MOTOR, MO_RE_HEADS, MO_RE_BASS, MO_RE_TREBLE, MO_DRUM_HEADS, MO_DRUM_TONE, MO_PLEX_BODY, MO_PLEX_PREAMP, MO_COMP_REL, MO_COMP_MODE, MO_PH_SPEED, MO_PH_TYPE, MO_PH_PAIR, MO_TAPE_SPEED, NUM_MACHINE_OPTS };
static const struct { const char *key, *label, *opt[12]; int n; float def; } MACHINE_OPTS[NUM_MACHINE_OPTS] = {
    {"echo_motor", "Motor", {"Real", "Quick"}, 2, 0.00f},
    {"space_heads", "RE Heads", {"1+2+3", "3", "2", "1", "2+3", "1+2", "1+3"}, 7, 0.00f},
    {"space_bass", "RE Bass", {"0"}, 0, 0.50f},
    {"space_treble", "RE Treble", {"0"}, 0, 0.50f},
    {"drum_heads", "Drum Heads", {"1", "2", "3", "4", "1+2", "2+3", "3+4", "1+3", "2+4", "1+2+3", "2+3+4", "All"}, 12, 3.00f},
    {"drum_tone", "Drum Tone", {"Low", "Mid", "High"}, 3, 1.00f},
    {"plex_body", "EP Body", {"0"}, 0, 1.00f},
    {"", "", {"Off", "On"}, 2, 1.00f},                 /* was EP Preamp, now always on. Its place in the saved sets stays */
    {"comp_release", "Comp Rel", {"Auto", "Fast", "Medium", "Slow"}, 4, 0.00f},
    {"comp_mode", "Comp Mode", {"Both", "Limiter", "Comp"}, 3, 0.00f},
    {"phaser_speed", "Ph Speed", {"0"}, 0, 0.00f},
    {"phaser_type", "Ph Type", {"Script", "Block"}, 2, 0.00f},
    {"phaser_pair", "Ph Pair", {"Locked", "Free"}, 2, 0.00f},
    {"tape_speed", "Tape Spd", {"38 cm/s", "76 cm/s"}, 2, 0.00f},
};
static int machine_opt(const char *key) { if (key[0]) for (int i = 0; i < NUM_MACHINE_OPTS; i++) if (strcmp(key, MACHINE_OPTS[i].key) == 0) return i; return -1; }
static float machine_opt_hold(int i, float v) { int n = MACHINE_OPTS[i].n; return n ? (float)(int)clampf(v + 0.5f, 0.0f, (float)n - 0.5f) : clampf(v, 0.0f, 1.0f); }
static float phaser_speed_hz(float v) { return v < 0.005f ? 0.0f : 0.05f * powf(92.0f, v); }        /* 0 = the Phaser knob sets it; else 0.05 to 4.6 Hz, the pedal's range */

/* The three echo machines share one tape memory; only one runs. Each is a mono machine with its own header and page in docs/circuits. */
typedef struct {
    union { kd_ep3_t ep3; kd_echorec_t echorec; kd_re201_t re201; } m;
    float ring[ECHO_RING];
    int   type;                           /* the machine that is threaded, -1 = none (asleep: Delay Mix at 0) */
    int   land;                           /* 1: the next time lands at once (new machine, loaded set) */
    float gain;                           /* fades the wet signal out before a change of machine */
    float side;                           /* left minus right, after the Echoplex's loss of highs */
} echo_t;

/* The three reverbs share one memory; only one runs, none at Reverb Mix 0. Mono in, stereo out. */
typedef struct {
    union { kd_plate_t plate; kd_bx20_t bx20; kd_chamber_t chamber; } m;
    int   type;                           /* 0 plate, 1 spring, 2 chamber; -1 = asleep */
    float gain;                           /* fades the wet signal out before a change */
} reverb_t;

/* Forward-declared state structs for Attitude and bus compressor (functions
 * implemented further down to keep the file's high-level grouping). */
typedef struct {                          /* mono up to the phaser: the drums are one signal */
    kd_v72_t v72;                         /* Telefunken V72: two tubes, three coils, one feedback loop */
    kd_a80_t a80;                         /* Studer A80: record EQ, tape, playback, head bump */
    biquad_t hpf, body, air;              /* EQ */
    kd_synthi_t filter;                   /* EMS Synthi: diode ladder, unequal halves, output transistor */
    kd_phase90_t phaser;                  /* two MXR Phase 90, left and right */
} attitude_state_t;


/* ──────────────────────────────────────────────────────────────────────────────
 * Instance state
 * ────────────────────────────────────────────────────────────────────────────── */

typedef struct {
    /* === Engine switch: the 1969 circuits, or the whole old instrument (kd_classic.c) === */
    void         *classic;
    int           engine;                 /* what the menu asks: 0 = 1969, 1 = Old */
    int           engine_on;              /* what is playing */
    int           fade_in;                /* first block after a switch */
    int           played;                 /* 0 until the first block: a set that loads before it starts on its own engine */
    int           wash;                   /* the resting engine is being emptied: position, -1 = done */

    /* === voices === */
    kd_drums_t    drums;
    int           tune_next;              /* voices are retuned a few per block while All Decay moves */

    /* === sequencer ===
     * rhythm_slots: 8 independent "rhythm channels", each holding either -1
     * (Off) or a rhythm index 0..15. The sequencer ORs together the patterns
     * referenced by all active slots — duplicates are naturally merged into
     * one. Right pads manipulate slots: pressing rhythm N → if N is already
     * in a slot, that slot is cleared; otherwise N takes the first free slot.
     * The 8-slot cap means you can have at most 8 distinct rhythms running.   */
    int           rhythm_slots[NUM_RHYTHM_SLOTS];
    int           clock_step;             /* 0..RHYTHM_CYCLE-1, advances at step rate */
    float         clock_phase;            /* 0..1, advances per-sample, wraps each step */
    float         clock_inc;              /* per-sample increment based on tempo */
    int           slow_step, slow_sync;   /* Slow Rock's own step, 0..143, and the tempo mode it was counted in */
    int           sync_to_host;           /* 0 = free, 1 = sync (uses host MIDI clock) */
    int           midi_clock_pulses;      /* counter for 24 PPQN host clock */

    /* === group levels (Menu 1) === */
    float         level[NUM_GROUPS];

    /* === FX (Menu 2) === */
    float         delay_mix, delay_time_norm, delay_fb;
    float         reverb_mix, reverb_decay, reverb_tone;
    float         bus_comp;              /* 0..1 — EMT 156 / Neumann broadcast limiter macro */
    float         all_decay;            /* 0..1 → 1.0× to 4.0× decay multiplier */
    echo_t        echo;
    reverb_t      reverb;
    kd_emt156_t    comp;                  /* EMT 156 */

    /* === Attitude (Menu 3) — pre-FX studio chain coloration === */
    float         preamp_drive;          /* 0..1 — V72/V76 tube preamp drive */
    float         tape_amount;           /* 0..1 — Studer A80 tape print */
    float         hpf_freq;              /* Hz — 30..500 */
    float         eq_body;               /* dB — -6..+6 (low shelf 80 Hz) */
    float         eq_air;                /* dB — -6..+6 (high shelf 6 kHz) */
    float         filter_cutoff;         /* Hz — 100..15000 */
    float         filter_reso;           /* 0..1 — Q from 0.5..10 */
    float         phaser_amount;         /* 0..1 — Phase 90 macro (depth+rate+wet) */
    attitude_state_t attitude;

    /* === General (Menu 4) === */
    float         tempo_bpm;
    int           limiter_on;
    int           delay_type;            /* 0=Tape, 1=Magnetic, 2=Space */
    float         drift_amount;
    /* Continuous slow drift baseline — random walk that the whole machine drifts
     * on, like a tape transport's pitch slowly wandering during a take. The
     * per-trigger Gaussian jitter (in voice_retune) perturbs around this baseline. */
    float         drift_slow_target;
    float         drift_slow_value;       /* current slewed value, ±1 nominal */
    int           reverb_type;            /* 0=Plate, 1=Spring, 2=Chamber */
    float         master_vol;
    float         density;

    /* === Delay sync mode (menu-only) === */
    int           delay_sync;            /* 0 = Free (ms), 1 = Synced (tempo divisions) */

    float         mopt[NUM_MACHINE_OPTS];         /* controls of the machines (Echo and Studio pages) */

    /* === current page (for knob overlay routing) === */
    int           current_page;          /* into KNOB_MAP_PAGE */

    /* === Smoothed knob params (10 ms time constant @ block rate) ===
     * Each smoothed value tracks its target via a one-pole filter applied
     * per-block in render_block. All audio-rate compute paths read the
     * *_s versions so knob movements never click.                              */
    float         level_s[NUM_GROUPS];
    float         delay_mix_s, delay_time_s, delay_fb_s;
    float         reverb_mix_s, reverb_decay_s, reverb_tone_s;
    float         bus_comp_s, all_decay_s;
    float         preamp_drive_s, tape_amount_s;
    float         hpf_freq_s, eq_body_s, eq_air_s;
    float         filter_cutoff_s, filter_reso_s, phaser_amount_s;
    float         master_vol_s, density_s;
} kd_inst_t;

/* ──────────────────────────────────────────────────────────────────────────────
 * Voice helpers
 * ────────────────────────────────────────────────────────────────────────────── */

static float all_decay_times(float knob) { return powf(100.0f, knob); }     /* 1 to 100 times the ring of the recorded machine */

static void voice_trigger(kd_inst_t *inst, int i, float velocity) {
    if (i < 0 || i >= NUM_VOICES) return;
    /* Drift, two layers: the whole machine wanders by 3 cents, and every hit finds the capacitors
     * a little elsewhere (up to 14 cents rms at 100 %). Both move all capacitors of the voice. */
    float cents = inst->drift_amount > 0.0f ? inst->drift_slow_value * 3.0f + inst->drift_amount * 25.0f * rand_gaussian() : 0.0f;
    kd_drums_tune(&inst->drums, i, exp2f(cents / 1200.0f), all_decay_times(inst->all_decay_s));
    kd_drums_trigger(&inst->drums, i, clampf(velocity, 0.0f, 1.0f));
}

/* ──────────────────────────────────────────────────────────────────────────────
 * Tempo / clock helpers
 * ────────────────────────────────────────────────────────────────────────────── */

static void update_clock_inc(kd_inst_t *inst) {
    /* One full revolution per 16th note → 16 steps per beat.
     * step_hz = bpm/60 × 4   (4 sixteenths per beat)
     * inc = step_hz / Fs */
    float step_hz = inst->tempo_bpm * 4.0f / 60.0f;
    inst->clock_inc = step_hz / SAMPLE_RATE;
}

/* ──────────────────────────────────────────────────────────────────────────────
 * Sequencer step — fire all voices that should trigger on this step
 * ────────────────────────────────────────────────────────────────────────────── */

/* Slow Rock is a 12/8 rhythm: two beats of six steps. So that its bar fits a 4/4 set, it goes at six steps a beat while the
 * others go at four; both are read from the same clock, so they meet on every beat. In the machine one counter drives all. [choice] */
#define SLOW_ROCK 13
static int slow_rock_step(const kd_inst_t *inst) {
    if (inst->clock_step < 0) return -1;
    if (inst->sync_to_host) return (inst->clock_step * 6 + (inst->midi_clock_pulses > 5 ? 5 : inst->midi_clock_pulses)) >> 2;   /* 4 clocks a step */
    return (inst->clock_step * 3 + (int)(inst->clock_phase * 3.0f)) >> 1;
}

/* step: a new sixteenth, or -1. slow: a new step of Slow Rock, or -1 */
static void sequencer_step(kd_inst_t *inst, int step, int slow) {
    /* The 8 rhythm slots as a mask: the same rhythm in two slots counts once */
    uint32_t mask = 0; uint16_t hits = 0;
    for (int s = 0; s < NUM_RHYTHM_SLOTS; s++) {
        int r = inst->rhythm_slots[s];
        if (r >= 0 && r < NUM_RHYTHMS) mask |= 1u << r;
    }

    /* The matrix knows one loudness. Waltz shortens the count of all to 12; buttons pressed together also share
     * their wires, as in the machine. Density is ours: the chance that a hit is played. */
    uint32_t slow_rock = mask & (1u << SLOW_ROCK); mask &= ~(1u << SLOW_ROCK);
    if (mask && step >= 0) hits |= kd_rhythm_step(mask, step % kd_rhythm_len(mask), 1);
    if (slow_rock && slow >= 0) hits |= kd_rhythm_step(slow_rock, slow % 12, 1);
    for (int v = 0; v < 9; v++)
        if ((hits >> v & 1) && rand_unipolar() <= inst->density_s) voice_trigger(inst, v, 1.0f);
}

/* Attitude: the studio chain in front of the effects. V72 preamp, A80 tape, EQ, filter, phaser. Each machine has its own header
 * and its own page in docs/circuits. Mono up to the phaser. */
static void attitude_init(attitude_state_t *a) {
    memset(a, 0, sizeof(*a));
    kd_v72_init(&a->v72, SAMPLE_RATE);
    kd_a80_init(&a->a80, SAMPLE_RATE);
    kd_synthi_init(&a->filter, SAMPLE_RATE);
    kd_phase90_init(&a->phaser, SAMPLE_RATE);
    biquad_set_hpf      (&a->hpf,    60.0f, 0.707f, SAMPLE_RATE);
    biquad_set_lowshelf (&a->body,   80.0f, 0.0f,   SAMPLE_RATE);
    biquad_set_highshelf(&a->air,  6000.0f, 0.0f,   SAMPLE_RATE);
}

/* The studio chain, a block at a time: preamp, tape, EQ, filter in mono, then the phaser opens it to left and right */
static void attitude_process(attitude_state_t *a, float *x, float *l, float *r, int n) {
    kd_v72_process(&a->v72, x, n);
    kd_a80_process(&a->a80, x, n);
    for (int i = 0; i < n; i++) x[i] = biquad_tick(&a->air, biquad_tick(&a->body, biquad_tick(&a->hpf, x[i])));
    kd_synthi_process(&a->filter, x, n);
    kd_phase90_process(&a->phaser, x, l, r, n);
}

/* ---- Echo: Echoplex EP-3, Binson Echorec, Roland RE-201 ---- */
static void echo_init(echo_t *e) { e->type = -1; e->land = 1; e->gain = 0.0f; }

static float echo_seconds(float knob) { return 0.010f * powf(100.0f, knob); }     /* Delay Time, 10 ms to 1 s */

/* in: stereo, out: left and right after Delay Mix. synced: the time comes from the tempo and lands at once */
static void echo_process(echo_t *e, const float *o, int type, float seconds, int synced, float feedback, float mix, float *l, float *r, int n) {
    float in[BLOCK_SIZE], wet[BLOCK_SIZE], dry[BLOCK_SIZE];
    if (mix < 0.0005f && e->gain <= 0.0f) { e->type = -1; return; }                /* asleep: nothing from before can be heard after init */
    if (e->type != type && e->gain <= 0.0f) {
        if (type == 0) kd_ep3_init(&e->m.ep3, e->ring, ECHO_RING, SAMPLE_RATE); else if (type == 1) kd_echorec_init(&e->m.echorec, e->ring, ECHO_RING, SAMPLE_RATE); else kd_re201_init(&e->m.re201, e->ring, ECHO_RING, SAMPLE_RATE);
        e->type = type; e->land = 1; e->side = 0.0f;
    }
    float g0 = e->gain, g1 = e->type == type && mix >= 0.0005f ? 1.0f : 0.0f; e->gain = g1;
    int snap = synced || e->land, glide = o[MO_MOTOR] < 0.5f, preamp = e->type == 0; e->land = 0;
    if (!glide) snap = 1;                                     /* Quick: a new time lands within 30 ms */
    for (int i = 0; i < n; i++) in[i] = 0.5f * (l[i] + r[i]);
    if (e->type == 0)      { kd_ep3_set(&e->m.ep3, seconds, feedback, o[MO_PLEX_BODY], preamp, 1, 1.0f, glide, snap); kd_ep3_process(&e->m.ep3, in, wet, dry, n); }
    else if (e->type == 1) { kd_echorec_set(&e->m.echorec, seconds, feedback, (int)o[MO_DRUM_HEADS], (int)o[MO_DRUM_TONE], 1.0f, glide, snap); kd_echorec_process(&e->m.echorec, in, wet, dry, n); }
    else                   { kd_re201_set(&e->m.re201, seconds, feedback, (int)o[MO_RE_HEADS], o[MO_RE_BASS], o[MO_RE_TREBLE], 0, 1.0f, 1.0f, glide, snap); kd_re201_process(&e->m.re201, in, wet, dry, n); }
    if (preamp)                                               /* the Echoplex's own input stage: the dry sound goes through it too, faded in and out with the machine */
        for (int i = 0; i < n; i++) {
            float g = g0 + (g1 - g0) * (float)i / (float)n; e->side += 0.384f * (0.5f * (l[i] - r[i]) - e->side);      /* the machine is mono. What differs left and right takes the same loss of highs (3.4 kHz) [choice] */
            l[i] += g * (dry[i] + e->side - l[i]); r[i] += g * (dry[i] - e->side - r[i]);
        }
    for (int i = 0; i < n; i++) { float w = wet[i] * mix * (g0 + (g1 - g0) * (float)i / (float)n); l[i] = l[i] * (1.0f - mix) + w; r[i] = r[i] * (1.0f - mix) + w; }
}

/* ---- Reverb: EMT 140 plate, AKG BX20 spring, echo chamber ---- */
static void reverb_init(reverb_t *v) { v->type = -1; v->gain = 0.0f; }

static void reverb_process(reverb_t *v, int type, float decay, float tone, float mix, float *l, float *r, int n) {
    float in[BLOCK_SIZE], wl[BLOCK_SIZE], wr[BLOCK_SIZE]; int fresh = 0;
    if (mix < 0.0005f && v->gain <= 0.0f) { v->type = -1; return; }
    if (v->type != type && v->gain <= 0.0f) {
        if (type == 0) kd_plate_init(&v->m.plate, SAMPLE_RATE); else if (type == 1) kd_bx20_init(&v->m.bx20, SAMPLE_RATE); else kd_chamber_init(&v->m.chamber, SAMPLE_RATE);
        v->type = type; fresh = 1;
    }
    float g0 = v->gain, g1 = v->type == type && mix >= 0.0005f ? 1.0f : 0.0f; v->gain = g1;
    for (int i = 0; i < n; i++) in[i] = 0.5f * (l[i] + r[i]);
    if (v->type == 0)      { kd_plate_set(&v->m.plate, decay, tone, fresh);     kd_plate_process(&v->m.plate, in, wl, wr, n); }
    else if (v->type == 1) { kd_bx20_set(&v->m.bx20, decay, tone, fresh);       kd_bx20_process(&v->m.bx20, in, wl, wr, n); }
    else                   { kd_chamber_set(&v->m.chamber, decay, tone, fresh); kd_chamber_process(&v->m.chamber, in, wl, wr, n); }
    for (int i = 0; i < n; i++) { float g = mix * (g0 + (g1 - g0) * (float)i / (float)n); l[i] = l[i] * (1.0f - mix) + wl[i] * g; r[i] = r[i] * (1.0f - mix) + wr[i] * g; }
}

/* ──────────────────────────────────────────────────────────────────────────────
 * Knob mapping table — for popup overlay (knob_N_name / knob_N_value)
 * ────────────────────────────────────────────────────────────────────────────── */

typedef struct { const char *key; const char *label; } knob_def_t;

/* in the order of the menu; set_param("_level") picks the page */
static const knob_def_t KNOB_MAP_PAGE[7][8] = {
    {   /* Kraut */
        {"lvl_bass",       "Bass"},
        {"lvl_conga",      "Conga"},
        {"lvl_tom1",       "Tom 1"},
        {"lvl_tom2",       "Tom 2"},
        {"lvl_claves",     "Claves"},
        {"lvl_snare",      "Snare"},
        {"lvl_cowbell",    "Cow Bell"},
        {"lvl_cymbals",    "Cymbals"},
    },
    {   /* Rhythms */
        {"rhythm_1",       "Rhythm 1"},
        {"rhythm_2",       "Rhythm 2"},
        {"rhythm_3",       "Rhythm 3"},
        {"rhythm_4",       "Rhythm 4"},
        {"rhythm_5",       "Rhythm 5"},
        {"rhythm_6",       "Rhythm 6"},
        {"rhythm_7",       "Rhythm 7"},
        {"rhythm_8",       "Rhythm 8"},
    },
    {   /* FX */
        {"delay_mix",      "Delay Mix"},
        {"delay_time",     "Delay Time"},
        {"delay_fb",       "Delay Fdbk"},
        {"delay_type",     "Delay Type"},
        {"reverb_mix",     "Reverb Mix"},
        {"reverb_decay",   "Reverb Dcy"},
        {"reverb_tone",    "Reverb Tone"},
        {"reverb_type",    "Reverb Mode"},
    },
    {   /* Attitude */
        {"preamp_drive",   "Drive"},
        {"hpf_freq",       "HPF"},
        {"eq_body",        "Body"},
        {"eq_air",         "Air"},
        {"filter_cutoff",  "Cutoff"},
        {"filter_reso",    "Reso"},
        {"phaser_amount",  "Phaser"},
        {"all_decay",      "All Decay"},
    },
    {   /* Echo */
        {"echo_motor",     "Motor"},
        {"space_heads",    "RE Heads"},
        {"space_bass",     "RE Bass"},
        {"space_treble",   "RE Treble"},
        {"drum_heads",     "Drum Heads"},
        {"drum_tone",      "Drum Tone"},
        {"plex_body",      "EP Body"},
        {"delay_sync",     "Delay Sync"},
    },
    {   /* Studio */
        {"comp_release",   "Comp Rel"},
        {"comp_mode",      "Comp Mode"},
        {"phaser_speed",   "Ph Speed"},
        {"phaser_type",    "Ph Type"},
        {"phaser_pair",    "Ph Pair"},
        {"tape_speed",     "Tape Spd"},
        {"bus_comp",       "Bus Comp"},
        {"tape_amount",    "Tape"},
    },
    {   /* General */
        {"tempo",          "Tempo"},
        {"tempo_mode",     "Tempo Mode"},
        {"drift",          "Drift"},
        {"limiter",        "Limiter"},
        {"master_vol",     "M.Volume"},
        {"density",        "Density"},
    },
};
static const char *const PAGE_NAMES[7] = {"Kraut", "Rhythms", "FX", "Attitude", "Echo", "Studio", "General"};

/* ──────────────────────────────────────────────────────────────────────────────
 * Lifecycle
 * ────────────────────────────────────────────────────────────────────────────── */

typedef struct {
    uint32_t api_version; int sample_rate, frames_per_block; uint8_t *mapped_memory;
    int audio_out_offset, audio_in_offset; void (*log)(const char *);
    int (*midi_send_internal)(const uint8_t *, int); int (*midi_send_external)(const uint8_t *, int);
    int (*get_clock_status)(void); void *mod_emit_value, *mod_clear_source, *mod_host_ctx;
    float (*get_bpm)(void);
} kd_host_t;
static const kd_host_t *g_host;

/* the smoothed copies jump to the knobs: at start, and when a set is loaded before anything has played */
static void settle_knobs(kd_inst_t *inst) {
    for (int i = 0; i < NUM_GROUPS; i++) inst->level_s[i] = inst->level[i];
    inst->delay_mix_s     = inst->delay_mix;
    inst->delay_time_s    = inst->delay_time_norm;
    inst->delay_fb_s      = inst->delay_fb;
    inst->reverb_mix_s    = inst->reverb_mix;
    inst->reverb_decay_s  = inst->reverb_decay;
    inst->reverb_tone_s   = inst->reverb_tone;
    inst->bus_comp_s      = inst->bus_comp;
    inst->all_decay_s     = inst->all_decay;
    inst->preamp_drive_s  = inst->preamp_drive;
    inst->tape_amount_s   = inst->tape_amount;
    inst->hpf_freq_s      = inst->hpf_freq;
    inst->eq_body_s       = inst->eq_body;
    inst->eq_air_s        = inst->eq_air;
    inst->filter_cutoff_s = inst->filter_cutoff;
    inst->filter_reso_s   = inst->filter_reso;
    inst->phaser_amount_s = inst->phaser_amount;
    inst->master_vol_s    = inst->master_vol;
    inst->density_s       = inst->density;
}

static void *create_instance(const char *module_dir, const char *json_defaults) {
    (void)module_dir;
    (void)json_defaults;
    kd_inst_t *inst = (kd_inst_t *)calloc(1, sizeof(kd_inst_t));
    if (!inst) return NULL;
    inst->classic = kdc_create(g_host);
    if (!inst->classic) { free(inst); return NULL; }
    inst->wash = -1;

    /* Default group levels */
    inst->level[VOICE_GROUP_BASS]    = 0.85f;
    inst->level[VOICE_GROUP_CONGA]   = 0.65f;
    inst->level[VOICE_GROUP_TOM1]    = 0.70f;
    inst->level[VOICE_GROUP_TOM2]    = 0.70f;
    inst->level[VOICE_GROUP_CLAVES]  = 0.55f;
    inst->level[VOICE_GROUP_SNARE]   = 0.80f;
    inst->level[VOICE_GROUP_COWBELL] = 0.60f;
    inst->level[VOICE_GROUP_CYMBALS] = 0.55f;

    /* Default FX — fully dry by default; user dials in delay/reverb to taste */
    inst->delay_mix       = 0.0f;
    inst->delay_time_norm = 0.35f;
    inst->delay_fb        = 0.35f;
    inst->reverb_mix      = 0.0f;
    inst->reverb_decay    = 0.55f;
    inst->reverb_tone     = 0.50f;
    inst->bus_comp        = 0.0f;     /* off by default — let user dial in */
    inst->all_decay       = 0.0f;

    /* Default Attitude — clean by default; Drive/Tape stay off until user opts in */
    inst->preamp_drive    = 0.0f;
    inst->tape_amount     = 0.25f;
    inst->hpf_freq        = 60.0f;     /* Hz */
    inst->eq_body         = 0.0f;      /* dB */
    inst->eq_air          = 0.0f;      /* dB */
    inst->filter_cutoff   = 15000.0f;  /* Hz — effectively open */
    inst->filter_reso     = 0.20f;
    inst->phaser_amount   = 0.0f;      /* off */

    /* Default General */
    inst->tempo_bpm       = 120.0f;
    inst->sync_to_host    = 1;     /* Sync */
    inst->limiter_on      = 1;     /* On */
    inst->delay_type      = 0;     /* Tape (Echoplex EP-3) */
    inst->reverb_type     = 0;     /* Plate (EMT 140) */
    inst->drift_amount    = 0.15f;
    inst->master_vol      = 0.85f;
    inst->density         = 1.00f;     /* every hit is played */
    inst->delay_sync      = 0;         /* Free (ms) by default */
    for (int i = 0; i < NUM_RHYTHM_SLOTS; i++) inst->rhythm_slots[i] = -1;  /* all slots Off */

    for (int i = 0; i < NUM_MACHINE_OPTS; i++) inst->mopt[i] = MACHINE_OPTS[i].def;
    settle_knobs(inst);

    kd_drums_init(&inst->drums, SAMPLE_RATE);
    kd_drums_levels(&inst->drums, inst->level, 1);

    /* Init FX + Attitude + Compressor */
    echo_init(&inst->echo); 
    reverb_init(&inst->reverb);
    attitude_init(&inst->attitude);
    kd_v72_set(&inst->attitude.v72, inst->preamp_drive, 1);
    kd_a80_set(&inst->attitude.a80, inst->tape_amount, 1);
    kd_synthi_set(&inst->attitude.filter, inst->filter_cutoff, inst->filter_reso, 1);
    kd_phase90_set(&inst->attitude.phaser, inst->phaser_amount, 0.0f, 0, 0, 1);
    kd_emt156_init(&inst->comp, SAMPLE_RATE);

    update_clock_inc(inst);

    return inst;
}

static void destroy_instance(void *instance) {
    if (instance) kdc_destroy(((kd_inst_t *)instance)->classic);
    free(instance);
}

/* ──────────────────────────────────────────────────────────────────────────────
 * MIDI handling
 * ────────────────────────────────────────────────────────────────────────────── */

static void on_midi(void *instance, const uint8_t *msg, int len, int source) {
    kd_inst_t *inst = (kd_inst_t *)instance;
    if (len < 1) return;
    /* Clock and rhythm pads go to both engines, so that they stay together; drum pads only to the one that plays */
    int drum_pad = len >= 3 && (msg[0] & 0xF0) == 0x90 && note_to_voice_idx(msg[1]) >= 0;
    if (!drum_pad || inst->engine_on == 1) kdc_midi(inst->classic, msg, len, source);
    if (drum_pad && inst->engine_on == 1) return;

    uint8_t status = msg[0];

    /* MIDI clock messages */
    if (status == 0xF8) {
        /* 24 PPQN clock pulse */
        inst->midi_clock_pulses++;
        if (inst->sync_to_host) {
            /* 6 pulses per 16th note (24/4) */
            if (inst->midi_clock_pulses >= 6) {
                inst->midi_clock_pulses = 0;
                /* Advance step on the next sample boundary in render_block */
                inst->clock_phase = 1.0f;  /* trigger immediate step at top of next block */
            }
        }
        return;
    }
    if (status == 0xFA) {
        /* Start */
        /* The first clock after Start is the downbeat: it must play step 0. */
        inst->clock_step = -1;
        inst->clock_phase = inst->sync_to_host ? 0.0f : 1.0f;
        inst->midi_clock_pulses = 5;
        inst->slow_step = -1;
        return;
    }
    if (status == 0xFC) {
        /* Stop */
        return;
    }

    if (len < 3) return;
    uint8_t cmd   = status & 0xF0;
    uint8_t data1 = msg[1];
    uint8_t data2 = msg[2];

    if (cmd == 0x90 && data2 > 0) {
        /* Note On — Drum Kit template:
         *   left half  (36-51) → momentary voice trigger
         *   right half (52-67) → latching rhythm-pattern toggle via slots      */
        int voice = note_to_voice_idx(data1);
        if (voice >= 0) {
            voice_trigger(inst, voice, data2 / 127.0f);
            return;
        }
        int rhythm = note_to_rhythm_idx(data1);
        if (rhythm >= 0) {
            /* If rhythm is already in a slot, clear that slot (toggle-off).
             * Otherwise assign to the first free slot (toggle-on). When all
             * 8 slots are taken, the press is ignored.                          */
            int found = -1;
            for (int s = 0; s < NUM_RHYTHM_SLOTS; s++) {
                if (inst->rhythm_slots[s] == rhythm) { found = s; break; }
            }
            if (found >= 0) {
                inst->rhythm_slots[found] = -1;
            } else {
                for (int s = 0; s < NUM_RHYTHM_SLOTS; s++) {
                    if (inst->rhythm_slots[s] < 0) {
                        inst->rhythm_slots[s] = rhythm;
                        break;
                    }
                }
            }
            return;
        }
    }
    /* Note Off ignored: voices are one-shots, rhythm pads are toggle-on-press */
}

/* ──────────────────────────────────────────────────────────────────────────────
 * Parameter dispatch
 * ────────────────────────────────────────────────────────────────────────────── */

static int parse_enum(const char *val, const char *const *opts, int n_opts) {
    for (int i = 0; i < n_opts; i++) {
        if (strcmp(val, opts[i]) == 0) return i;
    }
    /* Numeric fallback, bounded — defends against corrupted state files
     * that might serialize an out-of-range index. */
    int i = atoi(val);
    if (i < 0 || i >= n_opts) i = 0;
    return i;
}

static const char *TEMPO_MODE_OPTS[2]  = {"Free", "Sync"};
static const char *ENGINE_OPTS[2]      = {"1969", "Old"};
static const char *LIMITER_OPTS[2]     = {"Off",  "On"};
static const char *DELAY_TYPE_OPTS[3]  = {"Tape", "Magnetic", "Space"};
static const char *REVERB_TYPE_OPTS[3] = {"Plate", "Spring", "Chamber"};
static const char *DELAY_SYNC_OPTS[2]  = {"Free", "Synced"};

/* Rhythm enum — index 0 = "Off", 1..16 = pattern indices (RHYTHMS[0..15]).
 * (NUM_RHYTHM_SLOTS is also declared in the top-of-file constants block so
 * kd_inst_t can reference it.) */
static const char *RHYTHM_OPTS[NUM_RHYTHM_OPTS] = {
    "Off", "Waltz", "Tango", "Polka", "Paso Doble", "Swing", "Slow", "Beguine",
    "Cha-Cha", "Rumba", "Samba", "Mambo", "Bossa-Nova", "Rock", "Slow Rock",
    "Shake", "R & Blues"
};

/* Tempo-divisions table for synced delay. notes_per_beat: 1/4 note = 1.0.
 *   delay_ms = 60000 / (bpm × notes_per_beat)
 * E.g. 1/4 @ 120 BPM = 500 ms; 1/16T @ 120 BPM = 83.3 ms.
 *
 * Ordered SHORTEST → LONGEST so knob position 0 = quickest echo (1/64),
 * knob position 1 = longest echo (1/1 = whole note). Matches user intuition
 * of "low knob = short time, high knob = long time".                          */
#define NUM_DIVISIONS 12
static const char *DIV_NAMES[NUM_DIVISIONS] = {
    "1/64", "1/32T", "1/32", "1/16T", "1/16", "1/8T",
    "1/8",  "1/4T",  "1/4",  "1/2T",  "1/2",  "1/1"
};
static const float DIV_NOTES_PER_BEAT[NUM_DIVISIONS] = {
    16.0f, 12.0f, 8.0f, 6.0f, 4.0f, 3.0f,
    2.0f,  1.5f,  1.0f, 0.75f, 0.5f, 0.25f
};

/* Map a normalized knob value (0..1) to a tempo division index */
static inline int knob_to_div_idx(float norm) {
    int idx = (int)(norm * (float)(NUM_DIVISIONS - 1) + 0.5f);
    if (idx < 0) idx = 0;
    if (idx >= NUM_DIVISIONS) idx = NUM_DIVISIONS - 1;
    return idx;
}
/* "nan" and "inf" read as numbers and pass every range check: a text that holds one is refused, for both engines */
static int holds_nan(const char *t) {
    for (; *t; t++) { int a = t[0] | 32, b = a ? t[1] | 32 : 0, c = t[1] ? t[2] | 32 : 0; if ((a == 'n' && b == 'a' && c == 'n') || (a == 'i' && b == 'n' && c == 'f')) return 1; }
    return 0;
}

static void set_param(void *instance, const char *key, const char *val) {
    kd_inst_t *inst = (kd_inst_t *)instance;
    if (!key || !val) return;

    if (holds_nan(val)) return;
    if (strcmp(key, "engine") == 0) { inst->engine = parse_enum(val, ENGINE_OPTS, 2); return; }
    int mo = machine_opt(key);
    if (mo >= 0) {
        float v = (float)atof(val); for (int i = 0; i < MACHINE_OPTS[mo].n; i++) if (strcmp(val, MACHINE_OPTS[mo].opt[i]) == 0) v = (float)i;
        inst->mopt[mo] = machine_opt_hold(mo, v); return;
    }
    kdc_set(inst->classic, key, val);                         /* both engines share every other control */

    /* Page navigation: Schwung sends set_param("_level", "<PageName>") */
    if (strcmp(key, "_level") == 0) {
        for (int i = 0; i < 7; i++) if (strcmp(val, PAGE_NAMES[i]) == 0) inst->current_page = i;
        return;
    }

    /* Voice levels */
    if (strcmp(key, "lvl_bass")    == 0) { inst->level[VOICE_GROUP_BASS]    = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "lvl_conga")   == 0) { inst->level[VOICE_GROUP_CONGA]   = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "lvl_tom1")    == 0) { inst->level[VOICE_GROUP_TOM1]    = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "lvl_tom2")    == 0) { inst->level[VOICE_GROUP_TOM2]    = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "lvl_claves")  == 0) { inst->level[VOICE_GROUP_CLAVES]  = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "lvl_snare")   == 0) { inst->level[VOICE_GROUP_SNARE]   = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "lvl_cowbell") == 0) { inst->level[VOICE_GROUP_COWBELL] = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "lvl_cymbals") == 0) { inst->level[VOICE_GROUP_CYMBALS] = clampf((float)atof(val), 0, 1); return; }

    /* FX */
    if (strcmp(key, "delay_mix")    == 0) { inst->delay_mix       = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "delay_time")   == 0) { inst->delay_time_norm = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "delay_fb")     == 0) { inst->delay_fb        = clampf((float)atof(val), 0, 1.0f); return; }
    if (strcmp(key, "reverb_mix")   == 0) { inst->reverb_mix      = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "reverb_decay") == 0) { inst->reverb_decay    = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "reverb_tone")  == 0) { inst->reverb_tone     = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "bus_comp")     == 0) { inst->bus_comp        = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "all_decay")    == 0) {
        inst->all_decay = clampf((float)atof(val), 0, 1);
        return;
    }

    /* Attitude */
    if (strcmp(key, "preamp_drive") == 0) { inst->preamp_drive = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "tape_amount")  == 0) { inst->tape_amount  = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "hpf_freq")     == 0) { inst->hpf_freq     = clampf((float)atof(val), 30.0f, 500.0f); return; }
    if (strcmp(key, "eq_body")      == 0) { inst->eq_body      = clampf((float)atof(val), -6.0f, 6.0f); return; }
    if (strcmp(key, "eq_air")       == 0) { inst->eq_air       = clampf((float)atof(val), -6.0f, 6.0f); return; }
    if (strcmp(key, "filter_cutoff")== 0) { inst->filter_cutoff= clampf((float)atof(val), 100.0f, 15000.0f); return; }
    if (strcmp(key, "filter_reso")  == 0) { inst->filter_reso  = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "phaser_amount")== 0) { inst->phaser_amount= clampf((float)atof(val), 0, 1); return; }

    /* General */
    if (strcmp(key, "tempo") == 0) {
        inst->tempo_bpm = clampf((float)atof(val), 60.0f, 200.0f);
        update_clock_inc(inst);
        return;
    }
    if (strcmp(key, "tempo_mode") == 0) {
        inst->sync_to_host = parse_enum(val, TEMPO_MODE_OPTS, 2);
        return;
    }
    if (strcmp(key, "drift")        == 0) { inst->drift_amount   = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "limiter")      == 0) { inst->limiter_on     = parse_enum(val, LIMITER_OPTS, 2); return; }
    if (strcmp(key, "delay_type")   == 0) { inst->delay_type     = parse_enum(val, DELAY_TYPE_OPTS, 3); return; }
    if (strcmp(key, "reverb_type")  == 0) {
        int t = parse_enum(val, REVERB_TYPE_OPTS, 3);
        inst->reverb_type = t;
        return;
    }
    if (strcmp(key, "master_vol")   == 0) { inst->master_vol     = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "density")      == 0) { inst->density        = clampf((float)atof(val), 0, 1); return; }
    if (strcmp(key, "delay_sync")   == 0) { inst->delay_sync     = parse_enum(val, DELAY_SYNC_OPTS, 2); return; }

    /* Rhythm slots — 8 enum knobs, each holds Off (idx 0) or a rhythm 1..16. */
    if (strncmp(key, "rhythm_", 7) == 0) {
        int slot = atoi(key + 7) - 1;
        if (slot < 0 || slot >= NUM_RHYTHM_SLOTS) return;
        int idx = parse_enum(val, RHYTHM_OPTS, NUM_RHYTHM_OPTS);
        inst->rhythm_slots[slot] = (idx <= 0) ? -1 : (idx - 1);
        return;
    }

    /* State serialization (deserialize). 41 fields = 32 original + delay_sync
     * + 8 rhythm slots. Older state strings parse the first 32 or 33 cleanly,
     * leaving newer fields at their defaults.                                  */
    if (strcmp(key, "state") == 0) {
        int tempo_mode_i, limiter_i, delay_type_i, reverb_type_i, delay_sync_i = 0;
        int rs[NUM_RHYTHM_SLOTS] = {-1, -1, -1, -1, -1, -1, -1, -1}, engine_i = 0;
        int n = sscanf(val,
            "%f %f %f %f %f %f %f %f "    /* 8 levels */
            "%f %f %f %f %f %f %f %f "    /* 8 fx */
            "%f %f %f %f %f %f %f %f "    /* 8 attitude */
            "%f %d %f %d %d %d %f %f "    /* 8 general */
            "%d "                          /* delay_sync */
            "%d %d %d %d %d %d %d %d "    /* 8 rhythm slots */
            "%d",                          /* engine: absent in sets saved before it existed */
            &inst->level[0], &inst->level[1], &inst->level[2], &inst->level[3],
            &inst->level[4], &inst->level[5], &inst->level[6], &inst->level[7],
            &inst->delay_mix, &inst->delay_time_norm, &inst->delay_fb,
            &inst->reverb_mix, &inst->reverb_decay, &inst->reverb_tone,
            &inst->bus_comp, &inst->all_decay,
            &inst->preamp_drive, &inst->tape_amount, &inst->hpf_freq,
            &inst->eq_body, &inst->eq_air,
            &inst->filter_cutoff, &inst->filter_reso, &inst->phaser_amount,
            &inst->tempo_bpm, &tempo_mode_i, &inst->drift_amount,
            &limiter_i, &delay_type_i, &reverb_type_i,
            &inst->master_vol, &inst->density,
            &delay_sync_i,
            &rs[0], &rs[1], &rs[2], &rs[3], &rs[4], &rs[5], &rs[6], &rs[7], &engine_i);
        /* sscanf writes straight into the instance: hold every value in its range, also after a short string */
        for (int i = 0; i < NUM_GROUPS; i++) inst->level[i] = clampf(inst->level[i], 0, 1);
        float *u[] = { &inst->delay_mix, &inst->delay_time_norm, &inst->delay_fb, &inst->reverb_mix, &inst->reverb_decay,
                       &inst->reverb_tone, &inst->bus_comp, &inst->all_decay, &inst->preamp_drive, &inst->tape_amount,
                       &inst->filter_reso, &inst->phaser_amount, &inst->drift_amount, &inst->master_vol, &inst->density };
        for (int i = 0; i < (int)(sizeof u / sizeof *u); i++) *u[i] = clampf(*u[i], 0, 1);
        inst->hpf_freq      = clampf(inst->hpf_freq, 30.0f, 500.0f);
        inst->eq_body       = clampf(inst->eq_body, -6.0f, 6.0f);
        inst->eq_air        = clampf(inst->eq_air,  -6.0f, 6.0f);
        inst->filter_cutoff = clampf(inst->filter_cutoff, 100.0f, 15000.0f);
        inst->tempo_bpm     = clampf(inst->tempo_bpm, 60.0f, 200.0f);
        if (n >= 32) {
            inst->sync_to_host = tempo_mode_i ? 1 : 0;
            inst->limiter_on   = limiter_i ? 1 : 0;
            inst->delay_type   = (delay_type_i  < 0 || delay_type_i  > 2) ? 0 : delay_type_i;
            inst->reverb_type  = (reverb_type_i < 0 || reverb_type_i > 2) ? 0 : reverb_type_i;
            update_clock_inc(inst);
            if (n >= 33) {
                if (delay_sync_i < 0 || delay_sync_i > 1) delay_sync_i = 0;
                inst->delay_sync = delay_sync_i;
            }
            if (n >= 41) {
                for (int s = 0; s < NUM_RHYTHM_SLOTS; s++) {
                    if (rs[s] < -1 || rs[s] >= NUM_RHYTHMS) rs[s] = -1;
                    inst->rhythm_slots[s] = rs[s];
                }
            }
            inst->engine = n >= 42 ? engine_i == 1 : 1;       /* a set from before the switch keeps the sound it was saved with */
            inst->echo.land = 1;
            /* the machines' controls follow the 42 fields; what an older set lacks takes its default */
            const char *at = val; char *end; int f = 0; for (; f < 42; f++) { strtof(at, &end); if (end == at) break; at = end; }
            for (int i = 0; i < NUM_MACHINE_OPTS; i++) { float v = f == 42 ? strtof(at, &end) : 0.0f; int has = f == 42 && end != at; inst->mopt[i] = machine_opt_hold(i, has && MACHINE_OPTS[i].key[0] ? v : MACHINE_OPTS[i].def); if (has) at = end; }
            if (!inst->played) { inst->engine_on = inst->engine; settle_knobs(inst); }
        }
        return;
    }
}

/* ──────────────────────────────────────────────────────────────────────────────
 * get_param — return values, knob overlays, chain_params, etc.
 * ────────────────────────────────────────────────────────────────────────────── */

/* The full chain_params JSON is too big for stack-allocated snprintf chains.
 * We embed it as a static const char* and use memcpy. */
static const char CHAIN_PARAMS_JSON[] =
"["
  "{\"key\":\"lvl_bass\",\"name\":\"Bass\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"lvl_conga\",\"name\":\"Conga\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"lvl_tom1\",\"name\":\"Tom 1\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"lvl_tom2\",\"name\":\"Tom 2\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"lvl_claves\",\"name\":\"Claves\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"lvl_snare\",\"name\":\"Snare\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"lvl_cowbell\",\"name\":\"Cow Bell\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"lvl_cymbals\",\"name\":\"Cymbals\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"delay_mix\",\"name\":\"Delay Mix\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"delay_time\",\"name\":\"Delay Time\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"delay_fb\",\"name\":\"Delay Fdbk\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"reverb_mix\",\"name\":\"Reverb Mix\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"reverb_decay\",\"name\":\"Reverb Dcy\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"reverb_tone\",\"name\":\"Reverb Tone\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"bus_comp\",\"name\":\"Bus Comp\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"all_decay\",\"name\":\"All Decay\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"preamp_drive\",\"name\":\"Drive\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"tape_amount\",\"name\":\"Tape\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"hpf_freq\",\"name\":\"HPF\",\"type\":\"float\",\"min\":30,\"max\":500,\"step\":1},"
  "{\"key\":\"eq_body\",\"name\":\"Body\",\"type\":\"float\",\"min\":-6,\"max\":6,\"step\":0.1},"
  "{\"key\":\"eq_air\",\"name\":\"Air\",\"type\":\"float\",\"min\":-6,\"max\":6,\"step\":0.1},"
  "{\"key\":\"filter_cutoff\",\"name\":\"Cutoff\",\"type\":\"float\",\"min\":100,\"max\":15000,\"step\":50},"
  "{\"key\":\"filter_reso\",\"name\":\"Reso\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"phaser_amount\",\"name\":\"Phaser\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"tempo\",\"name\":\"Tempo\",\"type\":\"float\",\"min\":60,\"max\":200,\"step\":1},"
  "{\"key\":\"tempo_mode\",\"name\":\"Tempo Mode\",\"type\":\"enum\",\"options\":[\"Free\",\"Sync\"]},"
  "{\"key\":\"drift\",\"name\":\"Drift\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"limiter\",\"name\":\"Limiter\",\"type\":\"enum\",\"options\":[\"Off\",\"On\"]},"
  "{\"key\":\"delay_type\",\"name\":\"Delay Type\",\"type\":\"enum\",\"options\":[\"Tape\",\"Magnetic\",\"Space\"]},"
  "{\"key\":\"reverb_type\",\"name\":\"Reverb Mode\",\"type\":\"enum\",\"options\":[\"Plate\",\"Spring\",\"Chamber\"]},"
  "{\"key\":\"master_vol\",\"name\":\"M.Volume\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"density\",\"name\":\"Density\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"echo_motor\",\"name\":\"Motor\",\"type\":\"enum\",\"options\":[\"Real\",\"Quick\"]},"
  "{\"key\":\"space_heads\",\"name\":\"RE Heads\",\"type\":\"enum\",\"options\":[\"1+2+3\",\"3\",\"2\",\"1\",\"2+3\",\"1+2\",\"1+3\"]},"
  "{\"key\":\"space_bass\",\"name\":\"RE Bass\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"space_treble\",\"name\":\"RE Treble\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"drum_heads\",\"name\":\"Drum Heads\",\"type\":\"enum\",\"options\":[\"1\",\"2\",\"3\",\"4\",\"1+2\",\"2+3\",\"3+4\",\"1+3\",\"2+4\",\"1+2+3\",\"2+3+4\",\"All\"]},"
  "{\"key\":\"drum_tone\",\"name\":\"Drum Tone\",\"type\":\"enum\",\"options\":[\"Low\",\"Mid\",\"High\"]},"
  "{\"key\":\"plex_body\",\"name\":\"EP Body\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"comp_release\",\"name\":\"Comp Rel\",\"type\":\"enum\",\"options\":[\"Auto\",\"Fast\",\"Medium\",\"Slow\"]},"
  "{\"key\":\"comp_mode\",\"name\":\"Comp Mode\",\"type\":\"enum\",\"options\":[\"Both\",\"Limiter\",\"Comp\"]},"
  "{\"key\":\"phaser_speed\",\"name\":\"Ph Speed\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
  "{\"key\":\"phaser_type\",\"name\":\"Ph Type\",\"type\":\"enum\",\"options\":[\"Script\",\"Block\"]},"
  "{\"key\":\"phaser_pair\",\"name\":\"Ph Pair\",\"type\":\"enum\",\"options\":[\"Locked\",\"Free\"]},"
  "{\"key\":\"tape_speed\",\"name\":\"Tape Spd\",\"type\":\"enum\",\"options\":[\"38 cm/s\",\"76 cm/s\"]},"
  "{\"key\":\"engine\",\"name\":\"Engine\",\"type\":\"enum\",\"options\":[\"1969\",\"Old\"]},"
  "{\"key\":\"delay_sync\",\"name\":\"Delay Sync\",\"type\":\"enum\",\"options\":[\"Free\",\"Synced\"]},"
  "{\"key\":\"rhythm_1\",\"name\":\"Rhythm 1\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
  "{\"key\":\"rhythm_2\",\"name\":\"Rhythm 2\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
  "{\"key\":\"rhythm_3\",\"name\":\"Rhythm 3\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
  "{\"key\":\"rhythm_4\",\"name\":\"Rhythm 4\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
  "{\"key\":\"rhythm_5\",\"name\":\"Rhythm 5\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
  "{\"key\":\"rhythm_6\",\"name\":\"Rhythm 6\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
  "{\"key\":\"rhythm_7\",\"name\":\"Rhythm 7\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
  "{\"key\":\"rhythm_8\",\"name\":\"Rhythm 8\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]}"
"]";

/* ui_hierarchy: returned from get_param so the Shadow UI gets it via DSP fallback path.
 * (The same JSON is also in module.json — both paths are needed.) */
static const char UI_HIERARCHY_JSON[] =
"{"
  "\"modes\":null,"
  "\"levels\":{"
    "\"root\":{"
      "\"name\":\"KD\","
      "\"knobs\":[\"lvl_bass\",\"lvl_conga\",\"lvl_tom1\",\"lvl_tom2\",\"lvl_claves\",\"lvl_snare\",\"lvl_cowbell\",\"lvl_cymbals\"],"
      "\"params\":["
        "{\"level\":\"Kraut\",\"label\":\"Kraut\"},"
        "{\"level\":\"Rhythms\",\"label\":\"Rhythms\"},"
        "{\"level\":\"FX\",\"label\":\"FX\"},"
        "{\"level\":\"Attitude\",\"label\":\"Attitude\"},"
        "{\"level\":\"Echo\",\"label\":\"Echo\"},"
        "{\"level\":\"Studio\",\"label\":\"Studio\"},"
        "{\"level\":\"General\",\"label\":\"General\"}"
      "]"
    "},"
    "\"Kraut\":{"
      "\"label\":\"Kraut\","
      "\"knobs\":[\"lvl_bass\",\"lvl_conga\",\"lvl_tom1\",\"lvl_tom2\",\"lvl_claves\",\"lvl_snare\",\"lvl_cowbell\",\"lvl_cymbals\"],"
      "\"params\":["
        "{\"key\":\"lvl_bass\",\"label\":\"Bass\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"lvl_conga\",\"label\":\"Conga\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"lvl_tom1\",\"label\":\"Tom 1\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"lvl_tom2\",\"label\":\"Tom 2\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"lvl_claves\",\"label\":\"Claves\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"lvl_snare\",\"label\":\"Snare\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"lvl_cowbell\",\"label\":\"Cow Bell\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"lvl_cymbals\",\"label\":\"Cymbals\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01}"
      "]"
    "},"
    "\"Rhythms\":{"
      "\"label\":\"Rhythms\","
      "\"knobs\":[\"rhythm_1\",\"rhythm_2\",\"rhythm_3\",\"rhythm_4\",\"rhythm_5\",\"rhythm_6\",\"rhythm_7\",\"rhythm_8\"],"
      "\"params\":["
        "{\"key\":\"rhythm_1\",\"label\":\"Rhythm 1\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
        "{\"key\":\"rhythm_2\",\"label\":\"Rhythm 2\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
        "{\"key\":\"rhythm_3\",\"label\":\"Rhythm 3\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
        "{\"key\":\"rhythm_4\",\"label\":\"Rhythm 4\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
        "{\"key\":\"rhythm_5\",\"label\":\"Rhythm 5\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
        "{\"key\":\"rhythm_6\",\"label\":\"Rhythm 6\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
        "{\"key\":\"rhythm_7\",\"label\":\"Rhythm 7\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]},"
        "{\"key\":\"rhythm_8\",\"label\":\"Rhythm 8\",\"type\":\"enum\",\"options\":[\"Off\",\"Waltz\",\"Tango\",\"Polka\",\"Paso Doble\",\"Swing\",\"Slow\",\"Beguine\",\"Cha-Cha\",\"Rumba\",\"Samba\",\"Mambo\",\"Bossa-Nova\",\"Rock\",\"Slow Rock\",\"Shake\",\"R & Blues\"]}"
      "]"
    "},"
    "\"FX\":{"
      "\"label\":\"FX\","
      "\"knobs\":[\"delay_mix\",\"delay_time\",\"delay_fb\",\"delay_type\",\"reverb_mix\",\"reverb_decay\",\"reverb_tone\",\"reverb_type\"],"
      "\"params\":["
        "{\"key\":\"delay_mix\",\"label\":\"Delay Mix\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"delay_time\",\"label\":\"Delay Time\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"delay_fb\",\"label\":\"Delay Fdbk\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"delay_type\",\"label\":\"Delay Type\",\"type\":\"enum\",\"options\":[\"Tape\",\"Magnetic\",\"Space\"]},"
        "{\"key\":\"reverb_mix\",\"label\":\"Reverb Mix\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"reverb_decay\",\"label\":\"Reverb Dcy\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"reverb_tone\",\"label\":\"Reverb Tone\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"reverb_type\",\"label\":\"Reverb Mode\",\"type\":\"enum\",\"options\":[\"Plate\",\"Spring\",\"Chamber\"]}"
      "]"
    "},"
    "\"Attitude\":{"
      "\"label\":\"Attitude\","
      "\"knobs\":[\"preamp_drive\",\"hpf_freq\",\"eq_body\",\"eq_air\",\"filter_cutoff\",\"filter_reso\",\"phaser_amount\",\"all_decay\"],"
      "\"params\":["
        "{\"key\":\"preamp_drive\",\"label\":\"Drive\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"hpf_freq\",\"label\":\"HPF\",\"type\":\"float\",\"min\":30,\"max\":500,\"step\":1},"
        "{\"key\":\"eq_body\",\"label\":\"Body\",\"type\":\"float\",\"min\":-6,\"max\":6,\"step\":0.1},"
        "{\"key\":\"eq_air\",\"label\":\"Air\",\"type\":\"float\",\"min\":-6,\"max\":6,\"step\":0.1},"
        "{\"key\":\"filter_cutoff\",\"label\":\"Cutoff\",\"type\":\"float\",\"min\":100,\"max\":15000,\"step\":50},"
        "{\"key\":\"filter_reso\",\"label\":\"Reso\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"phaser_amount\",\"label\":\"Phaser\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"all_decay\",\"label\":\"All Decay\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01}"
      "]"
    "},"
    "\"Echo\":{"
      "\"label\":\"Echo\","
      "\"knobs\":[\"echo_motor\",\"space_heads\",\"space_bass\",\"space_treble\",\"drum_heads\",\"drum_tone\",\"plex_body\",\"delay_sync\"],"
      "\"params\":["
        "{\"key\":\"echo_motor\",\"label\":\"Motor\",\"type\":\"enum\",\"options\":[\"Real\",\"Quick\"]},"
        "{\"key\":\"space_heads\",\"label\":\"RE Heads\",\"type\":\"enum\",\"options\":[\"1+2+3\",\"3\",\"2\",\"1\",\"2+3\",\"1+2\",\"1+3\"]},"
        "{\"key\":\"space_bass\",\"label\":\"RE Bass\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"space_treble\",\"label\":\"RE Treble\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"drum_heads\",\"label\":\"Drum Heads\",\"type\":\"enum\",\"options\":[\"1\",\"2\",\"3\",\"4\",\"1+2\",\"2+3\",\"3+4\",\"1+3\",\"2+4\",\"1+2+3\",\"2+3+4\",\"All\"]},"
        "{\"key\":\"drum_tone\",\"label\":\"Drum Tone\",\"type\":\"enum\",\"options\":[\"Low\",\"Mid\",\"High\"]},"
        "{\"key\":\"plex_body\",\"label\":\"EP Body\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"delay_sync\",\"label\":\"Delay Sync\",\"type\":\"enum\",\"options\":[\"Free\",\"Synced\"]}"
      "]"
    "},"
    "\"Studio\":{"
      "\"label\":\"Studio\","
      "\"knobs\":[\"comp_release\",\"comp_mode\",\"phaser_speed\",\"phaser_type\",\"phaser_pair\",\"tape_speed\",\"bus_comp\",\"tape_amount\"],"
      "\"params\":["
        "{\"key\":\"comp_release\",\"label\":\"Comp Rel\",\"type\":\"enum\",\"options\":[\"Auto\",\"Fast\",\"Medium\",\"Slow\"]},"
        "{\"key\":\"comp_mode\",\"label\":\"Comp Mode\",\"type\":\"enum\",\"options\":[\"Both\",\"Limiter\",\"Comp\"]},"
        "{\"key\":\"phaser_speed\",\"label\":\"Ph Speed\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"phaser_type\",\"label\":\"Ph Type\",\"type\":\"enum\",\"options\":[\"Script\",\"Block\"]},"
        "{\"key\":\"phaser_pair\",\"label\":\"Ph Pair\",\"type\":\"enum\",\"options\":[\"Locked\",\"Free\"]},"
        "{\"key\":\"tape_speed\",\"label\":\"Tape Spd\",\"type\":\"enum\",\"options\":[\"38 cm/s\",\"76 cm/s\"]},"
        "{\"key\":\"bus_comp\",\"label\":\"Bus Comp\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"tape_amount\",\"label\":\"Tape\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01}"
      "]"
    "},"
    "\"General\":{"
      "\"label\":\"General\","
      "\"knobs\":[\"tempo\",\"tempo_mode\",\"drift\",\"limiter\",\"master_vol\",\"density\"],"
      "\"params\":["
        "{\"key\":\"tempo\",\"label\":\"Tempo\",\"type\":\"float\",\"min\":60,\"max\":200,\"step\":1},"
        "{\"key\":\"tempo_mode\",\"label\":\"Tempo Mode\",\"type\":\"enum\",\"options\":[\"Free\",\"Sync\"]},"
        "{\"key\":\"drift\",\"label\":\"Drift\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"limiter\",\"label\":\"Limiter\",\"type\":\"enum\",\"options\":[\"Off\",\"On\"]},"
        "{\"key\":\"master_vol\",\"label\":\"M.Volume\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"density\",\"label\":\"Density\",\"type\":\"float\",\"min\":0,\"max\":1,\"step\":0.01},"
        "{\"key\":\"engine\",\"label\":\"Engine\",\"type\":\"enum\",\"options\":[\"1969\",\"Old\"]}"
      "]"
    "}"
  "}"
"}";

static int get_param(void *instance, const char *key, char *buf, int buf_len) {
    kd_inst_t *inst = (kd_inst_t *)instance;
    if (!key || !buf || buf_len <= 0) return -1;

    /* Large JSON returns via memcpy */
    if (strcmp(key, "chain_params") == 0) {
        int n = (int)sizeof(CHAIN_PARAMS_JSON) - 1;
        if (n > buf_len - 1) n = buf_len - 1;
        memcpy(buf, CHAIN_PARAMS_JSON, n);
        buf[n] = '\0';
        return n;
    }
    if (strcmp(key, "ui_hierarchy") == 0) {
        int n = (int)sizeof(UI_HIERARCHY_JSON) - 1;
        if (n > buf_len - 1) n = buf_len - 1;
        memcpy(buf, UI_HIERARCHY_JSON, n);
        buf[n] = '\0';
        return n;
    }

    /* Knob overlay: knob_N_name / knob_N_value (page-aware) */
    if (strncmp(key, "knob_", 5) == 0) {
        int idx = atoi(key + 5) - 1;  /* 1-indexed */
        if (idx < 0 || idx > 7) return 0;
        int p = inst->current_page;
        if (p < 0 || p > 6) p = 0;

        const char *target = strchr(key, '_');
        if (!target) return 0;
        target = strchr(target + 1, '_');
        if (!target) return 0;
        target++;  /* point past the second underscore */

        if (strcmp(target, "name") == 0) {
            /* Empty slot (knob not mapped on this page) → no label */
            if (!KNOB_MAP_PAGE[p][idx].key || KNOB_MAP_PAGE[p][idx].key[0] == '\0') return snprintf(buf, buf_len, "—");
            return snprintf(buf, buf_len, "%s", KNOB_MAP_PAGE[p][idx].label);
        }
        if (strcmp(target, "value") == 0) {
            const char *pkey = KNOB_MAP_PAGE[p][idx].key;
            if (!pkey || !pkey[0]) return snprintf(buf, buf_len, "—");
            int mo = machine_opt(pkey);
            if (mo >= 0) {
                if (MACHINE_OPTS[mo].n) return snprintf(buf, buf_len, "%s", MACHINE_OPTS[mo].opt[(int)inst->mopt[mo]]);
                if (mo == MO_PH_SPEED) { float hz = phaser_speed_hz(inst->mopt[mo]); return hz > 0.0f ? snprintf(buf, buf_len, "%.2f Hz", hz) : snprintf(buf, buf_len, "Knob"); }
                return snprintf(buf, buf_len, "%d%%", (int)(inst->mopt[mo] * 100.0f + 0.5f));
            }
            if (pkey[0] == '\0') return snprintf(buf, buf_len, "—");
            /* Rhythm slots show the selected pattern name (or "Off") */
            if (strncmp(pkey, "rhythm_", 7) == 0) {
                int slot = atoi(pkey + 7) - 1;
                if (slot < 0 || slot >= NUM_RHYTHM_SLOTS) return snprintf(buf, buf_len, "Off");
                int r = inst->rhythm_slots[slot];
                int rid = (r < 0) ? 0 : (r + 1);
                if (rid >= NUM_RHYTHM_OPTS) rid = 0;
                return snprintf(buf, buf_len, "%s", RHYTHM_OPTS[rid]);
            }
            /* Get the value display based on the parameter type */
            if (strcmp(pkey, "tempo") == 0)
                return snprintf(buf, buf_len, "%.0f BPM", inst->tempo_bpm);
            if (strcmp(pkey, "tempo_mode") == 0)
                return snprintf(buf, buf_len, "%s", inst->sync_to_host ? "Sync" : "Free");
            if (strcmp(pkey, "limiter") == 0)
                return snprintf(buf, buf_len, "%s", inst->limiter_on ? "On" : "Off");
            if (strcmp(pkey, "delay_type") == 0)
                return snprintf(buf, buf_len, "%s", DELAY_TYPE_OPTS[inst->delay_type]);
            if (strcmp(pkey, "reverb_type") == 0)
                return snprintf(buf, buf_len, "%s", REVERB_TYPE_OPTS[inst->reverb_type]);
            if (strcmp(pkey, "delay_sync") == 0)
                return snprintf(buf, buf_len, "%s", DELAY_SYNC_OPTS[inst->delay_sync]);
            if (strcmp(pkey, "delay_time") == 0) {
                if (inst->delay_sync) {
                    /* Synced mode: knob value is a tempo-division index */
                    int idx = knob_to_div_idx(inst->delay_time_norm);
                    return snprintf(buf, buf_len, "%s", DIV_NAMES[idx]);
                } else {
                    float ms = 0.010f * powf(100.0f, inst->delay_time_norm) * 1000.0f;
                    return snprintf(buf, buf_len, "%.0f ms", ms);
                }
            }
            if (strcmp(pkey, "all_decay") == 0)
                { float t = inst->engine ? 1.0f + inst->all_decay * 15.0f : all_decay_times(inst->all_decay); return snprintf(buf, buf_len, t < 9.95f ? "%.1fx" : "%.0fx", t); }     /* each engine has its own law */
            /* Attitude — natural units */
            if (strcmp(pkey, "hpf_freq") == 0)
                return snprintf(buf, buf_len, "%.0f Hz", inst->hpf_freq);
            if (strcmp(pkey, "eq_body") == 0)
                return snprintf(buf, buf_len, "%+.1f dB", inst->eq_body);
            if (strcmp(pkey, "eq_air") == 0)
                return snprintf(buf, buf_len, "%+.1f dB", inst->eq_air);
            if (strcmp(pkey, "filter_cutoff") == 0) {
                if (inst->filter_cutoff >= 1000.0f)
                    return snprintf(buf, buf_len, "%.1f kHz", inst->filter_cutoff * 0.001f);
                return snprintf(buf, buf_len, "%.0f Hz", inst->filter_cutoff);
            }
            /* Default percent display */
            float v = 0.0f;
            if      (strcmp(pkey, "lvl_bass")     == 0) v = inst->level[VOICE_GROUP_BASS];
            else if (strcmp(pkey, "lvl_conga")    == 0) v = inst->level[VOICE_GROUP_CONGA];
            else if (strcmp(pkey, "lvl_tom1")     == 0) v = inst->level[VOICE_GROUP_TOM1];
            else if (strcmp(pkey, "lvl_tom2")     == 0) v = inst->level[VOICE_GROUP_TOM2];
            else if (strcmp(pkey, "lvl_claves")   == 0) v = inst->level[VOICE_GROUP_CLAVES];
            else if (strcmp(pkey, "lvl_snare")    == 0) v = inst->level[VOICE_GROUP_SNARE];
            else if (strcmp(pkey, "lvl_cowbell")  == 0) v = inst->level[VOICE_GROUP_COWBELL];
            else if (strcmp(pkey, "lvl_cymbals")  == 0) v = inst->level[VOICE_GROUP_CYMBALS];
            else if (strcmp(pkey, "delay_mix")    == 0) v = inst->delay_mix;
            else if (strcmp(pkey, "delay_fb")     == 0) v = inst->delay_fb;
            else if (strcmp(pkey, "reverb_mix")   == 0) v = inst->reverb_mix;
            else if (strcmp(pkey, "reverb_decay") == 0) v = inst->reverb_decay;
            else if (strcmp(pkey, "reverb_tone")  == 0) v = inst->reverb_tone;
            else if (strcmp(pkey, "bus_comp")     == 0) v = inst->bus_comp;
            else if (strcmp(pkey, "preamp_drive") == 0) v = inst->preamp_drive;
            else if (strcmp(pkey, "tape_amount")  == 0) v = inst->tape_amount;
            else if (strcmp(pkey, "filter_reso")  == 0) v = inst->filter_reso;
            else if (strcmp(pkey, "phaser_amount")== 0) v = inst->phaser_amount;
            else if (strcmp(pkey, "drift")        == 0) v = inst->drift_amount;
            else if (strcmp(pkey, "master_vol")   == 0) v = inst->master_vol;
            else if (strcmp(pkey, "density")      == 0) v = inst->density;
            return snprintf(buf, buf_len, "%d%%", (int)(v * 100.0f));
        }
    }

    /* Direct param reads (for state serialization compatibility) */
    if (strcmp(key, "lvl_bass")    == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_BASS]);
    if (strcmp(key, "lvl_conga")   == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_CONGA]);
    if (strcmp(key, "lvl_tom1")    == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_TOM1]);
    if (strcmp(key, "lvl_tom2")    == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_TOM2]);
    if (strcmp(key, "lvl_claves")  == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_CLAVES]);
    if (strcmp(key, "lvl_snare")   == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_SNARE]);
    if (strcmp(key, "lvl_cowbell") == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_COWBELL]);
    if (strcmp(key, "lvl_cymbals") == 0) return snprintf(buf, buf_len, "%.4f", inst->level[VOICE_GROUP_CYMBALS]);

    if (strcmp(key, "delay_mix")    == 0) return snprintf(buf, buf_len, "%.4f", inst->delay_mix);
    if (strcmp(key, "delay_time")   == 0) return snprintf(buf, buf_len, "%.4f", inst->delay_time_norm);
    if (strcmp(key, "delay_fb")     == 0) return snprintf(buf, buf_len, "%.4f", inst->delay_fb);
    if (strcmp(key, "reverb_mix")   == 0) return snprintf(buf, buf_len, "%.4f", inst->reverb_mix);
    if (strcmp(key, "reverb_decay") == 0) return snprintf(buf, buf_len, "%.4f", inst->reverb_decay);
    if (strcmp(key, "reverb_tone")  == 0) return snprintf(buf, buf_len, "%.4f", inst->reverb_tone);
    if (strcmp(key, "bus_comp")     == 0) return snprintf(buf, buf_len, "%.4f", inst->bus_comp);
    if (strcmp(key, "all_decay")    == 0) return snprintf(buf, buf_len, "%.4f", inst->all_decay);

    /* Attitude */
    if (strcmp(key, "preamp_drive") == 0) return snprintf(buf, buf_len, "%.4f", inst->preamp_drive);
    if (strcmp(key, "tape_amount")  == 0) return snprintf(buf, buf_len, "%.4f", inst->tape_amount);
    if (strcmp(key, "hpf_freq")     == 0) return snprintf(buf, buf_len, "%.2f", inst->hpf_freq);
    if (strcmp(key, "eq_body")      == 0) return snprintf(buf, buf_len, "%.2f", inst->eq_body);
    if (strcmp(key, "eq_air")       == 0) return snprintf(buf, buf_len, "%.2f", inst->eq_air);
    if (strcmp(key, "filter_cutoff")== 0) return snprintf(buf, buf_len, "%.2f", inst->filter_cutoff);
    if (strcmp(key, "filter_reso")  == 0) return snprintf(buf, buf_len, "%.4f", inst->filter_reso);
    if (strcmp(key, "phaser_amount")== 0) return snprintf(buf, buf_len, "%.4f", inst->phaser_amount);

    if (strcmp(key, "tempo")        == 0) return snprintf(buf, buf_len, "%.1f", inst->tempo_bpm);
    if (strcmp(key, "tempo_mode")   == 0) return snprintf(buf, buf_len, "%s", inst->sync_to_host ? "Sync" : "Free");
    if (strcmp(key, "drift")        == 0) return snprintf(buf, buf_len, "%.4f", inst->drift_amount);
    if (strcmp(key, "limiter")      == 0) return snprintf(buf, buf_len, "%s", inst->limiter_on ? "On" : "Off");
    if (strcmp(key, "delay_type")   == 0) return snprintf(buf, buf_len, "%s", DELAY_TYPE_OPTS[inst->delay_type]);
    if (strcmp(key, "reverb_type")  == 0) return snprintf(buf, buf_len, "%s", REVERB_TYPE_OPTS[inst->reverb_type]);
    if (strcmp(key, "master_vol")   == 0) return snprintf(buf, buf_len, "%.4f", inst->master_vol);
    if (strcmp(key, "density")      == 0) return snprintf(buf, buf_len, "%.4f", inst->density);
    if (strcmp(key, "engine")       == 0) return snprintf(buf, buf_len, "%s", ENGINE_OPTS[inst->engine]);
    int mo = machine_opt(key);
    if (mo >= 0) return MACHINE_OPTS[mo].n ? snprintf(buf, buf_len, "%s", MACHINE_OPTS[mo].opt[(int)inst->mopt[mo]]) : snprintf(buf, buf_len, "%.4f", inst->mopt[mo]);
    if (strcmp(key, "delay_sync")   == 0) return snprintf(buf, buf_len, "%s", DELAY_SYNC_OPTS[inst->delay_sync]);
    if (strncmp(key, "rhythm_", 7) == 0) {
        int slot = atoi(key + 7) - 1;
        if (slot < 0 || slot >= NUM_RHYTHM_SLOTS) return -1;
        int r = inst->rhythm_slots[slot];
        int idx = (r < 0) ? 0 : (r + 1);
        if (idx >= NUM_RHYTHM_OPTS) idx = 0;
        return snprintf(buf, buf_len, "%s", RHYTHM_OPTS[idx]);
    }

    /* State (serialize): 42 fields: 32 original + delay_sync + 8 rhythm slots + engine */
    if (strcmp(key, "state") == 0) {
        int len = snprintf(buf, buf_len,
            "%f %f %f %f %f %f %f %f "    /* 8 levels */
            "%f %f %f %f %f %f %f %f "    /* 8 fx */
            "%f %f %f %f %f %f %f %f "    /* 8 attitude */
            "%f %d %f %d %d %d %f %f "    /* 8 general */
            "%d "                          /* delay_sync */
            "%d %d %d %d %d %d %d %d "    /* 8 rhythm slots */
            "%d",                          /* engine */
            inst->level[0], inst->level[1], inst->level[2], inst->level[3],
            inst->level[4], inst->level[5], inst->level[6], inst->level[7],
            inst->delay_mix, inst->delay_time_norm, inst->delay_fb,
            inst->reverb_mix, inst->reverb_decay, inst->reverb_tone,
            inst->bus_comp, inst->all_decay,
            inst->preamp_drive, inst->tape_amount, inst->hpf_freq,
            inst->eq_body, inst->eq_air,
            inst->filter_cutoff, inst->filter_reso, inst->phaser_amount,
            inst->tempo_bpm, inst->sync_to_host, inst->drift_amount,
            inst->limiter_on, inst->delay_type, inst->reverb_type,
            inst->master_vol, inst->density,
            inst->delay_sync,
            inst->rhythm_slots[0], inst->rhythm_slots[1], inst->rhythm_slots[2],
            inst->rhythm_slots[3], inst->rhythm_slots[4], inst->rhythm_slots[5],
            inst->rhythm_slots[6], inst->rhythm_slots[7], inst->engine);
        for (int i = 0; i < NUM_MACHINE_OPTS && len > 0 && len < buf_len; i++) len += snprintf(buf + len, buf_len - len, " %.4g", inst->mopt[i]);
        return len;
    }

    /* Runtime module name — used by Shadow UI for the knob-popup prefix
     * ("KD: Bass" rather than "KrautDrums: Bass"). The picker/catalog name
     * stays "KrautDrums" via module.json's static `name` field.                */
    if (strcmp(key, "name") == 0) return snprintf(buf, buf_len, "KD");

    /* CRITICAL: -1 for unknown keys, NOT 0 — see /move-synth */
    return -1;
}

/* ──────────────────────────────────────────────────────────────────────────────
 * Audio rendering
 * ────────────────────────────────────────────────────────────────────────────── */

/* First fields of host_api_v1_t, up to get_bpm */

static void render_1969(void *instance, int16_t *out_lr, int frames) {
    kd_inst_t *inst = (kd_inst_t *)instance;

    /* === 10 ms knob smoothing (per-block one-pole filter) ===
     * SMOOTH_COEF = 1 - exp(-T_block / τ) with T_block = 128/44100 = 2.9 ms
     * and τ = 10 ms → coefficient ≈ 0.252. Settles to within ~5% in ~10 ms
     * (≈4 blocks). All audio-rate computations below read the *_s fields
     * so knob movements never click.                                          */
    const float SMOOTH = 0.252f;
    for (int i = 0; i < NUM_GROUPS; i++)
        inst->level_s[i]      += SMOOTH * (inst->level[i]         - inst->level_s[i]);
    inst->delay_mix_s     += SMOOTH * (inst->delay_mix         - inst->delay_mix_s);
    inst->delay_time_s    += SMOOTH * (inst->delay_time_norm   - inst->delay_time_s);
    inst->delay_fb_s      += SMOOTH * (inst->delay_fb          - inst->delay_fb_s);
    inst->reverb_mix_s    += SMOOTH * (inst->reverb_mix        - inst->reverb_mix_s);
    inst->reverb_decay_s  += SMOOTH * (inst->reverb_decay      - inst->reverb_decay_s);
    inst->reverb_tone_s   += SMOOTH * (inst->reverb_tone       - inst->reverb_tone_s);
    inst->bus_comp_s      += SMOOTH * (inst->bus_comp          - inst->bus_comp_s);
    inst->all_decay_s     += SMOOTH * (inst->all_decay         - inst->all_decay_s);
    inst->preamp_drive_s  += SMOOTH * (inst->preamp_drive      - inst->preamp_drive_s);
    inst->tape_amount_s   += SMOOTH * (inst->tape_amount       - inst->tape_amount_s);
    inst->hpf_freq_s      += SMOOTH * (inst->hpf_freq          - inst->hpf_freq_s);
    inst->eq_body_s       += SMOOTH * (inst->eq_body           - inst->eq_body_s);
    inst->eq_air_s        += SMOOTH * (inst->eq_air            - inst->eq_air_s);
    inst->filter_cutoff_s += SMOOTH * (inst->filter_cutoff     - inst->filter_cutoff_s);
    inst->filter_reso_s   += SMOOTH * (inst->filter_reso       - inst->filter_reso_s);
    inst->phaser_amount_s += SMOOTH * (inst->phaser_amount     - inst->phaser_amount_s);
    inst->master_vol_s    += SMOOTH * (inst->master_vol        - inst->master_vol_s);
    inst->density_s       += SMOOTH * (inst->density           - inst->density_s);

    kd_drums_levels(&inst->drums, inst->level_s, 0);
    for (int k = 0; k < 3; k++) {                             /* All Decay moves the trim pots of the drums that sound: three a block at most */
        int i = inst->tune_next = (inst->tune_next + 1) % NUM_VOICES; kd_dvoice_t *v = &inst->drums.v[i];
        if (v->run) kd_drums_tune(&inst->drums, i, KD_VOICES[i].size / v->size_now, all_decay_times(inst->all_decay_s));
    }

    /* Delay Time: 10 ms to 1 s, or a division of the beat (host tempo when synced to it) */
    float echo_time = echo_seconds(inst->delay_time_norm);       /* not smoothed: the machines have their own inertia */
    if (inst->delay_sync) {
        float bpm = inst->tempo_bpm;
        if (inst->sync_to_host && g_host && g_host->get_bpm) { float hb = g_host->get_bpm(); if (hb >= 20.0f && hb <= 999.0f) bpm = hb; }
        echo_time = clampf(60.0f / (bpm * DIV_NOTES_PER_BEAT[knob_to_div_idx(inst->delay_time_norm)]), 0.010f, 4.09f);
    }

    /* Slow continuous drift baseline — per-block update.
     * Denis-style slewed random walk: pick a new random target occasionally,
     * slew the current value toward it. Operates in normalized [-1, +1] units;
     * voice_retune scales by ±3 cents. The slew coefficient gives ~10-second
     * time constant. Re-targets on average every ~8 seconds.
     * 44100/128 ≈ 344 blocks/sec; p = 1/(8 × 344) ≈ 0.00036. */
    if (rand_unipolar() < 0.00036f) {
        inst->drift_slow_target = rand_gaussian() * 0.7f;  /* keep mostly in [-1,+1] */
    }
    inst->drift_slow_value += 0.003f * (inst->drift_slow_target - inst->drift_slow_value);

    /* === Attitude — per-block coefficient setup (reads smoothed knobs) ===
     * Recompute filter coefs once per block (~2.9 ms), avoids per-sample cosf/tanf.
     * Smoothing in the *_s values prevents knob clicks from propagating to coefs. */
    biquad_set_hpf      (&inst->attitude.hpf,  inst->hpf_freq_s, 0.707f,          SAMPLE_RATE);
    biquad_set_lowshelf (&inst->attitude.body, 80.0f,            inst->eq_body_s, SAMPLE_RATE);
    biquad_set_highshelf(&inst->attitude.air,  6000.0f,          inst->eq_air_s,  SAMPLE_RATE);
    kd_a80_speed(&inst->attitude.a80, (int)inst->mopt[MO_TAPE_SPEED]);
    kd_a80_set(&inst->attitude.a80, inst->tape_amount_s, 0);     /* record level: 0 to +24 dB on the tape, taken off again on playback */
    kd_v72_set(&inst->attitude.v72, inst->preamp_drive_s, 0);    /* input level: inside the rating at 0, +30 dB at 1, loudness held */

    kd_synthi_set(&inst->attitude.filter, inst->filter_cutoff_s, inst->filter_reso_s, 0);
    kd_phase90_set(&inst->attitude.phaser, inst->phaser_amount_s, phaser_speed_hz(inst->mopt[MO_PH_SPEED]), (int)inst->mopt[MO_PH_TYPE], (int)inst->mopt[MO_PH_PAIR], 0);

    /* === Sequencer and drums: the block is cut where a step falls === */
    float drums[BLOCK_SIZE]; int done = 0;
    if (frames > BLOCK_SIZE) frames = BLOCK_SIZE;
    if (inst->slow_sync != inst->sync_to_host) { inst->slow_sync = inst->sync_to_host; inst->slow_step = slow_rock_step(inst); }   /* counted another way from here: no hit */
    for (int i = 0; i < frames; i++) {
        int step = -1, slow = -1, now;
        if (!inst->sync_to_host) inst->clock_phase += inst->clock_inc;
        if (inst->clock_phase >= 1.0f) {
            inst->clock_phase -= 1.0f;
            step = inst->clock_step = (inst->clock_step + 1) % RHYTHM_CYCLE;
        }
        now = slow_rock_step(inst);
        if (now != inst->slow_step) slow = inst->slow_step = now;
        if (step < 0 && slow < 0) continue;
        if (i > done) { kd_drums_render(&inst->drums, drums + done, i - done); done = i; }
        sequencer_step(inst, step, slow);
    }
    kd_drums_render(&inst->drums, drums + done, frames - done);

    float left[BLOCK_SIZE], right[BLOCK_SIZE];
    attitude_process(&inst->attitude, drums, left, right, frames);
    static const float RELEASE[4] = {0.0f, 0.001f, 0.35f, 1.0f};      /* Auto, then the machine's manual release */
    kd_emt156_set(&inst->comp, inst->bus_comp_s, RELEASE[(int)inst->mopt[MO_COMP_REL]], (int)inst->mopt[MO_COMP_MODE]);
    kd_emt156_process(&inst->comp, left, right, frames);
    echo_process(&inst->echo, inst->mopt, inst->delay_type, echo_time, inst->delay_sync, inst->delay_fb_s, inst->delay_mix_s, left, right, frames);

    reverb_process(&inst->reverb, inst->reverb_type, inst->reverb_decay_s, inst->reverb_tone_s, inst->reverb_mix_s, left, right, frames);

    for (int i = 0; i < frames; i++) {
        float l = left[i] * inst->master_vol_s * OUT_1969, r = right[i] * inst->master_vol_s * OUT_1969;

        /* === Limiter (gentle soft-clip) === */
        if (inst->limiter_on) {
            l = fast_tanh(clampf(l * 0.9f, -3.0f, 3.0f));      /* the curve reaches 1.0 with a flat top at 3 */
            r = fast_tanh(clampf(r * 0.9f, -3.0f, 3.0f));
        }

        /* Final clamp + int16 output */
        l = clampf(l, -1.0f, 1.0f);
        r = clampf(r, -1.0f, 1.0f);
        out_lr[i * 2]     = (int16_t)(l * 32767.0f);
        out_lr[i * 2 + 1] = (int16_t)(r * 32767.0f);
    }
}

/* Empties the 1969 engine a piece at a time after a switch: position in, next position out, -1 when done */
static int engine_wash(kd_inst_t *inst, int pos, int bytes) {         /* echoes and reverbs start empty by themselves */
    (void)pos; (void)bytes;
    echo_init(&inst->echo); reverb_init(&inst->reverb); attitude_init(&inst->attitude); kd_emt156_init(&inst->comp, SAMPLE_RATE); kd_drums_silence(&inst->drums);
    return -1;
}

/* The Move's host rounds denormals to zero. A host on a Mac may not, and then silence costs more than sound: there the engine
 * sets it for the time of its own block and puts back what it found. Nothing on the Move. KD_FLUSH: the same elsewhere, for tests */
#if (defined(__APPLE__) || defined(KD_FLUSH)) && defined(__aarch64__)
static inline uint64_t kd_flush_on(void) { uint64_t f, g; __asm__ volatile("mrs %0, fpcr" : "=r"(f)); g = f | (1ull << 24); __asm__ volatile("msr fpcr, %0" : : "r"(g)); return f; }
static inline void kd_flush_back(uint64_t f) { __asm__ volatile("msr fpcr, %0" : : "r"(f)); }
#elif (defined(__APPLE__) || defined(KD_FLUSH)) && defined(__SSE__)
#include <xmmintrin.h>
static inline uint64_t kd_flush_on(void) { unsigned f = _mm_getcsr(); _mm_setcsr(f | 0x8040u); return f; }
static inline void kd_flush_back(uint64_t f) { _mm_setcsr((unsigned)f); }
#else
static inline uint64_t kd_flush_on(void) { return 0; }
static inline void kd_flush_back(uint64_t f) { (void)f; }
#endif

static void render_block(void *instance, int16_t *out_lr, int frames) {
    kd_inst_t *inst = (kd_inst_t *)instance; inst->played = 1; uint64_t found = kd_flush_on();
    for (int at = 0; at < frames; at += BLOCK_SIZE) {
        int16_t *out = out_lr + 2 * at; int n = frames - at < BLOCK_SIZE ? frames - at : BLOCK_SIZE, leaving = inst->engine != inst->engine_on;
        if (inst->wash >= 0) inst->wash = inst->engine_on ? engine_wash(inst, inst->wash, 65536) : kdc_wash(inst->classic, inst->wash, 65536);
        if (inst->engine_on) kdc_render(inst->classic, out, n); else render_1969(inst, out, n);
        /* A switch takes two blocks: this engine fades out, the other fades in on the same step of the rhythm */
        if (leaving || inst->fade_in)
            for (int i = 0; i < n; i++) { float g = (float)i / n; if (leaving) g = inst->fade_in ? 0.0f : 1.0f - g; out[2 * i] = (int16_t)(out[2 * i] * g); out[2 * i + 1] = (int16_t)(out[2 * i + 1] * g); }
        inst->fade_in = 0;
        if (leaving) {
            while (inst->wash >= 0) inst->wash = inst->engine_on ? engine_wash(inst, inst->wash, 1 << 22) : kdc_wash(inst->classic, inst->wash, 1 << 22);
            if (inst->engine_on) { kdc_clock_get(inst->classic, &inst->clock_step, &inst->clock_phase, &inst->midi_clock_pulses); inst->slow_step = slow_rock_step(inst); inst->slow_sync = inst->sync_to_host; }
            else kdc_clock_set(inst->classic, inst->clock_step, inst->clock_phase, inst->midi_clock_pulses);
            inst->engine_on = inst->engine; inst->fade_in = 1; inst->wash = 0;
        }
    }
    kd_flush_back(found);
}

/* ──────────────────────────────────────────────────────────────────────────────
 * Plugin API export
 * ────────────────────────────────────────────────────────────────────────────── */

typedef struct {
    uint32_t api_version;
    void* (*create_instance)(const char *, const char *);
    void  (*destroy_instance)(void *);
    void  (*on_midi)(void *, const uint8_t *, int, int);
    void  (*set_param)(void *, const char *, const char *);
    int   (*get_param)(void *, const char *, char *, int);
    int   (*get_error)(void *, char *, int);
    void  (*render_block)(void *, int16_t *, int);
} plugin_api_v2_t;

__attribute__((visibility("default")))
plugin_api_v2_t *move_plugin_init_v2(const void *host) {
    g_host = (const kd_host_t *)host;
    static plugin_api_v2_t api = {
        .api_version      = 2,
        .create_instance  = create_instance,
        .destroy_instance = destroy_instance,
        .on_midi          = on_midi,
        .set_param        = set_param,
        .get_param        = get_param,
        .get_error        = NULL,         /* MUST exist as NULL — 8-field struct */
        .render_block     = render_block,
    };
    return &api;
}
