"""The allophone set.

Names and durations follow the published SP0256-AL2 allophone table (the
64-entry list, with the durations in milliseconds that the table gives). The
acoustic parameters are mine: every formant, bandwidth, noise level and
amplitude below was set by hand for this project. No chip data is used, and
nothing here is derived from a ROM image.

The Currah uSpeech exposes a subset of these as its own symbols (see
frontend.py); the numbered variants (TT1/TT2, KK1..KK3, GG1..GG3, NN1/NN2,
RR1/RR2, DH1/DH2, HH1/HH2, UW1/UW2, YY1/YY2, ER1/ER2, BB1/BB2, DD1/DD2) are
the weak and strong forms the Currah manual refers to.
"""

# Published allophone durations in milliseconds, keyed by AL2 name.
DUR = {
    "PA1": 6.4, "PA2": 25.6, "PA3": 44.8, "PA4": 96.0, "PA5": 198.4,
    "OY": 291.2, "AY": 172.9, "EH": 54.6, "KK3": 76.8, "PP": 147.2,
    "JH": 98.4, "NN1": 172.9, "IH": 45.5, "TT2": 96.0, "RR1": 127.4,
    "AX": 54.6, "MM": 182.0, "TT1": 76.8, "DH1": 136.5, "IY": 172.9,
    "EY": 200.2, "DD1": 45.5, "UW1": 63.7, "AO": 72.8, "AA": 63.7,
    "YY2": 127.4, "AE": 81.9, "HH1": 89.6, "BB1": 36.4, "TH": 128.0,
    "UH": 72.8, "UW2": 172.9, "AW": 254.8, "DD2": 72.1, "GG3": 110.5,
    "VV": 127.4, "GG1": 72.1, "SH": 198.4, "ZH": 134.1, "RR2": 81.9,
    "FF": 108.8, "KK2": 134.4, "KK1": 115.2, "ZZ": 148.6, "NG": 200.2,
    "LL": 81.9, "WW": 145.6, "XR": 245.7, "WH": 145.2, "YY1": 91.0,
    "CH": 147.2, "ER1": 109.2, "ER2": 209.3, "OW": 172.9, "DH2": 182.0,
    "SS": 64.0, "NN2": 136.5, "HH2": 126.0, "OR": 236.6, "AR": 200.2,
    "YR": 245.7, "GG2": 69.4, "EL": 136.5, "BB2": 50.2,
    # Not in the published 64: one internal extension for the English "u" in
    # "but", which the AL2 set has no separate allophone for.
    "AH1": 90.0,
}

# --- formant data (male, Hz) -------------------------------------------------
V = {
    "IY": ((270, 2290, 3010, 3500), (60, 90, 120, 200)),
    "IH": ((400, 1920, 2560, 3400), (70, 100, 130, 200)),
    "EH": ((530, 1840, 2480, 3400), (80, 110, 140, 200)),
    "AE": ((660, 1720, 2410, 3300), (90, 120, 150, 220)),
    "AA": ((730, 1090, 2440, 3300), (90, 110, 160, 220)),
    "AO": ((570, 840, 2410, 3300), (80, 100, 150, 220)),
    "UH": ((440, 1020, 2240, 3200), (70, 100, 140, 210)),
    "UW": ((300, 870, 2240, 3200), (60, 90, 140, 210)),
    "UW1": ((300, 870, 2240, 3200), (60, 90, 140, 210)),
    "UW2": ((300, 870, 2240, 3200), (60, 90, 140, 210)),
    "AX": ((500, 1500, 2500, 3300), (80, 110, 150, 220)),
    "AH1": ((640, 1190, 2390, 3300), (90, 110, 160, 220)),
    "ER": ((490, 1350, 1690, 3300), (70, 100, 120, 200)),
    "ER1": ((490, 1350, 1690, 3300), (70, 100, 120, 200)),
    "ER2": ((490, 1350, 1690, 3300), (70, 100, 120, 200)),
    "AR": ((700, 1100, 2500, 3300), (90, 110, 160, 220)),
    "OR": ((500, 800, 2400, 3300), (80, 100, 150, 210)),
}

