"""The chip model: 12-pole LPC, pitch excited, clock driven.

Standard library only. The shape follows how the SP0256 family works: a
parameter frame every 3.2 ms, twelve quantised reflection coefficients, a pitch
period and a voiced/noise gain, and a clock that changes pitch, formants and
frame length together. It contains no chip data: the parameters come from
allophones.py, which is our own work.

Clock note: on the real chip the clock feeds the whole digital filter, so
raising it raises pitch *and* formants and shortens every frame. That is what
is modelled here, rather than bending pitch afterwards. Currah used exactly
this to put the intonation on upper-case letters.
"""

import math
import random

from . import lpc

FS = 10000
FRAME_SAMPLES = 32  # 3.2 ms at 10 kHz
BW_SCALE = (1.2, 1.6, 2.4, 3.5)
TILT = 0.75
OUT_RATE = 22050

# tone: (spectral tilt, output low-pass corner). The tilt is the bigger
# lever: it is what makes an LPC toy sound muffled rather than bright.
_TONE = {0: (0.50, 5400.0), 1: (0.65, 4600.0), 2: (0.85, 3400.0)}


class Chip:
    def __init__(self, fs=FS, seed=1983):
        self.fs = fs
        self.rng = random.Random(seed)
        self._coeff_cache = {}
        self._filter_cache = {}
        self._tilt = 0.75

    # -- parameter conversion -------------------------------------------------
    def frame_coeffs(self, fr, clock=1.0):
        """Formants -> quantised all-pole / numerator coefficients."""
        F = tuple(round(f * clock, 1) for f in fr["F"])
        B = tuple(round(b * clock * (BW_SCALE[k] if k < len(BW_SCALE) else 3.5), 1)
                  for k, b in enumerate(fr["B"]))
        zeros = tuple((round(f * clock, 1), round(b * clock, 1)) for f, b in fr["zeros"])
        key = (F, B, zeros, round(fr.get("tilt", 0.0), 2), round(self._tilt, 2))
        hit = self._coeff_cache.get(key)
        if hit is not None:
            return hit
        Fp = list(F)
        Bp = list(B)
        # pad to six pole pairs so the filter is 12th order, like the chip's
        while len(Fp) < 6:
            Fp.append(3800.0 * clock if len(Fp) == 4 else 4600.0 * clock)
            Bp.append(2500.0)
        a = lpc.formants_to_lpc(Fp, Bp, self.fs,
                                tilt=self._tilt + fr.get("tilt", 0.0))
        k = lpc.quantise_reflection(lpc.lpc_to_reflection(a), bits=6)
        aq = lpc.reflection_to_lpc(k)
        b = lpc.zeros_to_poly(zeros, self.fs) if zeros else [1.0]
        if len(self._coeff_cache) < 20000:
            self._coeff_cache[key] = (aq, b)
        return aq, b

    def _filters(self, hp, lp, fs):
        key = (round(hp), round(lp), fs)
        hit = self._filter_cache.get(key)
        if hit is None:
            hit = (lpc.highpass_coeffs(hp, fs, 4) if hp > 0 else [],
                   lpc.lowpass_coeffs(lp, fs, 2) if lp > 0 else [])
            self._filter_cache[key] = hit
        return hit

    # -- synthesis ------------------------------------------------------------
    def render(self, frames, clocks=None, phase0=0.0, speed=1.0, tone=1):
        """Render frames to a list of floats at self.fs."""
        if not frames:
            return []
        self._tilt = _TONE.get(tone, _TONE[1])[0]
        if clocks is None:
            clocks = [1.0] * len(frames)
        fs = self.fs
        out = []
        append = out.append
        yh = [0.0] * 20
        xh = [0.0] * 8
        next_pulse = float(phase0)
        prev_av = prev_an = 0.0
        rng = self.rng
        random_ = rng.random

        for i, fr in enumerate(frames):
            clock = clocks[i]
            if clock < 0.5:
                clock = 0.5
            elif clock > 2.0:
                clock = 2.0
            nsamp = int(round(FRAME_SAMPLES * speed / clock))
            if nsamp < 1:
                nsamp = 1
            a, b = self.frame_coeffs(fr, clock)
            f0 = lpc.quantise_pitch(fr.get("f0", 108.0) * clock, bits=6)
            av = lpc.quantise_gain(fr["av"], bits=4)
            an = lpc.quantise_gain(fr["an"], bits=4)
            period = fs / f0 if f0 > 0.0 else 0.0
            na = len(a)
            nb = len(b)
            b0 = b[0]
            hp = fr.get("hp", 0.0)
            lp = fr.get("lp", 0.0)
            hpsec, lpsec = self._filters(hp, lp, fs) if an > 0.0 else ([], [])
            # high-pass state (2 biquads per section)
            hs = [[0.0, 0.0, 0.0, 0.0] for _ in hpsec]
            ls = [[0.0, 0.0, 0.0, 0.0] for _ in lpsec]

            for n in range(nsamp):
                # gain ramps from the previous frame's level
                t = n / nsamp if nsamp > 1 else 1.0
                gv = prev_av + (av - prev_av) * t
                gn = prev_an + (an - prev_an) * t
                x = 0.0
                if av > 0.0 and period > 0.0:
                    if next_pulse < 1.0:
                        x += gv
                        next_pulse += period
                    else:
                        next_pulse -= 1.0
                        if next_pulse < 1.0:
                            x += gv
                            next_pulse += period
                if an > 0.0:
                    nz = random_() * 2.0 - 1.0
                    for sec, st in zip(hpsec, hs):
                        y0 = (sec[0] * nz + sec[1] * st[0] + sec[2] * st[1]
                              - sec[3] * st[2] - sec[4] * st[3])
                        st[1] = st[0]
                        st[0] = nz
                        st[3] = st[2]
                        st[2] = y0
                        nz = y0
                    for sec, st in zip(lpsec, ls):
                        y0 = (sec[0] * nz + sec[1] * st[0] + sec[2] * st[1]
                              - sec[3] * st[2] - sec[4] * st[3])
                        st[1] = st[0]
                        st[0] = nz
                        st[3] = st[2]
                        st[2] = y0
                        nz = y0
                    x += nz * gn

                acc = b0 * x
                for j in range(1, nb):
                    acc += b[j] * xh[j - 1]
                for j in range(1, na):
                    acc -= a[j] * yh[j - 1]
                y = acc
                yh.insert(0, y)
                yh.pop()
                xh.insert(0, x)
                xh.pop()
                append(y)
            prev_av = av
            prev_an = an
        return out


