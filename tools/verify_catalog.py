# -*- coding: utf-8 -*-
"""Verify the model catalog against the cached payloads, and test downloads.

Run from the repository root:

    py -3.13 tools/verify_catalog.py
    py -3.13 tools/verify_catalog.py --download micro-voca-english

The cached files are the ones tools/prepare_english.py downloaded into
.payload/models/<id>/onnx/. The download test writes to a temporary directory
and never touches the real NVDA configuration.
"""

import argparse
import importlib.util
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVER_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts")
PLUGIN_DIR = os.path.join(ROOT, "addon", "globalPlugins", "tinyVocaTts")
CACHE = os.path.join(ROOT, ".payload", "models")
PACKS = os.path.join(ROOT, ".payload", "packs")


def load(name, path):
	spec = importlib.util.spec_from_file_location(name, path)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--download", metavar="MODEL_ID", help="download this pack to a temporary directory")
	args = parser.parse_args()

	registry = load("tinyVocaTts_registry", os.path.join(DRIVER_DIR, "registry.py"))
	download = load("tinyVocaTts_download", os.path.join(PLUGIN_DIR, "download.py"))

	failures = 0
	for pack in registry.models():
		if pack.get("bundled"):
			continue
		print("%s (%s)" % (pack["name"], pack["id"]))
		for entry in pack["files"]:
			path = os.path.join(PACKS, pack["id"], entry["name"].replace("/", os.sep))
			if not os.path.isfile(path):
				path = os.path.join(CACHE, pack["id"], entry["path"].replace("/", os.sep))
			if not os.path.isfile(path):
				print("  %-18s not cached" % entry["name"])
				continue
			size = os.path.getsize(path)
			checksum = download.sha256(path)
			ok = size == entry["size"] and checksum == entry["sha256"]
			print("  %-18s %s" % (entry["name"], "OK" if ok else "MISMATCH"))
			if not ok:
				failures += 1

	if args.download:
		pack = registry.find(args.download)
		if pack is None or pack.get("bundled"):
			raise SystemExit("unknown downloadable model: %s" % args.download)
		target = tempfile.mkdtemp(prefix="tinyvoca-catalog-")
		print("\ndownloading %s to %s" % (pack["name"], target))
		download.download(pack, target)
		for entry in pack["files"]:
			path = os.path.join(target, entry["name"])
			ok = os.path.isfile(path) and download.sha256(path) == entry["sha256"]
			print("  %-18s %s" % (entry["name"], "OK" if ok else "MISSING"))
			if not ok:
				failures += 1

	if failures:
		print("\n%d problem(s)" % failures)
		return 1
	print("\ncatalog checks passed")
	return 0


if __name__ == "__main__":
	sys.exit(main())
