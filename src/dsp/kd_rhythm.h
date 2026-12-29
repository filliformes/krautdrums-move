/* kd_rhythm.h: the rhythm logic of the 1969 Elka Drummer One, from its wiring.  Filliformes, MIT.
 *
 * A counter raises one row per step. Diodes carry the rows to lines, and each rhythm button ties some lines to the
 * drum buses. Several buttons together tie lines and buses into larger nets, so a set of rhythms is not simply the
 * sum of its rhythms: that is what wired = 1 computes. Source drawing and readings: docs/circuits/drummer1-logic.md.
 *
 * Rhythms (bit of the mask): 0 Waltz, 1 Tango, 2 Polka, 3 Paso Doble, 4 Swing, 5 Slow, 6 Beguine, 7 Cha-Cha,
 *   8 Rumba, 9 Samba, 10 Mambo, 11 Bossa-Nova, 12 Rock, 13 Slow Rock, 14 Shake, 15 R & Blues.
 * Drums (bit of the result): 0 Bass, 1 Conga, 2 Tom 1, 3 Tom 2, 4 Claves, 5 Snare, 6 Short cymbal, 7 Long cymbal,
 *   8 Cow bell.
 * Safe on the audio thread: no allocation, bounded loops.
 */
#ifndef KD_RHYTHM_H
#define KD_RHYTHM_H
#include <stdint.h>

/* The one hole in the drawing: line P (Polka's bass and long cymbal, also Tango) has no source on paper.
 * Bit n = step n + 1. 0x1111 = the four beats (used). 0x0101 = the two half bars (other reading). */
#ifndef KD_LINE_P
#define KD_LINE_P 0x1111
#endif

/* lines taken straight from the counter, bit n = step n + 1 (the same on the 12-step count, cut at 12) */
#define KD_TAP_D      0x0101
#define KD_TAP_E_RISE 0x4444
#define KD_TAP_E_FALL 0x1111            /* only the cow bell takes a fall */
#define KD_TAP_F      0x1111
#define KD_TAP_H      0x5555

#define KD_TWELVE ((1u << 0) | (1u << 13))    /* Waltz and Slow Rock close the 12-step link */

/* nets: matrix lines M1..M31 are 0..30, then the direct lines, the points between diodes, and the nine buses */
enum { KD_D = 31, KD_E, KD_F, KD_HB, KD_HA, KD_HC, KD_SA, KD_DD, KD_SR, KD_WZ, KD_P,
       KD_BASS, KD_CONGA, KD_TOM1, KD_TOM2, KD_CLAVES, KD_SNARE, KD_SHORT, KD_LONG, KD_COW };
#define KD_M(n) ((n) - 1)

/* rows with a diode on each matrix line, bit n = row n + 1 */
static const uint16_t KD_MATRIX[31] = {
    0x0501, 0xA590, 0x0141, 0x0410, 0x4001, 0x0040, 0x415D, 0x0808, 0x1919, 0xFFFF,   /* M1 to M10 */
    0x2449, 0x0411, 0x0140, 0x5000, 0x1101, 0x0111, 0x1449, 0x4949, 0x4040, 0xA0A0,   /* M11 to M20 */
    0x5101, 0x1444, 0x1001, 0x4518, 0x0008, 0x9010, 0x1010, 0x4CCC, 0x4000, 0x0110,   /* M21 to M30 */
    0x0001 };                                                                         /* M31 */

/* loose diodes: a rise goes from the first net to the second, a fall the other way */
static const uint8_t KD_DIODE[13][2] = {
    {KD_SR, KD_CLAVES}, {KD_SR, KD_SNARE}, {KD_E, KD_M(8)}, {KD_HB, KD_HA}, {KD_D, KD_SA}, {KD_D, KD_DD},
    {KD_HB, KD_HC}, {KD_HC, KD_M(25)}, {KD_F, KD_M(28)}, {KD_P, KD_M(28)}, {KD_P, KD_M(29)},
    {KD_WZ, KD_SHORT}, {KD_WZ, KD_SNARE} };

