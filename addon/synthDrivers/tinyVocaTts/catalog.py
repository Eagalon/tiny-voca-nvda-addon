# -*- coding: utf-8 -*-
# Voice metadata for the tiny-voca model.
#
# Everything here comes from the model repository's own config.json, so the
# add-on does not keep a second, drift-prone copy of the model's catalogue.
#
# This file is covered by the GNU General Public License.

import json
import os

#: The model is American English only. Both voices carry the same tag.
LANGUAGE = "en-US"

#: The model card describes the two voices; config.json only names them.
DESCRIPTIONS = {
	"F2": "Female",
	"M2": "Male",
}


class Voice:
	"""One built-in voice. ``index`` is the value the graph's ``voice`` input takes."""

	def __init__(self, index, name, language=LANGUAGE):
		self.index = index
		self.name = name
		self.language = language
		self.description = DESCRIPTIONS.get(name, "")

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
	"""The model's voices, read from its config.json."""

	def __init__(self, modelDir):
		with open(os.path.join(modelDir, "config.json"), encoding="utf-8") as file:
			config = json.load(file)
		speakers = config.get("voices") or config.get("model", {}).get("speakers") or []
		self.voices = [Voice(index, name) for index, name in enumerate(speakers)]
		if not self.voices:
			raise ValueError("config.json lists no voices")
		self.defaultVoice = self.voices[0]

	def voiceForId(self, voiceId):
		for voice in self.voices:
			if voice.id == voiceId:
				return voice
		return None
