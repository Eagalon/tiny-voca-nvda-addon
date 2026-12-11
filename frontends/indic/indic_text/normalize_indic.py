"""Text normalizer for the multilingual TTS (2026-12-03): written forms -> spoken words, per language, MIXED-LANGUAGE aware.

Languages: hi (delegates to normalize_hi, the 5M's proven normalizer), bn gu kn ml mr or pa ta te ur sa sd mni, and en
for English stretches inside them.

Mixed sentences: every number/format is read in the language of the words it belongs with: the nearest word on the
right, else on the left (a script decides the language: Latin = English, Tamil script = Tamil, ...), else the voice's
language. Native digits (৫, ௫, ५ ...) say their own script. "meeting 5 pm" -> five pm; "5 बजे" -> पाँच बजे.

Number words: AI4Bharat's indic-numtowords (MIT), with fixes found by a number check script: Urdu letters
(Arabic ي/ك -> ی/ک) and misspelled numbers, Manipuri doubled vowel signs and 89, Punjabi 73, Kannada 83 and its broken
hundreds (composed here by rule), Sindhi crashes on hundreds/thousands (composed here by rule). Connecting words that are
not verified for a language fall back to English in Latin letters (read by the front end as English, as people mix).
  from indic_text import normalize
  normalize("மீட்டிங் 5 pm-க்கு, கட்டணம் ₹250", "ta")
"""
import re
import unicodedata

from indic_numtowords import num2words

LANGS = ("hi", "bn", "gu", "kn", "ml", "mr", "or", "pa", "ta", "te", "ur", "sa", "sd", "mni", "en")
SCRIPT_LANG = {"beng": "bn", "guru": "pa", "gujr": "gu", "orya": "or", "taml": "ta", "telu": "te", "knda": "kn", "mlym": "ml",
               "arab": "ur", "mtei": "mni", "latn": "en"}
RANGES = [("deva", 0x0900, 0x097F), ("beng", 0x0980, 0x09FF), ("guru", 0x0A00, 0x0A7F), ("gujr", 0x0A80, 0x0AFF),
          ("orya", 0x0B00, 0x0B7F), ("taml", 0x0B80, 0x0BFF), ("telu", 0x0C00, 0x0C7F), ("knda", 0x0C80, 0x0CFF),
          ("mlym", 0x0D00, 0x0D7F), ("arab", 0x0600, 0x06FF), ("mtei", 0xABC0, 0xABFF)]
NATIVE_DIGITS = {"०१२३४५६७८९": "deva", "০১২৩৪৫৬৭৮৯": "beng", "੦੧੨੩੪੫੬੭੮੯": "guru", "૦૧૨૩૪૫૬૭૮૯": "gujr",
                 "୦୧୨୩୪୫୬୭୮୯": "orya", "௦௧௨௩௪௫௬௭௮௯": "taml", "౦౧౨౩౪౫౬౭౮౯": "telu", "೦೧೨೩೪೫೬೭೮೯": "knda",
                 "൦൧൨൩൪൫൬൭൮൯": "mlym", "۰۱۲۳۴۵۶۷۸۹": "arab", "٠١٢٣٤٥٦٧٨٩": "arab", "꯰꯱꯲꯳꯴꯵꯶꯷꯸꯹": "mtei"}
DIGIT_MAP = {ch: str(i) for digits in NATIVE_DIGITS for i, ch in enumerate(digits)}
DIGIT_SCRIPT = {ch: script for digits, script in NATIVE_DIGITS.items() for ch in digits}

# Connecting words per language. Only entries checked against that language's Rasa text are native; the rest are absent
# and fall back to the English word (TABLE_EN). "rupees": word after an amount; "percent"; "point": decimal point;
# "to": a range (10-15).
TABLE = {
    "bn": {"rupees": "টাকা", "percent": "শতাংশ"},
    "gu": {"rupees": "રૂપિયા", "percent": "ટકા"},
    "kn": {"rupees": "ರೂಪಾಯಿ", "percent": "ಶೇಕಡಾ"},
    "ml": {"rupees": "രൂപ", "percent": "ശതമാനം"},
    "mr": {"rupees": "रुपये", "percent": "टक्के"},
    "or": {"rupees": "ଟଙ୍କା", "percent": "ପ୍ରତିଶତ"},
    "pa": {"rupees": "ਰੁਪਏ", "percent": "ਪ੍ਰਤੀਸ਼ਤ"},
    "ta": {"rupees": "ரூபாய்", "percent": "சதவீதம்"},
    "te": {"rupees": "రూపాయలు", "percent": "శాతం"},
    "ur": {"rupees": "روپے", "percent": "فیصد"},
    "sa": {"rupees": "रूप्यकाणि", "percent": "प्रतिशतम्"},
    "sd": {"rupees": "रुपया"},
    "mni": {},
}
TABLE_EN = {"rupees": "rupees", "percent": "percent", "point": "point", "to": "to"}
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]