/* closed contacts of each button: {line, bus or point}. KD_FIRST[r] is where rhythm r starts. */
static const uint8_t KD_CONTACT[][2] = {
    /* Waltz */      {KD_M(31), KD_LONG}, {KD_M(31), KD_BASS}, {KD_M(30), KD_WZ},
    /* Tango */      {KD_M(29), KD_SNARE}, {KD_M(29), KD_BASS}, {KD_M(15), KD_LONG},
    /* Polka */      {KD_M(27), KD_CLAVES}, {KD_E, KD_SNARE}, {KD_P, KD_BASS}, {KD_P, KD_LONG},
    /* Paso Doble */ {KD_F, KD_BASS}, {KD_M(28), KD_SNARE},
    /* Swing */      {KD_DD, KD_LONG}, {KD_F, KD_BASS}, {KD_M(27), KD_SNARE}, {KD_M(26), KD_SHORT},
    /* Slow */       {KD_DD, KD_BASS}, {KD_DD, KD_LONG}, {KD_M(26), KD_SHORT},
    /* Beguine */    {KD_M(22), KD_CLAVES}, {KD_M(15), KD_BASS}, {KD_M(25), KD_SHORT}, {KD_M(23), KD_TOM1}, {KD_M(24), KD_TOM2},
    /* Cha-Cha */    {KD_E, KD_COW}, {KD_DD, KD_BASS}, {KD_HC, KD_SHORT}, {KD_M(21), KD_TOM1}, {KD_M(6), KD_TOM2},
    /* Rumba */      {KD_M(17), KD_CLAVES}, {KD_M(18), KD_CONGA}, {KD_M(10), KD_SHORT}, {KD_M(19), KD_TOM1}, {KD_M(20), KD_TOM2},
    /* Samba */      {KD_M(15), KD_CLAVES}, {KD_SA, KD_BASS}, {KD_HB, KD_SHORT}, {KD_M(14), KD_TOM1}, {KD_M(16), KD_TOM2},
    /* Mambo */      {KD_M(12), KD_CLAVES}, {KD_SA, KD_BASS}, {KD_HB, KD_SHORT}, {KD_M(13), KD_TOM1}, {KD_M(14), KD_TOM2},
    /* Bossa-Nova */ {KD_M(9), KD_BASS}, {KD_M(11), KD_CLAVES}, {KD_M(10), KD_SHORT},
    /* Rock */       {KD_F, KD_BASS}, {KD_M(8), KD_SNARE}, {KD_HB, KD_SHORT},
    /* Slow Rock */  {KD_M(5), KD_BASS}, {KD_M(6), KD_SR}, {KD_M(7), KD_SHORT},
    /* Shake */      {KD_M(3), KD_BASS}, {KD_M(4), KD_CLAVES}, {KD_M(4), KD_SNARE}, {KD_HA, KD_SHORT},
    /* R & Blues */  {KD_M(1), KD_BASS}, {KD_M(2), KD_SNARE}, {KD_HA, KD_SHORT} };
static const uint8_t KD_FIRST[17] = { 0, 3, 6, 10, 12, 16, 19, 24, 29, 34, 39, 44, 47, 50, 53, 57, 60 };

/* each rhythm alone, per drum, bit n = step n + 1 */
static const uint16_t KD_ALONE[16][9] = {
    /*               bass       conga   tom 1   tom 2   claves  snare               short   long       cow  */
    /* Waltz */      {0x0001,    0,      0,      0,      0,      0x0110,             0x0110, 0x0001,    0},
    /* Tango */      {KD_LINE_P | 0x4000, 0, 0,   0,      0,      KD_LINE_P | 0x4000, 0,      0x1101,    0},
    /* Polka */      {KD_LINE_P, 0,      0,      0,      0x1010, 0x4444,             0,      KD_LINE_P, 0},
    /* Paso Doble */ {0x1111,    0,      0,      0,      0,      0x5DDD,             0,      0,         0},
    /* Swing */      {0x1111,    0,      0,      0,      0,      0x1010,             0x9010, 0x0101,    0},
    /* Slow */       {0x0101,    0,      0,      0,      0,      0,                  0x9010, 0x0101,    0},
    /* Beguine */    {0x1101,    0,      0x1001, 0x4518, 0x1444, 0,                  0x555D, 0,         0},
    /* Cha-Cha */    {0x0101,    0,      0x5101, 0x0040, 0,      0,                  0x5555, 0,         0x1111},
    /* Rumba */      {0,         0x4949, 0x4040, 0xA0A0, 0x1449, 0,                  0xFFFF, 0,         0},
    /* Samba */      {0x0101,    0,      0x5000, 0x0111, 0x1101, 0,                  0x5555, 0,         0},
    /* Mambo */      {0x0101,    0,      0x0140, 0x5000, 0x0411, 0,                  0x5555, 0,         0},
    /* Bossa-Nova */ {0x1919,    0,      0,      0,      0x2449, 0,                  0xFFFF, 0,         0},
    /* Rock */       {0x1111,    0,      0,      0,      0,      0x4C4C,             0x5555, 0,         0},
    /* Slow Rock */  {0x0401,    0,      0,      0,      0x0040, 0x0040,             0x055D, 0,         0},
    /* Shake */      {0x0141,    0,      0,      0,      0x0410, 0x0410,             0x5555, 0,         0},
    /* R & Blues */  {0x0501,    0,      0,      0,      0,      0xA590,             0x5555, 0,         0} };

