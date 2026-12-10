# -*- coding: utf-8 -*-
"""Static checks over the shipped sources.

Run from the repository root:

    py -3.13 tools/validate.py

Compiles every driver and global-plugin module and reports names that are used
but never bound in that module. It is not order-sensitive and cannot catch
attribute typos.
"""

import ast
import builtins
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVER_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts")
GLOBAL_DIR = os.path.join(ROOT, "addon", "globalPlugins", "tinyVocaTts")

NVDA = {
	"_", "nvwave", "synthDriverHandler", "logHandler", "addonHandler", "config",
	"globalVars", "autoSettingsUtils", "speech", "gui", "ui", "wx",
	"globalPluginHandler",
}


def sources():
	paths = []
	for directory in (DRIVER_DIR, GLOBAL_DIR):
		paths.extend(
			os.path.join(directory, name)
			for name in os.listdir(directory)
			if name.endswith(".py")
		)
	return sorted(paths)


def check(path):
	source = open(path, encoding="utf-8").read()
	tree = ast.parse(source, filename=path)
	compile(source, path, "exec")
	defined = set(dir(builtins)) | NVDA | {"__file__", "__name__"}
	for node in ast.walk(tree):
		if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
			defined.add(node.name)
		elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
			defined.add(node.id)
		elif isinstance(node, ast.arg):
			defined.add(node.arg)
		elif isinstance(node, ast.ExceptHandler) and node.name:
			defined.add(node.name)
		elif isinstance(node, (ast.Import, ast.ImportFrom)):
			for alias in node.names:
				defined.add((alias.asname or alias.name).split(".")[0])
	used = {
		node.id for node in ast.walk(tree)
		if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
	}
	return sorted(used - defined)


def checkCatalog():
	path = os.path.join(DRIVER_DIR, "models.json")
	with open(path, encoding="utf-8") as handle:
		catalog = json.load(handle)
	models = catalog["models"]
	assert catalog["default"] in {model["id"] for model in models}, catalog["default"]
	for model in models:
		assert model.get("voices"), model["id"]
		if model.get("bundled"):
			continue
		assert model.get("repo"), model["id"]
		for entry in model.get("files") or []:
			assert entry.get("path") and entry.get("name"), (model["id"], entry)
			assert int(entry["size"]) > 0, (model["id"], entry)
			assert len(entry["sha256"]) == 64, (model["id"], entry)
	print("models.json          clean (%d packs)" % len(models))


def main():
	failures = 0
	for path in sources():
		missing = check(path)
		status = "clean" if not missing else "MISSING %s" % missing
		print("%-28s %s" % (os.path.relpath(path, ROOT), status))
		if missing:
			failures += 1

	banned = ("torch", "spacy", "transformers", "tensorflow")
	for path in sources():
		text = open(path, encoding="utf-8").read()
		for name in banned:
			if ("import " + name) in text:
				print("BANNED import %s in %s" % (name, path))
				failures += 1

	try:
		checkCatalog()
	except Exception as error:
		print("models.json          INVALID: %s" % error)
		failures += 1

	for relative in ("addon/manifest.ini", "addon/doc/en/readme.html", "addon/doc/en/readme.md"):
		if not os.path.isfile(os.path.join(ROOT, relative)):
			print("MISSING %s" % relative)
			failures += 1

	if failures:
		print("\n%d problem(s)" % failures)
		return 1
	print("\nstatic checks clean")
	return 0


if __name__ == "__main__":
	sys.exit(main())
