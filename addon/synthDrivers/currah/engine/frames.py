"""Turn allophone names into parameter frames.

A frame is one chip parameter update: 3.2 ms at the nominal 10 kHz rate
(32 samples), which is the unit every published allophone duration is a
multiple of.
"""

from . import allophones as A

FRAME_MS = 3.2
BASE_F0 = 108.0

# A neutral, wide tract for sounds made of shaped noise. The colour of a
# fricative comes from its noise band, not from narrow resonances near
# Nyquist, which the 12-pole model cannot hold accurately.
NOISE_TRACT = ((500.0, 1500.0, 2500.0, 3500.0), (450.0, 550.0, 650.0, 750.0))


def _n(dur_ms, minimum=1):
    return max(minimum, int(round(dur_ms / FRAME_MS)))


def _frame(F, B, av=0.0, an=0.0, zeros=(), tilt=0.0, hp=0.0, lp=0.0):
    return {
        "F": tuple(float(x) for x in F),
        "B": tuple(float(x) for x in B),
        "av": float(av),
        "an": float(an),
        "zeros": tuple(zeros),
        "tilt": float(tilt),
        "hp": float(hp),
        "lp": float(lp),
    }


def build(name):
    """Frames for one allophone, before coarticulation."""
    dur = A.DUR.get(name, 80.0)
    kind = A.kind_of(name)
    frames = []

    if kind == "pause":
        n = _n(dur)
        for _ in range(n):
            frames.append(_frame((500, 1500, 2500, 3300), (200, 200, 250, 300), 0.0, 0.0))
        return frames

    if kind == "vowel":
        F, B = A.V[name]
        n = _n(dur)
        for i in range(n):
            av = 0.8 if i else 0.45
            frames.append(_frame(F, B, av))
        return frames

    if kind == "dip":
        Fs, Fe, B = A.DIPH[name]
        n = _n(dur)
        for i in range(n):
            t = i / max(1, n - 1)
            F = tuple(Fs[k] + (Fe[k] - Fs[k]) * t for k in range(4))
            frames.append(_frame(F, B, 0.8 if i else 0.5))
        return frames

    if kind == "stop":
        c = A.C[name]
        total = _n(dur)
        ncl = max(1, int(round(c["closure"] / FRAME_MS)))
        nb = max(1, int(round(c["burst"] / FRAME_MS)))
        ncl = min(ncl, total - nb - 1) if total > nb + 1 else 1
        for _ in range(ncl):
            frames.append(_frame(c["place"], c["bw"], c.get("voiced", 0.0), 0.0))
        for _ in range(nb):
            frames.append(_frame(NOISE_TRACT[0], NOISE_TRACT[1], 0.0, 0.45,
                                 hp=800.0, lp=4500.0))
        rest = max(0, total - ncl - nb)
        for i in range(rest):
            an = c.get("asp", 0.0) * (1.0 - 0.4 * i / max(1, rest))
            frames.append(_frame(NOISE_TRACT[0], NOISE_TRACT[1], 0.0, an,
                                 hp=800.0, lp=4500.0))
        return frames

    if kind == "affr":
        c = A.C[name]
        total = _n(dur)
        ncl = max(1, int(round(c["closure"] / FRAME_MS)))
        ncl = min(ncl, max(1, total - 2))
        for _ in range(ncl):
            frames.append(_frame(c["place"], c["bw"], 0.0, 0.0))
        an, av = c["fric"]
        for i in range(max(1, total - ncl)):
            frames.append(_frame(NOISE_TRACT[0], NOISE_TRACT[1], av, an,
                                 hp=c.get("hp", 0.0), lp=c.get("lp", 0.0)))
        return frames

    if kind == "fric":
        c = A.C[name]
        n = _n(dur, minimum=2)
        for i in range(n):
            frames.append(_frame(NOISE_TRACT[0], NOISE_TRACT[1], c.get("av", 0.0),
                                 c["an"], hp=c.get("hp", 0.0), lp=c.get("lp", 0.0)))
        return frames

    if kind == "nasal":
        c = A.C[name]
        n = _n(dur)
        for i in range(n):
            frames.append(_frame(c["f"], c["b"], c["av"], 0.0, c.get("zeros", ())))
        return frames

    if kind == "liquid":
        c = A.C[name]
        n = _n(dur)
        for i in range(n):
            frames.append(_frame(c["f"], c["b"], c["av"], 0.0))
        return frames

    if kind == "glide":
        c = A.C[name]
        n = _n(dur)
        for i in range(n):
            t = i / max(1, n - 1)
            F = tuple(c["f0"][k] + (c["f1"][k] - c["f0"][k]) * t for k in range(4))
            frames.append(_frame(F, c["b"], c["av"], c.get("an", 0.0)))
        return frames

    if kind == "asp":
        c = A.C[name]
        n = _n(dur)
        for i in range(n):
            frames.append(_frame(NOISE_TRACT[0], NOISE_TRACT[1], 0.0, c["an"],
                                 hp=c.get("hp", 0.0), lp=c.get("lp", 0.0)))
        return frames

    raise ValueError("unknown allophone kind for %r" % name)


def build_sequence(events):
    """Concatenate events [(name, clock_scale, is_stressed)] into frames.

    Coarticulation: formants of voiced frames near a vowel are pulled toward
    that vowel's target, which is what stops the output sounding like beads on
    a string.
    """
    frames = []
    owner = []  # index into events for each frame
    for idx, ev in enumerate(events):
        name = ev["name"]
        fs = build(name)
        frames.extend(fs)
        owner.extend([idx] * len(fs))

    # nearest vowel target for each frame (search outward a few frames)
    vowel_at = {}
    for idx, ev in enumerate(events):
        v = A.vowel_of(ev["name"])
        if v is not None and A.kind_of(ev["name"]) in ("vowel", "dip", "liquid", "glide", "nasal"):
            vowel_at[idx] = v

    def nearest_vowel(i, direction):
        j = i + direction
        steps = 0
        while 0 <= j < len(frames) and steps < 3:
            if owner[j] in vowel_at and A.kind_of(events[owner[j]]["name"]) in ("vowel", "dip"):
                return vowel_at[owner[j]]
            j += direction
            steps += 1
        return None

    out = []
    for i, fr in enumerate(frames):
        fr = dict(fr)
        if A.kind_of(events[owner[i]]["name"]) in ("vowel", "dip"):
            out.append(fr)
            continue
        if fr["av"] > 0.05 or fr["an"] > 0.05:
            for direction, weight in ((-1, 0.3), (1, 0.45)):
                v = nearest_vowel(i, direction)
                if v is not None:
                    Fv, Bv = v
                    if fr["av"] <= 0.05:
                        weight *= 0.7  # a whisper takes the next vowel's shape
                    fr["F"] = tuple(
                        fr["F"][k] * (1 - weight) + Fv[k] * weight for k in range(4)
                    )
                    fr["B"] = tuple(
                        fr["B"][k] * (1 - weight * 0.5) + Bv[k] * weight * 0.5 for k in range(4)
                    )
                    break
        out.append(fr)

    # light smoothing of formant tracks inside voiced runs
    smoothed = []
    for i, fr in enumerate(out):
        if i == 0 or i == len(out) - 1:
            smoothed.append(fr)
            continue
        a, b, c = out[i - 1], fr, out[i + 1]
        if min(a["av"], b["av"], c["av"]) > 0.1:
            F = tuple((a["F"][k] + 2 * b["F"][k] + c["F"][k]) / 4.0 for k in range(4))
            b = dict(b)
            b["F"] = F
        smoothed.append(b)
    return smoothed
