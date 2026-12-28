"""Voice: events in, audio out.

Ties the front end, the frame builder and the chip model together, and adds
the two behaviours the Currah unit is known for: the ramp between intonation
levels, and the fact that the chip cannot stop on its own, so a trailing pause
is needed after the last sound.

Standard library only: this runs inside NVDA.
"""

from . import allophones as A
from . import frames as F
from . import frontend
from .chip import Chip, resample, tone_filter, normalise, pcm16, FS, OUT_RATE

BASE_F0 = 108.0


class Voice:
    def __init__(self, fs_out=OUT_RATE, seed=1983):
        self.fs_out = fs_out
        self.chip = Chip(seed=seed)

    def events_to_frames(self, events, pitch=1.0, speed=1.0):
        if not events:
            return [], []
        events = list(events)
        if not A.is_pause(events[-1]["name"]):
            # the chip repeats its last frame until it is muted
            events.append({"name": "PA1", "clock_from": 1.0, "clock_to": 1.0})
        built = [{"name": ev["name"]} for ev in events]
        frames = F.build_sequence(built)

        clocks = []
        for ev in events:
            n = len(F.build(ev["name"]))
            a = ev.get("clock_from", 1.0)
            b = ev.get("clock_to", 1.0)
            for k in range(n):
                if k < frontend.CLOCK_RAMP_FRAMES and abs(a - b) > 1e-6:
                    clocks.append(a + (b - a) * (k + 1) / frontend.CLOCK_RAMP_FRAMES)
                else:
                    clocks.append(b)
        clocks = clocks[: len(frames)]
        while len(clocks) < len(frames):
            clocks.append(clocks[-1] if clocks else 1.0)

        f0 = BASE_F0 * float(pitch)
        for fr in frames:
            fr["f0"] = f0
        return frames, clocks

    def render_samples(self, events, pitch=1.0, speed=1.0, tone=1):
        frames, clocks = self.events_to_frames(events, pitch=pitch, speed=speed)
        y = self.chip.render(frames, clocks, speed=speed, tone=tone)
        y = resample(y, FS, self.fs_out)
        y = tone_filter(y, self.fs_out, tone)
        return normalise(y)

    def render_pcm(self, events, pitch=1.0, speed=1.0, volume=1.0, tone=1):
        y = self.render_samples(events, pitch=pitch, speed=speed, tone=tone)
        if volume != 1.0:
            y = [v * float(volume) for v in y]
        return pcm16(y)

    def render_text_pcm(self, text, mode="text", pitch=1.0, speed=1.0,
                        volume=1.0, tone=1):
        events = frontend.text_to_events(text, mode=mode)
        return self.render_pcm(events, pitch=pitch, speed=speed, volume=volume,
                               tone=tone)

    # NVDA settings are 0..100; map them onto something usable
    @staticmethod
    def nvda_rate_to_speed(rate):
        """NVDA rate -> a multiplier on how long each frame lasts.

        Higher NVDA rate means shorter frames, so the factor goes down as the
        rate goes up. 50 is the chip's natural speed.
        """
        r = max(0, min(100, int(rate)))
        return 2.0 ** (-(r - 50) / 50.0 * 1.2)

    @staticmethod
    def nvda_pitch_to_scale(pitch):
        p = max(0, min(100, int(pitch)))
        return 2.0 ** ((p - 50) / 50.0 * 0.45)
