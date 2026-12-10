# -*- coding: utf-8 -*-
# Update check for the tiny-voca add-on.
#
# Uses the public GitHub releases API. The panel runs latestRelease() on a
# background thread; nothing here touches wx.
#
# This file is covered by the GNU General Public License.

import json
import urllib.request

API = "https://api.github.com/repos/Eagalon/tiny-voca-nvda-addon/releases/latest"
_USER_AGENT = "tiny-voca-nvda-addon"


def currentVersion():
	try:
		import addonHandler
		return addonHandler.getCodeAddon().manifest["version"]
	except Exception:
		return "0.0.0"


def versionTuple(text):
	parts = []
	for piece in str(text).strip().lstrip("vV").split("."):
		digits = "".join(char for char in piece if char.isdigit())
		parts.append(int(digits) if digits else 0)
	while len(parts) < 3:
		parts.append(0)
	return tuple(parts[:3])


def isNewer(latest, current):
	return versionTuple(latest) > versionTuple(current)


def latestRelease():
	request = urllib.request.Request(
		API,
		headers={"User-Agent": _USER_AGENT, "Accept": "application/vnd.github+json"},
	)
	with urllib.request.urlopen(request, timeout=20) as response:
		data = json.load(response)
	return {
		"tag": data.get("tag_name", ""),
		"name": data.get("name", ""),
		"url": data.get("html_url", ""),
	}
