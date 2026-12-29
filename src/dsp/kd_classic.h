/* kd_classic.h: the instrument before the 1969 circuits, behind the Engine switch. Filliformes, MIT. */
#ifndef KD_CLASSIC_H
#define KD_CLASSIC_H
#include <stdint.h>
#pragma GCC visibility push(hidden)
void *kdc_create(const void *host);
void  kdc_destroy(void *p);
void  kdc_midi(void *p, const uint8_t *m, int n, int src);
void  kdc_set(void *p, const char *k, const char *v);
void  kdc_render(void *p, int16_t *out, int frames);
void  kdc_clock_get(const void *p, int *step, float *phase, int *pulses);
void  kdc_clock_set(void *p, int step, float phase, int pulses);
int   kdc_wash(void *p, int pos, int bytes);
#pragma GCC visibility pop
#endif
