CURRAH uSPEECH FOR NVDA
version 0.1.0
Muhammed Musthafa R V Edappal
https://github.com/muhammedmusthafarvedappal


WHAT THIS IS

The Currah MicroSpeech was a speech unit for the ZX Spectrum, sold in 1983. It
plugged into the expansion port and said things like "hello" in a buzzy,
mechanical voice. This is that voice, built as an NVDA synthesiser.

It is built from scratch. There is no ROM and no firmware in it, and nothing
was taken from a ROM site. The Currah unit was a General Instrument SP0256-AL2
allophone chip with a small ROM that only converted text into allophone codes;
the sound itself came from the chip. This add-on contains our own
SP0256-style synthesiser (12-pole LPC, 3.2 ms parameter frames, quantised
reflection coefficients, 10 kHz sample rate, output limited to about 5 kHz) and
our own allophone table, so every sound is generated rather than copied.


INSTALL

1. Open currah-uspeech-0.1.0.nvda-addon. In File Explorer, press Enter on it.
   Or use NVDA menu, Tools, Add-on store, Install from file.
2. Restart NVDA when it asks.
3. NVDA menu, Preferences, Settings, Speech, then choose "Currah uSpeech" as
   the synthesizer.


SETTINGS

Voice
  "Currah uSpeech" reads ordinary English text. The letter-to-sound rules are
  ours and they are described below.
  "Currah uSpeech (allophone strings)" says exactly what you type, in the
  Currah convention. Use this one to type the sounds yourself.

Variant
  Bright, Normal or Dark. This is how muffled the output is: Bright keeps more
  of the top octave, Dark rolls it off hard. Normal is the default.

Rate, Pitch, Volume
  As usual. Rate changes how long each sound lasts, not the pitch.


THE CURRAH CONVENTION (allophone strings)

This is the 1983 notation, from the unit's own manual.

  Single letters a to z, except x and q, are single phonetic allophones:
  "a" as in at, "b" as in tab, and so on. "x" and "q" are missing on purpose:
  you spell them out, so "queen" is "kw(ee)n" and "box" is "boks".

  Double vowels, in brackets:
    (aa) or (ay)   ay in hay
    (ee)           ee in see
    (ii)           i in hive
    (oo) or (eau)  o in stove

  Strong forms, used at the start of a word or for emphasis:
    (bb) (dd) (gg) (ggg) (hh) (ll) (nn) (rr) (tt) (yy)

  Complex sounds:
    (ar) arm        (aer) repair     (ch) church     (ck) clock
    (ear) clear     (eh) wary        (er) leader     (err) purr
    (ng) tongue     (or) sore        (ou) root       (ouu) food
    (ow) now        (oy) boy         (sh) ship       (th) thin
    (dth) then      (uh) took        (wh) whig       (zh) azure

  Pauses:
    apostrophe   very short pause, as in can't
    space        pause between words
    comma        pause between phrases
    full stop    pause between sentences

So "this" is "(dth)is", "hello" is "he(ll)(oo)", and "string" is "stri(ng)".

INTONATION. Upper case raises the pitch. In a bracketed sound it is the last
character inside the bracket that decides, so "(oUu)" is not raised and
"(ouU)" is. Try "aaAAaaAAaaAAaaAAaa": it yodels, as the manual says it should.

The pitch does not jump. It ramps, because the intonation is made by changing
the clock fed to the chip, and that changes the pitch, the formants and the
length of each sound together. That is how the real unit did it, and it is how
this one does it.


TEXT MODE AND ITS KNOWN FAILURES

In text mode the add-on turns English into allophones with rules, not with a
pronouncing dictionary. That is the honest description: it is not a general
letter-to-sound system, and it will get things wrong.

It handles: common words from a built-in list, the usual digraphs (sh, ch, th,
ph, wh, ck, ng, qu), vowel digraphs and magic-e, soft c and g, r-coloured
vowels, -ing, -ed, -es and plural -s, numbers as words, years, and acronyms
spelled out letter by letter.

It will fail on:
  - names and proper nouns it does not know
  - words borrowed from other languages
  - the "ough" family beyond the common cases
  - unusual silent letters
  - unstressed syllables: every vowel is given its full value, so it sounds
    over-articulated, which is also how allophone speech always sounds
  - letter names inside a mixed-case word

If a word comes out wrong, the reliable fix is to type it in allophone mode.


WHAT IS MODELLED AND WHAT IS OUR OWN CHOICE

Modelled on the hardware and the Currah unit:
  - the allophone set and its published durations
  - a parameter frame every 3.2 ms (every published duration is a multiple of
    3.2 ms, which is where that number comes from)
  - 12-pole LPC with pitch and noise excitation, and coarse quantisation of the
    coefficients, which is where the buzz comes from
  - the clock-driven intonation, including the ramp
  - the chip repeating its last frame until it is muted, so a trailing pause
    is added after the last sound
  - a new command chopping off the one being spoken

Our own choices, because the chip's internals are not published:
  - the frame length and the coefficient widths (6-bit reflection
    coefficients, 4-bit gains, 6-bit pitch)
  - the 108 Hz base pitch and every formant, bandwidth and level in the
    allophone table
  - the three tone settings and their filters

None of those are claimed as chip facts.


LICENCE AND CREDITS

GPL version 2 or later, the same licence NVDA itself uses.

The allophone names and their durations come from the published SP0256-AL2
allophone table. The speech conventions come from the Currah MicroSpeech
programming manual, first edition, 1983. Everything else here, the synthesiser,
the parameters and the front end, was written for this add-on.
