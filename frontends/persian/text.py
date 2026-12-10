"""Persian front end: text -> phoneme tokens with a stress feature.

Same interface as the Egyptian, Turkish and Urdu front ends, so the model,
annotation and training code are unchanged.

  text -> fa_normalize.normalize (numbers in words, letter forms, ZWNJ) ->
       phrases (split at pause punctuation, kept as tokens) -> eSpeak NG's
       Persian voice per phrase (IPA, one separator between phonemes, stress)
       -> tokens

eSpeak NG comes from the espeakng-loader wheel (library + data), so the
phonemes do not depend on a system install. Its version is part of the runtime
identity recorded by annotation.

A token is one phoneme. The inventory is the checkpoint's 41-symbol Persian
inventory. eSpeak's allophones are folded onto it: æ/a -> a, ɑ/ɒ -> ɑː,
e/ɛ/ə -> e, i/ɪ -> iː, o/ɔ -> o, u/ʊ -> uː; ɾ/ɹ -> r, χ -> x, ʁ/ɣ -> q,
ɢ/ɟ/g -> ɡ, c -> k, ɲ/ŋ -> n, w/ʋ -> v, ɫ/ɬ -> l, θ -> s, ð -> z, ɦ -> h.
A geminate (tː) is two identical tokens.

Stress is eSpeak's primary stress, a parallel feature on the vowel that carries
it (1 = primary). Punctuation, word boundaries and the utterance edges are
tokens that may last zero frames.
"""

from dataclasses import dataclass, field
import ctypes
import hashlib
import json
import os
import re
import threading
import unicodedata

from .fa_normalize import normalize

FRONTEND_VERSION = "fa-2"
FRONTENDS = ("fa",)
FRONTEND_VARIABLE = "TINY_VOCA_FRONTEND"
_frontend = "fa"

PAD, BOS, EOS, SP, UNK = "<pad>", "<bos>", "<eos>", "<sp>", "<unk>"
SPECIALS = (PAD, BOS, EOS, SP, UNK)
PUNCTUATION = (",", ".", "?", "!", ";", ":", "…")
PAUSE_PUNCT = "،,.؟?!:;؛…"
_PUNCT_MAP = {"،": ",", ",": ",", ".": ".", "؟": "?", "?": "?", "!": "!", "؛": ";", ";": ";", ":": ":", "…": "…"}
CONSONANTS = ("b", "t", "d", "k", "ɡ", "q", "ʔ", "f", "v", "p", "s", "z", "ʃ", "ʒ", "x", "h", "tʃ", "dʒ",
              "m", "n", "l", "r", "j")
VOWELS = ("a", "ɑː", "e", "o", "iː", "uː")
PHONES = CONSONANTS + VOWELS
# Append-only: changing the order or removing a symbol invalidates checkpoints.
SYMBOLS = SPECIALS + PUNCTUATION + PHONES
SYMBOL_TO_ID = {symbol: index for index, symbol in enumerate(SYMBOLS)}
PHONE_SET = frozenset(PHONES)
PHONE_IDS = frozenset(SYMBOL_TO_ID[p] for p in PHONES) | {SYMBOL_TO_ID[UNK]}
VOICELESS = frozenset(("p", "t", "k", "q", "ʔ", "f", "s", "ʃ", "x", "h", "tʃ"))
VOWEL_SET = frozenset(VOWELS)

