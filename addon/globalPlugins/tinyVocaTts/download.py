# -*- coding: utf-8 -*-
# Download and install model packs into NVDA's user configuration directory.
#
# Every file is pinned by size and SHA256 in models.json. Downloads go to a
# .part file and are moved into place only after both checks pass, so a
# truncated or tampered file can never be loaded as a model.
#
# This file is covered by the GNU General Public License.

import hashlib
import os
import shutil
import urllib.request

BASE = "https://huggingface.co/%s/resolve/main/%s"


class DownloadCancelled(Exception):
	pass


def sha256(path):
	value = hashlib.sha256()
	with open(path, "rb") as handle:
		for block in iter(lambda: handle.read(1 << 20), b""):
			value.update(block)
	return value.hexdigest()


def _url(pack, entry):
	if entry.get("url"):
		return entry["url"]
	return BASE % (pack["repo"], entry["path"])


def _removePartials(directory):
	try:
		names = os.listdir(directory)
	except OSError:
		return
	for name in names:
		if name.endswith(".part"):
			try:
				os.remove(os.path.join(directory, name))
			except OSError:
				pass


def download(pack, destination, progress=None, cancel=None):
	"""Download one pack into ``destination`` and verify every file.

	``progress(done, total)`` is called with byte counts. ``cancel`` is a
	``threading.Event``; setting it aborts the download and removes partial
	files. Raises on error.
	"""
	os.makedirs(destination, exist_ok=True)
	files = pack["files"]
	total = sum(entry["size"] for entry in files)
	done = 0
	try:
		for entry in files:
			if cancel is not None and cancel.is_set():
				raise DownloadCancelled()
			path = os.path.join(destination, entry["name"])
			os.makedirs(os.path.dirname(path), exist_ok=True)
			if os.path.isfile(path) and os.path.getsize(path) == entry["size"]:
				if sha256(path) == entry["sha256"]:
					done += entry["size"]
					if progress:
						progress(min(done, total), total)
					continue
			temporary = path + ".part"
			request = urllib.request.Request(
				_url(pack, entry), headers={"User-Agent": "tiny-voca-nvda-addon"}
			)
			with urllib.request.urlopen(request, timeout=60) as response, open(temporary, "wb") as handle:
				while True:
					if cancel is not None and cancel.is_set():
						raise DownloadCancelled()
					block = response.read(1 << 20)
					if not block:
						break
					handle.write(block)
					done += len(block)
					if progress:
						progress(min(done, total), total)
			size = os.path.getsize(temporary)
			if size != entry["size"]:
				raise ValueError(
					"%s: expected %d bytes, got %d" % (entry["name"], entry["size"], size)
				)
			if sha256(temporary) != entry["sha256"]:
				raise ValueError("%s: checksum mismatch" % (entry["name"],))
			os.replace(temporary, path)
			if progress:
				progress(min(done, total), total)
	except Exception:
		_removePartials(destination)
		raise
	frontend = pack.get("frontend") or {}
	if frontend.get("type", "dizione") != "dizione":
		init = os.path.join(destination, "frontend", "__init__.py")
		if not os.path.isfile(init):
			os.makedirs(os.path.dirname(init), exist_ok=True)
			open(init, "w", encoding="utf-8").close()
	return destination


def remove(pack, destination):
	"""Delete an installed pack's directory."""
	shutil.rmtree(destination, ignore_errors=True)
