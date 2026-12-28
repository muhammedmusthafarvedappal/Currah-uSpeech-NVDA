"""Tests for the Currah uSpeech engine.

Run with:  python3 -m tests.test_engine    (or python3 tests/test_engine.py)

They check the things that can be checked without hearing the voice: that every
allophone builds, that the synthesis filter really has the formants we asked
for, that the Currah conventions parse the way the manual says, that upper case
really raises the pitch, and that nothing clips or blows up.
"""

import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "addon", "synthDrivers", "currah"))

from engine import allophones as A  # noqa: E402
from engine import frames as F  # noqa: E402
from engine import frontend as FE  # noqa: E402
from engine import lpc  # noqa: E402
from engine.chip import Chip, pcm16  # noqa: E402
from engine.voice import Voice  # noqa: E402


def response_peaks(a, fs=10000, n=4096, top=4):
    """Peak frequencies of an all-pole filter, by evaluating it on a grid."""
    peaks = []
    prev = prev2 = None
    for i in range(1, n - 1):
        w = math.pi * i / (n - 1)
        zr, zi = math.cos(-w), math.sin(-w)
        # evaluate a(z) by Horner in complex arithmetic
        hr, hi = a[-1], 0.0
        for c in reversed(a[:-1]):
            hr, hi = (hr * zr - hi * zi + c, hr * zi + hi * zr)
        mag = 1.0 / (math.hypot(hr, hi) + 1e-12)
        if prev is not None and prev2 is not None:
            if prev > prev2 and prev > mag:
                peaks.append((w * fs / (2 * math.pi), prev))
        prev2, prev = prev, mag
    peaks.sort(key=lambda p: -p[1])
    return sorted(p[0] for p in peaks[:top])


