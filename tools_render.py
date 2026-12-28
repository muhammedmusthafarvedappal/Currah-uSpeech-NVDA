"""Render the demo WAVs with the packaged engine."""
import os
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "addon", "synthDrivers", "currah"))
from engine.voice import Voice  # noqa: E402

OUT = "/downloads/currah-demo"
os.makedirs(OUT, exist_ok=True)


def save(path, pcm, fs):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes(pcm)


v = Voice()
DEMOS = [
    ("01-hello", "he(ll)(oo)", "allophones", 1),
    ("02-pangram", "the quick brown fox jumps over the lazy dog", "text", 1),
    ("03-intro", "this is the currah uspeech voice, running in nvda.", "text", 1),
    ("04-allophone-mode", "(dth)is iz (dth)e curra y(ouu)sp(ee)ch", "allophones", 1),
    ("05-case-intonation", "aaAAaaAAaaAAaaAAaa", "allophones", 1),
    ("06-numbers", "one 2 three 1984 21 100", "text", 1),
    ("07-letters", "A B C D E F", "text", 1),
    ("08-manual-examples", "(II)'m sor(ee), but y(OR) ans(er) woz incurrect", "allophones", 1),
    ("09-bright", "the quick brown fox jumps over the lazy dog", "text", 0),
    ("10-dark", "the quick brown fox jumps over the lazy dog", "text", 2),
    ("11-currah-sentence", "the currah uspeech adds a voice to the spectrum.", "text", 1),
]

for name, text, mode, tone in DEMOS:
    pcm = v.render_text_pcm(text, mode=mode, tone=tone)
    save(os.path.join(OUT, name + ".wav"), pcm, v.fs_out)
    print(f"{name:22s} {len(pcm)/2/v.fs_out:5.2f}s  {text[:44]}")
