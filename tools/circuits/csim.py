"""csim.py: Circuit with the same calls as circuit_sim.py, run by csim.c (about 100 times faster). Filliformes, MIT.
In the audit container (gcc, numpy): sh tools/circuits/run.sh script.py args..."""
import ctypes as C, os, subprocess, tempfile, numpy as np
VT = 0.02585; HERE = os.path.dirname(os.path.abspath(__file__)); _lib = None
def lib():
    global _lib
    if _lib is None:
        if os.environ.get("CSIM_SO"): _lib = C.CDLL(os.environ["CSIM_SO"]); return _lib
        so = os.path.join(tempfile.gettempdir(), "csim_%d.so" % os.getpid()); subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-o", so, os.path.join(HERE, "csim.c"), "-lm"]); _lib = C.CDLL(so); os.unlink(so)
    return _lib
IP, DP = C.POINTER(C.c_int), C.POINTER(C.c_double)
class Net(C.Structure):
    _fields_ = [("nR", C.c_int), ("Ra", IP), ("Rb", IP), ("R", DP), ("nC", C.c_int), ("Ca", IP), ("Cb", IP), ("C", DP), ("nV", C.c_int), ("Vn", IP), ("nD", C.c_int), ("Da", IP), ("Dk", IP), ("DIs", DP), ("Dnvt", DP),
                ("nQ", C.c_int), ("Qc", IP), ("Qb", IP), ("Qe", IP), ("Qs", DP), ("QIs", DP), ("Qbf", DP), ("Qbr", DP), ("Qbv", DP), ("N", C.c_int)]
class Circuit:
    def __init__(self): self.nodes = {"0": -1}; self.R, self.C, self.V, self.D, self.Q = [], [], [], [], []; self.x = None; self.t = 0.0; self.hard = 0
    def _n(self, a): return self.nodes.setdefault(str(a), len(self.nodes) - 1)
    def r(self, a, b, ohm): self.R.append([self._n(a), self._n(b), ohm]); return len(self.R) - 1
    def c(self, a, b, farad): self.C.append([self._n(a), self._n(b), farad, 0.0, 0.0])
    def v(self, a, f): self.V.append([self._n(a), f])
    def d(self, a, k, Is=2.52e-9, n=1.752): self.D.append([self._n(a), self._n(k), Is, n * VT])
    def q(self, c, b, e, pnp=False, Is=1e-14, bf=300.0, br=5.0, bv=0.0): self.Q.append([self._n(c), self._n(b), self._n(e), -1 if pnp else 1, Is, bf, br, bv])
    def run(self, seconds, h, probe, trap=True):
        N = len(self.nodes) - 1; nv = len(self.V); K = int(round(seconds / h)); keep = []
        def ia(l, i): a = np.array([q[i] for q in l] or [0], np.int32); keep.append(a); return a.ctypes.data_as(IP)
        def da(l, i): a = np.array([q[i] for q in l] or [0], float); keep.append(a); return a.ctypes.data_as(DP)
        n = Net(len(self.R), ia(self.R, 0), ia(self.R, 1), da(self.R, 2), len(self.C), ia(self.C, 0), ia(self.C, 1), da(self.C, 2), nv, ia(self.V, 0), len(self.D), ia(self.D, 0), ia(self.D, 1), da(self.D, 2), da(self.D, 3),
                len(self.Q), ia(self.Q, 0), ia(self.Q, 1), ia(self.Q, 2), da(self.Q, 3), da(self.Q, 4), da(self.Q, 5), da(self.Q, 6), da(self.Q, 7), N)
        ts = self.t + h * np.arange(1, K + 1); tab = np.empty((K, max(nv, 1)))
        for j, (_, f) in enumerate(self.V): tab[:, j] = f if not callable(f) else [f(t) for t in ts]
        x = np.zeros(64); cv, ci, jm = np.zeros(64), np.zeros(64), np.zeros(128)
        if self.x is not None: x[:len(self.x)] = self.x; jm[:] = self.jm
        for i, q in enumerate(self.C): cv[i], ci[i] = q[3], q[4]
        p = np.array([self.nodes[str(a)] for a in probe], np.int32); out = np.empty((K, len(probe)))
        P = lambda a: a.ctypes.data_as(DP); r = lib().csim_run(C.byref(n), C.c_double(h), int(trap), K, P(tab), P(x), P(cv), P(ci), P(jm), len(probe), p.ctypes.data_as(IP), P(out))
        if r < 0: raise RuntimeError("no convergence at %.6f s" % (self.t + h * (-1 - r)))
        self.hard += r; self.x = x[:N + nv + 1].copy(); self.x[N + nv] = 0; self.jm = jm; self.t += K * h
        for i, q in enumerate(self.C): q[3], q[4] = cv[i], ci[i]
        return ts, out
def crossings(t, y):
    i = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]; return t[i] - y[i] * (t[i + 1] - t[i]) / (y[i + 1] - y[i])
