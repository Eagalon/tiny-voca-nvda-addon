# -*- coding: utf-8 -*-
# Voice metadata for a tiny-voca model pack.
#
# The list of voices comes from the pack's config.json / model.json; the
# human-readable labels come from models.json. Both are kept in the model's
# own order, because that order is the graph's ``voice`` input.
#
# This file is covered by the GNU General Public License.

from . import registry

#: The model is American English only. Every bundled pack shares this tag.
LANGUAGE = "en-US"

#: Fallback labels for the original tiny-voca voices.
DESCRIPTIONS = {
	"F2": "Female",
	"M2": "Male",
}


class Voice:
	"""One built-in voice. ``index`` is the value the graph's ``voice`` input takes."""

	def __init__(self, index, name, language=LANGUAGE, description=""):
		self.index = index
		self.name = name
		self.language = language
		self.description = description or DESCRIPTIONS.get(name, "")

	@property
	def id(self):
		"""Stable identifier. The model has one voice per name, but the
		language prefix keeps the id globally unique as NVDA expects."""
		return "%s:%s" % (self.language, self.name)

	@property
	def displayName(self):
		if self.description:
			return "%s (%s)" % (self.name, self.description)
		return self.name

	def __repr__(self):
		return "<Voice %s>" % self.id


class Catalog:
	"""The voices of one model directory, read from its own metadata."""

	def __init__(self, modelDir, pack=None):
		metadata = registry.readMetadata(modelDir)
		speakers = metadata["voices"]
		if not speakers:
			raise ValueError("the model lists no voices")
		language = registry.language(pack) if pack else LANGUAGE
		packVoices = {
			voice["key"]: voice
			for voice in (pack or {}).get("voices", [])
		}
		labels = {
			key: voice.get("label", "")
			for key, voice in packVoices.items()
		}
		self.voices = [
			Voice(
				index,
				name,
				(packVoices.get(name) or {}).get("language") or language,
				labels.get(name, ""),
			)
			for index, name in enumerate(speakers)
		]
		self.defaultVoice = self.voices[0]

	def voiceForId(self, voiceId):
		for voice in self.voices:
			if voice.id == voiceId:
				return voice
		return None

	def voiceForName(self, name):
		for voice in self.voices:
			if voice.name == name:
				return voice
		return None
