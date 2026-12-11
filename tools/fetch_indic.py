# -*- coding: utf-8 -*-
"""Fetch the tiny-voca-indic-30m C++ source, q8 GGUF, licenses and normalizer.

This is a maintainer tool, not part of the add-on build:

    py -3.13 tools/fetch_indic.py

The source is pinned to the repository commit the release was built from.
"""

import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, ".payload", "indic")
BASE = "https://huggingface.co/RL10x/tiny-voca-indic-30m/resolve/main/"
TREE = "https://huggingface.co/api/models/RL10x/tiny-voca-indic-30m/tree/main?recursive=true"


def get(url, timeout=300):
	request = urllib.request.Request(url, headers={"User-Agent": "tiny-voca-nvda-addon"})
	with urllib.request.urlopen(request, timeout=timeout) as response:
		return response.read()


def save(url, local):
	target = os.path.join(OUT, local.replace("/", os.sep))
	os.makedirs(os.path.dirname(target), exist_ok=True)
	if os.path.isfile(target) and os.path.getsize(target) > 0:
		print("  have %10d %s" % (os.path.getsize(target), local))
		return
	data = get(url)
	with open(target, "wb") as handle:
		handle.write(data)
	print("  got  %10d %s" % (len(data), local))


items = json.loads(get(TREE))
for item in items:
	path = item["path"]
	if path.startswith("cpp/") and item["type"] == "file":
		save(BASE + path, path)
	elif path in (
		"models/config.json",
		"models/tts_indic_30m_q8_0.gguf",
		"LICENSE",
		"NOTICE",
		"tiny_voca/infer.py",
		"indic_text/__init__.py",
		"indic_text/normalize_hi.py",
		"indic_text/normalize_indic.py",
		"indic_text/text_norm.py",
		"indic_text/respell_hi.tsv",
		"requirements.txt",
	):
		local = "model.gguf" if path == "models/tts_indic_30m_q8_0.gguf" else path
		save(BASE + path, local)
print("Indic sources ready in", os.path.relpath(OUT, ROOT))
