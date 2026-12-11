# -*- coding: utf-8 -*-
"""Build the native Indic 30M engine (tts_m14.exe) for win-x64.

This is a maintainer tool, not part of the add-on build. It needs Windows with
Visual Studio 2022 C++ tools, CMake, Git and Python; CMake downloads ggml
v0.29.0 itself.

    py -3.13 tools/fetch_indic.py
    py -3.13 tools/build_indic.py

The executable is written to dist/tts_m14.exe. It is built with the static MSVC
runtime and without OpenMP so the pack does not need the VC++ redistributable.
Attach that file to the GitHub release and keep the SHA-256 in models.json.
"""

import hashlib
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, ".payload", "indic")
CPP = os.path.join(SOURCE, "cpp")
BUILD = os.path.join(CPP, "build")
DIST = os.path.join(ROOT, "dist")
LIBS = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts", "libs", "espeakng_loader")


def sha256(path):
	value = hashlib.sha256()
	with open(path, "rb") as handle:
		for block in iter(lambda: handle.read(1 << 20), b""):
			value.update(block)
	return value.hexdigest()


def find_espeak():
	if os.path.isdir(LIBS):
		return LIBS
	try:
		import espeakng_loader

		return os.path.dirname(espeakng_loader.__file__)
	except Exception:
		subprocess.run(
			[sys.executable, "-m", "pip", "install", "--quiet", "espeakng-loader==0.2.4"],
			check=True,
		)
		import espeakng_loader

		return os.path.dirname(espeakng_loader.__file__)


def ensure_ninja(environment):
	if shutil.which("ninja"):
		return
	subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "ninja"], check=True)
	scripts = os.path.join(os.path.dirname(sys.executable), "Scripts")
	if os.path.isdir(scripts):
		environment["PATH"] = scripts + os.pathsep + environment.get("PATH", "")


def main():
	if not os.path.isfile(os.path.join(CPP, "build.bat")):
		subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fetch_indic.py")], check=True)
	environment = os.environ.copy()
	ensure_ninja(environment)
	environment["ESPEAK_DIR"] = find_espeak()
	command = [
		"cmd", "/c", "build.bat",
		"-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded",
		"-DCMAKE_DISABLE_FIND_PACKAGE_OpenMP=ON",
	]
	print(" ".join(command))
	subprocess.run(command, cwd=CPP, env=environment, check=True)
	executable = os.path.join(BUILD, "tts_m14.exe")
	if not os.path.isfile(executable):
		raise SystemExit("build finished but tts_m14.exe is missing")
	os.makedirs(DIST, exist_ok=True)
	target = os.path.join(DIST, "tts_m14.exe")
	shutil.copyfile(executable, target)
	print("wrote %s (%d bytes, sha256 %s)" % (target, os.path.getsize(target), sha256(target)))


if __name__ == "__main__":
	main()
