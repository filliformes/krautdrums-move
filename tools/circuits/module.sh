#!/bin/bash
# module.sh < script.py   builds the whole module for x86 in the lab container (the old engine is cached as its own object) and runs the script there; kdhost.py drives the module like the host
D="$(dirname "$0")"; docker inspect kd-lab > /dev/null 2>&1 || "$D/run.sh" "-c pass"
MSYS_NO_PATHCONV=1 docker exec -i kd-lab timeout 55 bash -c 'cd /w/tools/circuits; S=../../src/dsp; F="-O2 -fPIC -ffast-math -Wall -Wno-unused-function -Wno-unused-variable"
{ [ /tmp/classic.o -nt $S/kd_classic.c ] && [ /tmp/classic.o -nt $S/kd_classic.h ] || gcc $F -c -o /tmp/classic.o $S/kd_classic.c; } &
{ [ -f /tmp/new.o ] && [ -z "$(find $S -newer /tmp/new.o -name "*.[ch]" ! -name kd_classic.c)" ] || { rm -f /tmp/new.o; gcc $F -c -o /tmp/new.tmp $S/krautdrums.c && mv /tmp/new.tmp /tmp/new.o; }; } & wait; [ -f /tmp/new.o ] || { echo "BUILD FAILED"; exit 1; }
[ /tmp/mod.so -nt /tmp/new.o ] && [ /tmp/mod.so -nt /tmp/classic.o ] || gcc -shared -ffast-math -o /tmp/mod.so /tmp/new.o /tmp/classic.o -lm || exit 1
OPENBLAS_NUM_THREADS=1 python3 -B -'
