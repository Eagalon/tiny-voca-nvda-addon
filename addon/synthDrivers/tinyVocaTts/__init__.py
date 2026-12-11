# -*- coding: utf-8 -*-
# tiny-voca synthesizer driver for NVDA.
#
# A 4.5M-parameter, two-voice English neural TTS model. The waveform is
# produced by an official fp32 ONNX graph (opset 17) on the CPU, so synthesis
# runs on a worker thread and NVDA is never blocked.
#
# This file is covered by the GNU General Public License.

import contextlib
import os
import queue
import sys
import threading

from collections import OrderedDict

import nvwave
import synthDriverHandler
from logHandler import log
from speech.commands import (
	BreakCommand,
	CharacterModeCommand,
	IndexCommand,
	RateCommand,
	VolumeCommand,
)
from synthDriverHandler import synthDoneSpeaking, synthIndexReached

import addonHandler

addonHandler.initTranslation()

_ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
LIBS_DIR = os.path.join(_ADDON_DIR, "libs")

SAMPLE_RATE = 24000
#: Silence inserted between independently synthesised sentences.
CHUNK_GAP_S = 0.08
#: NVDA's rate midpoint is the model's natural pace. The range is kept
#: moderate: the model starts to slur well below 0.6 and consonants smear well
#: above 1.8.
_MIN_SPEED = 0.6
_MAX_SPEED = 1.8
#: The vendor leaves twelve tokens of headroom below the graph's 512-token cap.
_MAX_TOKENS = 500
#: The model's pitch_shift input is in log F0; 0.058 is about one semitone.
_SEMITONE_LOG_F0 = 0.058
_PITCH_RANGE_SEMITONES = 6.0


@contextlib.contextmanager
def _bundledLibs():
	"""Put this add-on's libs/ first for the duration of an import.

	Add-ons share one flat module namespace, so the path is removed once the
	imports below are done. Modules are deliberately never evicted from
	sys.modules: re-importing numpy in one process is unsupported.
	"""
	sys.path.insert(0, LIBS_DIR)
	try:
		yield
	finally:
		try:
			sys.path.remove(LIBS_DIR)
		except ValueError:
			pass


with _bundledLibs():
	import numpy as np  # noqa: E402
	import onnxruntime  # noqa: E402,F401
	try:
		import espeakng_loader  # noqa: E402,F401
	except Exception:
		espeakng_loader = None

from . import catalog as catalogModule  # noqa: E402
from . import engine as engineModule  # noqa: E402
from . import indic as indicModule  # noqa: E402
from . import g2p as g2pModule  # noqa: E402
from . import registry as registryModule  # noqa: E402
from . import text as textModule  # noqa: E402


def _modelPresent():
	try:
		pack = registryModule.activePack()
		directory = registryModule.packDir(pack)
		if pack.get("engine") == "indic":
			return (
				os.path.isfile(os.path.join(directory, "tts_m14.exe"))
				and os.path.isfile(
					os.path.join(directory, pack.get("gguf", "tts_indic_30m_q8_0.gguf"))
				)
			)
		return (
			os.path.isfile(os.path.join(directory, "model.onnx"))
			and os.path.isfile(os.path.join(registryModule.phonemizerDir(), "lexicon.tsv"))
		)
	except Exception:
		return False