_MAP = {
	"ɑ": "ɑː", "ɑː": "ɑː", "ɒ": "ɑː", "ɒː": "ɑː", "a": "a", "æ": "a", "aː": "a",
	"e": "e", "eː": "e", "ɛ": "e", "ɛː": "e", "ə": "e",
	"i": "iː", "iː": "iː", "ɪ": "iː", "ɨ": "iː",
	"o": "o", "oː": "o", "ɔ": "o", "ɔː": "o",
	"u": "uː", "uː": "uː", "ʊ": "uː", "y": "uː", "ʏ": "uː",
	"ɾ": "r", "ɹ": "r", "r": "r", "χ": "x", "x": "x", "ʁ": "q", "ɣ": "q", "q": "q", "ɢ": "ɡ",
	"c": "k", "k": "k", "ɟ": "ɡ", "ɡ": "ɡ", "g": "ɡ", "ɲ": "n", "ŋ": "n", "n": "n",
	"w": "v", "ʋ": "v", "v": "v", "ɫ": "l", "ɬ": "l", "l": "l", "θ": "s", "ð": "z", "s": "s", "z": "z",
	"ɦ": "h", "h": "h", "ʔ": "ʔ", "j": "j", "tʃ": "tʃ", "dʒ": "dʒ", "ʃ": "ʃ", "ʒ": "ʒ",
	"b": "b", "p": "p", "t": "t", "d": "d", "f": "f", "m": "m",
}
_MAP = {unicodedata.normalize("NFC", k): unicodedata.normalize("NFC", v) for k, v in _MAP.items()}
_SPLIT = {"ts": ("t", "s"), "dz": ("d", "z")}
_FA_WORD = re.compile(r"[؀-ۿ‌]")


class NothingToPronounce(ValueError):
	"""The text has no Persian word to say."""


@dataclass(frozen=True)
class Phonemized:
	symbols: tuple
	ids: tuple
	stress: tuple
	unknown: tuple
	optional: tuple = field(default=())
	diacritized: tuple = field(default=())  # here: eSpeak's IPA of each phrase, for inspection

	def __len__(self):
		return len(self.ids)


def frontend():
	return _frontend


def set_frontend(name):
	if name not in FRONTENDS:
		raise ValueError(f"front end must be one of {FRONTENDS}, not {name!r}")


def _espeak_version():
	try:
		import importlib.metadata as md
		return md.version("espeakng-loader")
	except Exception:
		return "unknown"


def frontend_identity():
	return {"frontend_version": FRONTEND_VERSION, "phonemizer": "eSpeak NG fa (IPA) via espeakng-loader + inventory map",
		"symbols": list(SYMBOLS)}


def frontend_runtime():
	h = hashlib.sha256()
	for name in ("text.py", "fa_normalize.py"):
		h.update(open(os.path.join(os.path.dirname(__file__), name), "rb").read())
	return {"phonemizer": h.hexdigest(), "espeakng_loader": _espeak_version()}


