"""Currah uSpeech front end: text in, allophone events out.

Two ways in, both landing on the same interpreter:

1. Currah syntax, exactly as the 1983 manual describes it: bare letters a-z
   (x and q absent) are single phonetic allophones, brackets mark the strong
   and complex ones, so "(dth)is" says "this"; apostrophe, space, comma and
   full stop are the four pauses; and the LAST character inside a bracket
   decides the intonation, so "(oUu)" is not intoned and "(ouU)" is.

2. English text, turned into the same symbols by our own letter-to-sound
   rules, so NVDA can read ordinary words. The rules are ours; the known
   failures are listed in the readme.
"""

import re

# Currah symbol -> allophone name. The bracketed "strong" forms are the
# word-initial variants, which is what the manual means by "used at the start
# of words or where extra emphasis is required".
SYMBOLS = {
    # single phonetic allophones
    "a": "AE", "b": "BB2", "c": "KK1", "d": "DD1", "e": "EH", "f": "FF",
    "g": "GG2", "h": "HH1", "i": "IH", "j": "JH", "k": "KK1", "l": "EL",
    "m": "MM", "n": "NN1", "o": "AA", "p": "PP", "r": "RR2", "s": "SS",
    "t": "TT1", "u": "AH1", "v": "VV", "w": "WW", "y": "YY2", "z": "ZZ",
    # double vowels
    "aa": "EY", "ay": "EY", "ee": "IY", "ii": "AY", "oo": "OW", "eau": "OW",
    # strong phonetic
    "bb": "BB1", "dd": "DD2", "gg": "GG1", "ggg": "GG3", "hh": "HH2",
    "ll": "LL", "nn": "NN2", "rr": "RR1", "tt": "TT2", "yy": "YY1",
    # complex
    "ar": "AR", "aer": "XR", "ch": "CH", "ck": "KK2", "ear": "YR",
    "eh": "AE", "er": "ER1", "err": "ER2", "ng": "NG", "or": "OR",
    "ou": "UW1", "ouu": "UW2", "ow": "AW", "oy": "OY", "sh": "SH",
    "th": "TH", "dth": "DH1", "uh": "UH", "wh": "WH", "zh": "ZH",
}

PAUSE_SYMBOLS = {
    "'": "PA1",
    " ": "PA3",
    ",": "PA4",
    ";": "PA4",
    ":": "PA4",
    ".": "PA5",
    "!": "PA5",
    "?": "PA4",
    "\n": "PA4",
}

# How much the chip clock moves for upper case. Currah's own manual describes
# it as a step up with a ramp between, not a jump.
CLOCK_UP = 1.07
CLOCK_LOW = 1.0
CLOCK_RAMP_FRAMES = 3


def parse_currah(text, sentence_intonation=False):
    """Currah allophone syntax -> events."""
    events = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "(":
            j = text.find(")", i + 1)
            if j < 0:
                # unterminated bracket: the real unit reported a syntax error
                # and said nothing. We drop the rest of the string.
                break
            inner = text[i + 1:j]
            key = inner.lower()
            if key in SYMBOLS:
                upper = inner[-1:].isupper() if inner else False
                events.append({"name": SYMBOLS[key], "upper": bool(upper)})
                i = j + 1
                continue
            # not a known symbol: treat the letters as separate allophones
            for sub in inner:
                ev = _letter_event(sub)
                if ev:
                    events.append(ev)
            i = j + 1
            continue
        if ch in PAUSE_SYMBOLS:
            events.append({"name": PAUSE_SYMBOLS[ch], "upper": False})
            i += 1
            continue
        ev = _letter_event(ch)
        if ev:
            events.append(ev)
        i += 1
    return _apply_intonation(events, sentence_intonation)


def _letter_event(ch):
    low = ch.lower()
    if low in SYMBOLS:
        return {"name": SYMBOLS[low], "upper": ch.isupper()}
    return None


def _apply_intonation(events, sentence_intonation):
    """Turn the upper-case flags into chip clock values."""
    clocks = []
    prev = CLOCK_LOW
    for ev in events:
        target = CLOCK_UP if ev.get("upper") else CLOCK_LOW
        clocks.append((prev, target))
        prev = target
    out = []
    for ev, (a, b) in zip(events, clocks):
        ev = dict(ev)
        ev["clock_from"] = a
        ev["clock_to"] = b
        out.append(ev)
    if sentence_intonation:
        out = _sentence_intonation(out)
    return out