# diphthongs: (start formants, end formants, bandwidths)
DIPH = {
    "EY": ((400, 2000, 2500, 3300), (300, 2300, 2900, 3400), (80, 110, 140, 200)),
    "AY": ((700, 1200, 2400, 3300), (400, 2000, 2700, 3400), (90, 120, 150, 220)),
    "OY": ((500, 800, 2400, 3300), (400, 2000, 2700, 3400), (90, 120, 150, 220)),
    "AW": ((700, 1200, 2400, 3300), (400, 900, 2200, 3200), (90, 120, 150, 220)),
    "OW": ((500, 900, 2300, 3300), (400, 800, 2200, 3200), (80, 110, 140, 210)),
    "YR": ((400, 1920, 2560, 3400), (490, 1350, 1690, 3300), (70, 100, 130, 200)),
    "XR": ((530, 1840, 2480, 3400), (490, 1350, 1690, 3300), (80, 110, 140, 200)),
}

# --- consonant data ---------------------------------------------------------
# kind, place formants, bandwidths, and the pieces each kind needs.
C = {
    # voiceless plosives: closure, burst, aspiration
    "PP": dict(kind="stop", closure=45, burst=9, place=(300, 900, 2200, 3200),
               bw=(150, 250, 300, 400), voiced=0.0, asp=0.55),
    "TT1": dict(kind="stop", closure=40, burst=9, place=(400, 1800, 2600, 3300),
                bw=(150, 250, 300, 400), voiced=0.0, asp=0.5),
    "TT2": dict(kind="stop", closure=45, burst=10, place=(400, 1800, 2600, 3300),
                bw=(150, 250, 300, 400), voiced=0.0, asp=0.6),
    "KK1": dict(kind="stop", closure=50, burst=11, place=(300, 1900, 2400, 3200),
                bw=(150, 300, 350, 400), voiced=0.0, asp=0.55),
    "KK2": dict(kind="stop", closure=50, burst=11, place=(300, 1900, 2400, 3200),
                bw=(150, 300, 350, 400), voiced=0.0, asp=0.55),
    "KK3": dict(kind="stop", closure=55, burst=12, place=(300, 1900, 2400, 3200),
                bw=(150, 300, 350, 400), voiced=0.0, asp=0.65),
    # voiced plosives: shorter closure, buzz through the closure, short burst
    "BB1": dict(kind="stop", closure=35, burst=6, place=(300, 900, 2200, 3200),
                bw=(150, 250, 300, 400), voiced=0.35, asp=0.0),
    "BB2": dict(kind="stop", closure=30, burst=6, place=(300, 900, 2200, 3200),
                bw=(150, 250, 300, 400), voiced=0.35, asp=0.0),
    "DD1": dict(kind="stop", closure=30, burst=6, place=(400, 1800, 2600, 3300),
                bw=(150, 250, 300, 400), voiced=0.4, asp=0.0),
    "DD2": dict(kind="stop", closure=30, burst=6, place=(400, 1800, 2600, 3300),
                bw=(150, 250, 300, 400), voiced=0.4, asp=0.0),
    "GG1": dict(kind="stop", closure=40, burst=8, place=(300, 1900, 2400, 3200),
                bw=(150, 300, 350, 400), voiced=0.35, asp=0.0),
    "GG2": dict(kind="stop", closure=38, burst=8, place=(300, 1900, 2400, 3200),
                bw=(150, 300, 350, 400), voiced=0.35, asp=0.0),
    "GG3": dict(kind="stop", closure=45, burst=8, place=(300, 1900, 2400, 3200),
                bw=(150, 300, 350, 400), voiced=0.35, asp=0.0),
    # affricates
    "CH": dict(kind="affr", closure=45, hp=1700, lp=3700,
               place=(400, 1800, 2600, 3300), bw=(150, 250, 300, 400),
               fric=(0.8, 0.0)),
    "JH": dict(kind="affr", closure=28, hp=1700, lp=3700,
               place=(400, 1800, 2600, 3300), bw=(150, 250, 300, 400),
               fric=(0.45, 0.3)),
    # nasals: low first formant plus an antiformant
    "MM": dict(kind="nasal", f=(250, 1100, 2200, 3200), b=(90, 200, 300, 400),
               zeros=((900, 250),), av=0.55),
    "NN1": dict(kind="nasal", f=(250, 1700, 2600, 3300), b=(90, 250, 300, 400),
                zeros=((1500, 300),), av=0.55),
    "NN2": dict(kind="nasal", f=(250, 1700, 2600, 3300), b=(90, 250, 300, 400),
                zeros=((1500, 300),), av=0.55),
    "NG": dict(kind="nasal", f=(250, 2000, 2600, 3300), b=(90, 300, 300, 400),
               zeros=((1800, 300),), av=0.55),
    # liquids
    "LL": dict(kind="liquid", f=(350, 900, 2600, 3300), b=(80, 130, 300, 400), av=0.7),
    "EL": dict(kind="liquid", f=(350, 900, 2600, 3300), b=(80, 130, 300, 400), av=0.65),
    "RR1": dict(kind="liquid", f=(400, 1200, 1600, 3300), b=(80, 120, 200, 300), av=0.7),
    "RR2": dict(kind="liquid", f=(400, 1200, 1600, 3300), b=(80, 120, 200, 300), av=0.7),
    # glides
    "WW": dict(kind="glide", f0=(300, 600, 2200, 3200), f1=(500, 900, 2400, 3300),
               b=(70, 110, 200, 300), av=0.65),
    "YY1": dict(kind="glide", f0=(300, 2200, 3000, 3400), f1=(400, 1900, 2560, 3400),
                b=(70, 110, 150, 200), av=0.65),
    "YY2": dict(kind="glide", f0=(300, 2200, 3000, 3400), f1=(400, 1900, 2560, 3400),
                b=(70, 110, 150, 200), av=0.65),
    # unvoiced fricatives
    "SS": dict(kind="fric", hp=3600, lp=4800, an=0.85, av=0.0),
    "SH": dict(kind="fric", hp=1700, lp=3700, an=0.80, av=0.0),
    "FF": dict(kind="fric", hp=900,  lp=4300, an=0.40, av=0.0),
    "TH": dict(kind="fric", hp=2400, lp=4800, an=0.28, av=0.0),
    # voiced fricatives
    "VV": dict(kind="fric", hp=800,  lp=4000, an=0.18, av=0.30),
    "DH1": dict(kind="fric", hp=2000, lp=4500, an=0.16, av=0.26),
    "DH2": dict(kind="fric", hp=2000, lp=4500, an=0.16, av=0.26),
    "ZZ": dict(kind="fric", hp=3500, lp=4900, an=0.35, av=0.22),
    "ZH": dict(kind="fric", hp=1700, lp=3700, an=0.35, av=0.26),
    # aspiration
    "HH1": dict(kind="asp", hp=250, lp=2600, an=0.40),
    "HH2": dict(kind="asp", hp=250, lp=2600, an=0.40),
    "WH": dict(kind="glide", f0=(300, 600, 2200, 3200), f1=(500, 900, 2400, 3300),
               b=(70, 110, 200, 300), av=0.4, an=0.3),
}

PAUSES = ("PA1", "PA2", "PA3", "PA4", "PA5")


def is_pause(name):
    return name in PAUSES


def kind_of(name):
    if name in PAUSES:
        return "pause"
    if name in DIPH:
        return "dip"
    if name in C:
        return C[name]["kind"]
    return "vowel"


def vowel_of(name):
    """Formant target of a voiced allophone, or None."""
    if name in V:
        return V[name]
    if name in DIPH:
        return DIPH[name][1], DIPH[name][2]
    if name in C:
        c = C[name]
        for key in ("f", "place", "f1"):
            if key in c:
                return c[key], c.get("b", c.get("bw", (90, 120, 180, 250)))
    return None
