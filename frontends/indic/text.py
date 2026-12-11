"""Text normalization for the Indic 30M pack.

The native engine does the phonemes; this module only expands numbers, dates,
times and money, exactly as the model's Python inference does.
"""

from .indic_text import normalize as _normalize


def normalize(text, language=None):
	lang = (language or "hi").replace("_", "-").split("-")[0].lower()
	return _normalize(text, lang)
