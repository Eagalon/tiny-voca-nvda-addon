"""Hindi / Hinglish text front-end for the small TTS: written forms -> the words a speaker says.

Applied identically to training transcripts (build_manifest.py) and to input text at synthesis time, so the model
only ever sees spoken forms. Small TTS models fail on numbers, dates, codes and English words (Phonon and Underdog
Woof both ship a separate normaliser + a respelling list for exactly this); this is ours.

Handled, in order: money (₹/Rs/INR/$, lakh/crore, paise), percent, clock times (साढ़े/सवा/पौने), dates
(15/08/1947, 15 अगस्त 2024), phone numbers / PIN / OTP (digit by digit), ordinals (Hindi forms with gender:
पहला/पहली, ग्यारहवाँ/ग्यारहवीं/ग्यारहवें; English-style "12th" before an English-ish word -> "ट्वेल्थ"), decimals and
fractions (डेढ़, ढाई, साढ़े), units (km, kg, °C, GB, ...), ranges (10-15 -> दस से पंद्रह), simple maths, acronyms
(UPSC -> यूपीएससी, letter by letter), a respelling dictionary for common English words and brands
(respell_hi.tsv: WhatsApp -> व्हाट्सऐप), then any digits left (text_norm.digits_to_words).
English words not in the dictionary stay in Latin script (Hinglish convention: the model learns them from English
and code-mixed speech).

  from indic_text import normalize_hi
  normalize_hi("12th class का result 15/08/2024 को 7:30 बजे आएगा, fees ₹2,50,000 है")
"""
import re
import unicodedata
from pathlib import Path

from .text_norm import digits_to_words, hindi_number, normalize

MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
MONTH_IN = {unicodedata.normalize("NFC", m.lower()): i for i, ms in enumerate([
    ["jan", "january", "जनवरी"], ["feb", "february", "फ़रवरी", "फरवरी"], ["mar", "march", "मार्च"],
    ["apr", "april", "अप्रैल"], ["may", "मई"], ["jun", "june", "जून"], ["jul", "july", "जुलाई"],
    ["aug", "august", "अगस्त"], ["sep", "sept", "september", "सितंबर", "सितम्बर"], ["oct", "october", "अक्टूबर"],
    ["nov", "november", "नवंबर", "नवम्बर"], ["dec", "december", "दिसंबर", "दिसम्बर"]]) for m in ms}
DIGIT = ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ"]
LETTER = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ए बी सी डी ई एफ़ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split()))
EN_ORD = {1: "फ़र्स्ट", 2: "सेकंड", 3: "थर्ड", 4: "फ़ोर्थ", 5: "फ़िफ़्थ", 6: "सिक्स्थ", 7: "सेवंथ", 8: "एटथ", 9: "नाइंथ",
          10: "टेंथ", 11: "इलेवंथ", 12: "ट्वेल्थ", 13: "थर्टींथ", 14: "फ़ोर्टींथ", 15: "फ़िफ़्टींथ", 16: "सिक्स्टींथ",
          17: "सेवनटींथ", 18: "एटींथ", 19: "नाइनटींथ"}
EN_TENS = {2: ("ट्वेंटी", "ट्वेंटिएथ"), 3: ("थर्टी", "थर्टिएथ"), 4: ("फ़ोर्टी", "फ़ोर्टिएथ"), 5: ("फ़िफ़्टी", "फ़िफ़्टिएथ"),
           6: ("सिक्स्टी", "सिक्स्टिएथ"), 7: ("सेवंटी", "सेवंटिएथ"), 8: ("एटी", "एटिएथ"), 9: ("नाइंटी", "नाइंटिएथ")}
EN_DIGIT = ["ज़ीरो", "वन", "टू", "थ्री", "फ़ोर", "फ़ाइव", "सिक्स", "सेवन", "एट", "नाइन"]
EN_TEEN = ["टेन", "इलेवन", "ट्वेल्व", "थर्टीन", "फ़ोर्टीन", "फ़िफ़्टीन", "सिक्सटीन", "सेवनटीन", "एटीन", "नाइनटीन"]


