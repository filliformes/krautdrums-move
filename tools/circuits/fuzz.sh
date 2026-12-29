#!/bin/bash
# fuzz.sh SECONDS [SEED0]   the whole module under AddressSanitizer and UBSan, six seeds side by side.
# The sanitizer sometimes dies at start-up with this kernel's address layout (DEADLYSIGNAL before main): such a start is simply repeated.
"$(dirname "$0")/run.sh" "-c pass" > /dev/null; MSYS_NO_PATHCONV=1 docker exec kd-lab timeout 58 bash -c 'cd /w/tools/circuits; S=../../src/dsp; F="-g -O1 -fsanitize=address,undefined -fno-sanitize-recover=undefined -w"
for f in $S/krautdrums.c $S/kd_classic.c fuzz.c; do gcc $F -c -o /tmp/fz_$(basename $f .c).o $f & done; wait; gcc -fsanitize=address,undefined -o /tmp/fuzz /tmp/fz_*.o -lm || exit 1
one() { for t in $(seq 1 60); do /tmp/fuzz $1 $2 2>&1 | awk "/DEADLYSIGNAL/{exit} {print}" | head -22 > /tmp/fz_out$1; [ -s /tmp/fz_out$1 ] && break; done; echo "[start $t] $(cat /tmp/fz_out$1)"; }
for i in 1 2 3 4 5 6; do one $((i + '"${2:-0}"')) '"${1:-25}"' & done; wait'
