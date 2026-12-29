#!/bin/bash
# run.sh "VAR=x script.py args" "script.py args" ...   all jobs side by side in one reused audit container (gcc, numpy), 55 s at most, read-only mount
# The container stops by itself after 6 hours; run.sh stop ends it now. C parts are rebuilt only when a source changed.
H="$(cd "$(dirname "$0")/../.." && (pwd -W 2>/dev/null || pwd))"; export MSYS_NO_PATHCONV=1; N=kd-lab
[ "$1" = stop ] && { docker rm -f $N; exit; }
docker inspect $N > /dev/null 2>&1 || docker run -d --rm --name $N -v "$H:/w:ro" analog-audit timeout 21600 sleep 21600 > /dev/null
docker exec $N timeout 55 bash -c 'cd /w/tools/circuits; D=$(mktemp -d)
[ -f /tmp/csim.so ] && [ /tmp/csim.so -nt csim.c ] || gcc -O2 -shared -fPIC -o /tmp/csim.so csim.c -lm &
if [ ! -f /tmp/kd.so ] || [ -n "$(find ../../src/dsp kd_test.c -newer /tmp/kd.so -name "*.[ch]")" ]; then gcc -O2 -shared -fPIC -ffast-math -Wall -Wno-unused-function -I../../src/dsp -o $D/kd.so kd_test.c -lm && mv $D/kd.so /tmp/kd.so || exit 1; fi & wait
export CSIM_SO=/tmp/csim.so KD_SO=/tmp/kd.so OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1; i=0
for j in "$@"; do i=$((i+1)); v=(); set -- $j; while [[ "$1" == *=* ]]; do v+=("$1"); shift; done; { a=$(date +%s%N); env "${v[@]}" python3 -B "$@"; echo "[$(( ($(date +%s%N) - a) / 1000000 )) ms]"; } > $D/o$i 2>&1 & n[$i]="$j"; done; wait
for k in $(seq 1 $i); do echo "### ${n[$k]}"; cat $D/o$k; done; rm -r $D' x "$@"