def en_number(s):
    """Digits as said in English, for codes and model names (EV7, X15, FRESH50, 3D): 0-999 as a number, longer or
    zero-led digit strings digit by digit."""
    if len(s) > 3 or (len(s) > 1 and s[0] == "0"):
        return " ".join(EN_DIGIT[int(c)] for c in s)
    n = int(s)
    if n < 10:
        return EN_DIGIT[n]
    if n < 20:
        return EN_TEEN[n - 10]
    if n < 100:
        tens, unit = divmod(n, 10)
        return EN_TENS[tens][0] + ("" if unit == 0 else " " + EN_DIGIT[unit])
    hundreds, rest = divmod(n, 100)
    return EN_DIGIT[hundreds] + " हंड्रेड" + ("" if rest == 0 else " " + en_number(str(rest)))


def en_ordinal(n):
    """1-99 as said in Hinglish: 12th -> ट्वेल्थ, 21st -> ट्वेंटी फ़र्स्ट; None above 99 (Hindi ordinal then)."""
    if n in EN_ORD:
        return EN_ORD[n]
    if 20 <= n <= 99:
        tens, unit = divmod(n, 10)
        return EN_TENS[tens][1] if unit == 0 else f"{EN_TENS[tens][0]} {EN_ORD[unit]}"
    return None
HI_ORD = {1: ("पहला", "पहली", "पहले"), 2: ("दूसरा", "दूसरी", "दूसरे"), 3: ("तीसरा", "तीसरी", "तीसरे"),
          4: ("चौथा", "चौथी", "चौथे"), 6: ("छठा", "छठी", "छठे")}
FEMININE_NEXT = {"कक्षा", "क्लास", "किताब", "तारीख", "तारीख़", "मंज़िल", "मंजिल", "बार", "पंक्ति", "सीट", "रैंक", "पोजीशन",
                 "वर्षगांठ", "सालगिरह", "जयंती", "पुण्यतिथि", "शताब्दी", "सदी", "लोकसभा", "योजना", "परीक्षा", "रात"}
FEMININE_NEXT = {unicodedata.normalize("NFC", w) for w in FEMININE_NEXT}  # input text is NFC (nukta separate)
UNITS = {"km/h": "किलोमीटर प्रति घंटा", "kmph": "किलोमीटर प्रति घंटा", "km": "किलोमीटर", "kg": "किलो", "kgs": "किलो",
         "g": "ग्राम", "gm": "ग्राम", "mg": "मिलीग्राम", "cm": "सेंटीमीटर", "mm": "मिलीमीटर", "m": "मीटर",
         "l": "लीटर", "ltr": "लीटर", "ml": "मिलीलीटर", "°c": "डिग्री सेल्सियस", "°f": "डिग्री फ़ारेनहाइट",
         "gb": "जीबी", "mb": "एमबी", "tb": "टीबी", "gbps": "जीबीपीएस", "mbps": "एमबीपीएस", "kbps": "केबीपीएस", "mah": "एमएएच", "mp": "मेगापिक्सल", "hz": "हर्ट्ज़", "w": "वॉट",
         "kw": "किलोवॉट", "ft": "फ़ुट", "inch": "इंच", "sq": "स्क्वेयर"}
NUM = r"\d[\d,]*(?:\.\d+)?"


def load_respell(path=Path(__file__).with_name("respell_hi.tsv")):
    rs = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#") and "\t" in line:
                k, v = line.split("\t", 1)
                rs[k.strip().lower()] = v.strip()
    return rs


RESPELL = load_respell()


def num_words(s):
    """'2,50,000' / '2.5' / '1947' -> Hindi words, with डेढ़ / ढाई / साढ़े for halves."""
    s = s.replace(",", "")
    if "." in s:
        whole, frac = s.split(".", 1)
        w = int(whole or 0)
        if frac.rstrip("0") == "5":
            if w == 0:
                return "आधा"
            if w == 1:
                return "डेढ़"
            if w == 2:
                return "ढाई"
            return "साढ़े " + hindi_number(w)
        return hindi_number(w) + " दशमलव " + " ".join(DIGIT[int(c)] for c in frac)
    return hindi_number(int(s))