def _sentence_intonation(events):
    """Declination across a sentence, with a rise before a question pause."""
    # find sentence boundaries at PA4/PA5
    sentence = []
    sentences = []
    for ev in events:
        sentence.append(ev)
        if ev["name"] in ("PA4", "PA5"):
            sentences.append(sentence)
            sentence = []
    if sentence:
        sentences.append(sentence)
    out = []
    for s in sentences:
        voiced = [e for e in s if e["name"] not in ("PA1", "PA2", "PA3", "PA4", "PA5")]
        n = max(1, len(voiced) - 1)
        question = s[-1]["name"] == "PA4" and False
        for k, ev in enumerate(s):
            if ev["name"] in ("PA1", "PA2", "PA3", "PA4", "PA5"):
                out.append(ev)
                continue
            idx = voiced.index(ev) if ev in voiced else 0
            t = idx / n
            clock = 1.05 - 0.09 * t
            if question:
                clock += 0.06 * t
            ev = dict(ev)
            ev["clock_from"] = ev.get("clock_from", 1.0) * clock
            ev["clock_to"] = ev.get("clock_to", 1.0) * clock
            out.append(ev)
    return out


# ---------------------------------------------------------------------------
# English letter to sound, producing Currah symbols
# ---------------------------------------------------------------------------

IRREGULAR = {
    "a": "a", "the": "(dth)e", "of": "ov", "to": "t(ouu)", "and": "and",
    "is": "iz", "are": "(ar)", "was": "woz", "were": "w(er)", "one": "wun",
    "two": "t(ouu)", "said": "s(ed)", "you": "y(ouu)", "i": "(ii)",
    "he": "h(ee)", "she": "(sh)(ee)", "we": "w(ee)", "me": "m(ee)",
    "be": "b(ee)", "they": "(dth)(ay)", "them": "(dth)em", "their": "(dth)(aer)",
    "there": "(dth)(aer)", "these": "(dth)(ee)z", "those": "(dth)(oo)z",
    "this": "(dth)is", "that": "(dth)at", "than": "(dth)an", "then": "(dth)en",
    "with": "wi(dth)", "have": "hav", "has": "haz", "had": "had",
    "do": "d(ouu)", "does": "duz", "done": "dun", "come": "cum", "some": "sum",
    "what": "wot", "where": "w(aer)", "when": "wen", "why": "w(ii)",
    "who": "h(ouu)", "whose": "h(ouu)z", "how": "h(ow)", "now": "n(ow)",
    "would": "w(uh)d", "could": "c(uh)d", "should": "(sh)(uh)d",
    "any": "en(ee)", "many": "men(ee)", "very": "ver(ee)", "only": "(oo)nl(ee)",
    "other": "u(dth)(er)", "another": "an u(dth)(er)", "because": "bic(oz)",
    "people": "p(ee)pol", "again": "agen", "against": "agenst",
    "work": "w(er)k", "word": "w(er)d", "world": "w(er)ld", "were": "w(er)",
    "your": "y(or)", "you're": "y(or)", "our": "(ow)(er)", "are": "(ar)",
    "here": "h(ear)", "hear": "h(ear)", "heart": "h(ar)t", "were": "w(er)",
    "friend": "frend", "said": "sed", "says": "sez", "done": "dun",
    "gone": "gon", "love": "luv", "move": "m(ouu)v", "live": "liv",
    "give": "giv", "have": "hav", "leave": "l(ee)v", "above": "ubuv",
    "money": "mun(ee)", "monkey": "mungkee", "none": "nun", "once": "wuns",
    "water": "w(ot)(er)", "want": "wont", "watch": "woch", "wash": "wosh",
    "was": "woz", "war": "w(or)", "warm": "w(or)m", "word": "w(er)d",
    "put": "p(uh)t", "push": "p(uh)(sh)", "pull": "p(uh)l", "full": "f(uh)l",
    "book": "b(uh)k", "look": "l(uh)k", "good": "g(uh)d", "food": "f(ouu)d",
    "moon": "m(ouu)n", "soon": "s(ouu)n", "door": "d(or)", "floor": "fl(or)",
    "four": "f(or)", "your": "y(or)", "year": "y(ear)", "years": "y(ear)z",
    "eye": "(ii)", "eyes": "(ii)z", "buy": "b(ii)", "by": "b(ii)",
    "my": "m(ii)", "why": "w(ii)", "try": "tr(ii)", "fly": "fl(ii)",
    "city": "sit(ee)", "very": "ver(ee)", "body": "bod(ee)",
    "language": "langgwij", "science": "s(ii)ens", "school": "s(ck)(ouu)l",
    "people": "p(ee)pul", "little": "litul", "table": "t(ay)bul",
    "question": "kwes(tion)", "nation": "n(ay)(sh)un", "action": "ak(sh)un",
    "inform": "inform", "information": "inform(ay)(sh)un",
    "computer": "comput(er)", "screen": "scr(ee)n", "reader": "r(ee)d(er)",
    "window": "wind(oo)", "speech": "sp(ee)ch", "voice": "voys",
    "hello": "he(ll)(oo)", "world": "w(er)ld", "currah": "curra",
    "muhammed": "muhummed", "musthafa": "mustafa", "edappal": "edappal",
    "thirteen": "(th)(er)t(ee)n", "fourteen": "f(or)t(ee)n",
    "fifteen": "fift(ee)n", "sixteen": "sikst(ee)n", "seventeen": "sevnt(ee)n",
    "eighteen": "(ay)t(ee)n", "nineteen": "n(ii)nt(ee)n",
    "twenty": "twent(ee)", "thirty": "(th)(er)t(ee)", "forty": "f(or)t(ee)",
    "fifty": "fift(ee)", "sixty": "sikst(ee)", "seventy": "sevnt(ee)",
    "eighty": "(ay)t(ee)", "ninety": "n(ii)nt(ee)", "hundred": "hundr(ed)",
    "thousand": "(th)(ow)zand", "zero": "z(ear)(oo)", "seven": "sevn",
    "eleven": "ilevn", "twelve": "twelv",
    "one": "wun", "two": "t(ouu)", "three": "(th)r(ee)", "four": "f(or)",
    "five": "f(ii)v", "six": "siks", "eight": "(ay)t", "nine": "n(ii)n",
    "first": "f(er)st", "second": "sekund", "third": "(th)(er)d",
    "please": "pl(ee)z", "sorry": "sor(ee)", "thank": "(th)angk",
    "thanks": "(th)angks", "yes": "yes", "no": "n(oo)",

}