/* steps in the bar for this set of buttons */
static inline int kd_rhythm_len(uint32_t mask) {
    if (mask & KD_TWELVE) return 12;
    return (mask & 0xFFFFu) ? 16 : 0;
}

/* every net a pulse reaches from the nets in `on`, through closed contacts (both ways) and diodes (one way).
 * fall = 1 turns the diodes round. Each pass but the last adds a net, so the loop ends. */
static inline uint64_t kd_flood(uint64_t on, const uint64_t *tie, int nt, int fall) {
    uint64_t was;
    if (!on) return 0;
    do {
        was = on;
        for (int i = 0; i < nt; i++) on |= tie[i] & (0 - (uint64_t)((on & tie[i]) != 0));
        for (int i = 0; i < 13; i++) on |= ((on >> KD_DIODE[i][fall]) & 1u) << KD_DIODE[i][!fall];
    } while (on != was);
    return on;
}

/* the drums that fire at `step` (0-based, below kd_rhythm_len(mask)) */
static inline uint16_t kd_rhythm_step(uint32_t mask, int step, int wired) {
    int len = kd_rhythm_len(mask);
    if (step < 0 || step >= len) return 0;
    uint32_t now = 1u << step;

    if (!wired) {                                       /* the plain sum of the rhythms */
        uint32_t out = 0;
        for (int r = 0; r < 16; r++) {
            if (!((mask >> r) & 1u)) continue;
            for (int d = 0; d < 9; d++) out |= (uint32_t)((KD_ALONE[r][d] & now) != 0) << d;
        }
        return (uint16_t)out;
    }

    uint64_t tie[sizeof KD_CONTACT / sizeof KD_CONTACT[0] + 1];
    int nt = 0;
    for (int r = 0; r < 16; r++) {
        if (!((mask >> r) & 1u)) continue;
        for (int i = KD_FIRST[r]; i < KD_FIRST[r + 1]; i++)
            tie[nt++] = (1ull << KD_CONTACT[i][0]) | (1ull << KD_CONTACT[i][1]);
    }

    /* rows high during this step. On the 12-step count, step 9 gives row 9 then row 13, then come rows 14 to 16. */
    uint32_t rows = now;
    if (len == 12 && step >= 8) rows = step == 8 ? (1u << 8) | (1u << 12) : now << 4;

    uint64_t rise = 0, fall = 0;
    for (int i = 0; i < 31; i++) rise |= (uint64_t)((KD_MATRIX[i] & rows) != 0) << i;
    if (now & KD_TAP_D)      rise |= 1ull << KD_D;
    if (now & KD_TAP_E_RISE) rise |= 1ull << KD_E;
    if (now & KD_TAP_F)      rise |= 1ull << KD_F;
    if (now & KD_TAP_H)      rise |= 1ull << KD_HB;
    if (now & KD_TAP_E_FALL) fall |= 1ull << KD_E;

    /* line P is wired to the direct line that has its steps; any other mask drives it on its own */
#if KD_LINE_P == KD_TAP_F
    tie[nt++] = (1ull << KD_P) | (1ull << KD_F);
#elif KD_LINE_P == KD_TAP_D
    tie[nt++] = (1ull << KD_P) | (1ull << KD_D);
#else
    if (now & KD_LINE_P) rise |= 1ull << KD_P;
#endif

    /* a rise fires every bus but the cow bell, whose diode only lets a fall through */
    uint32_t out = (uint32_t)(kd_flood(rise, tie, nt, 0) >> KD_BASS) & 0xFFu;
    out |= (uint32_t)((kd_flood(fall, tie, nt, 1) >> KD_COW) & 1u) << 8;
    return (uint16_t)out;
}
#endif