class SynthDriver(synthDriverHandler.SynthDriver):
	"""NVDA synthesizer driver for the tiny-voca voices."""

	name = "tinyVocaTts"
	description = "tiny-voca TTS"

	supportedCommands = {
		IndexCommand,
		CharacterModeCommand,
		BreakCommand,
		RateCommand,
		VolumeCommand,
	}
	supportedNotifications = {synthIndexReached, synthDoneSpeaking}

	supportedSettings = (
		synthDriverHandler.SynthDriver.VoiceSetting(),
		synthDriverHandler.SynthDriver.RateSetting(),
		synthDriverHandler.SynthDriver.VolumeSetting(),
		synthDriverHandler.SynthDriver.PitchSetting(),
	)

	@classmethod
	def check(cls):
		"""Whether this synthesizer can load; NVDA hides it if this is False."""
		if not _modelPresent():
			return False
		try:
			with _bundledLibs():
				import onnxruntime  # noqa: F401
			return True
		except Exception:
			log.debugWarning("tiny-voca: onnxruntime is not usable", exc_info=True)
			return False

	def __init__(self):
		super().__init__()
		self._rate = 50
		self._volume = 100
		self._pitch = 50
		self._sampleRate = SAMPLE_RATE
		self._modelId = None
		self._configuredId = None
		self._catalog = None
		self._engine = None
		self._voice = None
		self._voiceInfos = OrderedDict()
		self._phonemizer = None
		self._pack = None
		self._language = "en-US"
		self._engineType = "tiny-voca"
		self._packGain = 1.0

		self._loadModel()
		self._warmUp()

		self._player = self._openPlayer()

		self._gap = np.zeros(int(CHUNK_GAP_S * self._sampleRate), dtype=np.int16)
		self._queue = queue.Queue()
		self._generation = 0
		self._lock = threading.Lock()
		self._stop = threading.Event()
		self._worker = threading.Thread(
			target=self._workerLoop, name="tinyVocaTts", daemon=True
		)
		self._worker.start()

	def _loadModel(self, pack=None):
		"""Open the selected model pack, keeping the voice by name if present."""
		if pack is None:
			pack = registryModule.activePack()
		directory = registryModule.packDir(pack)
		engineType = pack.get("engine", "tiny-voca")
		if engineType == "indic":
			engine = indicModule.IndicEngine(directory, pack)
		else:
			engine = engineModule.Engine(directory)
		catalog = catalogModule.Catalog(directory, pack)
		previous = self._voice
		voice = catalog.voiceForName(previous.name) if previous is not None else None
		if voice is None:
			voice = catalog.defaultVoice
		infos = OrderedDict(
			(
				entry.id,
				synthDriverHandler.VoiceInfo(entry.id, entry.displayName, entry.language),
			)
			for entry in catalog.voices
		)
		oldEngine = self._engine
		self._catalog = catalog
		self._engine = engine
		self._voice = voice
		self._voiceInfos = infos
		self._sampleRate = engine.sampleRate
		self._maxTokens = max(1, min(_MAX_TOKENS, engine.maxTokens - 12))
		self._modelId = pack["id"]
		self._configuredId = registryModule.activeId()
		self._pack = pack
		self._language = registryModule.language(pack)
		self._engineType = engineType
		self._packGain = max(0.0, float(pack.get("gain", 1.0) or 1.0))
		self._phonemizer = None
		if oldEngine is not None and oldEngine is not engine:
			oldEngine.close()
		log.debug(
			"tiny-voca: loaded model %s (%d voices)", pack["id"], len(catalog.voices)
		)

	def _ensureModel(self):
		"""Switch packs when the settings panel changed the configured model."""
		configured = registryModule.activeId()
		if configured == self._configuredId:
			return
		self._configuredId = configured
		pack = registryModule.activePack()
		if pack["id"] == self._modelId:
			return
		try:
			self._loadModel(pack)
		except Exception:
			log.error("tiny-voca: could not switch to model %r" % (configured,), exc_info=True)

	@staticmethod
	def _outputDevice():
		import config

		for section in ("audio", "speech"):
			try:
				return config.conf[section]["outputDevice"]
			except (KeyError, AttributeError):
				continue
		return None

	def _openPlayer(self):
		kwargs = {
			"channels": 1,
			"samplesPerSec": self._sampleRate,
			"bitsPerSample": 16,
			"outputDevice": self._outputDevice(),
		}
		try:
			return nvwave.WavePlayer(
				wantDucking=True,
				purpose=nvwave.AudioPurpose.SPEECH,
				**kwargs
			)
		except (TypeError, AttributeError):
			return nvwave.WavePlayer(**kwargs)

	def _ensurePhonemizer(self):
		"""Load the active pack's front end on the worker, never on the UI thread."""
		if self._phonemizer is None:
			pack = self._pack or registryModule.activePack()
			self._phonemizer = g2pModule.Phonemizer(pack, registryModule.packDir(pack))

	def _warmUp(self):
		frontend = (self._pack or {}).get("frontend") or {}
		if frontend.get("type", "dizione") != "dizione":
			# A downloaded front end may be heavy (CATT); let the worker load it.
			return
		try:
			self._ensurePhonemizer()
			ids, stress = self._phonemizer.phonemize("ready")
			self._engine.synthesize(ids, stress, self._voice.index)
		except Exception:
			log.debugWarning("tiny-voca warm-up failed", exc_info=True)

	# --- speech ---------------------------------------------------------

	def speak(self, speechSequence):
		parts = []
		indexes = []
		breaks = []
		length = 0
		charMode = False
		rateMultiplier = 1.0
		volumeMultiplier = 1.0

		for item in speechSequence:
			if isinstance(item, str):
				chunk = " ".join(item) if charMode else item
				parts.append(chunk)
				length += len(chunk)
			elif isinstance(item, IndexCommand):
				indexes.append((length, item.index))
			elif isinstance(item, CharacterModeCommand):
				charMode = item.state
			elif isinstance(item, BreakCommand):
				breaks.append((length, max(0, int(item.time or 0))))
			elif isinstance(item, RateCommand):
				rateMultiplier = float(item.multiplier)
			elif isinstance(item, VolumeCommand):
				volumeMultiplier = float(item.multiplier)

		text = "".join(parts)
		if not text.strip():
			for _offset, index in indexes:
				synthIndexReached.notify(synth=self, index=index)
			synthDoneSpeaking.notify(synth=self)
			return

		with self._lock:
			generation = self._generation
		self._queue.put((
			generation,
			text,
			tuple(indexes),
			tuple(breaks),
			self._voice,
			self._rate * rateMultiplier,
			self._volume * volumeMultiplier,
			self._pitch,
		))

	def _workerLoop(self):
		while not self._stop.is_set():
			try:
				job = self._queue.get(timeout=0.5)
			except queue.Empty:
				continue
			try:
				self._runJob(*job)
			except Exception:
				log.error("tiny-voca synthesis failed", exc_info=True)
				synthDoneSpeaking.notify(synth=self)
			finally:
				self._queue.task_done()

	def _cancelled(self, generation):
		with self._lock:
			return generation != self._generation

	@staticmethod
	def _speed(rate):
		"""NVDA's 0..100 rate to the model's speed multiplier."""
		fraction = max(0.0, min(100.0, float(rate))) / 100.0
		if fraction <= 0.5:
			return _MIN_SPEED + (fraction / 0.5) * (1.0 - _MIN_SPEED)
		return 1.0 + ((fraction - 0.5) / 0.5) * (_MAX_SPEED - 1.0)

	@staticmethod
	def _pitchShift(pitch):
		"""NVDA's 0..100 pitch to the model's log-F0 offset."""
		fraction = (max(0.0, min(100.0, float(pitch))) - 50.0) / 50.0
		return fraction * _PITCH_RANGE_SEMITONES * _SEMITONE_LOG_F0

	@staticmethod
	def _splitAtBreaks(text, breaks):
		"""``[("say", text, offset) | ("pause", milliseconds)]``."""
		actions = []
		cursor = 0
		for offset, milliseconds in sorted(breaks):
			offset = max(cursor, min(int(offset), len(text)))
			if offset > cursor:
				actions.append(("say", text[cursor:offset], cursor))
			if milliseconds > 0:
				actions.append(("pause", milliseconds))
			cursor = offset
		if cursor < len(text):
			actions.append(("say", text[cursor:], cursor))
		return actions

	def _runJob(self, generation, text, indexes, breaks, voice, rate, volume, pitch):
		if self._cancelled(generation):
			return
		self._ensureModel()
		if self._cancelled(generation):
			return
		try:
			self._ensurePhonemizer()
		except Exception:
			log.error("tiny-voca: could not load the front end", exc_info=True)
			synthDoneSpeaking.notify(synth=self)
			return
		voice = self._catalog.voiceForName(voice.name) or self._catalog.defaultVoice
		speed = self._speed(rate)
		gain = max(0.0, min(100.0, float(volume))) / 100.0
		if self._engineType == "vietnamese":
			pitchShift = (max(0.0, min(100.0, float(pitch))) - 50.0) / 50.0 * 4.0
		else:
			pitchShift = self._pitchShift(pitch)
		pending = sorted(indexes)
		state = {"fed": False, "gap": False}

		for action in self._splitAtBreaks(text, breaks):
			if self._cancelled(generation):
				return
			if action[0] == "pause":
				self._feedPause(action[1], state)
				continue
			_say, segment, offset = action
			for sentence, relative in textModule.sentences(
				textModule.finished(segment, voice.language), voice.language
			):
				self._read(
					sentence,
					offset + relative,
					generation,
					voice,
					speed,
					pitchShift,
					gain,
					pending,
					state,
				)
				if self._cancelled(generation):
					return

		if self._cancelled(generation):
			return
		for _offset, index in pending:
			synthIndexReached.notify(synth=self, index=index)
		if state["fed"]:
			self._player.idle()
		synthDoneSpeaking.notify(synth=self)

	def _read(self, piece, offset, generation, voice, speed, pitchShift, gain, pending, state):
		if self._engineType == "indic":
			self._readIndic(piece, offset, generation, voice, speed, pitchShift, gain, pending, state)
			return
		if not piece.strip():
			return
		try:
			raw = self._phonemizer.phonemizeRaw(piece)
		except g2pModule.NothingToPronounce:
			return
		except Exception:
			log.error("tiny-voca: could not phonemize %r" % (piece,), exc_info=True)
			return
		if self._cancelled(generation):
			return
		ids = raw.ids

		if len(ids) > self._maxTokens:
			parts = textModule.shorter(piece, self._language)
			if not parts:
				log.warning("tiny-voca: one word is too long to speak: %r" % (piece[:40],))
				return
			for part, relative in parts:
				self._read(
					part,
					offset + relative,
					generation,
					voice,
					speed,
					pitchShift,
					gain,
					pending,
					state,
				)
				if self._cancelled(generation):
					return
			return

		try:
			if self._engineType == "vietnamese":
				audio = self._engine.synthesizeVietnamese(raw, voice.index, speed, pitchShift)
			else:
				audio = self._engine.synthesize(ids, raw.stress, voice.index, speed, pitchShift)
		except Exception:
			log.error("tiny-voca: synthesis failed for %r" % (piece,), exc_info=True)
			return
		if self._cancelled(generation):
			return

		limit = offset + len(piece)
		while pending and pending[0][0] < limit:
			synthIndexReached.notify(synth=self, index=pending.pop(0)[1])
		self._feedChunk(audio, gain * self._packGain, state)

	def _readIndic(self, piece, offset, generation, voice, speed, pitchShift, gain, pending, state):
		if not piece.strip():
			return
		text = piece
		try:
			if self._phonemizer is None:
				self._ensurePhonemizer()
			text = self._phonemizer.normalize(piece, voice.language)
		except Exception:
			log.error("tiny-voca: could not normalize %r" % (piece,), exc_info=True)
		if self._cancelled(generation):
			return
		style = (self._pack or {}).get("style", "neutral")
		try:
			audio = self._engine.synthesize(text, voice.name, style, speed, 0)
		except Exception:
			log.error("tiny-voca: Indic synthesis failed for %r" % (piece,), exc_info=True)
			return
		if self._cancelled(generation):
			return
		limit = offset + len(piece)
		while pending and pending[0][0] < limit:
			synthIndexReached.notify(synth=self, index=pending.pop(0)[1])
		self._feedChunk(audio, gain * self._packGain, state)

	def _feedChunk(self, audio, gain, state):
		if state["fed"] and state["gap"]:
			self._player.feed(self._gap.tobytes())
		if audio.size:
			pcm = np.clip(audio * gain * 32767.0, -32768, 32767).astype(np.int16)
			self._player.feed(pcm.tobytes())
		state["fed"] = True
		state["gap"] = True

	def _feedPause(self, milliseconds, state):
		samples = int(self._sampleRate * milliseconds / 1000.0)
		if samples <= 0:
			return
		self._player.feed(np.zeros(samples, dtype=np.int16).tobytes())
		state["fed"] = True
		state["gap"] = False

	def cancel(self):
		with self._lock:
			self._generation += 1
		while True:
			try:
				self._queue.get_nowait()
				self._queue.task_done()
			except queue.Empty:
				break
		if self._player is not None:
			self._player.stop()

	def pause(self, switch):
		if self._player is not None:
			self._player.pause(switch)

	def terminate(self):
		self._stop.set()
		self.cancel()
		if self._worker is not None:
			self._worker.join(timeout=5)
			self._worker = None
		if self._player is not None:
			self._player.close()
			self._player = None
		self._engine.close()

	# --- settings -------------------------------------------------------

	def _get_availableVoices(self):
		return self._voiceInfos

	def _get_voice(self):
		return self._voice.id

	def _set_voice(self, value):
		voice = self._catalog.voiceForId(value)
		if voice is not None:
			self._voice = voice

	def _get_rate(self):
		return self._rate

	def _set_rate(self, value):
		self._rate = max(0, min(100, int(value)))

	def _get_volume(self):
		return self._volume

	def _set_volume(self, value):
		self._volume = max(0, min(100, int(value)))

	def _get_pitch(self):
		return self._pitch

	def _set_pitch(self, value):
		self._pitch = max(0, min(100, int(value)))
