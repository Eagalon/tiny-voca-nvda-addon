# -*- coding: utf-8 -*-
"""Download the tiny-voca ONNX model and its phonemizer data.

Run from the repository root:

    py -3.13 tools/fetch_model.py [--force]

The payload is written under addon/synthDrivers/tinyVocaTts/model/. It is
gitignored because it is large and reproducible from the model repository.
"""

import argparse
import hashlib
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts", "model")
BASE = "https://huggingface.co/n4ze3m/tiny-voca/resolve/main/"

# remote path -> (local path, size)
FILES = {
	"config.json": ("config.json", 2129),
	"onnx/model.onnx": ("model.onnx", 21386372),
	"phonemizer/align.json": ("phonemizer/align.json", 29729),
	"phonemizer/g2p.json": ("phonemizer/g2p.json", 834),
	"phonemizer/g2p.npz": ("phonemizer/g2p.npz", 1840104),
	"phonemizer/homographs.json": ("phonemizer/homographs.json", 51956),
	"phonemizer/lexicon.json": ("phonemizer/lexicon.json", 245),
	"phonemizer/lexicon.tsv": ("phonemizer/lexicon.tsv", 3454357),
	"phonemizer/sources.json": ("phonemizer/sources.json", 213),
	"phonemizer/LICENSE.cmudict": ("phonemizer/LICENSE.cmudict", 1754),
	"phonemizer/LICENSE.homograph-data": ("phonemizer/LICENSE.homograph-data", 11358),
	"LICENSE": ("LICENSE", 11358),
}

MODEL_SHA256 = "fe6d918791a15b82e37465981d7f27a070e46b46635e5a3482fc8dff87a1ae46"


def digest(path):
	value = hashlib.sha256()
	with open(path, "rb") as handle:
		for block in iter(lambda: handle.read(1 << 20), b""):
			value.update(block)
	return value.hexdigest()


def fetch(remote, local, size, force):
	path = os.path.join(MODEL_DIR, local)
	if not force and os.path.isfile(path) and os.path.getsize(path) == size:
		print("skip   %s" % local)
		return
	os.makedirs(os.path.dirname(path), exist_ok=True)
	print("fetch  %s (%.1f MB)" % (local, size / 1048576.0))
	request = urllib.request.Request(BASE + remote, headers={"User-Agent": "tiny-voca-nvda-addon"})
	with urllib.request.urlopen(request, timeout=180) as response, open(path, "wb") as handle:
		while True:
			block = response.read(1 << 20)
			if not block:
				break
			handle.write(block)
	actual = os.path.getsize(path)
	if actual != size:
		raise RuntimeError("%s: expected %d bytes, got %d" % (local, size, actual))


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--force", action="store_true", help="re-download even when the size already matches")
	args = parser.parse_args()
	for remote, (local, size) in FILES.items():
		fetch(remote, local, size, args.force)
	model = os.path.join(MODEL_DIR, "model.onnx")
	actual = digest(model)
	if actual != MODEL_SHA256:
		raise SystemExit("model.onnx SHA256 mismatch: %s" % actual)
	print("model.onnx SHA256 verified")
	print("payload ready in %s" % os.path.relpath(MODEL_DIR, ROOT))


if __name__ == "__main__":
	main()
