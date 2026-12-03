# -*- coding: utf-8 -*-
"""Vendor dizione, the model's English front end, next to the driver.

Run from the repository root:

    py -3.13 tools/fetch_dizione.py [--force]

dizione is Apache-2.0 and pure Python; its only runtime dependency is numpy.
The copy is unmodified and keeps its package name so its relative imports keep
working. The built phonemizer data it reads is fetched by tools/fetch_model.py.
"""

import argparse
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIZIONE_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts", "dizione")
BASE = "https://raw.githubusercontent.com/n4ze3m/dizione/main/"

FILES = [
	"src/dizione/__init__.py",
	"src/dizione/__main__.py",
	"src/dizione/align.py",
	"src/dizione/convert.py",
	"src/dizione/engine.py",
	"src/dizione/g2p.py",
	"src/dizione/homographs.py",
	"src/dizione/morphology.py",
	"src/dizione/normalize.py",
	"src/dizione/sentence.py",
	"src/dizione/symbols.py",
	"src/dizione/tables.py",
	"src/dizione/data/abbreviations.txt",
	"src/dizione/data/chat.txt",
	"src/dizione/data/endings.txt",
	"src/dizione/data/exceptions.txt",
	"src/dizione/data/function_words.txt",
	"src/dizione/data/homograph_fixes.txt",
	"src/dizione/data/homograph_rules.txt",
	"src/dizione/data/letters.txt",
	"src/dizione/data/phrases.txt",
	"src/dizione/data/units.txt",
	"LICENSE",
]


def fetch(remote, force):
	relative = remote[len("src/dizione/"):] if remote.startswith("src/dizione/") else remote
	path = os.path.join(DIZIONE_DIR, relative.replace("/", os.sep))
	if not force and os.path.isfile(path):
		print("skip   %s" % relative)
		return
	os.makedirs(os.path.dirname(path), exist_ok=True)
	print("fetch  %s" % relative)
	request = urllib.request.Request(BASE + remote, headers={"User-Agent": "tiny-voca-nvda-addon"})
	with urllib.request.urlopen(request, timeout=120) as response, open(path, "wb") as handle:
		handle.write(response.read())


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--force", action="store_true", help="re-download every file")
	args = parser.parse_args()
	for remote in FILES:
		fetch(remote, args.force)
	print("dizione ready in %s" % os.path.relpath(DIZIONE_DIR, ROOT))


if __name__ == "__main__":
	main()
