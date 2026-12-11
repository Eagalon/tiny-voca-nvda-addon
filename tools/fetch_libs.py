# -*- coding: utf-8 -*-
"""Vendor the runtime wheels into the add-on.

Run from the repository root:

    py -3.13 tools/fetch_libs.py

Downloads the cp313 / win_amd64 numpy and onnxruntime wheels, the
espeakng-loader wheel (Turkish front end), and the pure-Python Chinese front-end
dependencies. Unpacks only what the driver needs; onnxruntime's optional
dependencies are not required for InferenceSession and are not shipped.
"""

import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts", "libs")
WHEEL_DIR = os.path.join(ROOT, ".payload", "wheels")
PY_TARGET = os.path.join(ROOT, ".payload", "pyfrontends")

NUMPY = "numpy==2.5.5"
ONNXRUNTIME = "onnxruntime==1.32.0"
ESPEAK = "espeakng-loader==0.2.4"
CHINESE = ("cn2an==0.5.24", "jieba==0.42.1", "pypinyin==0.55.0")
INDIC = ("indic-numtowords==1.1.0",)

#: Top-level directories each wheel contributes to libs/.
PACKAGES = {
	"numpy": ("numpy/", "numpy.libs/"),
	"onnxruntime": ("onnxruntime/",),
	"espeakng_loader": ("espeakng_loader/",),
}


def download():
	os.makedirs(WHEEL_DIR, exist_ok=True)
	base = [sys.executable, "-m", "pip", "download", "--no-deps", "--only-binary=:all:", "--dest", WHEEL_DIR]
	commands = [
		base + ["--python-version", "3.13", "--implementation", "cp", "--abi", "cp313",
		        "--platform", "win_amd64", NUMPY, ONNXRUNTIME],
		base + ["--python-version", "3.13", "--implementation", "py", "--abi", "none",
		        "--platform", "win_amd64", ESPEAK],
	]
	for command in commands:
		print(" ".join(command))
		subprocess.run(command, check=True)
	return sorted(
		os.path.join(WHEEL_DIR, name)
		for name in os.listdir(WHEEL_DIR)
		if name.endswith(".whl")
	)


def packageFor(wheel):
	name = os.path.basename(wheel).lower()
	for package in PACKAGES:
		if name.startswith(package.replace("-", "_") + "-"):
			return package
	raise SystemExit("unrecognised wheel: %s" % wheel)


def unpack(wheels):
	os.makedirs(LIBS_DIR, exist_ok=True)
	for package in PACKAGES:
		for directory in (package, package + ".libs"):
			path = os.path.join(LIBS_DIR, directory)
			if os.path.isdir(path):
				shutil.rmtree(path)

	for wheel in wheels:
		package = packageFor(wheel)
		prefixes = PACKAGES[package]
		with zipfile.ZipFile(wheel) as archive:
			for member in archive.namelist():
				if not member.startswith(prefixes):
					continue
				if member.endswith((".pyc", ".pyo")) or "/__pycache__/" in member:
					continue
				archive.extract(member, LIBS_DIR)
			licenses = [
				member for member in archive.namelist()
				if ".dist-info/" in member and member.lower().endswith("licenses/license.txt")
			]
			for member in sorted(licenses, key=len)[:1]:
				target = os.path.join(LIBS_DIR, "%s-LICENSE.txt" % package)
				with archive.open(member) as source, open(target, "wb") as handle:
					shutil.copyfileobj(source, handle)
		print("unpacked %s" % os.path.basename(wheel))

	# onnxruntime ships its licences inside the package rather than in dist-info.
	for name, target in (
		("LICENSE", "onnxruntime-LICENSE.txt"),
		("ThirdPartyNotices.txt", "onnxruntime-ThirdPartyNotices.txt"),
	):
		source = os.path.join(LIBS_DIR, "onnxruntime", name)
		if os.path.isfile(source):
			shutil.copyfile(source, os.path.join(LIBS_DIR, target))

	# eSpeak NG is GPL-3.0; keep its licence next to the loader.
	try:
		request = urllib.request.Request(
			"https://raw.githubusercontent.com/espeak-ng/espeak-ng/master/COPYING",
			headers={"User-Agent": "tiny-voca-nvda-addon"},
		)
		with urllib.request.urlopen(request, timeout=60) as response:
			with open(os.path.join(LIBS_DIR, "espeakng-COPYING.txt"), "wb") as handle:
				handle.write(response.read())
	except Exception as error:
		print("warning: could not fetch the eSpeak licence:", error)

	# Chinese front-end dependencies: pure Python, installed for the host.
	os.makedirs(PY_TARGET, exist_ok=True)
	subprocess.run(
		[sys.executable, "-m", "pip", "install", "--quiet", "--target", PY_TARGET] + list(CHINESE) + list(INDIC),
		check=True,
	)
	for package in ("cn2an", "proces", "pypinyin", "indic_numtowords"):
		source = os.path.join(PY_TARGET, package)
		target = os.path.join(LIBS_DIR, package)
		if os.path.isdir(target):
			shutil.rmtree(target)
		if os.path.isdir(source):
			shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))

	# jieba ships model data for features this add-on does not use; keep the
	# segmenter, its dictionary and the HMM fallback only.
	jiebaSource = os.path.join(PY_TARGET, "jieba")
	jiebaTarget = os.path.join(LIBS_DIR, "jieba")
	if os.path.isdir(jiebaTarget):
		shutil.rmtree(jiebaTarget)
	os.makedirs(jiebaTarget)
	for name in ("__init__.py", "_compat.py", "__main__.py", "dict.txt"):
		shutil.copyfile(os.path.join(jiebaSource, name), os.path.join(jiebaTarget, name))
	shutil.copytree(
		os.path.join(jiebaSource, "finalseg"),
		os.path.join(jiebaTarget, "finalseg"),
		ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
	)

	# Copy any licences the pure-Python packages ship.
	for package in ("cn2an", "jieba", "pypinyin", "indic-numtowords"):
		for entry in os.listdir(PY_TARGET):
			if entry.startswith(package + "-") and entry.endswith(".dist-info"):
				for name in os.listdir(os.path.join(PY_TARGET, entry)):
					source = os.path.join(PY_TARGET, entry, name)
					if os.path.isfile(source) and name.upper().startswith(("LICENSE", "COPYING")):
						shutil.copyfile(
							source,
							os.path.join(LIBS_DIR, "%s-%s" % (package, name)),
						)
	# indic-numtowords 1.1.0 keeps its MIT text under licenses/.
	for entry in os.listdir(PY_TARGET):
		if entry.startswith("indic_numtowords-") and entry.endswith(".dist-info"):
			source = os.path.join(PY_TARGET, entry, "licenses", "LICENSE")
			if os.path.isfile(source):
				shutil.copyfile(source, os.path.join(LIBS_DIR, "indic-numtowords-LICENSE.txt"))


def verify():
	code = (
		"import sys; sys.path.insert(0, r'%s'); "
		"import numpy, onnxruntime, espeakng_loader, cn2an, jieba, pypinyin, indic_numtowords; "
		"print('numpy', numpy.__version__); print('onnxruntime', onnxruntime.__version__); "
		"print('jieba', jieba.__version__)"
	) % LIBS_DIR
	subprocess.run([sys.executable, "-c", code], check=True, cwd=ROOT)


if __name__ == "__main__":
	unpack(download())
	verify()
	print("libs ready in %s" % os.path.relpath(LIBS_DIR, ROOT))
