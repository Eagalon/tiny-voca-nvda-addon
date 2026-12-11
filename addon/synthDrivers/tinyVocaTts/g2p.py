# -*- coding: utf-8 -*-
# Text to phoneme ids for tiny-voca.
#
# English packs use dizione (Apache-2.0), vendored next to this file. Packs in
# other languages ship their own front end inside the downloaded model pack:
# a ``frontend/`` package with ``text.py`` exposing ``phonemize(text)`` and
# returning an object with ``ids`` and ``stress``. The package is loaded under
# a private name while its directory (and its optional ``vendor/`` directory)
# is on sys.path, then the path entry is removed again. Lazy dependencies the
# front end imports later are imported eagerly while the path is present.
#
# This file is covered by the GNU General Public License.

import importlib
import importlib.util
import os
import re
import sys

from . import registry


class NothingToPronounce(ValueError):
	"""The text has no word, number or letter to say."""


class RawResult:
	"""One phonemized utterance plus any model-specific feature streams."""

	def __init__(self, ids, stress, extra=None):
		self.ids = ids
		self.stress = stress
		self.extra = extra


class Phonemizer:
	"""One loaded front end for one model pack."""

	def __init__(self, pack, packDir):
		self._pack = pack
		self._spec = pack.get("frontend") or {"type": "dizione"}
		self._module = None
		self._engine = None
		self._symbols = None
		if self._spec.get("type", "dizione") == "dizione":
			from .dizione import engine as dizioneEngine
			from .dizione import symbols as dizioneSymbols

			self._engine = dizioneEngine.Phonemizer(registry.phonemizerDir())
			self._symbols = dizioneSymbols
		else:
			self._module = self._loadCustom(packDir)

	def _loadCustom(self, packDir):
		folder = os.path.join(packDir, "frontend")
		vendor = os.path.join(folder, self._spec.get("vendor", "vendor"))
		libs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "libs")
		package = "tinyVocaFrontend_%s" % re.sub(r"\W", "_", self._pack["id"])
		added = []
		# Only vendor dependencies and the add-on's own libs go on sys.path. The
		# front-end package itself is loaded by path and uses relative imports,
		# so files such as the Arabic numbers.py cannot shadow the stdlib.
		for path in (vendor, libs):
			if os.path.isdir(path) and path not in added:
				sys.path.insert(0, path)
				added.append(path)
		env = self._spec.get("env") or {}
		previous = {key: os.environ.get(key) for key in env}
		os.environ.update(env)
		try:
			init = os.path.join(folder, "__init__.py")
			if not os.path.isfile(init):
				os.makedirs(folder, exist_ok=True)
				open(init, "w", encoding="utf-8").close()
			spec = importlib.util.spec_from_file_location(
				package,
				init,
				submodule_search_locations=[folder],
			)
			if spec is None or spec.loader is None:
				raise ImportError("cannot load the front end for %s" % self._pack["id"])
			module = importlib.util.module_from_spec(spec)
			sys.modules[package] = module
			spec.loader.exec_module(module)
			frontend = importlib.import_module(
				package + "." + self._spec.get("module", "text")
			)
			for name in self._spec.get("eager", []):
				importlib.import_module(name)
			return frontend
		finally:
			for key, value in previous.items():
				if value is None:
					os.environ.pop(key, None)
				else:
					os.environ[key] = value
			for path in added:
				try:
					sys.path.remove(path)
				except ValueError:
					pass

	def phonemizeRaw(self, text):
		"""Text -> :class:`RawResult`.

		Most front ends expose ``ids`` and ``stress``. The Vietnamese front end
		also exposes a stress-feature table and the token streams its HN-Vocos
		graph takes; those travel in ``extra``.
		"""
		try:
			if self._module is not None:
				result = self._module.phonemize(text)
				extra = None
				if hasattr(self._module, "stress_features") and hasattr(result, "phoneme_ids"):
					extra = {
						"utterance": result,
						"stress": self._module.stress_features(result, 1.0),
					}
				ids = getattr(result, "ids", getattr(result, "phoneme_ids", None))
				stress = getattr(result, "stress", None)
				return RawResult(ids, stress, extra)
			pieces = self._engine.pieces(text)
			phones = self._symbols.tokenize(pieces)
			return RawResult(phones.ids, phones.stress)
		except ValueError as error:
			raise NothingToPronounce(str(error)) from error

	def phonemize(self, text):
		"""Text -> ``(ids, stress)`` for the standard tiny-voca graph."""
		raw = self.phonemizeRaw(text)
		return raw.ids, raw.stress

	def normalize(self, text, language=None):
		"""Normalize numbers/dates for a front end that only normalizes.

		The Indic pack sends text to a native engine whose C++ front end does
		the phonemes; only the model's Python normalizer is needed here.
		"""
		if self._module is not None:
			function = getattr(self._module, "normalize", None)
			if function is not None:
				return function(text, language)
		return text