def money(m):
    sym, amount, scale = m.group("sym"), m.group("amt"), (m.group("scale") or "").lower()
    cur = "डॉलर" if sym == "$" else "रुपये"
    a = amount.replace(",", "")
    if scale:
        sc = {"k": "हज़ार", "हज़ार": "हज़ार", "हजार": "हज़ार", "lakh": "लाख", "lac": "लाख", "लाख": "लाख",
              "cr": "करोड़", "crore": "करोड़", "करोड़": "करोड़"}.get(scale.strip("."), scale)
        return f"{num_words(a)} {sc} {cur}"
    if "." in a and cur == "रुपये":
        r, p = a.split(".", 1)
        paise = int((p + "0")[:2])
        return f"{hindi_number(int(r or 0))} रुपये" + (f" {hindi_number(paise)} पैसे" if paise else "")
    return f"{num_words(a)} {cur}"


def clock(m):
    return clock_hm(int(m.group(1)), int(m.group(2)))


def clock_hm(h, mi):
    if mi == 0:
        t = hindi_number(h)
    elif mi == 30:
        t = {1: "डेढ़", 2: "ढाई"}.get(h, "साढ़े " + hindi_number(h))
    elif mi == 15:
        t = "सवा " + hindi_number(h)
    elif mi == 45:
        t = "पौने " + hindi_number(h % 12 + 1)
    else:
        return f"{hindi_number(h)} बजकर {hindi_number(mi)} मिनट"
    return t + " बजे"   # an explicit बजे after the time is consumed by the match


def ampm(m):
    """3:45 PM / 10 AM -> शाम पौने चार बजे / सुबह दस बजे; a written सुबह/दोपहर/शाम/रात is kept, else picked from the hour."""
    period, h, mi, ap = m.group(1), int(m.group(2)), int(m.group(3) or 0), m.group(4).lower()
    if not 1 <= h <= 12:
        return m.group(0)
    if not period:
        if ap == "a":
            period = "सुबह" if 4 <= h <= 11 else "रात"
        else:
            period = "दोपहर" if h == 12 or h <= 3 else "शाम" if h <= 6 else "रात"
    return f"{period} {clock_hm(h, mi)}"


FRACTION = {(1, 2): "आधा", (1, 3): "एक तिहाई", (2, 3): "दो तिहाई", (1, 4): "एक चौथाई", (3, 4): "तीन चौथाई"}


def fraction(m):
    """1/2 -> आधा, 3/4 -> तीन चौथाई, 4.5/5 -> साढ़े चार बटा पाँच, 15/08 -> पंद्रह अगस्त (dates with a year come first)."""
    num, den = m.group(1), m.group(2)
    b = int(den)
    if "." not in num:
        a = int(num)
        if (a, b) in FRACTION:
            return FRACTION[(a, b)]
        if len(den) == 2 and den[0] == "0" and 1 <= a <= 31 and 1 <= b <= 12:   # day/month without a year
            return f"{hindi_number(a)} {MONTHS[b - 1]}"
    return f"{num_words(num)} बटा {hindi_number(b)}"


def date_numeric(m):
    d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
    if not (1 <= d <= 31 and 1 <= mo <= 12):
        return m.group(0)
    y = int(y) + (2000 if len(y) == 2 else 0)
    return f"{hindi_number(d)} {MONTHS[mo - 1]} {hindi_number(y)}"


def date_words(m):
    d, mon, y = int(m.group(1)), m.group(2), m.group(3)
    mo = MONTH_IN.get(mon.lower().strip("."))
    if mo is None:
        return m.group(0)
    return f"{hindi_number(d)} {MONTHS[mo]}" + (f" {hindi_number(int(y))}" if y else "")


def ordinal(m):
    n, suffix, nxt = int(m.group(1)), m.group(2), m.group(3) or ""
    # the written suffix says how it's spoken: "12th" (मैंने 12th पास किया) is said ट्वेल्थ, "12वीं" बारहवीं
    if suffix.lower() in ("st", "nd", "rd", "th") and en_ordinal(n):
        return en_ordinal(n) + nxt
    if suffix in ("वीं", "वी", "ली", "री", "थी") or nxt.strip().split(" ")[0] in FEMININE_NEXT:
        g = 1
    elif suffix in ("वें", "वे", "ले", "रे", "थे"):
        g = 2
    else:
        g = 0
    if n in HI_ORD:
        word = HI_ORD[n][g]
    else:
        word = hindi_number(n) + ("वाँ", "वीं", "वें")[g]
    return word + nxt


