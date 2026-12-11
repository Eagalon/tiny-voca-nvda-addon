"""Hindi text normalization, applied identically to training transcripts and to inference input.

Rules (documented in DATA.md):
  0. SYSPIN annotates numbers as {written}{spoken}, e.g. {१९७२}{उन्नीस सौ बहत्तर}.
     The speaker read the spoken form, so that's the one we keep.
  1. Unicode NFC. Note: precomposed nukta letters (U+0958-095F, e.g. क़) are excluded
     from composition, so NFC always produces base letter + U+093C nukta. Typed
     input and corpus text therefore end up identical either way.
  2. Remove invisible characters that carry no pronunciation: zero-width space,
     BOM, soft hyphen. ZWJ/ZWNJ are kept because they change conjunct rendering.
  3. ASCII '|' used as a sentence end becomes the danda '।', and '||' becomes '॥'.
  4. Curly quotes become straight quotes.
  5. Whitespace: collapse runs to one space, drop spaces before . , ; : ? ! । ॥,
     and strip the ends.

Deliberately NOT normalized: spelling variants (ज़/ज, ँ/ं), digits, and Latin
words. The recording follows the text as written, so "fixing" the text would make
it disagree with the audio.
"""
import re
import unicodedata

_INVISIBLE = dict.fromkeys(map(ord, "​﻿­"))
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:?!।॥])")
# One transcript has a space between the two braces, hence the \s*.
_NUMBER_PAIR = re.compile(r"\{([^{}]*)\}\s*\{([^{}]*)\}")


_HI_0_99 = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस "
    "पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस "
    "सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरेपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ "
    "इकसठ बासठ तिरेसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर "
    "पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी "
    "अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()


def hindi_number(n: int) -> str:
    if n < 100:
        return _HI_0_99[n]
    if 1100 <= n <= 1999:  # years are read as hundreds: 1972 = उन्नीस सौ बहत्तर
        return " ".join([_HI_0_99[n // 100], "सौ"] + ([_HI_0_99[n % 100]] if n % 100 else []))
    parts = []
    for unit, name in ((10_000_000, "करोड़"), (100_000, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= unit:
            parts += [hindi_number(n // unit), name]
            n %= unit
    return " ".join(parts + ([_HI_0_99[n]] if n else []))


def digits_to_words(text: str) -> str:
    """Spells out ASCII and Devanagari digits in Hindi. The model was trained on numbers in
    words (SYSPIN's spoken form), so digits in Whisper transcripts or typed input are converted."""
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # 32,050 -> 32050
    text = re.sub(r"\d+", lambda m: f" {hindi_number(int(m.group()))} ", text)
    return re.sub(r" {2,}", " ", text).strip()


def normalize(text: str) -> str:
    text = _NUMBER_PAIR.sub(r"\2", text)
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_INVISIBLE).translate(_QUOTES)
    text = text.replace("||", "॥").replace("|", "।")
    text = re.sub(r"\s+", " ", text)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    return text.strip()
