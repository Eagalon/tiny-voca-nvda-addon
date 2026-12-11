# -*- coding: utf-8 -*-
# Native engine bridge for the Indic 30M pack.
#
# The model ships a C++/GGUF program, tts_m14.exe. It runs a local HTTP server
# (--serve) whose /speak endpoint takes JSON and returns a 16-bit mono WAV. This
# module starts that program once, keeps it warm, and hands float32 samples to
# the synth driver. Nothing here needs torch or onnxruntime.
#
# This file is covered by the GNU General Public License.

import json
import os
import socket
import struct
import subprocess
import threading
import time
import urllib.error
import urllib.request

import numpy as np

#: Do not flash a console window when NVDA starts the helper.
CREATE_NO_WINDOW = 0x08000000

#: Samples returned by tts_m14.
SAMPLE_RATE = 24000


class IndicError(RuntimeError):
	"""The native Indic engine could not start or did not answer."""


class IndicEngine:
	"""One warm tts_m14.exe server for the Indic pack."""

	sampleRate = SAMPLE_RATE
	maxTokens = 512

	def __init__(self, directory, pack=None):
		self.directory = directory
		self.pack = pack or {}
		self.exe = os.path.join(directory, "tts_m14.exe")
		self.model = os.path.join(
			directory, self.pack.get("gguf", "tts_indic_30m_q8_0.gguf")
		)
		self.process = None
		self.port = None
		self.log = None
		self.lock = threading.Lock()

	def synthesize(self, text, voice, style="neutral", speed=1.0, seed=0):
		"""Normalized text -> float32 samples at 24 kHz."""
		with self.lock:
			self._ensure()
			body = json.dumps(
				{
					"text": text,
					"voice": voice,
					"style": style,
					"speed": float(speed),
					"seed": int(seed),
				}
			).encode("utf-8")
			request = urllib.request.Request(
				"http://127.0.0.1:%d/speak" % self.port,
				data=body,
				headers={"Content-Type": "application/json"},
			)
			try:
				with urllib.request.urlopen(request, timeout=120) as response:
					data = response.read()
			except Exception as error:
				self._stop()
				raise IndicError("the Indic engine failed to synthesize") from error
			return self._wav(data)

	def close(self):
		with self.lock:
			self._stop()

	def _ensure(self):
		if self.process is not None and self.process.poll() is None:
			return
		self._start()

	def _start(self):
		if not os.path.isfile(self.exe):
			raise IndicError("tts_m14.exe is missing from the Indic pack")
		if not os.path.isfile(self.model):
			raise IndicError("the Indic GGUF model is missing from the pack")
		port = self._freePort()
		threads = max(1, min(4, (os.cpu_count() or 4) - 1))
		args = [
			self.exe,
			"--model",
			self.model,
			"--serve",
			str(port),
			"--threads",
			str(threads),
		]
		dll, data = self._espeak()
		if dll:
			args += ["--espeak-dll", dll]
		if data:
			args += ["--espeak-data", data]
		self.log = open(os.path.join(self.directory, "tiny-voca-indic.log"), "wb")
		self.process = subprocess.Popen(
			args,
			cwd=self.directory,
			stdin=subprocess.DEVNULL,
			stdout=subprocess.DEVNULL,
			stderr=self.log,
			creationflags=CREATE_NO_WINDOW,
		)
		deadline = time.time() + 30.0
		while time.time() < deadline:
			if self.process.poll() is not None:
				code = self.process.returncode
				self._stop()
				raise IndicError("tts_m14.exe exited while loading (code %s)" % code)
			try:
				with urllib.request.urlopen(
					"http://127.0.0.1:%d/info" % port, timeout=1
				) as response:
					if response.status == 200:
						self.port = port
						return
			except Exception:
				time.sleep(0.25)
		self._stop()
		raise IndicError("tts_m14.exe did not become ready within 30 seconds")

	def _stop(self):
		process = self.process
		self.process = None
		self.port = None
		if process is not None and process.poll() is None:
			process.terminate()
			try:
				process.wait(timeout=3)
			except Exception:
				process.kill()
				try:
					process.wait(timeout=2)
				except Exception:
					pass
		if self.log is not None:
			try:
				self.log.close()
			except Exception:
				pass
			self.log = None

	@staticmethod
	def _freePort():
		sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
		try:
			sock.bind(("127.0.0.1", 0))
			return sock.getsockname()[1]
		finally:
			sock.close()

	@staticmethod
	def _espeak():
		try:
			import espeakng_loader

			return espeakng_loader.get_library_path(), espeakng_loader.get_data_path()
		except Exception:
			return None, None

	def _wav(self, data):
		if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
			raise IndicError("the Indic engine did not return a WAV file")
		position = 12
		fmt = None
		pcm = None
		while position + 8 <= len(data):
			chunk = data[position : position + 4]
			size = struct.unpack("<I", data[position + 4 : position + 8])[0]
			body = data[position + 8 : position + 8 + size]
			if chunk == b"fmt " and len(body) >= 16:
				fmt = struct.unpack("<HHIIHH", body[:16])
			elif chunk == b"data":
				pcm = body
			position += 8 + size + (size & 1)
		if fmt is None or pcm is None:
			raise IndicError("the Indic WAV has no fmt or data chunk")
		channels, rate, bits = fmt[1], fmt[2], fmt[5]
		if channels != 1 or bits != 16:
			raise IndicError("unexpected Indic WAV format (%d channels, %d bits)" % (channels, bits))
		if rate != SAMPLE_RATE:
			raise IndicError("unexpected Indic sample rate: %d" % rate)
		samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
		return self._shape(samples)

	def _shape(self, samples):
		"""Trim the model's planned lead-in and trailing silence, then fade."""
		if not samples.size:
			return samples
		loud = np.flatnonzero(np.abs(samples) > 1e-4)
		if loud.size:
			start = max(0, int(loud[0]) - int(0.01 * SAMPLE_RATE))
			end = min(len(samples), int(loud[-1]) + int(0.08 * SAMPLE_RATE))
			samples = samples[start:end]
		fade = max(1, int(0.005 * SAMPLE_RATE))
		if len(samples) > 2 * fade:
			samples = samples.copy()
			samples[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
			samples[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
		return samples
