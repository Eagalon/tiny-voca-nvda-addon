# -*- coding: utf-8 -*-
# Sentence splitting and end-of-text handling for tiny-voca.
#
# The rules are the model vendor's own (tiny_voca.infer): split at sentence
# ends only, not after a title or an initial, and add a full stop to text that
# ends without a mark so the last syllable is released instead of breaking off.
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


def finished(text):
	"""``text`` with a full stop added when it ends without a mark."""
	body = _TEXT_END.sub("", text)
	if not body:
		return text
	last = _SPACE.split(body)[-1]
	if any(char.isalnum() for char in last):
		marked = last.rstrip(_CLOSING)[-1:] in tuple(".!?…,;:")
	else:
		marked = any(char in ".!?…" for char in last) or last in (",", ";", ":")
	return text if marked else body + "."


def sentences(text):
	"""``[(sentence, offset), ...]`` in the original string.

	A piece that ends with a title, an initial or a decimal point is joined to
	the next one, so "Dr. Smith" stays a single sentence.
	"""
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


def shorter(text):
	"""``[(piece, offset), ...]`` for a sentence too long for one model call.

	Cuts after commas and the like when there are any, otherwise in two
	between words. Returns ``[]`` for a single word.
	"""
	parts = _CLAUSE_END.split(text)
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
