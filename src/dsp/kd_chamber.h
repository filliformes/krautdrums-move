/* kd_chamber.h: a live echo chamber, Reverb Mode "Chamber".  Filliformes, MIT.
 *
 * A loudspeaker in the corner of a hard room of 2,000 cubic feet and two microphones, built by the published rules of the time: the send
 * filter, 24 arrivals per microphone from the image sources of the room, then the network of kd_fdn.h with walls and air as losses.
 * Recipe, sources and acceptance numbers: docs/circuits/chamber.md (sections 4 and 5). Reference: tools/circuits/chamber_sim.py.
 * Proof: tools/circuits/reverb_check.py chamber. Mono in, stereo out, float32, 44100 Hz only. Linear.
 */
#ifndef KD_CHAMBER_H
#define KD_CHAMBER_H
#include "kd_fdn.h"

#define KD_CHAMBER_LEVEL 2.35f                                 /* 7.4 dB: wet level on top of the recipe: pink noise and drums as loud as the dry signal at the default knobs */
#define KD_CHAMBER_RING 1024

static const short KD_CHAMBER_TAP[2][16] = {{41, 263, 402, 577, 131, 713, 611, 97, 521, 35, 794, 310, 452, 223, 178, 692}, {331, 129, 65, 502, 677, 456, 90, 214, 757, 385, 138, 583, 613, 289, 741, 47}};
static const short KD_CHAMBER_ED[2][24] = {{452, 502, 537, 579, 589, 599, 628, 638, 656, 691, 708, 741, 773, 803, 853, 860, 881, 881, 887, 901, 908, 914, 927, 940},
    {481, 572, 577, 590, 602, 654, 666, 670, 681, 692, 694, 738, 759, 761, 767, 773, 783, 807, 830, 833, 840, 854, 864, 877}};
static const float KD_CHAMBER_EG[2][24] = {
    {.1706f, .2520f, .2360f, .2153f, .2152f, .2113f, .1986f, .1955f, .1903f, .1778f, .1762f, .1658f, .1614f, .1530f, .1484f, .1429f, .1416f, .1416f, .1364f, .1385f, .1354f, .1386f, .1325f, .1328f},
    {.1603f, .2215f, .2196f, .2147f, .2103f, .1907f, .1874f, .1862f, .1832f, .1802f, .1825f, .1666f, .1642f, .1614f, .1626f, .1613f, .1594f, .1545f, .1480f, .1476f, .1463f, .1439f, .1422f, .1402f}};

typedef struct {
    float decay, tone, g, tg; int pos, p[3];                   /* knobs; tan of the send high-pass now and at the end of the block; ring of the room, all-passes */
    float s[4], x[KD_CHAMBER_RING + KD_FDN_BLOCK], ap[1387];   /* state from here: send filter, what the loudspeaker played, all-passes of 149, 331 and 523 samples */
    kd_fdn_t net;
} kd_chamber_t;

/* once per block. decay: the walls, 1 to 5 s (the air takes its share on top). tone: the send high-pass, 60 (the loudspeaker alone) to 600 Hz */
static void kd_chamber_set(kd_chamber_t *q, float decay, float tone, int snap) {
    decay = decay < 0.0f ? 0.0f : decay > 1.0f ? 1.0f : decay; tone = tone < 0.0f ? 0.0f : tone > 1.0f ? 1.0f : tone;
    if (decay != q->decay) { kd_fdn_losses(&q->net, -60.0f * powf(5.0f, -decay), 0.0f, 0.0f, -30.87f); q->decay = decay; }
    if (tone != q->tone) { q->tg = tanf(3.14159265f / 44100.0f * 60.0f * powf(10.0f, tone)); q->tone = tone; }
    if (snap) { q->g = q->tg; kd_fdn_settle(&q->net); }
}

static int kd_chamber_clear(kd_chamber_t *q, int pos, int bytes) { return kd_fdn_wipe(q->s, (int)(offsetof(kd_chamber_t, net) + offsetof(kd_fdn_t, c) - offsetof(kd_chamber_t, s)), pos, bytes); }

static void kd_chamber_init(kd_chamber_t *q, float fs) { (void)fs; memset(q, 0, sizeof *q); q->decay = q->tone = -1.0f; kd_chamber_set(q, 0.55f, 0.5f, 1); }

