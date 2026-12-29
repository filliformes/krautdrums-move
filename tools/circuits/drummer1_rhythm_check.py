"""drummer1_rhythm_check.py: src/dsp/kd_rhythm.h against drummer1-logic_sim.py, step by step. Filliformes, MIT.
    bash tools/circuits/run.sh "drummer1_rhythm_check.py"
Both readings of line P (F, used; D, the other) and the drawing as it is (none) are compared."""
import ctypes, importlib.util, itertools, json, os, random, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("logic", os.path.join(HERE, "drummer1-logic_sim.py"))
ref = importlib.util.module_from_spec(spec); spec.loader.exec_module(ref)

WRAP = r"""
#include <time.h>
#include "kd_rhythm.h"
int len(uint32_t m) { return kd_rhythm_len(m); }
unsigned step(uint32_t m, int s, int w) { return kd_rhythm_step(m, s, w); }
/* mean ns per call over all steps of one mask */
double ns(uint32_t m, int w, int reps) {
    struct timespec a, b; volatile uint32_t vm = m; volatile unsigned sink = 0; int n = kd_rhythm_len(m);
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (int k = 0; k < reps; k++) for (int s = 0; s < n; s++) sink |= kd_rhythm_step(vm, s, w);
    clock_gettime(CLOCK_MONOTONIC, &b);
    return ((b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec)) / ((double)reps * n);
}
"""

def build(tmp, name, line_p):
    src, so = os.path.join(tmp, "w.c"), os.path.join(tmp, name)
    with open(src, "w") as f: f.write(WRAP)
    cmd = ["gcc", "-std=gnu99", "-O2", "-ffast-math", "-shared", "-fPIC", "-Wall", "-Wextra", "-I", os.path.join(HERE, "../../src/dsp"), "-o", so, src]
    if line_p is not None: cmd.insert(1, "-DKD_LINE_P=" + line_p)
    subprocess.run(cmd, check=True)
    lib = ctypes.CDLL(so)
    lib.len.argtypes = [ctypes.c_uint32]; lib.step.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_int]; lib.step.restype = ctypes.c_uint
    lib.ns.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_int]; lib.ns.restype = ctypes.c_double
    return lib

def names(h, s):
    return [n for i, n in enumerate(ref.INSTR) if h >> i & 1]

def compare(lib, feed, sets):
    alone = [ref.play([n], feed)[0] for n in ref.ORDER]
    steps, bad = 0, []
    for chosen in sets:
        mask = sum(1 << r for r in chosen)
        hits, N = ref.play([ref.ORDER[r] for r in chosen], feed)
        if lib.len(mask) != N: bad.append("length %s: C %d, reference %d" % ([ref.ORDER[r] for r in chosen], lib.len(mask), N))
        for wired in (0, 1):
            for s in range(N):
                if wired: want = sum(1 << i for i, k in enumerate(ref.INSTR) if s + 1 in hits[k])
                else:     want = sum(1 << i for i, k in enumerate(ref.INSTR) if any(s + 1 in alone[r][k] for r in chosen))
                got = lib.step(mask, s, wired); steps += 1
                if got != want: bad.append("%s wired=%d step %d: C %s, reference %s" % (" + ".join(ref.ORDER[r] for r in chosen), wired, s + 1, names(got, s), names(want, s)))
    return steps, bad

def main():
    singles = [(r,) for r in range(16)]
    pairs = list(itertools.combinations(range(16), 2))
    rng = random.Random(1969)
    rand = [tuple(sorted(rng.sample(range(16), rng.randint(3, 8)))) for _ in range(200)]
    sets = singles + pairs + rand + [tuple(range(16))]
    bad = []
    with tempfile.TemporaryDirectory(dir=tempfile.gettempdir()) as tmp:
        main_lib = build(tmp, "main.so", None)
        for label, lib, feed in (("line P on F (default)", main_lib, "F"), ("line P on D", build(tmp, "d.so", "0x0101"), "D"), ("line P dead", build(tmp, "n.so", "0"), None)):
            steps, b = compare(lib, feed, sets); bad += b
            print("%-22s %d singles, %d pairs, %d random sets, all 16: %d steps compared, %d mismatches" % (label, len(singles), len(pairs), len(rand), steps, len(b)))
        # the shipped JSON is the plain (wired = 0) pattern of each rhythm
        J = json.load(open(os.path.join(HERE, "drummer1_rhythms.json")))
        for r, n in enumerate(ref.ORDER):
            for s in range(J[n]["steps"]):
                want = sum(J[n]["lines"][k][s] << i for i, k in enumerate(ref.INSTR))
                if main_lib.step(1 << r, s, 0) != want or main_lib.len(1 << r) != J[n]["steps"]: bad.append("JSON %s step %d" % (n, s + 1))
        if main_lib.len(0) or main_lib.step(0, 0, 0) or main_lib.step(0, 0, 1): bad.append("empty mask is not empty")
        for wired in (0, 1):
            every = [main_lib.ns(sum(1 << r for r in c), wired, 200) for c in sets]
            full = main_lib.ns(0xFFFF, wired, 20000)
            print("wired=%d time per call: mean %.0f ns, slowest set %.0f ns, all 16 buttons %.0f ns" % (wired, sum(every) / len(every), max(every), full))
    for m in bad: print("MISMATCH", m)
    print("total mismatches: %d" % len(bad))
    sys.exit(1 if bad else 0)

main()