# (grapheme, left context, right context, output). Left/right are regexes
# matched against the characters immediately before/after the grapheme.
RULES = [
    # word-level endings first
    ("tion", None, None, "(sh)un"),
    ("sion", None, None, "(zh)un"),
    ("cious", None, None, "(sh)us"),
    ("tious", None, None, "(sh)us"),
    ("ture", None, None, "(ch)(er)"),
    ("sure", None, None, "(zh)(er)"),
    ("ought", None, None, "(or)t"),
    ("ough", None, None, "(ouu)"),
    ("eigh", None, None, "(ay)"),
    ("igh", None, None, "(ii)"),
    ("ight", None, None, "(ii)t"),
    ("augh", None, None, "(or)"),
    ("air", None, None, "(aer)"),
    ("ear", None, None, "(ear)"),
    ("eer", None, None, "(ear)"),
    ("oor", None, None, "(or)"),
    ("our", None, None, "(ow)(er)"),
    ("ure", None, None, "(y)(ouu)(er)"),
    ("ex", None, None, "eks"),
    # consonants
    ("tch", None, None, "(ch)"),
    ("dge", None, None, "j"),
    ("sch", None, None, "sk"),
    ("ck", None, None, "k"),
    ("ch", None, None, "(ch)"),
    ("sh", None, None, "(sh)"),
    ("th", None, None, "(th)"),
    ("ph", None, None, "f"),
    ("gh", None, None, ""),
    ("wh", None, None, "(wh)"),
    ("ng", None, None, "(ng)"),
    ("qu", None, None, "kw"),
    ("kn", "^", None, "n"),
    ("wr", "^", None, "r"),
    ("gn", "^", None, "n"),
    ("ps", "^", None, "s"),
    ("mb", None, "$", "m"),
    ("mn", None, "$", "m"),
    ("x", None, None, "ks"),
    ("q", None, None, "k"),
    # r-coloured vowels
    ("ar", None, None, "(ar)"),
    ("or", None, None, "(or)"),
    ("er", None, None, "(er)"),
    ("ir", None, None, "(err)"),
    ("ur", None, None, "(err)"),
    # vowel digraphs
    ("ee", None, None, "(ee)"),
    ("ea", None, None, "(ee)"),
    ("ai", None, None, "(ay)"),
    ("ay", None, None, "(ay)"),
    ("oa", None, None, "(oo)"),
    ("ow", None, None, "(ow)"),
    ("ou", None, None, "(ow)"),
    ("oi", None, None, "(oy)"),
    ("oy", None, None, "(oy)"),
    ("au", None, None, "(or)"),
    ("aw", None, None, "(or)"),
    ("ew", None, None, "(ouu)"),
    ("ie", None, None, "(ee)"),
    ("ei", None, None, "(ay)"),
    ("ue", None, None, "(ouu)"),
    ("ui", None, None, "(ouu)"),
    ("oo", None, None, "(ouu)"),
    # magic e
    ("a", None, "[bcdfgklmnprstvz]e$", "(ay)"),
    ("i", None, "[bcdfgklmnprstvz]e$", "(ii)"),
    ("o", None, "[bcdfgklmnprstvz]e$", "(oo)"),
    ("u", None, "[bcdfgklmnprstvz]e$", "(ouu)"),
    ("e", None, "[bcdfgklmnprstvz]e$", "(ee)"),
    # soft c and g
    ("c", None, "[eiy]", "s"),
    ("c", None, None, "k"),
    ("g", None, "[eiy]", "j"),
    ("g", None, None, "g"),
    # final y
    ("y", None, "$", "(ee)"),
    # doubled letters
    ("bb", None, None, "b"), ("cc", None, None, "k"), ("dd", None, None, "d"),
    ("ff", None, None, "f"), ("gg", None, None, "g"), ("ll", None, None, "l"),
    ("mm", None, None, "m"), ("nn", None, None, "n"), ("pp", None, None, "p"),
    ("rr", None, None, "r"), ("ss", None, None, "s"), ("tt", None, None, "t"),
    ("zz", None, None, "z"),
    # single letters
    ("a", None, None, "a"),
    ("b", None, None, "b"),
    ("d", None, None, "d"),
    ("e", None, None, "e"),
    ("f", None, None, "f"),
    ("h", None, None, "h"),
    ("i", None, None, "i"),
    ("j", None, None, "j"),
    ("k", None, None, "k"),
    ("l", None, None, "l"),
    ("m", None, None, "m"),
    ("n", None, None, "n"),
    ("o", None, None, "o"),
    ("p", None, None, "p"),
    ("r", None, None, "r"),
    ("s", None, None, "s"),
    ("t", None, None, "t"),
    ("u", None, None, "u"),
    ("v", None, None, "v"),
    ("w", None, None, "w"),
    ("y", None, None, "y"),
    ("z", None, None, "z"),
]

