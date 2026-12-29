#!/bin/bash
# module.sh "python code"   builds the whole module for x86 in the lab container and drives it like the host (rig of the 2026-12-27 audit if KD_RIG is set, else kdhost.py)
"$(dirname "$0")/run.sh" > /dev/null 2>&1
MSYS_NO_PATHCONV=1 docker exec -i kd-lab timeout 55 bash -c 'cd /w/tools/circuits; if [ ! -f /tmp/mod.so ] || [ -n "$(find ../../src/dsp -newer /tmp/mod.so -name "*.[ch]")" ]; then gcc -O2 -shared -fPIC -ffast-math -Wall -Wno-unused-function -Wno-unused-variable -o /tmp/mod.so.new ../../src/dsp/krautdrums.c ../../src/dsp/kd_classic.c -lm && mv /tmp/mod.so.new /tmp/mod.so || exit 1; fi; OPENBLAS_NUM_THREADS=1 python3 -B -'
