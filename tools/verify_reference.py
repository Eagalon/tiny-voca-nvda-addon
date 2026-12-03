# -*- coding: utf-8 -*-
"""Compare the ONNX graph with the vendor's published reference samples.

Run from the repository root:

    py -3.13 tools/verify_reference.py

The model card publishes F2-1.wav and M2-1.wav for a known sentence, generated
by the vendor. The release ONNX graph draws its own noise signal, so the
waveforms are not expected to be identical, but the length, peak and
correlation must match closely. This checks the token wrapper, the voice
index, the graph and the phonemizer end to end.
"""

import os
import sys
import urllib.request
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts")
REFERENCE_DIR = os.path.join(ROOT, ".payload", "reference")
BASE = "https://huggingface.co/n4ze3m/tiny-voca/resolve/main/samples/"
TEXT = "Hello! This is tiny voca, a small text to speech model that runs on a phone or in a browser."
SAMPLE_RATE = 24000
PEAK_TOLERANCE = 0.03
CORRELATION = 0.95

sys.path.insert(0, os.path.join(ADDON_DIR, "libs"))
sys.path.insert(0, ADDON_DIR)

import numpy as np  # noqa: E402
import onnxruntime as ort  # noqa: E402
from dizione import engine as dizioneEngine  # noqa: E402
from dizione import symbols as dizioneSymbols  # noqa: E402


def reference(name):
	path = os.path.join(REFERENCE_DIR, name)
	if not os.path.isfile(path):
		os.makedirs(REFERENCE_DIR, exist_ok=True)
		request = urllib.request.Request(BASE + name, headers={"User-Agent": "tiny-voca-nvda-addon"})
		with urllib.request.urlopen(request, timeout=120) as response, open(path, "wb") as handle:
			handle.write(response.read())
	with wave.open(path, "rb") as handle:
		assert handle.getframerate() == SAMPLE_RATE, handle.getframerate()
		assert handle.getsampwidth() == 2, "expected 16-bit samples"
		channels = handle.getnchannels()
		samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
	if channels > 1:
		samples = samples.reshape(-1, channels).mean(axis=1)
	return samples


def main():
	phonemizer = dizioneEngine.Phonemizer(os.path.join(ADDON_DIR, "model", "phonemizer"))
	phones = dizioneSymbols.tokenize(phonemizer.pieces(TEXT))
	session = ort.InferenceSession(
		os.path.join(ADDON_DIR, "model", "model.onnx"), providers=["CPUExecutionProvider"]
	)
	one = lambda value: np.array([value], dtype=np.float32)
	failures = 0

	for voice, name in ((0, "F2"), (1, "M2")):
		audio = session.run(None, {
			"tokens": np.array([phones.ids], dtype=np.int64),
			"stress": np.array([phones.stress], dtype=np.int64),
			"voice": np.array([voice], dtype=np.int64),
			"speed": one(1.0),
			"pitch_shift": one(0.0),
			"pitch_range": one(1.0),
		})[0][0]
		expected = reference("%s-1.wav" % name)
		length = min(len(audio), len(expected))
		correlation = float(np.corrcoef(audio[:length], expected[:length])[0, 1])
		peakDelta = abs(float(np.abs(audio).max()) - float(np.abs(expected).max())) / float(np.abs(expected).max())
		sameLength = len(audio) == len(expected)
		passed = sameLength and peakDelta < PEAK_TOLERANCE and correlation > CORRELATION
		if not passed:
			failures += 1
		print("%s: samples %d/%d  peak delta %.2f%%  correlation %.5f  %s" % (
			name, len(audio), len(expected), peakDelta * 100.0, correlation, "PASS" if passed else "FAIL"
		))

	if failures:
		print("\n%d reference check(s) failed" % failures)
		return 1
	print("\nreference checks passed")
	return 0


if __name__ == "__main__":
	sys.exit(main())
