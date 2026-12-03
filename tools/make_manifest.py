# -*- coding: utf-8 -*-
"""Render addon/manifest.ini from buildVars.py and manifest.ini.tpl.

Run from the repository root:

    py -3.13 tools/make_manifest.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from buildVars import addon_info  # noqa: E402


def render():
	with open(os.path.join(ROOT, "manifest.ini.tpl"), encoding="utf-8") as handle:
		template = handle.read()
	text = template.format(**addon_info)
	path = os.path.join(ROOT, "addon", "manifest.ini")
	with open(path, "w", encoding="utf-8", newline="\n") as handle:
		handle.write(text)
	print("wrote %s" % os.path.relpath(path, ROOT))
	return path


def validate(path):
	try:
		import configobj
	except ImportError:
		configobj = None

	if configobj is not None:
		config = configobj.ConfigObj(path, encoding="utf-8")
		assert config["name"] == addon_info["addon_name"], config["name"]
		assert config["updateChannel"] == "None", config["updateChannel"]
		print("manifest validated with configobj")
		return

	# configparser would require a [section] header, which manifests do not
	# have, so fall back to checking the fields we depend on directly.
	values = {}
	with open(path, encoding="utf-8") as handle:
		for line in handle:
			if "=" in line and not line.lstrip().startswith("#"):
				key, value = line.split("=", 1)
				values[key.strip()] = value.strip().strip('"')
	assert values["name"] == addon_info["addon_name"], values.get("name")
	assert values["updateChannel"] == "None", values.get("updateChannel")
	assert values["docFileName"] == "readme.html"
	print("manifest checked (configobj not installed)")


if __name__ == "__main__":
	validate(render())
