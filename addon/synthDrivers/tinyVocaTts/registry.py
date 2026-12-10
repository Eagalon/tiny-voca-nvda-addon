# -*- coding: utf-8 -*-
# Model-pack registry and path helpers.
#
# This module is deliberately stdlib-only so the settings panel can load it
# without importing the synthesizer (which pulls in numpy and onnxruntime).
# It is imported normally by the driver and by file path by the global plugin.
#
# This file is covered by the GNU General Public License.

import json
import os

_SECTION = "tinyVocaTts"
_KEY = "model"
CATALOG_NAME = "models.json"


def driverDir():
	return os.path.dirname(os.path.abspath(__file__))


def loadCatalog():
	with open(os.path.join(driverDir(), CATALOG_NAME), encoding="utf-8") as handle:
		return json.load(handle)


def models():
	return loadCatalog()["models"]


def defaultId():
	return loadCatalog().get("default") or models()[0]["id"]


def find(modelId):
	for pack in models():
		if pack["id"] == modelId:
			return pack
	return None


def bundledDir():
	return os.path.join(driverDir(), "model")


def phonemizerDir():
	"""The dizione data shared by every English pack."""
	return os.path.join(bundledDir(), "phonemizer")


def userRoot():
	"""Where downloaded packs live: NVDA's config directory."""
	configPath = None
	try:
		import globalVars
		configPath = getattr(globalVars.appArgs, "configPath", None)
	except Exception:
		pass
	if not configPath:
		configPath = os.path.join(os.path.expanduser("~"), ".nvda")
	return os.path.join(configPath, _SECTION, "models")


def packDir(pack):
	if pack.get("bundled"):
		return bundledDir()
	return os.path.join(userRoot(), pack["id"])


def isInstalled(pack):
	if pack.get("bundled"):
		return os.path.isfile(os.path.join(bundledDir(), "model.onnx"))
	files = pack.get("files") or []
	if not files:
		return False
	directory = packDir(pack)
	for entry in files:
		path = os.path.join(directory, entry["name"])
		if not os.path.isfile(path) or os.path.getsize(path) != entry["size"]:
			return False
	return True


def installed(pack):
	return isInstalled(pack)


def _readJson(path):
	try:
		with open(path, encoding="utf-8") as handle:
			return json.load(handle)
	except (OSError, ValueError):
		return {}


def readMetadata(directory):
	"""The audio and voice settings of one model directory.

	Supports both config shapes used by tiny-voca releases:
	- n4ze3m: ``{"model": {"sample_rate": ...}, "voices": [...]}``
	- oddadmix: ``{"sample_rate": ..., "speakers": [...]}``
	and falls back to the ONNX export's ``model.json``.
	"""
	config = _readJson(os.path.join(directory, "config.json"))
	modelJson = _readJson(os.path.join(directory, "model.json"))
	inner = config.get("model") if isinstance(config.get("model"), dict) else {}

	def first(*values):
		for value in values:
			if value:
				return value
		return None

	voices = first(
		config.get("voices"),
		inner.get("speakers"),
		config.get("speakers"),
		modelJson.get("voices"),
	) or []
	return {
		"voices": list(voices),
		"sample_rate": int(first(
			config.get("sample_rate"), inner.get("sample_rate"), modelJson.get("sample_rate"), 24000
		)),
		"hop": int(first(
			config.get("hop"), inner.get("hop"), modelJson.get("hop"), 256
		)),
		"max_tokens": int(first(
			config.get("max_tokens"), inner.get("max_tokens"), modelJson.get("max_tokens"), 512
		)),
		"max_frames": int(first(
			config.get("max_frames"), inner.get("max_frames"), modelJson.get("max_frames"), 3000
		)),
	}


def _bundledFingerprint():
	config = _readJson(os.path.join(bundledDir(), "config.json"))
	phonemizer = config.get("phonemizer") if isinstance(config.get("phonemizer"), dict) else {}
	return phonemizer.get("fingerprint")


def compatible(pack):
	"""Whether a downloaded pack's metadata matches its declared front end."""
	if pack.get("bundled"):
		return True
	meta = _readJson(os.path.join(packDir(pack), "model.json"))
	if not meta:
		# A custom-engine pack may not ship model.json; its files are pinned.
		return True
	frontend = pack.get("frontend") or {"type": "dizione"}
	expected = frontend.get("fingerprint")
	if expected and meta.get("frontend_fingerprint") != expected:
		return False
	if frontend.get("type", "dizione") == "dizione":
		bundled = _bundledFingerprint()
		if bundled and meta.get("frontend_fingerprint") != bundled:
			return False
	config = _readJson(os.path.join(packDir(pack), "config.json"))
	inner = config.get("model") if isinstance(config.get("model"), dict) else {}
	vocab = config.get("vocab_size") or inner.get("vocab_size")
	return not vocab or not meta.get("symbols") or len(meta["symbols"]) == vocab


def language(pack):
	return pack.get("language", "en-US")


def activeId():
	try:
		import config
		return config.conf[_SECTION][_KEY]
	except Exception:
		return defaultId()


def setActiveId(modelId):
	if find(modelId) is None:
		raise ValueError("unknown model %r" % (modelId,))
	import config
	registerConfigSpec()
	try:
		section = config.conf[_SECTION]
	except KeyError:
		config.conf[_SECTION] = {}
		section = config.conf[_SECTION]
	section[_KEY] = modelId


def registerConfigSpec():
	"""Declare the section so ConfigManager accepts writes to it."""
	try:
		import config
		section = config.conf.spec.setdefault(_SECTION, {})
		section.setdefault(_KEY, 'string(default="%s")' % defaultId())
	except Exception:
		pass


def activePack():
	"""The pack to load: the configured one when usable, else the bundled one."""
	catalog = loadCatalog()
	default = find(catalog.get("default")) or find(models()[0]["id"])
	pack = find(activeId()) or default
	if not isInstalled(pack):
		return default
	if not compatible(pack):
		return default
	return pack


def humanSize(size):
	size = float(size)
	for unit in ("B", "KB", "MB", "GB"):
		if size < 1024 or unit == "GB":
			return "%.1f %s" % (size, unit)
		size /= 1024.0
