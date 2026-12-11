# -*- coding: utf-8 -*-
"""Build dist/<addon>-<version>.nvda-addon from the contents of addon/.

Run from the repository root:

    py -3.13 tools/make_manifest.py
    py -3.13 tools/package.py
"""

import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from buildVars import addon_info  # noqa: E402

ADDON_DIR = os.path.join(ROOT, "addon")
DIST_DIR = os.path.join(ROOT, "dist")
SKIP_DIRS = {"__pycache__"}
SKIP_SUFFIXES = (".pyc", ".pyo")
SKIP_NAMES = {".DS_Store", "Thumbs.db"}


def package():
	output = os.path.join(
		DIST_DIR, "%s-%s.nvda-addon" % (addon_info["addon_name"], addon_info["addon_version"])
	)
	os.makedirs(DIST_DIR, exist_ok=True)
	count = 0
	with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
		for directory, subdirectories, files in os.walk(ADDON_DIR):
			subdirectories[:] = sorted(d for d in subdirectories if d not in SKIP_DIRS)
			for name in sorted(files):
				if name in SKIP_NAMES or name.endswith(SKIP_SUFFIXES):
					continue
				full = os.path.join(directory, name)
				relative = os.path.relpath(full, ADDON_DIR).replace(os.sep, "/")
				archive.write(full, relative)
				count += 1
	print("wrote %s (%d files, %.1f MB)" % (
		os.path.relpath(output, ROOT), count, os.path.getsize(output) / 1048576.0
	))
	return output


def verify(path):
	with zipfile.ZipFile(path) as archive:
		names = set(archive.namelist())
		required = [
			"manifest.ini",
			"synthDrivers/tinyVocaTts/__init__.py",
			"synthDrivers/tinyVocaTts/engine.py",
			"synthDrivers/tinyVocaTts/indic.py",
			"synthDrivers/tinyVocaTts/registry.py",
			"synthDrivers/tinyVocaTts/models.json",
			"synthDrivers/tinyVocaTts/model/model.onnx",
			"synthDrivers/tinyVocaTts/model/config.json",
			"synthDrivers/tinyVocaTts/model/LICENSE",
			"synthDrivers/tinyVocaTts/dizione/LICENSE",
			"synthDrivers/tinyVocaTts/model/phonemizer/lexicon.tsv",
			"synthDrivers/tinyVocaTts/model/phonemizer/align.json",
			"synthDrivers/tinyVocaTts/model/phonemizer/g2p.npz",
			"synthDrivers/tinyVocaTts/libs/onnxruntime/capi/onnxruntime.dll",
			"synthDrivers/tinyVocaTts/libs/numpy/__init__.py",
			"synthDrivers/tinyVocaTts/libs/espeakng_loader/__init__.py",
			"synthDrivers/tinyVocaTts/libs/espeakng_loader/espeak-ng.dll",
			"synthDrivers/tinyVocaTts/libs/espeakng_loader/espeak-ng-data/tr_dict",
			"synthDrivers/tinyVocaTts/libs/cn2an/__init__.py",
			"synthDrivers/tinyVocaTts/libs/jieba/__init__.py",
			"synthDrivers/tinyVocaTts/libs/jieba/dict.txt",
			"synthDrivers/tinyVocaTts/libs/pypinyin/__init__.py",
			"globalPlugins/tinyVocaTts/__init__.py",
			"globalPlugins/tinyVocaTts/download.py",
			"globalPlugins/tinyVocaTts/updates.py",
			"doc/en/readme.html",
			"doc/en/readme.md",
		]
		missing = [name for name in required if name not in names]
		assert not missing, "missing from package: %s" % missing
		assert any(name.startswith("synthDrivers/tinyVocaTts/libs/numpy.libs/") for name in names), "numpy.libs missing"
		assert not any(name.endswith(SKIP_SUFFIXES) for name in names), "bytecode in package"
		assert archive.testzip() is None, "corrupt zip"
	print("package structure verified (%d entries)" % len(names))


if __name__ == "__main__":
	verify(package())
