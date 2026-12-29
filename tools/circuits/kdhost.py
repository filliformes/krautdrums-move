"""kdhost.py: loads the built module (/tmp/mod.so) and drives it as Schwung does: 44.1 kHz, 128 frames, int16 stereo."""
import ctypes as C, numpy as np, os
FS, N = 44100, 128; VP, CP, IP = C.c_void_p, C.c_char_p, C.POINTER(C.c_int16)
class Api(C.Structure): _fields_ = [("v", C.c_uint32), ("create", C.CFUNCTYPE(VP, CP, CP)), ("destroy", C.CFUNCTYPE(None, VP)), ("midi", C.CFUNCTYPE(None, VP, CP, C.c_int, C.c_int)), ("set", C.CFUNCTYPE(None, VP, CP, CP)),
                                ("get", C.CFUNCTYPE(C.c_int, VP, CP, CP, C.c_int)), ("err", VP), ("render", C.CFUNCTYPE(None, VP, IP, C.c_int))]
BPM = C.CFUNCTYPE(C.c_float)
class Host(C.Structure): _fields_ = [("v", C.c_uint32), ("sr", C.c_int), ("fr", C.c_int), ("mem", VP), ("oo", C.c_int), ("io", C.c_int), ("log", VP), ("a", VP), ("b", VP), ("c", VP), ("m1", VP), ("m2", VP), ("m3", VP), ("bpm", BPM), ("pad", VP * 16)]
class Kd:
    def __init__(self, so="/tmp/mod.so", bpm=120.0, **p):
        self.bpm = bpm; self._b = BPM(lambda: self.bpm); self.h = Host(2, FS, N); self.h.bpm = self._b; self.lib = C.CDLL(so); f = self.lib.move_plugin_init_v2; f.restype = C.POINTER(Api); f.argtypes = [C.POINTER(Host)]
        self.api = f(C.byref(self.h)).contents; self.i = self.api.create(b"/tmp", b"{}"); self.buf = (C.c_int16 * (2 * N))()
        for k, v in p.items(): self.set(k, v)
        if p: self.render(40)
    def set(self, k, v): self.api.set(self.i, k.encode(), str(v).encode())
    def get(self, k): b = C.create_string_buffer(65536); r = self.api.get(self.i, k.encode(), b, 65536); return b.value.decode() if r >= 0 else None
    def midi(self, *b): self.api.midi(self.i, bytes(b), len(b), 0)
    def pad(self, n, v=127): self.midi(0x90, 36 + n, v)
    def render(self, blocks):
        o = np.empty((blocks * N, 2))
        for k in range(blocks): self.api.render(self.i, self.buf, N); o[k * N:(k + 1) * N] = np.frombuffer(self.buf, np.int16).reshape(N, 2) / 32768.0
        return o
def db(x): return 20 * np.log10(np.maximum(np.abs(x), 1e-9))
