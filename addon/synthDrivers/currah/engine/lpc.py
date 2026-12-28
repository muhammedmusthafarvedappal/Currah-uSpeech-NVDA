"""LPC core for the Currah uSpeech voice.

Pure Python, standard library only, because this has to run inside NVDA where
there is no scipy and where an add-on should not depend on numpy either.

Nothing here comes from a chip dump. Formant targets become an all-pole
polynomial, are stepped down to reflection coefficients, and the coefficients
are quantised coarsely on purpose: the coarse grid is part of the buzz.
"""

import math

ORDER = 12


def formant_section(f, b, fs):
    """One complex-conjugate pole pair as a 2nd order polynomial."""
    if f < 20.0:
        f = 20.0
    if f > 0.45 * fs:
        f = 0.45 * fs
    if b < 5.0:
        b = 5.0
    r = math.exp(-math.pi * b / fs)
    th = 2.0 * math.pi * f / fs
    return (1.0, -2.0 * r * math.cos(th), r * r)


def _convolve(a, b):
    out = [0.0] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if ai == 0.0:
            continue
        for j, bj in enumerate(b):
            out[i + j] += ai * bj
    return out


def formants_to_lpc(formants, bandwidths, fs, tilt=0.0):
    """Cascade of pole pairs -> all-pole polynomial a(z), a[0] == 1."""
    a = [1.0]
    for f, b in zip(formants, bandwidths):
        a = _convolve(a, formant_section(f, b, fs))
    if tilt:
        a = _convolve(a, [1.0, -float(tilt)])
    return a


def zeros_to_poly(zeros, fs):
    """Cascade of zero pairs -> numerator polynomial (nasal antiformants)."""
    b = [1.0]
    for f, bw in zeros:
        b = _convolve(b, formant_section(f, bw, fs))
    return b


def lpc_to_reflection(a):
    """Step-down recursion: all-pole polynomial -> reflection coefficients."""
    m = len(a) - 1
    k = [0.0] * m
    cur = [x / a[0] for x in a]
    for i in range(m, 0, -1):
        ki = cur[i]
        if ki > 0.999:
            ki = 0.999
        elif ki < -0.999:
            ki = -0.999
        k[i - 1] = ki
        prev = [0.0] * i
        prev[0] = 1.0
        denom = 1.0 - ki * ki
        for j in range(1, i):
            prev[j] = (cur[j] - ki * cur[i - j]) / denom
        cur = prev
    return k


def reflection_to_lpc(k):
    """Step-up recursion: reflection coefficients -> all-pole polynomial."""
    a = [1.0]
    for ki in k:
        n = len(a)
        new = [0.0] * (n + 1)
        for j in range(n):
            new[j] += a[j]
            new[n - j] += ki * a[j]
        new[n] += 0.0
        a = new
    return a


def quantise_reflection(k, bits=6):
    """Coarse signed quantisation of reflection coefficients, as the chip does."""
    step = 1.0 / (2 ** (bits - 1))
    top = 1.0 - step
    out = []
    for x in k:
        q = round(x / step) * step
        if q > top:
            q = top
        elif q < -top:
            q = -top
        out.append(q)
    return out


def quantise_gain(g, bits=4, floor_db=-60.0):
    """Quantise a linear gain on a dB grid."""
    if g <= 0.0:
        return 0.0
    db = 20.0 * math.log10(g)
    if db < floor_db:
        db = floor_db
    if db > 0.0:
        db = 0.0
    step = (0.0 - floor_db) / (2 ** bits - 1)
    db = round(db / step) * step
    return 10.0 ** (db / 20.0)


def quantise_pitch(f0, bits=6, lo=40.0, hi=400.0):
    """Quantise pitch on a log grid."""
    if f0 <= 0:
        return 0.0
    if f0 < lo:
        f0 = lo
    if f0 > hi:
        f0 = hi
    lo_l, hi_l = math.log(lo), math.log(hi)
    t = (math.log(f0) - lo_l) / (hi_l - lo_l)
    step = 1.0 / (2 ** bits - 1)
    t = round(t / step) * step
    return math.exp(lo_l + t * (hi_l - lo_l))


def lowpass_coeffs(corner, fs, order=2):
    """Butterworth low-pass as cascaded biquads, bilinear transform."""
    corner = min(corner, 0.45 * fs)
    k = math.tan(math.pi * corner / fs)
    k2 = k * k
    sections = []
    for s in range(order // 2):
        theta = math.pi * (2 * s + order + 1) / (2 * order)
        c = -2.0 * math.cos(theta)
        norm = 1.0 + c * k + k2
        b0 = k2 / norm
        b1 = 2.0 * b0
        b2 = b0
        a1 = 2.0 * (k2 - 1.0) / norm
        a2 = (1.0 - c * k + k2) / norm
        sections.append((b0, b1, b2, a1, a2))
    return sections


def highpass_coeffs(corner, fs, order=4):
    """Butterworth high-pass as cascaded biquads."""
    corner = max(20.0, min(corner, 0.45 * fs))
    k = math.tan(math.pi * corner / fs)
    k2 = k * k
    sections = []
    for s in range(order // 2):
        theta = math.pi * (2 * s + order + 1) / (2 * order)
        c = -2.0 * math.cos(theta)
        norm = 1.0 + c * k + k2
        b0 = 1.0 / norm
        b1 = -2.0 / norm
        b2 = 1.0 / norm
        a1 = 2.0 * (k2 - 1.0) / norm
        a2 = (1.0 - c * k + k2) / norm
        sections.append((b0, b1, b2, a1, a2))
    return sections
