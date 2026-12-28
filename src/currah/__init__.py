"""Currah uSpeech voice for NVDA.

An allophone speech synthesiser in the SP0256-AL2 family, written from
scratch: our own 12-pole LPC core, our own allophone parameters, and our own
Currah-style front end. No ROM, no firmware, no chip data.
"""

__version__ = "0.1.0"

from .voice import Voice, OUT_RATE, BASE_F0  # noqa: F401
from . import frontend, allophones, frames, lpc, chip  # noqa: F401