def autocorrelation_pitch(samples, fs):
    """Crude pitch estimate over the loudest part of the signal."""
    n = min(len(samples), int(0.04 * fs))
    if n < 200:
        return 0.0
    start = max(0, len(samples) // 2 - n // 2)
    x = samples[start:start + n]
    mean = sum(x) / len(x)
    x = [v - mean for v in x]
    energy = sum(v * v for v in x)
    if energy <= 0:
        return 0.0
    lo, hi = int(fs / 350), int(fs / 60)
    best, best_lag = 0.0, 0
    for lag in range(lo, min(hi, len(x) - 1)):
        acc = 0.0
        for i in range(len(x) - lag):
            acc += x[i] * x[i + lag]
        acc /= energy
        if acc > best:
            best, best_lag = acc, lag
    return fs / best_lag if best_lag else 0.0


class TestAllophones(unittest.TestCase):
    def test_every_allophone_builds_and_renders(self):
        chip = Chip()
        for name in A.DUR:
            fr = F.build(name)
            self.assertTrue(fr, name)
            y = chip.render(fr, [1.0] * len(fr))
            self.assertTrue(all(v == v and abs(v) < 100.0 for v in y),
                            "unstable or NaN output for %s" % name)

    def test_every_currah_symbol_maps_to_an_allophone(self):
        for sym, name in FE.SYMBOLS.items():
            self.assertIn(name, A.DUR, "%s -> %s" % (sym, name))

    def test_durations_are_multiples_of_the_frame(self):
        for name, dur in A.DUR.items():
            frames = F.build(name)
            self.assertGreaterEqual(len(frames), 1, name)
            self.assertAlmostEqual(len(frames) * F.FRAME_MS, dur,
                                   delta=F.FRAME_MS, msg=name)


class TestFilter(unittest.TestCase):
    def test_quantised_filter_keeps_the_formants(self):
        chip = Chip()
        for name, target in (("IY", (270, 2290)), ("AA", (730, 1090)),
                             ("UW", (300, 870)), ("AE", (660, 1720))):
            fr = F.build(name)[2]
            a, _b = chip.frame_coeffs(fr, 1.0)
            peaks = response_peaks(a)
            self.assertLess(abs(peaks[0] - target[0]) / target[0], 0.30,
                            "%s F1 %.0f vs %.0f" % (name, peaks[0], target[0]))
            self.assertLess(abs(peaks[1] - target[1]) / target[1], 0.15,
                            "%s F2 %.0f vs %.0f" % (name, peaks[1], target[1]))

    def test_reflection_roundtrip(self):
        a = lpc.formants_to_lpc([500, 1500, 2500], [80, 100, 120], 10000, tilt=0.7)
        a2 = lpc.reflection_to_lpc(lpc.lpc_to_reflection(a))
        for x, y in zip(a, a2):
            self.assertAlmostEqual(x, y, places=6)

    def test_lowpass_is_flat_then_falls(self):
        secs = lpc.lowpass_coeffs(4200.0, 22050.0, 2)

        def gain(f):
            zr, zi = math.cos(-2 * math.pi * f / 22050.0), math.sin(-2 * math.pi * f / 22050.0)
            h = 1.0 + 0j
            for b0, b1, b2, a1, a2 in secs:
                num = b0 + b1 * complex(zr, zi) + b2 * complex(zr, zi) ** 2
                den = 1 + a1 * complex(zr, zi) + a2 * complex(zr, zi) ** 2
                h *= num / den
            return abs(h)

        self.assertGreater(gain(500), 0.9)
        self.assertLess(gain(9000), 0.05)


class TestConventions(unittest.TestCase):
    def names(self, text):
        return [e["name"] for e in FE.parse_currah(text)]

    def test_bare_letters_are_single_allophones(self):
        self.assertEqual(self.names("abc"), ["AE", "BB2", "KK1"])

    def test_brackets_give_the_complex_sounds(self):
        self.assertEqual(self.names("(dth)is"), ["DH1", "IH", "SS"])
        self.assertEqual(self.names("he(ll)(oo)"), ["HH1", "EH", "LL", "OW"])

    def test_pauses(self):
        self.assertEqual(self.names("a'b c.d"),
                         ["AE", "PA1", "BB2", "PA3", "KK1", "PA5", "DD1"])

    def test_last_character_decides_intonation(self):
        quiet = FE.parse_currah("(oUu)")[0]
        loud = FE.parse_currah("(ouU)")[0]
        self.assertEqual(quiet["clock_to"], 1.0)
        self.assertGreater(loud["clock_to"], 1.0)

    def test_upper_case_raises_the_clock(self):
        lower = FE.parse_currah("aa")[0]
        upper = FE.parse_currah("AA")[0]
        self.assertGreater(upper["clock_to"], lower["clock_to"])

    def test_letter_to_sound(self):
        cases = {
            "this": "(dth)is", "hello": "(hh)e(ll)(oo)", "fox": "foks",
            "night": "(nn)(ii)t", "school": "s(ck)(ouu)l", "quick": "kwik",
        }
        for word, expected in cases.items():
            self.assertEqual(FE.word_to_symbols(word), expected, word)

    def test_numbers_become_words(self):
        self.assertIn("nineteen", FE.expand_numbers("1984"))
        self.assertEqual(FE.expand_numbers("21"), "twenty one")


class TestAudio(unittest.TestCase):
    def test_upper_case_is_higher_in_pitch(self):
        v = Voice()
        low = v.render_samples(FE.parse_currah("(aa)"))
        high = v.render_samples(FE.parse_currah("(AA)"))
        f_low = autocorrelation_pitch(low, v.fs_out)
        f_high = autocorrelation_pitch(high, v.fs_out)
        self.assertGreater(f_high, f_low * 1.02,
                           "%.1f Hz vs %.1f Hz" % (f_high, f_low))

    def test_no_clipping_and_audible(self):
        v = Voice()
        pcm = v.render_text_pcm("the quick brown fox jumps over the lazy dog")
        samples = memoryview(pcm).cast("h")
        peak = max(abs(s) for s in samples)
        self.assertLessEqual(peak, 32767)
        self.assertGreater(peak, 8000)

    def test_tone_changes_the_top_octave(self):
        v = Voice()

        def high_energy(pcm):
            samples = [s / 32768.0 for s in memoryview(pcm).cast("h")]
            total = sum(s * s for s in samples) or 1.0
            # crude: first difference emphasises the top of the spectrum
            d = sum((samples[i] - samples[i - 1]) ** 2 for i in range(1, len(samples)))
            return d / total

        bright = high_energy(v.render_text_pcm("say s and sh", tone=0))
        dark = high_energy(v.render_text_pcm("say s and sh", tone=2))
        self.assertGreater(bright, dark * 1.1)

    def test_pcm_is_little_endian_16_bit(self):
        pcm = pcm16([0.0, 0.5, -0.5])
        self.assertEqual(len(pcm), 6)
        self.assertEqual(pcm[2:4], b"\xff\x3f")


if __name__ == "__main__":
    unittest.main(verbosity=2)