VOWEL_SYMBOLS = set("aeiou") | {"(ee)", "(ii)", "(oo)", "(ay)", "(ou)", "(ouu)",
                                "(uh)", "(er)", "(err)", "(ar)", "(or)", "(ear)",
                                "(aer)", "(ow)", "(oy)"}

STRONG_INITIAL = {"b": "(bb)", "d": "(dd)", "g": "(gg)", "t": "(tt)",
                  "l": "(ll)", "n": "(nn)", "r": "(rr)", "h": "(hh)",
                  "y": "(yy)", "m": "m", "s": "s"}


def _match(pattern, text):
    if pattern is None:
        return True
    if pattern == "^":
        return text == ""
    if pattern == "$":
        return text == ""
    return re.search(pattern, text) is not None


def word_to_symbols(word):
    """One English word -> Currah symbol string."""
    low = word.lower().strip()
    if not low:
        return ""
    if low in IRREGULAR:
        out = IRREGULAR[low]
    else:
        out = _inflect(low)
    # word-initial strengthening, as the manual describes
    for weak, strong in (("b", "(bb)"), ("d", "(dd)"), ("g", "(gg)"),
                         ("t", "(tt)"), ("l", "(ll)"), ("n", "(nn)"),
                         ("r", "(rr)"), ("h", "(hh)"), ("y", "(yy)")):
        if out.startswith(weak):
            out = strong + out[len(weak):]
            break
    return out


VOICELESS_END = ("p", "t", "k", "f", "(th)")


