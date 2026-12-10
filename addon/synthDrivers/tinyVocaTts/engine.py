# -*- coding: utf-8 -*-
# ONNX inference and audio shaping for tiny-voca.
#
# The released graph takes phoneme ids, stress, a voice index, speed and two
# pitch controls, and returns a 24 kHz waveform plus the length of every token
# in frames. It is fp32, opset 17, and runs on the CPU.
#
# This file is covered by the GNU General Public License.

import os

import numpy as np
import onnxruntime as ort

from . import registry

SAMPLE_RATE = 24000
#: Length of the fade applied at both ends of a chunk, in seconds.
_FADE_S = 0.005
#: Audio quieter than this fraction of the chunk's peak is treated as silence.
_SILENCE_RATIO = 0.02
#: Silence kept around the trimmed audio, in samples (~10 ms).
_SILENCE_PAD = 240
#: The model can peak slightly above 1.0; the vendor scales those utterances
#: down to this level before they are written as 16-bit samples.
_PEAK = 0.99


class Engine:
	"""Lazily-opened handle on one tiny-voca model directory."""

	def __init__(self, modelDir):
		self.modelDir = modelDir
		metadata = registry.readMetadata(modelDir)
		self.sampleRate = metadata["sample_rate"]
		self.hop = metadata["hop"]
		self.maxTokens = metadata["max_tokens"]
		self.maxFrames = metadata["max_frames"]
		self._session = None

	def _modelPath(self):
		return os.path.join(self.modelDir, "model.onnx")

	@property
	def session(self):
		if self._session is None:
			options = ort.SessionOptions()
			options.log_severity_level = 3
			self._session = ort.InferenceSession(
				self._modelPath(), options, providers=["CPUExecutionProvider"]
			)
		return self._session

	def close(self):
		self._session = None

	def synthesize(self, ids, stress, voiceIndex, speed=1.0, pitchShift=0.0, pitchRange=1.0):
		"""Phoneme ids -> float32 samples at :data:`SAMPLE_RATE`."""
		one = lambda value: np.array([value], dtype=np.float32)
		audio, durations = self.session.run(None, {
			"tokens": np.array([ids], dtype=np.int64),
			"stress": np.array([stress], dtype=np.int64),
			"voice": np.array([voiceIndex], dtype=np.int64),
			"speed": one(speed),
			"pitch_shift": one(pitchShift),
			"pitch_range": one(pitchRange),
		})
		return self._shapeAudio(audio[0], durations[0])

	def synthesizeVietnamese(self, raw, voiceIndex, speed=1.0, pitchShift=0.0):
		"""Vietnamese HN-Vocos graph: phoneme/tone/syllable streams in, audio out.

		``pitchShift`` is in semitones here, not log F0, and the model's speed
		range is 0.7-1.5.
		"""
		extra = getattr(raw, "extra", None)
		if not extra:
			raise ValueError("the Vietnamese front end did not return its feature streams")
		utterance = extra["utterance"]
		one = lambda value: np.array([value], dtype=np.float32)
		audio, durations = self.session.run(None, {
			"phoneme_ids": np.array([utterance.phoneme_ids], dtype=np.int64),
			"tone_ids": np.array([utterance.tone_ids], dtype=np.int64),
			"syl_pos": np.array([utterance.syl_pos], dtype=np.int64),
			"voice_id": np.array([voiceIndex], dtype=np.int64),
			"speed": one(max(0.7, min(1.5, float(speed)))),
			"pitch_shift": one(float(pitchShift)),
			"pause": one(1.0),
			"stress": np.array([extra["stress"]], dtype=np.float32),
		})
		return self._shapeAudio(audio[0], durations[0])

	def _shapeAudio(self, waveform, durations):
		"""Trim the planned and residual silence, then fade the edges.

		The model puts a pause of several frames at the start of every
		utterance. For a screen reader that pause is added to every
		announcement, so it is cut from every chunk rather than only from the
		second one onwards.
		"""
		audio = waveform.astype(np.float32).ravel()
		frames = int(durations.sum())
		if frames > 0 and audio.size >= frames * self.hop:
			lead = max(0, int(durations[0]) - 1) * self.hop
			trail = max(0, int(durations[-1]) - 1) * self.hop
			if lead + trail + self.hop < audio.size:
				audio = audio[lead:audio.size - trail] if trail else audio[lead:]

		audio = self._trimSilence(audio)

		peak = float(np.abs(audio).max()) if audio.size else 0.0
		if peak > _PEAK:
			audio = audio * (_PEAK / peak)

		fade = min(int(_FADE_S * self.sampleRate), audio.size // 8)
		if fade:
			audio[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
			audio[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
		return np.ascontiguousarray(audio, dtype=np.float32)

	@staticmethod
	def _trimSilence(audio):
		if not audio.size:
			return audio
		peak = float(np.abs(audio).max())
		if peak <= 0:
			return audio[:0]
		loud = np.nonzero(np.abs(audio) > peak * _SILENCE_RATIO)[0]
		if not loud.size:
			return audio[:0]
		start = max(0, int(loud[0]) - _SILENCE_PAD)
		end = min(audio.size, int(loud[-1]) + 1 + _SILENCE_PAD)
		return audio[start:end]
