# -*- coding: utf-8 -*-
# Text to phoneme ids for tiny-voca.
#
# The model's own front end is dizione (Apache-2.0), vendored unchanged next to
# this file under ``dizione/``. It is pure Python and its only dependency is
# numpy, which this add-on already ships for onnxruntime. The built data that
# seeds it (lexicon, unknown-word model, alignment and homograph tables) is in
# ``model/phonemizer/``; the hand-written tables it needs live in
# ``dizione/data/``.
#
# This file is covered by the GNU General Public License.

from .dizione import engine as dizioneEngine
from .dizione import symbols as dizioneSymbols


class NothingToPronounce(ValueError):
	"""The text has no word, number or letter to say."""


class Phonemizer:
	"""One loaded dizione instance over a fixed data directory."""

	def __init__(self, dataDir):
		self._engine = dizioneEngine.Phonemizer(dataDir)

	def phonemize(self, text):
		"""Text -> ``(ids, stress)``: two sequences of equal length.

		The ids include the model's ``<bos>`` and ``<eos>`` tokens; the graph
		expects them. Stress is 0 (none), 1 (primary) or 2 (secondary).
		"""
		try:
			pieces = self._engine.pieces(text)
			phones = dizioneSymbols.tokenize(pieces)
		except ValueError as error:
			raise NothingToPronounce(str(error)) from error
		return phones.ids, phones.stress