def _inflect(low):
    """Handle the regular English endings before the plain rules."""
    if len(low) > 4 and low.endswith("ing"):
        return _rules(low[:-3]) + "i(ng)"
    if len(low) > 3 and low.endswith("ed"):
        stem = low[:-2]
        if stem.endswith(("t", "d")):
            return _rules(stem) + "(e)d"
        return _rules(stem) + "d"
    if len(low) > 3 and low.endswith("es"):
        stem = low[:-2]
        if stem.endswith(("s", "z", "x", "(sh)", "ch", "j")):
            return _rules(stem) + "(e)z"
        return _rules(stem) + "z"
    if len(low) > 2 and low.endswith("s") and not low.endswith("ss"):
        stem = low[:-1]
        out = _rules(stem)
        return out + ("s" if out.endswith(VOICELESS_END) else "z")
    if len(low) > 4 and low.endswith("ly"):
        return _rules(low[:-2]) + "l(ee)"
    return _rules(low)


def _rules(low):
    out = []
    i = 0
    n = len(low)
    while i < n:
        matched = False
        for grapheme, left, right, phones in RULES:
            g = grapheme
            if not low.startswith(g, i):
                continue
            before = low[:i][-3:]
            after = low[i + len(g):]
            if not _match(left, before):
                continue
            if right == "$":
                if after != "":
                    continue
            elif right is not None:
                if not re.match(right, after):
                    continue
            out.append(phones)
            i += len(g)
            matched = True
            break
        if not matched:
            out.append(low[i])
            i += 1
    return "".join(out)


DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven",
          "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
          "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
        "eighty", "ninety"]


def number_words(n):
    n = int(n)
    if n < 20:
        return DIGITS[n]
    if n < 100:
        return TENS[n // 10] + (" " + DIGITS[n % 10] if n % 10 else "")
    if n < 1000:
        return DIGITS[n // 100] + " hundred" + (
            " " + number_words(n % 100) if n % 100 else "")
    if n < 1000000:
        return number_words(n // 1000) + " thousand" + (
            " " + number_words(n % 1000) if n % 1000 else "")
    return " ".join(DIGITS[int(d)] for d in str(n))


def expand_numbers(text):
    def repl(m):
        s = m.group(0)
        if len(s) == 4 and s.isdigit() and 1100 <= int(s) <= 2099:
            hi, lo = int(s[:2]), int(s[2:])
            if lo == 0:
                return number_words(int(s))
            if lo < 10:
                return number_words(hi) + " oh " + number_words(lo)
            return number_words(hi) + " " + number_words(lo)
        if "." in s:
            whole, frac = s.split(".", 1)
            return number_words(int(whole)) + " point " + " ".join(
                DIGITS[int(d)] for d in frac)
        return number_words(int(s))

    return re.sub(r"\d+(?:\.\d+)?", repl, text)


LETTER_NAMES = {
    "a": "(ay)", "b": "b(ee)", "c": "s(ee)", "d": "d(ee)", "e": "(ee)",
    "f": "e(f)", "g": "j(ee)", "h": "(ay)(ch)", "i": "(ii)", "j": "j(ay)",
    "k": "k(ay)", "l": "e(ll)", "m": "e(m)", "n": "e(n)", "o": "(oo)",
    "p": "p(ee)", "q": "k(y)(ouu)", "r": "(ar)", "s": "e(s)", "t": "t(ee)",
    "u": "(y)(ouu)", "v": "v(ee)", "w": "dubuly(ouu)", "x": "e(ks)",
    "y": "w(ii)", "z": "z(ee)",
}


def text_to_symbols(text):
    """English text -> Currah symbol string, one word at a time."""
    text = expand_numbers(text)
    out = []
    for token in re.findall(r"[A-Za-z']+|[^A-Za-z']+", text):
        if re.fullmatch(r"[A-Za-z']+", token):
            bare = token.replace("'", "")
            if len(bare) == 1 and bare.lower() in LETTER_NAMES:
                out.append(LETTER_NAMES[bare.lower()])
            elif token.upper() == token and len(bare) <= 4:
                # an acronym: spell it
                out.append(" ".join(LETTER_NAMES.get(c.lower(), "") for c in bare))
            else:
                out.append(word_to_symbols(token))
        else:
            for ch in token:
                if ch in PAUSE_SYMBOLS:
                    out.append(ch)
    return "".join(out)


def text_to_events(text, mode="text"):
    """Top level: text in, allophone events out."""
    if mode == "allophones":
        return parse_currah(text, sentence_intonation=False)
    return parse_currah(text_to_symbols(text), sentence_intonation=True)