/* 12 dB per octave high-pass (trapezoidal state-variable filter, written out as a 2 x 2 matrix), then the loudspeaker's low-pass at 10 kHz */
static void kd_chamber_send(kd_chamber_t *q, const float *x, float *o, int n) {
    const float B0 = 0.25137999f, B1 = 0.50275999f, A1 = -0.17124139f, A2 = 0.17676136f;
    float s0 = q->s[0], s1 = q->s[1], s2 = q->s[2], s3 = q->s[3], d = q->tg - q->g; int mv = d != 0.0f;
    for (int i = 0; i < n;) {
        int e = mv && i + 16 < n ? i + 16 : n; float g = mv ? q->g + d * (float)e / (float)n : q->g;
        float w = g + 1.41421356f, a = 1.0f / (1.0f + g * w), g2 = 2.0f * g, b0 = g2 * a, b1 = g * b0, m00 = 1.0f - b0 * w, m10 = g2 - b1 * w, m11 = 1.0f - b1, h0 = -a * w;
        for (; i < e; i++) {
            float u = x[i], h = a * u + h0 * s0 - a * s1, t = b0 * u - b0 * s1 + m00 * s0; s1 = b1 * u + m11 * s1 + m10 * s0; s0 = t;
            float y = B0 * h + s2; s2 = B1 * h - A1 * y + s3; s3 = B0 * h - A2 * y; o[i] = y;
        }
    }
    q->g = q->tg; q->s[0] = s0; q->s[1] = s1; q->s[2] = s2; q->s[3] = s3;
}

/* the room: what the loudspeaker plays in, the two microphones out, times k */
static void kd_chamber_room(kd_chamber_t *q, const float *x, float *l, float *r, int n, float k) {
    float el[2][KD_FDN_BLOCK], d[KD_FDN_BLOCK + 4], wl[KD_FDN_BLOCK], wr[KD_FDN_BLOCK];
#define KD_CHAMBER_AT(t) (q->x + (q->pos >= (t) ? q->pos - (t) : q->pos - (t) + KD_CHAMBER_RING))       /* every delay is longer than a block: read first, write after */
    for (int s = 0; s < 2; s++) for (int j = 0; j < 24; j += 4) {
        const short *t = KD_CHAMBER_ED[s] + j; const float *g = KD_CHAMBER_EG[s] + j, *a = KD_CHAMBER_AT(t[0]), *b = KD_CHAMBER_AT(t[1]), *c = KD_CHAMBER_AT(t[2]), *e = KD_CHAMBER_AT(t[3]); float *o = el[s];
        kd_fdn_v4 ga = kd_fdn_all(g[0]), gb = kd_fdn_all(g[1]), gc = kd_fdn_all(g[2]), ge = kd_fdn_all(g[3]);
        for (int i = 0; i < n; i += 4) { kd_fdn_v4 v = ga * kd_fdn_ld(a + i) + gb * kd_fdn_ld(b + i) + gc * kd_fdn_ld(c + i) + ge * kd_fdn_ld(e + i); kd_fdn_st(o + i, j ? v + kd_fdn_ld(o + i) : v); }
    }
    kd_fdn_diffuse(q->ap, 149, q->p, 0.6f, KD_CHAMBER_AT(450), d, n); kd_fdn_diffuse(q->ap + 277, 331, q->p + 1, 0.6f, d, d, n); kd_fdn_diffuse(q->ap + 736, 523, q->p + 2, 0.6f, d, d, n);
#undef KD_CHAMBER_AT
    memcpy(q->x + q->pos, x, (size_t)n * sizeof *x); q->pos = kd_fdn_turn(q->x, KD_CHAMBER_RING, KD_FDN_BLOCK, q->pos, n);
    for (int i = n; i & 3; i++) d[i] = 0.0f;
    kd_fdn_run(&q->net, d, KD_CHAMBER_TAP, wl, wr, n, 0);
    int i = 0; kd_fdn_v4 s = {0.0f, 0.0f, 0.0f, 0.0f}; float t = 0.0f, kw = 0.5f * 1.60f * k;
    for (; i + 4 <= n; i += 4) { kd_fdn_v4 u = k * kd_fdn_ld(el[0] + i) + kw * kd_fdn_ld(wl + i), v = k * kd_fdn_ld(el[1] + i) + kw * kd_fdn_ld(wr + i); kd_fdn_st(l + i, u); kd_fdn_st(r + i, v); s += kd_fdn_abs(u) + kd_fdn_abs(v); }
    for (; i < n; i++) { l[i] = k * el[0][i] + kw * wl[i]; r[i] = k * el[1][i] + kw * wr[i]; t += fabsf(l[i]) + fabsf(r[i]); }
    /* every line loses at every frequency: only a broken input can get here */
    if (kd_fdn_broken(s, t)) { memset(l, 0, (size_t)n * sizeof *l); memset(r, 0, (size_t)n * sizeof *r); kd_chamber_clear(q, 0, (int)sizeof *q); }
}

/* mono in, wet stereo out, n up to 128 */
static void kd_chamber_process(kd_chamber_t *q, const float *x, float *l, float *r, int n) {
    if (n <= 0) return;
    float a[KD_FDN_BLOCK]; kd_chamber_send(q, x, a, n); kd_chamber_room(q, a, l, r, n, 0.1105f * KD_CHAMBER_LEVEL);
}
#endif