def resample(y, fs_in, fs_out):
    """Cubic interpolation to the output rate.

    Cubic rather than linear: linear interpolation droops badly by 4 kHz, and
    the top octave is where the fricatives live.
    """
    if not y or fs_in == fs_out:
        return y
    n_in = len(y)
    n_out = int(n_in * fs_out / fs_in)
    step = fs_in / fs_out
    out = [0.0] * n_out
    for i in range(n_out):
        pos = i * step
        k = int(pos)
        if k < 1:
            out[i] = y[0]
            continue
        if k >= n_in - 2:
            out[i] = y[n_in - 1]
            continue
        f = pos - k
        y0, y1, y2, y3 = y[k - 1], y[k], y[k + 1], y[k + 2]
        a = -0.5 * y0 + 1.5 * y1 - 1.5 * y2 + 0.5 * y3
        b = y0 - 2.5 * y1 + 2.0 * y2 - 0.5 * y3
        c = -0.5 * y0 + 0.5 * y2
        out[i] = ((a * f + b) * f + c) * f + y1
    return out


def tone_filter(y, fs, tone=1):
    """The chip's output stage: roll off the top octave."""
    corner = _TONE.get(tone, _TONE[1])[1]
    if not y:
        return y
    out = []
    for b0, b1, b2, a1, a2 in lpc.lowpass_coeffs(corner, fs, 2):
        x1 = x2 = y1 = y2 = 0.0
        res = []
        for x in y:
            v = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2 = x1
            x1 = x
            y2 = y1
            y1 = v
            res.append(v)
        y = res
    return y


def normalise(y, target_rms=0.10, peak_limit=0.95):
    if not y:
        return y
    peak = max(max(y), -min(y))
    if peak <= 0.0:
        return y
    floor = 0.02 * peak
    total = 0.0
    count = 0
    for v in y:
        if v > floor or v < -floor:
            total += v * v
            count += 1
    if not count:
        return y
    rms = math.sqrt(total / count)
    gain = target_rms / rms if rms > 0 else 0.0
    if peak * gain > peak_limit:
        gain = peak_limit / peak
    return [v * gain for v in y]


def pcm16(y):
    """float samples -> little-endian 16-bit mono bytes."""
    buf = bytearray(len(y) * 2)
    i = 0
    for v in y:
        if v > 1.0:
            v = 1.0
        elif v < -1.0:
            v = -1.0
        s = int(v * 32767.0)
        if s < 0:
            s += 65536
        buf[i] = s & 0xFF
        buf[i + 1] = s >> 8
        i += 2
    return bytes(buf)
