# -*- coding: utf-8 -*-
"""Vendor the cp313 / win_amd64 runtime wheels into the add-on.

Run from the repository root:

    py -3.13 tools/fetch_libs.py

Downloads numpy and onnxruntime for CPython 3.13 on Windows x64 and unpacks
only the packages the driver imports. onnxruntime's optional dependencies
(flatbuffers, protobuf, packaging) are not needed for InferenceSession and are
not shipped, which matches the working reference add-on.
"""

import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts", "libs")
WHEEL_DIR = os.path.join(ROOT, ".payload", "wheels")

NUMPY = "numpy==2.5.5"
ONNXRUNTIME = "onnxruntime==1.32.0"

#: Top-level directories each wheel contributes to libs/.
PACKAGES = {
	"numpy": ("numpy/", "numpy.libs/"),
	"onnxruntime": ("onnxruntime/",),
}


def download():
	os.makedirs(WHEEL_DIR, exist_ok=True)
	command = [
		sys.executable, "-m", "pip", "download", "--no-deps",
		"--only-binary=:all:", "--dest", WHEEL_DIR,
		"--python-version", "3.13", "--implementation", "cp",
		"--abi", "cp313", "--platform", "win_amd64",
		NUMPY, ONNXRUNTIME,
	]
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

	# onnxruntime ships its licences inside the package rather than in
	# dist-info; copy them to the flat names the notices use.
	for name, target in (
		("LICENSE", "onnxruntime-LICENSE.txt"),
		("ThirdPartyNotices.txt", "onnxruntime-ThirdPartyNotices.txt"),
	):
		source = os.path.join(LIBS_DIR, "onnxruntime", name)
		if os.path.isfile(source):
			shutil.copyfile(source, os.path.join(LIBS_DIR, target))


def verify():
	code = (
		"import sys; sys.path.insert(0, r'%s'); "
		"import numpy, onnxruntime; "
		"print('numpy', numpy.__version__); print('onnxruntime', onnxruntime.__version__)"
	) % LIBS_DIR
	subprocess.run([sys.executable, "-c", code], check=True, cwd=ROOT)


if __name__ == "__main__":
	unpack(download())
	verify()
	print("libs ready in %s" % os.path.relpath(LIBS_DIR, ROOT))