def frontend_fingerprint():
	return hashlib.sha256(json.dumps(frontend_identity(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()


_lib = None
_lock = threading.Lock()
_mem = {}
_MODE = 0x02 | (ord("_") << 8)   # IPA, "_" between phonemes


def _espeak():
	global _lib
	if _lib is None:
		import espeakng_loader
		lib = ctypes.cdll.LoadLibrary(espeakng_loader.get_library_path())
		lib.espeak_Initialize.restype = ctypes.c_int
		if lib.espeak_Initialize(0x02, 0, espeakng_loader.get_data_path().encode(), 0) <= 0:
			raise RuntimeError("eSpeak NG failed to initialize")
		if lib.espeak_SetVoiceByName(b"fa") != 0:
			raise RuntimeError("eSpeak NG has no Persian voice")
		lib.espeak_TextToPhonemes.restype = ctypes.c_char_p
		lib.espeak_TextToPhonemes.argtypes = [ctypes.POINTER(ctypes.c_char_p), ctypes.c_int, ctypes.c_int]
		_lib = lib
	return _lib


def _ipa(phrase):
	"""eSpeak IPA of one phrase: words separated by spaces, phonemes by '_'."""
	if phrase in _mem:
		return _mem[phrase]
	with _lock:
		lib = _espeak()
		buf = ctypes.c_char_p(phrase.encode()); ptr = ctypes.pointer(buf); out = []
		while ptr.contents.value:
			result = lib.espeak_TextToPhonemes(ptr, 1, _MODE)
			if result:
				out.append(result.decode())
	res = " ".join(" ".join(out).split())
	_mem[phrase] = res
	return res


def prefetch(texts):
	"""Interface parity (eSpeak is fast; nothing to batch)."""


def sentence_addressee(text):
	return None


def passage_addressee(text):
	return None


def split_phrases(text):
	"""[(phrase, punct)] split at pause punctuation; punct is the closing mark or '' at the end."""
	parts = re.split(f"([{re.escape(PAUSE_PUNCT)}]+)", text)
	out = []
	for i in range(0, len(parts), 2):
		ph = " ".join(parts[i].split()); pu = parts[i + 1][0] if i + 1 < len(parts) else ""
		if ph and _FA_WORD.search(ph):
			out.append((ph, pu))
		elif pu and out:
			out[-1] = (out[-1][0], out[-1][1] or pu)
	return out


def _word_tokens(word):
	"""eSpeak word ('s_a_l_ˈɑ_m') -> (symbols, stress, unknown)."""
	symbols, stress, unknown = [], [], []
	word = re.sub(r"\([a-z]+\)", "", word)   # language-switch markers
	for raw in word.split("_"):
		primary = "ˈ" in raw
		p = re.sub("ː+", "ː", unicodedata.normalize("NFC", raw.replace("ˈ", "").replace("ˌ", "").replace("ʲ", "")))
		if not p:
			continue
		if p.endswith("ː") and p[:-1] in CONSONANTS:
			gem = p[:-1]
			p = ""
		else:
			gem = None
			p = _MAP.get(p, p)
		seq = _SPLIT[p] if p in _SPLIT else ((p,) if p else ())
		for k, s in enumerate(seq):
			if s not in PHONE_SET:
				symbols.append(UNK); stress.append(0); unknown.append(raw); continue
			symbols.append(s); stress.append(1 if primary and k == 0 and s in VOWEL_SET else 0)
		if gem is not None and gem in PHONE_SET:
			symbols.append(gem); stress.append(0)
	if sum(stress) > 1:   # one primary per word: keep the last
		last = max(i for i, v in enumerate(stress) if v)
		stress = [1 if i == last else 0 for i in range(len(stress))]
	return symbols, stress, unknown


def tokenize_ipa(ipa):
	symbols, stress, unknown = [], [], []
	for word in ipa.split():
		s, st, unk = _word_tokens(word)
		if not s:
			continue
		if symbols:
			symbols.append(SP); stress.append(0)
		symbols += s; stress += st; unknown += unk
	return symbols, stress, unknown


def phonemize(text, addressee=None):
	"""``addressee`` is accepted for interface parity and ignored."""
	if not isinstance(text, str) or not text.strip():
		raise ValueError("text must not be empty")
	parts = split_phrases(normalize(text))
	if not parts:
		raise NothingToPronounce("the text has nothing to pronounce")
	symbols, stress, unknown, shown = [BOS], [0], [], []
	for phrase, pu in parts:
		r = _ipa(phrase)
		s, st, unk = tokenize_ipa(r)
		if not s:
			continue
		if symbols[-1] != BOS and symbols[-1] not in PUNCTUATION:
			symbols.append(SP); stress.append(0)
		symbols += s; stress += st; unknown += unk; shown.append(r)
		if pu:
			symbols.append(_PUNCT_MAP.get(pu, ",")); stress.append(0)
	symbols.append(EOS); stress.append(0)
	if not any(s in PHONE_SET for s in symbols):
		raise NothingToPronounce("the text has nothing to pronounce")
	return Phonemized(tuple(symbols), tuple(SYMBOL_TO_ID[s] for s in symbols), tuple(stress), tuple(unknown),
		tuple(0 for _ in symbols), tuple(shown))


def drop(ph, remove):
	"""Copy of ``ph`` without the token positions in ``remove`` (interface parity; no optional tokens here)."""
	remove = set(remove)
	keep = [i for i in range(len(ph.symbols)) if i not in remove]
	pick = lambda seq: tuple(seq[i] for i in keep) if seq else seq
	return Phonemized(pick(ph.symbols), pick(ph.ids), pick(ph.stress), ph.unknown, pick(ph.optional), pick(ph.diacritized))


def is_phone(token_ids):
	return [int(i) in PHONE_IDS for i in token_ids]
