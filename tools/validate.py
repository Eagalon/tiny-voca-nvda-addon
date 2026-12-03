# -*- coding: utf-8 -*-
"""Static checks over the shipped driver sources.

Run from the repository root:

    py -3.13 tools/validate.py

Compiles every driver module and reports names that are used but never bound
in that module. It is not order-sensitive and cannot catch attribute typos.
"""

import ast
import builtins
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVER_DIR = os.path.join(ROOT, "addon", "synthDrivers", "tinyVocaTts")

NVDA = {
	"nvwave", "synthDriverHandler", "logHandler", "addonHandler", "config",
	"globalVars", "autoSettingsUtils", "speech", "gui", "ui", "wx",
}


def sources():
	return sorted(
		os.path.join(DRIVER_DIR, name)
		for name in os.listdir(DRIVER_DIR)
		if name.endswith(".py")
	)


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
	missing = sorted(used - defined)
	return missing


def main():
	failures = 0
	for path in sources():
		missing = check(path)
		status = "clean" if not missing else "MISSING %s" % missing
		print("%-18s %s" % (os.path.basename(path), status))
		if missing:
			failures += 1

	banned = ("torch", "spacy", "transformers", "tensorflow")
	for path in sources():
		text = open(path, encoding="utf-8").read()
		for name in banned:
			if ("import " + name) in text:
				print("BANNED import %s in %s" % (name, path))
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