# ---------------------------------------------------------------- number words
_EN_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen " \
           "eighteen nineteen".split()
_EN_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def english_number(n):
    """Indian-English cardinal (lakh and crore, as English is spoken in India)."""
    if n < 20:
        return _EN_ONES[n]
    if n < 100:
        return _EN_TENS[n // 10] + ("" if n % 10 == 0 else " " + _EN_ONES[n % 10])
    for size, name in ((10 ** 7, "crore"), (10 ** 5, "lakh"), (1000, "thousand"), (100, "hundred")):
        if n >= size:
            head, rest = divmod(n, size)
            return english_number(head) + " " + name + ("" if rest == 0 else " " + english_number(rest))
    return str(n)


# fixes found by the audit (a number check script, 2026-12-03)
_FIX = {
    "ur": {5: "پانچ", 23: "تئیس", 27: "ستائیس", 28: "اٹھائیس", 29: "انتیس", 26: "چھبیس"},
    "pa": {73: "ਤਿਹੱਤਰ"},
    "kn": {83: "ಎಂಬತ್ತಮೂರು"},
    "mni": {},
}


def _library(n, lang):
    w = num2words(n, lang=lang, variations=False)
    if lang == "ur":
        w = w.replace("ي", "ی").replace("ك", "ک")     # Arabic yeh/kaf -> Urdu
    if lang == "mni":
        w = re.sub(r"([ꯣ-ꯪ])\1+", r"\1", w)                      # doubled vowel signs
    return w.strip()


def _kannada(n):
    """Kannada composed by rule: the library's 0-99 (with 83 fixed); hundreds drop the final -u before a remainder
    (ನೂರು -> ನೂರ ಹತ್ತು); thousand/lakh/crore take -ದ before a remainder (ಸಾವಿರದ, ಲಕ್ಷದ)."""
    if n < 100:
        return _FIX["kn"].get(n) or _library(n, "kn")
    if n < 1000:
        h, r = divmod(n, 100)
        head = _library(h * 100, "kn")
        return head if r == 0 else head[:-1] + " " + _kannada(r)
    for size, name in ((10 ** 7, "ಕೋಟಿ"), (10 ** 5, "ಲಕ್ಷ"), (1000, "ಸಾವಿರ")):
        if n >= size:
            h, r = divmod(n, size)
            head = _kannada(h) + " " + name
            return head if r == 0 else head + "ದ " + _kannada(r)
    return str(n)


SINDHI_SCALE = None     # filled by _sindhi_scale() from words checked in Rasa Sindhi text (see verify script)


def _sindhi(n):
    """Sindhi composed by rule from the library's 0-99 and the scale words (सौ, हज़ार, लख, करोड़)."""
    scale = {100: "सौ", 1000: "हज़ार", 10 ** 5: "लख", 10 ** 7: "करोड़"}
    if n < 100:
        return _library(n, "sd")
    for size in (10 ** 7, 10 ** 5, 1000, 100):
        if n >= size:
            h, r = divmod(n, size)
            head = (_sindhi(h) + " " if h > 1 or size > 100 else "") + scale[size]
            return head if r == 0 else head + " " + _sindhi(r)
    return str(n)


def number_words(n, lang):
    if lang == "en":
        return english_number(n)
    if lang == "hi":
        from .text_norm import hindi_number
        return hindi_number(n)
    if lang == "kn":
        return _kannada(n)
    if lang == "sd":
        return _sindhi(n)
    fix = _FIX.get(lang, {})
    if n in fix:
        return fix[n]
    if n >= 10 ** 9:
        # the library reads >9-digit numbers digit by digit, but crashes when given an int (iterates it); do it here
        # (found 2026-12-03 on account / phone numbers in rumik's indic22 prompts: bn_000158, bn_000249, bn_000335)
        return digit_words(str(n), lang)
    w = _library(n, lang)
    if lang == "mni" and n % 100 == 99 and w.endswith("ꯃꯔꯐꯨ ꯃꯥꯄꯟ"):
        # the library says 80+9 for every -99 (ꯃꯔꯐꯨ ꯃꯥꯄꯟ); 90 is ꯃꯧꯗ꯭ꯔꯥ (its own 98 = ꯃꯧꯗ꯭ꯔꯥ ꯅꯤꯄꯥꯟ)
        w = w[: -len("ꯃꯔꯐꯨ ꯃꯥꯄꯟ")] + _library(90, "mni") + " ꯃꯥꯄꯟ"
    return w


def digit_words(s, lang):
    return " ".join(number_words(int(d), lang) for d in s if d.isdigit())


def word(key, lang):
    return TABLE.get(lang, {}).get(key) or TABLE_EN[key]


# ---------------------------------------------------------------- language of a number from its neighbours
def char_script(ch):
    if ch.isascii() and ch.isalpha():
        return "latn"
    o = ord(ch)
    for name, lo, hi in RANGES:
        if lo <= o <= hi and not ch.isdigit():
            return name
    return None


def _word_script(w):
    for ch in w:
        s = char_script(ch)
        if s:
            return s
    return None


def context_lang(text, start, end, default):
    """Language for a number at text[start:end]: its own native digits, else the nearest word right, else left."""
    for ch in text[start:end]:
        if ch in DIGIT_SCRIPT:
            s = DIGIT_SCRIPT[ch]
            return default if s == "deva" else SCRIPT_LANG.get(s, default)
    right = re.findall(r"[^\s\d.,:/\-–%₹$]+", text[end:end + 40])
    left = re.findall(r"[^\s\d.,:/\-–%₹$]+", text[max(0, start - 40):start])
    for w in right[:1] + left[-1:]:
        s = _word_script(w)
        if s == "deva":
            return default if default in ("hi", "mr", "sa", "sd") else "hi"
        if s:
            return SCRIPT_LANG.get(s, default)
    return default


# ---------------------------------------------------------------- formats
NUM = r"\d+(?:,\d{2,3})*(?:\.\d+)?"


def _num(s, lang):
    s = s.replace(",", "")
    if "." in s:
        whole, frac = s.split(".", 1)
        return number_words(int(whole or 0), lang) + " " + word("point", lang) + " " + digit_words(frac, lang)
    return number_words(int(s), lang)


def normalize(text, lang):
    """Spoken form of ``text`` read by a voice of language ``lang`` (numbers in mixed stretches follow their context)."""
    if lang == "hi":
        from .normalize_hi import normalize_hi
        return normalize_hi(text, english=False)
    t = unicodedata.normalize("NFC", text)
    rules = [
        # money, percent first (an amount must not be read digit by digit)
        (rf"(?:₹|Rs\.?|INR)\s?({NUM})", lambda m, L: _num(m.group(1), L) + " " + word("rupees", L)),
        (rf"({NUM})\s?%", lambda m, L: _num(m.group(1), L) + " " + word("percent", L)),
        # Indian mobile numbers: digit by digit
        (r"(?:\+91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b", lambda m, L: digit_words(m.group(0).replace("+91", ""), L)),
        # dates dd/mm/yyyy -> day month year (Gregorian month names are said in English across India)
        (r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b",
         lambda m, L: (number_words(int(m.group(1)), L) + " " + MONTHS_EN[int(m.group(2)) - 1] + " " + number_words(int(m.group(3)), L))
         if 1 <= int(m.group(2)) <= 12 else m.group(0)),
        # clock times h:mm
        (r"\b(\d{1,2}):([0-5]\d)\b",
         lambda m, L: number_words(int(m.group(1)), L) + ("" if m.group(2) == "00" else " " + number_words(int(m.group(2)), L))),
        # English ordinals 1st 2nd 21st
        (r"\b(\d+)(st|nd|rd|th)\b", lambda m, L: english_ordinal(int(m.group(1)))),
        # ranges 10-15
        (rf"\b({NUM})\s?[-–]\s?({NUM})\b", lambda m, L: _num(m.group(1), L) + " " + word("to", L) + " " + _num(m.group(2), L)),
        # any other number
        (NUM, lambda m, L: _num(m.group(0), L)),
    ]
    native = "".join(DIGIT_MAP)
    for pattern, render in rules:
        t = _sub(pattern.replace(r"\d", "[0-9" + native + "]"), render, t, lang)
    t = re.sub(r"\s+", " ", t).strip()
    for w in {v["rupees"] for v in TABLE.values() if "rupees" in v} | {"rupees"}:
        t = t.replace(f"{w} {w}", w)                                  # "₹500 টাকা" already had the word
    return t


class _Match:
    """A match whose groups have native digits turned into ASCII (the render functions do integer maths)."""

    def __init__(self, m):
        self._m = m

    def group(self, i=0):
        g = self._m.group(i)
        return None if g is None else "".join(DIGIT_MAP.get(ch, ch) for ch in g)

    def start(self):
        return self._m.start()

    def end(self):
        return self._m.end()


def _sub(pattern, render, text, lang):
    out, last = [], 0
    for m in re.finditer(pattern, text):
        out.append(text[last:m.start()])
        target = context_lang(text, m.start(), m.end(), lang)
        out.append(" " + render(_Match(m), target) + " ")
        last = m.end()
    out.append(text[last:])
    return "".join(out)


_EN_ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
           "twelve": "twelfth"}


def english_ordinal(n):
    w = english_number(n)
    head, _, last = w.rpartition(" ")
    if last in _EN_ORD:
        last = _EN_ORD[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return (head + " " + last).strip()
