# -*- coding: utf-8 -*-
"""Export the tiny-voca-persian checkpoint to ONNX (maintainer tool).

This is not part of the add-on build; it is the script that produced the
Persian graph attached to the GitHub release. It needs:

- the tiny-voca-persian source package on PYTHONPATH (``code/`` from
  https://huggingface.co/oddadmix/tiny-voca-persian),
- ``frontends/persian/export.py`` copied over the package's
  ``tiny_voca/export.py`` (it adds the ``voicing_gate`` path),
- ``torch``, ``onnx`` and ``tiny-voca-persian.pt``.

    set TINY_VOCA_FRONTEND=fa
    set PYTHONPATH=...\code
    py -3.14 tools/export_fa.py --checkpoint tiny-voca-persian.pt --output model.onnx

The exporter writes ``model.onnx`` and ``model.json`` beside it.
"""

import argparse
import json
import os
from pathlib import Path

os.environ["TINY_VOCA_FRONTEND"] = "fa"

from tiny_voca.export import export, metadata  # noqa: E402
from tiny_voca.infer import load_model  # noqa: E402


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--checkpoint", type=Path, required=True)
	parser.add_argument("--output", type=Path, required=True)
	parser.add_argument("--opset", type=int, default=17)
	args = parser.parse_args()

	model = load_model(args.checkpoint, "cpu", check_frontend=True)
	args.output.parent.mkdir(parents=True, exist_ok=True)
	export(model, args.output, False, args.opset)
	args.output.with_suffix(".json").write_text(
		json.dumps(metadata(model, args.checkpoint), ensure_ascii=False, indent=1) + "\n",
		encoding="utf-8",
	)
	print("wrote %s (%.1f MB)" % (args.output, args.output.stat().st_size / 1e6))


if __name__ == "__main__":
	main()