def digits_each(s):
    return " ".join(DIGIT[int(c)] for c in s if c.isdigit())


def phone_groups(s, split=0):
    """A phone number digit by digit with a pause between its written groups; an unbroken one is cut at `split`."""
    groups = [g for g in re.split(r"[\s-]+", s.strip()) if g]
    if len(groups) == 1 and split and len(groups[0]) > split:
        groups = [groups[0][:split], groups[0][split:]]
    return ", ".join(digits_each(g) for g in groups)


def acronym(m, english=True):
    w = m.group(0)
    letters = "".join(LETTER[c] for c in w)
    if w.lower() in RESPELL:
        # english=False: an all-caps word said as a word (HELLO, NASA) stays as typed; one spelled out stays spelled
        return RESPELL[w.lower()] if english or RESPELL[w.lower()] == letters else w
    return letters


EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍]")


def normalize_hi(text, english=True):
    # english=False (round 12, plain mode): English words stay as typed, in Latin letters, for the model to read;
    # only the fixed formats (numbers, money, dates, phone numbers, units, letter-by-letter acronyms) are rewritten
    # what LLM answers carry that nobody reads aloud: emoji, markdown emphasis/headings/code, list bullets; a line
    # break (list items, paragraphs) becomes a sentence end so the voice pauses there
    t = EMOJI.sub("", text)
    t = re.sub(r"(?m)^[ \t]*(?:[-•▪●]|\d{1,2}[.)])[ \t]+", "", t)
    t = re.sub(r"[*#_`~•▪●]+", "", t)
    t = re.sub(r"(?<![।?!.,;:\s])[ \t]*\n\s*", "। ", t)
    t = normalize(t)
    t = t.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    t = re.sub(r"\b([2-5])G\b", lambda m: f"{EN_DIGIT[int(m.group(1))]} जी", t)   # 4G/5G, not "चार ग्राम"
    t = re.sub(r"\b[Nn]o\.\s?(?=\d)", "नंबर ", t)
    t = re.sub(r"\b(Mr|Mrs|Ms|Dr|Prof|Smt|Shri)\.\s?", r"\1 ", t)   # a title's dot is not a sentence end
    t = re.sub(r"\s?&\s?", " एंड ", t)
    t = re.sub(r"\b24\s?[/x×*]\s?7\b", "ट्वेंटी फ़ोर सेवन", t)   # 24/7, 24x7: an idiom, said in English
    t = re.sub(r"\b50\s?[/-]\s?50\b", "फ़िफ़्टी फ़िफ़्टी", t)
    # phone numbers, PIN, OTP: digit by digit; a phone number pauses between its groups (98765, 43210)
    t = re.sub(r"(?:\+91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b",
               lambda m: ("प्लस नौ एक " if "+91" in m.group(0) else "") + phone_groups(m.group(0).replace("+91", ""), 5), t)
    # landlines (0141 401 2345, 011-2345-6789) and toll-free numbers (1800 123 4567), read as written, group by group
    t = re.sub(r"\b(?:0\d{2,4}(?:[\s-]\d{2,4}){1,3}|1[89]00[\s-]?\d{3}[\s-]?\d{3,4})\b",
               lambda m: phone_groups(m.group(0)) if 10 <= sum(c.isdigit() for c in m.group(0)) <= 12 else m.group(0), t)
    t = re.sub(r"(?i)\b(pin|पिन|otp|ओटीपी|pincode|पिनकोड|code|कोड)(\s*(?:code|कोड)?\s*[:\-]?\s*)(\d{4,6})\b",
               lambda m: m.group(1) + m.group(2) + digits_each(m.group(3)), t)
    # money
    # scale end: a lookahead, not \b ("करोड़" ends in a nukta, which is not a word character)
    t = re.sub(rf"(?P<sym>₹|Rs\.?|INR|\$)\s?(?P<amt>{NUM})(?:\s?(?P<scale>k|lakh|lac|cr\.?|crore|हज़ार|हजार|लाख|करोड़)(?![\wऀ-ॿ]))?",
               money, t, flags=re.I)
    t = re.sub(rf"\b({NUM})\s?(रुपये|रुपए|रु\.?)", lambda m: f"{num_words(m.group(1))} रुपये", t)
    # percent
    t = re.sub(rf"({NUM})\s?%", lambda m: ("सौ" if m.group(1) == "100" else num_words(m.group(1))) + " प्रतिशत", t)
    # dates before times (15/08/1947), then times (7:30, 7:30 बजे)
    t = re.sub(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b", date_numeric, t)
    t = re.sub(r"\b(\d{1,2})\s+([A-Za-z]{3,9}\.?|[ऀ-ॿ]+)(?:,?\s+(\d{4}))?\b",
               lambda m: date_words(m) if m.group(2).lower().strip(".") in MONTH_IN else m.group(0), t)
    t = re.sub(r"(?<![\d.,/])(\d{1,3}(?:\.\d+)?)/(\d{1,3})\b(?!/)", fraction, t)
    t = re.sub(r"(?:(सुबह|दोपहर|शाम|रात)\s+)?\b(\d{1,2})(?::([0-5]\d))?\s?([AaPp])\.?\s?[Mm]\b\.?(?:\s*बजे)?", ampm, t)
    t = re.sub(r"\b(\d{1,2}):([0-5]\d)\b(\s*बजे)?", clock, t)
    # ordinals: 12th class, 11वीं कक्षा, 1st, 2nd
    # Devanagari vowel signs aren't \w, so the suffix end is a lookahead rather than \b; longer suffixes first
    t = re.sub(r"\b(\d{1,3})(st|nd|rd|th|वाँ|वां|वीं|वें|वी|वे|ला|ली|ले|रा|री|रे|था|थी|थे)(?![\wऀ-ॿ])(\s+\S+)?",
               ordinal, t, flags=re.I)
    # ranges and simple maths
    t = re.sub(rf"\b({NUM})\s?[-–]\s?({NUM})\b", lambda m: f"{num_words(m.group(1))} से {num_words(m.group(2))}", t)
    t = re.sub(rf"({NUM})\s?\+\s?({NUM})", lambda m: f"{num_words(m.group(1))} जमा {num_words(m.group(2))}", t)
    t = re.sub(rf"({NUM})\s?[x×]\s?({NUM})", lambda m: f"{num_words(m.group(1))} गुणा {num_words(m.group(2))}", t)
    t = re.sub(r"\s?=\s?", " बराबर ", t)
    t = re.sub(r"(?<![\wऀ-ॿ])[-−](?=\d)", "माइनस ", t)   # -5 डिग्री; ranges (10-15, 3-2) were read above
    # units
    unit_re = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
    t = re.sub(rf"({NUM})\s?({unit_re})\b", lambda m: f"{num_words(m.group(1))} {UNITS[m.group(2).lower()]}", t, flags=re.I)
    # decimals and plain numbers
    t = re.sub(r"\d+\.\d+", lambda m: num_words(m.group(0)), t)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    t = re.sub(r"(?<=[A-Za-z])-(?=\d)", "", t)   # COVID-19, F-16: a code, its number said in English below
    t = re.sub(r"\b(\d{4}|\d0)'?s\b", lambda m: hindi_number(int(m.group(1))) + " के दशक", t)   # 1990s, 80s
    # codes and model names say their numbers in English, as people read them: EV7 -> ईवी सेवन, X15 -> एक्स फ़िफ़्टीन,
    # FRESH50, 3D -> थ्री डी, 4K, 2BHK, SPF 50+ -> एसपीएफ़ फ़िफ़्टी प्लस (ordinals, units, 4G and dates were read above)
    t = re.sub(r"\b([A-Z]{2,6}) (\d{1,3})(\+|(?=\s*$)|(?=\s*[,.।?!])|(?=\s+[A-Za-z]))",
               lambda m: f"{m.group(1)} {en_number(m.group(2))}" + (" प्लस" if m.group(3) else ""), t)
    t = re.sub(r"(?<![A-Za-z])([A-Za-z]+)(\d+)(\+?)([A-Z]{1,2}(?![A-Za-z]))?(?![\d.,])",
               lambda m: (LETTER[m.group(1)] if m.group(1) in LETTER else m.group(1)) + " " + en_number(m.group(2))
               + (" प्लस" if m.group(3) else "") + (" " + "".join(LETTER[c] for c in m.group(4)) if m.group(4) else ""), t)
    t = re.sub(r"(?<![\d.,])\b(\d{1,3})([A-Za-z]+)\b",
               lambda m: m.group(0) if m.group(2) == "s" else en_number(m.group(1)) + " " + (
                   "".join(LETTER[c] for c in m.group(2)) if m.group(2).isupper() and len(m.group(2)) <= 4 else m.group(2)), t)
    # a slash between words: per (मील / घंटा -> मील प्रति घंटा) before a time unit, else "or" (हिंदी/अंग्रेज़ी)
    t = re.sub(r"\s*/\s*(?=(?:घंटा|घंटे|सेकंड|मिनट|दिन|सप्ताह|हफ़्ता|हफ्ता|महीना|महीने|माह|साल|वर्ष)(?![ऀ-ॿ]))", " प्रति ", t)
    t = re.sub(r"(?<=[ऀ-ॿ])\s*/\s*(?=[ऀ-ॿ])", " या ", t)
    # acronyms and respelled English words
    t = re.sub(r"\b[A-Z]{2,6}s?\b", lambda m: acronym(m, english) if m.group(0).isupper() else m.group(0), t)
    if english:
        t = re.sub(r"\b[A-Za-z][A-Za-z'+.-]*\b", lambda m: RESPELL.get(m.group(0).lower(), m.group(0)), t)
    t = re.sub(r"(?<![\d.,])\b0\b(?![\d.,])", "ज़ीरो", t)   # "0 vibes", "0 रन": ज़ीरो, not शून्य
    t = digits_to_words(t)
    # punctuation nobody says: the phonemizer would keep it as a symbol in place of the word gap ("हैं: या" was heard
    # as "हैंथिया"), so brackets, colons, semicolons and spaced dashes become a comma pause and quotes go
    t = re.sub(r"\s*[()\[\]{}:;]\s*", ", ", t)                      # times, ratios and codes were read above
    t = re.sub(r"\s+[-–—]+\s+|\s*[–—]+\s*", ", ", t)                # a hyphen inside a word (त्रि-आयामी) stays
    t = re.sub(r"[\"“”«»„]|(?<![A-Za-z])['‘’]|['‘’](?![A-Za-z])", " ", t)   # don't / don’t keep their apostrophe
    t = re.sub(r"\s+([।?!,.])", r"\1", t)
    t = re.sub(r",+(?=\s*[,।?!.])|(?<=[।?!.,])\s*,+|^\s*,+|,+\s*$", "", t)  # no comma by another pause or at either end
    t = re.sub(r"\s+([।?!,.;:])", r"\1", t)  # "आठ सौ ।" -> "आठ सौ।" (number words are inserted with spaces)
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", t).strip())


if __name__ == "__main__":
    for s in ["12th class का result 15/08/2024 को 7:30 बजे आएगा, fees ₹2,50,000 है।",
              "वो 11वीं कक्षा में पढ़ती है और उसका 3रा नंबर आया।",
              "मेरा नंबर 98765 43210 है, OTP 4821 बताइए।",
              "पेट्रोल ₹102.50 हो गया, यानी 5% महँगा, और 2.5 लाख लोग प्रभावित।",
              "दिल्ली में आज 40°C तापमान, हवा 25 km/h, बैठक 6:45 पर।",
              "UPSC की तैयारी के लिए WhatsApp group और YouTube पर 10-15 videos देखें।",
              "भारत को 15 अगस्त 1947 को आज़ादी मिली, 2+2=4 होता है, 1.5 kg आटा लाओ।"]:
        print(s, "\n  ->", normalize_hi(s))
