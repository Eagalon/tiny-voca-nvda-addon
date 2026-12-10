# -*- coding: utf-8 -*-
"""Test the update-check helpers, and optionally query the live release.

Run from the repository root:

    py -3.13 tools/test_updates.py
    py -3.13 tools/test_updates.py --online
"""

import argparse
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPDATES = os.path.join(ROOT, "addon", "globalPlugins", "tinyVocaTts", "updates.py")


def load():
	spec = importlib.util.spec_from_file_location("tinyVocaUpdates", UPDATES)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--online", action="store_true", help="also query the GitHub releases API")
	args = parser.parse_args()

	updates = load()
	cases = [
		("1.2.0", "1.1.0", True),
		("v1.2.0", "1.2.0", False),
		("1.2.1", "1.2.0", True),
		("1.10.0", "1.9.9", True),
		("2.0", "1.99.99", True),
		("0.9.9", "1.0.0", False),
	]
	failures = 0
	for latest, current, expected in cases:
		actual = updates.isNewer(latest, current)
		status = "OK" if actual == expected else "FAIL"
		print("%-10s vs %-10s -> %-5s %s" % (latest, current, actual, status))
		if actual != expected:
			failures += 1

	if args.online:
		try:
			info = updates.latestRelease()
			print("latest release:", info["tag"], info["url"])
		except Exception as error:
			print("online check failed:", error)
			failures += 1

	if failures:
		print("\n%d problem(s)" % failures)
		return 1
	print("\nupdate checks passed")
	return 0


if __name__ == "__main__":
	sys.exit(main())
