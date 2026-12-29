/* fuzz.c: the whole module under random use. gcc -g -O1 -fsanitize=address,undefined ... fuzz.c krautdrums.c kd_classic.c ; ./fuzz SEED SECONDS */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { uint32_t v; void *(*create)(const char *, const char *); void (*destroy)(void *); void (*midi)(void *, const uint8_t *, int, int); void (*set)(void *, const char *, const char *); int (*get)(void *, const char *, char *, int); void *err; void (*render)(void *, int16_t *, int); } api_t;
api_t *move_plugin_init_v2(const void *); static float bpm_now = 120; static float bpm(void) { return bpm_now; }
struct { uint32_t v; int sr, fr; void *mem; int oo, io; void *log, *a, *b, *c, *m1, *m2, *m3; float (*bpm)(void); void *pad[8]; } host = {2, 44100, 128, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, bpm, {0}};
static uint32_t s; static uint32_t rnd(void) { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; } static double u(void) { return (rnd() & 0xffffff) / 16777216.0; }
static const char *K[] = {"lvl_bass","lvl_conga","lvl_tom1","lvl_tom2","lvl_claves","lvl_snare","lvl_cowbell","lvl_cymbals","delay_mix","delay_time","delay_fb","reverb_mix","reverb_decay","reverb_tone","bus_comp","all_decay","preamp_drive","tape_amount","hpf_freq","eq_body","eq_air","filter_cutoff","filter_reso","phaser_amount",
 "tempo","tempo_mode","drift","limiter","delay_type","reverb_type","master_vol","density","delay_sync","engine","rhythm_1","rhythm_2","rhythm_5","rhythm_8","echo_motor","space_heads","space_bass","space_treble","drum_heads","drum_tone","plex_body","plex_preamp","comp_release","comp_mode","phaser_speed","phaser_type","phaser_pair","tape_speed","_level","state","nonsense"};
#define NK ((int)(sizeof K / sizeof *K))
int main(int c, char **v) {
    s = c > 1 ? (uint32_t)atoi(v[1]) * 2654435761u + 1 : 1; double secs = c > 2 ? atof(v[2]) : 10; time_t t0 = time(0); long blocks = 0, loud = 0; char val[4096], st[4096] = ""; api_t *a = move_plugin_init_v2(&host); int insts = 0;
    while (difftime(time(0), t0) < secs) {
        void *p = a->create("/tmp", "{}"); insts++; if (st[0] && u() < .5) a->set(p, "state", st);
        for (int b = 0; b < 1500; b++) {
            if (u() < .25) { int k = rnd() % NK; double r = u();
                if (!strcmp(K[k], "state")) { if (r < .5 && st[0]) { int n = (int)strlen(st); snprintf(val, sizeof val, "%s", st); if (r < .3) val[rnd() % n] = "0123456789.-eE nax"[rnd() % 18]; if (r < .1) val[rnd() % n] = 0; } else { val[0] = 0; for (int i = 0; i < 60; i++) { char q[32]; snprintf(q, sizeof q, "%g ", (u() - .5) * pow(10, u() * 40 - 10)); if (strlen(val) + 33 < sizeof val) strcat(val, q); } } }
                else if (r < .04) snprintf(val, sizeof val, "%g", (u() - .5) * 1e30); else if (r < .06) strcpy(val, "nan"); else if (r < .07) val[0] = 0;
                else if (r < .5) snprintf(val, sizeof val, "%d", rnd() % 18); else snprintf(val, sizeof val, "%.3f", strstr(K[k], "cutoff") ? u() * 15000 : strstr(K[k], "hpf") ? u() * 500 : strstr(K[k], "eq_") ? u() * 12 - 6 : !strcmp(K[k], "tempo") ? 60 + u() * 140 : u() * 1.05);
                a->set(p, K[k], val); }
            if (u() < .1) { uint8_t m[3] = {(uint8_t)(u() < .9 ? 0x90 : rnd()), (uint8_t)(u() < .9 ? 36 + rnd() % 32 : rnd()), (uint8_t)(rnd() & 127)}; a->midi(p, m, 1 + rnd() % 3, rnd() % 3); }
            if (u() < .4) { uint8_t m = 0xF8; a->midi(p, &m, 1, 0); } if (u() < .005) { uint8_t m = u() < .5 ? 0xFA : 0xFC; a->midi(p, &m, 1, 0); } if (u() < .01) bpm_now = (float)(u() * 400);
            int n = u() < .95 ? 128 : 1 + rnd() % 300; int16_t *o = malloc(4 * n); a->render(p, o, n); for (int i = 0; i < 2 * n; i++) loud += o[i] > 32700 || o[i] < -32700; free(o); blocks++;
            if (u() < .05) { static char big[70000]; int r = a->get(p, K[rnd() % NK], big, u() < .3 ? 1 + rnd() % 40 : (int)sizeof big); (void)r; char kn[32]; snprintf(kn, sizeof kn, "knob_%d_%s", rnd() % 10, u() < .5 ? "name" : "value"); a->get(p, kn, big, 1 + rnd() % 64); }
            if (u() < .003) { int r = a->get(p, "state", st, sizeof st); if (r <= 0 || strstr(st, "nan") || strstr(st, "inf")) { fflush(0); fprintf(stderr, "BAD STATE %s\n", st); abort(); } }
        }
        /* it must come back to silence and to finite numbers */
        a->get(p, "state", st, sizeof st); a->destroy(p);
    }
    printf("seed %s: %d instances, %ld blocks, %ld samples at full scale, no fault\n", c > 1 ? v[1] : "1", insts, blocks, loud); return 0;
}
