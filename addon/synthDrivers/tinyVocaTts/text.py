# -*- coding: utf-8 -*-
# Sentence splitting and end-of-text handling for tiny-voca.
#
# English uses the model vendor's own rules (tiny_voca.infer): split at
# sentence ends only, not after a title or an initial, and add a full stop to
# text that ends without a mark. Other languages use their own sentence marks
# (Arabic ؟, Chinese 。！？, and so on), because the English abbreviation rules
# do not apply to them.
#
# This file is covered by the GNU General Public License.

import re

_SPACE = re.compile("[\\s\uFEFF]+")
_SENTENCE_END = re.compile(
	r"""(?:(?<=[.!?…])|(?<=[.!?…]["')\]]))\s+(?=["'(\[]?[A-Z0-9])"""
)
_NOT_AN_END = re.compile(
	r"(?:\b(?:mr|mrs|ms|dr|prof|sr|jr|st|vs|etc|no|inc|ltd|co|e\.g|i\.e|a\.m|p\.m)|\b[A-Z])\.$",
	re.IGNORECASE | re.ASCII,
)
_CLAUSE_END = re.compile(r"(?<=[,;:—])\s+")
_TEXT_END = re.compile("[\\s\uFEFF]+$")
_CLOSING = "\"'”’)]»"

#: Sentence ends used outside English. The lookbehind keeps the mark with the
#: sentence it closes; ``\s*`` also splits Chinese and Japanese text, which has
#: no spaces after punctuation.
_ANY_SENTENCE_END = re.compile(r"(?<=[.!?…؟۔。！？\u0964\u0965])\s*")
#: Clause ends used outside English, including Arabic and CJK commas.
_ANY_CLAUSE_END = re.compile(r"(?<=[;:,،؛：，、])\s*")
_MARK_END = re.compile(r"[.!?…؟۔。！？\u0964\u0965,;:،؛：，、]\s*$")
_WORD = re.compile(r"[\w\u0600-\u06ff\u4e00-\u9fff]")


def _isEnglish(language):
	return not language or language.lower().startswith("en")


def finished(text, language="en"):
	"""``text`` with a full stop added when it ends without a mark."""
	body = _TEXT_END.sub("", text)
	if not body:
		return text
	if not _isEnglish(language):
		return text if _MARK_END.search(body) else body + "."
	last = _SPACE.split(body)[-1]
	if any(char.isalnum() for char in last):
		marked = last.rstrip(_CLOSING)[-1:] in tuple(".!?…,;:")
	else:
		marked = any(char in ".!?…" for char in last) or last in (",", ";", ":")
	return text if marked else body + "."


def sentences(text, language="en"):
	"""``[(sentence, offset), ...]`` in the original string.

	English joins a piece that ends with a title, an initial or a decimal point
	to the next one, so "Dr. Smith" stays a single sentence. Other languages
	split at every sentence mark.
	"""
	if not _isEnglish(language):
		pieces = []
		position = 0
		for part in _ANY_SENTENCE_END.split(text):
			if not part.strip():
				continue
			offset = text.find(part, position)
			if offset < 0:
				offset = position
			position = offset + len(part)
			if _WORD.search(part):
				pieces.append((part, offset))
		return pieces
	pieces = []
	position = 0
	for part in _SENTENCE_END.split(text):
		if not part:
			continue
		offset = text.find(part, position)
		if offset < 0:
			offset = position
		position = offset + len(part)
		if pieces and _NOT_AN_END.search(pieces[-1][0]):
			previous, previousOffset = pieces[-1]
			pieces[-1] = (previous + " " + part, previousOffset)
		else:
			pieces.append((part, offset))
	return [
		(piece, offset) for piece, offset in pieces if any(char.isalnum() for char in piece)
	]


def shorter(text, language="en"):
	"""``[(piece, offset), ...]`` for a sentence too long for one model call.

	Cuts after commas and the like when there are any, otherwise in two
	between words. Chinese has no spaces, so it is cut in half by characters.
	Returns ``[]`` for a single word.
	"""
	pattern = _CLAUSE_END if _isEnglish(language) else _ANY_CLAUSE_END
	parts = pattern.split(text)
	if len(parts) > 1:
		pieces = []
		position = 0
		for part in parts:
			if not part:
				continue
			offset = text.find(part, position)
			if offset < 0:
				offset = position
			position = offset + len(part)
			pieces.append((part, offset))
		return pieces
	if language.lower().startswith("zh"):
		if len(text) < 2:
			return []
		half = len(text) // 2
		return [(text[:half], 0), (text[half:], half)]
	words = text.split(" ")
	if len(words) < 2:
		return []
	half = (len(words) + 1) // 2
	first = " ".join(words[:half])
	second = " ".join(words[half:])
	secondOffset = text.find(second, len(first))
	if secondOffset < 0:
		secondOffset = len(first)
	return [(first, 0), (second, secondOffset)]
