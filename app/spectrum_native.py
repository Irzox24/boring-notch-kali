"""GStreamer's native real FFT with the original RC1 analysis window and bands."""
from array import array
import ctypes as C
import math
import operator
import sys


class GstFFT:
    def __init__(self, window, edges):
        self.size = len(window)
        self.scale = [v / 32768.0 for v in window]
        self.edges = edges
        self.lib = lib = C.CDLL("libgstfft-1.0.so.0")
        lib.gst_fft_f64_new.argtypes = [C.c_int, C.c_int]
        lib.gst_fft_f64_new.restype = C.c_void_p
        lib.gst_fft_f64_fft.argtypes = [C.c_void_p, C.POINTER(C.c_double), C.POINTER(C.c_double)]
        lib.gst_fft_f64_fft.restype = None
        lib.gst_fft_f64_free.argtypes = [C.c_void_p]
        lib.gst_fft_f64_free.restype = None
        self.inputs = array("d", [0.0]) * self.size
        self.samples = (C.c_double * self.size).from_buffer(self.inputs)
        # GstFFTF64Complex is an interleaved pair of doubles. A real FFT has N/2+1 bins.
        self.outputs = array("d", [0.0]) * (self.size + 2)
        self.bins = (C.c_double * len(self.outputs)).from_buffer(self.outputs)
        self.plan = lib.gst_fft_f64_new(self.size, False)
        if not self.plan:
            raise RuntimeError("GstFFT plan unavailable")

    def close(self):
        if self.plan:
            self.lib.gst_fft_f64_free(self.plan)
            self.plan = None

    def __call__(self, pcm):
        if not self.plan or len(pcm) != 2 * self.size:
            raise ValueError("Invalid FFT plan or frame size")
        samples = array("h", pcm)
        if sys.byteorder != "little":
            samples.byteswap()
        self.inputs[:] = array("d", map(operator.mul, self.scale, samples))
        self.lib.gst_fft_f64_fft(self.plan, self.samples, self.bins)
        out = self.outputs
        peaks = list(map(math.hypot, out[::2], out[1::2]))
        result = []
        for low, high in zip(self.edges, self.edges[1:]):
            peak = max(peaks[low:high]) * 4 / self.size
            db = 20 * math.log10(max(peak, 1e-10))
            result.append(round(max(0., min(1., (db + 66) / 54)), 3))
        return result
