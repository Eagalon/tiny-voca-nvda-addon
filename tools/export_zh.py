# -*- coding: utf-8 -*-
"""Export the tiny-voca-zh checkpoint to ONNX (maintainer tool).

This is not part of the add-on build; it is the script that produced the
Chinese graph attached to the GitHub release. It needs:

- the tiny-voca-zh source package on PYTHONPATH (``src/`` from
  https://huggingface.co/songLucasXXX/tiny-voca-zh),
- ``torch``, ``onnx``, ``cn2an``, ``jieba`` and ``pypinyin``,
- ``tiny-voca-zh.pt`` from the same model repository.

    set TINY_VOCA_FRONTEND=zh
    set PYTHONPATH=...\src;...\deps
    py -3.14 tools/export_zh.py --checkpoint tiny-voca-zh.pt --output model.onnx

The exporter writes ``model.onnx`` and, beside it, ``model.json`` with the
voice and symbol metadata the add-on needs.
"""

import argparse
import json
import os
from pathlib import Path

os.environ["TINY_VOCA_FRONTEND"] = "zh"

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
