# Third-party notices

This add-on ships some components and can download model packs at the user's
request. Build-only tools are listed last.

## Shipped in the add-on

| Component | Version | License | Source |
|---|---|---|---|
| tiny-voca model (`model/model.onnx`, `model/config.json`) | 0.2.0 | Apache-2.0 | https://huggingface.co/n4ze3m/tiny-voca |
| dizione (`dizione/`) | 0.1.0 (front-end version 4) | Apache-2.0 | https://github.com/n4ze3m/dizione |
| dizione built data (`model/phonemizer/`) | config fingerprint `c729f235e10daa1a08ce7711169c1cb93fb552b3c24eecb16527513d7b69d4da` | see the LICENSE files in that directory | https://huggingface.co/n4ze3m/tiny-voca |
| numpy | 2.5.5 | BSD-3-Clause | https://numpy.org |
| onnxruntime | 1.32.0 | MIT | https://onnxruntime.ai |
| eSpeak NG (`libs/espeakng_loader/`) | 0.2.4 loader | GPL-3.0 | https://github.com/espeak-ng/espeak-ng |
| jieba | 0.42.1 | MIT | https://github.com/fxsjy/jieba |
| pypinyin | 0.55.0 | MIT | https://github.com/mozillazg/python-pinyin |
| cn2an | 0.5.24 | MIT | https://github.com/AterCatt/cn2an |
| proces | 0.1.7 | MIT | https://pypi.org/project/proces/ |
| indic-numtowords (`libs/indic_numtowords/`) | 1.1.0 | MIT | https://github.com/AI4Bharat/indic-numtowords |

The model's phonemizer data is derived from the CMU Pronouncing Dictionary and
from homograph data. Their license texts ship as
`model/phonemizer/LICENSE.cmudict` and
`model/phonemizer/LICENSE.homograph-data`.

The dizione license text ships as `dizione/LICENSE`. numpy's and onnxruntime's
license texts ship as `libs/numpy-LICENSE.txt`, `libs/onnxruntime-LICENSE.txt`
and `libs/onnxruntime-ThirdPartyNotices.txt`. eSpeak NG's text ships as
`libs/espeakng-COPYING.txt`; the pure-Python dependencies' license files are
copied next to them in `libs/` when their wheels provide one, including
`libs/indic-numtowords-LICENSE.txt`.

## Downloaded at runtime

These packs are not part of the `.nvda-addon`. The add-on downloads them only
when the user presses Download in its settings, and each pack's own license
files are included in the download.

| Component | Parameters | License | Source |
|---|---:|---|---|
| tiny-voca English | 4.54M | Apache-2.0 | https://huggingface.co/oddadmix/tiny-voca-english |
| micro-voca English | 2.29M | Apache-2.0 | https://huggingface.co/oddadmix/micro-voca-english |
| tiny-voca pt-BR | 4.5M | Apache-2.0 (code), CC-BY-4.0 (lexicon) | https://huggingface.co/semfence/tiny-voca-ptbr |
| dizione-ptbr | - | Apache-2.0; lexicon CC-BY-4.0 | https://github.com/SemFence/dizione-ptbr |
| tiny-voca Türkçe | 4.53M | Apache-2.0 | https://huggingface.co/oddadmix/tiny-voca-turkish |
| tiny-voca العربية | 4.5M | Apache-2.0 | https://huggingface.co/oddadmix/tiny-voca-arabic-v2.1 |
| CATT (Arabic diacritizer) | - | Apache-2.0 | https://github.com/abjadai/catt |
| tiny-voca 中文 | 4.5M | Apache-2.0 | https://huggingface.co/songLucasXXX/tiny-voca-zh |
| tiny-voca Tiếng Việt | 4.77M | Apache-2.0 | https://huggingface.co/datmt24/tiny-voca-vi |
| Vietnamese G2P and English lexicon | - | Apache-2.0; lexicon derived from CMUdict (BSD-style) | https://github.com/datmt/tiny-voca-vi |
| tiny-voca فارسی | 4.6M | Apache-2.0 | https://huggingface.co/oddadmix/tiny-voca-persian |
| tiny-voca Indic 30M | 29.5M | Apache-2.0 | https://huggingface.co/RL10x/tiny-voca-indic-30m |
| `tts_m14.exe` (native C++/GGUF engine) | - | Apache-2.0; statically links ggml and cpp-httplib (MIT) | https://huggingface.co/RL10x/tiny-voca-indic-30m |
| Indic normalizer (`indic_text`) | - | Apache-2.0 | https://huggingface.co/RL10x/tiny-voca-indic-30m |

Every downloaded file is pinned by size and SHA256 in
`addon/synthDrivers/tinyVocaTts/models.json`.

The Chinese ONNX graph is an export of the original checkpoint, produced with
the model's own exporter and the `zh` front end; see `tools/export_zh.py`.

The Persian ONNX graph is an export of the original checkpoint with the
`voicing_gate` path added to the model's exporter; see
`frontends/persian/export.py` and `tools/export_fa.py`. The Persian pack uses the
bundled eSpeak NG Persian voice for phonemes; the upstream ByT5 G2P
(`mehdi-hf/persian-g2p-tiny`) is not downloaded or shipped.

The Indic 30M pack runs the model's native `tts_m14.exe` (built from the
repository's `cpp/` with `tools/build_indic.py`) against
`tts_indic_30m_q8_0.gguf`. The engine embeds ggml v0.29.0 and cpp-httplib, both
MIT; its `NOTICE` file is included in the pack. Numbers and dates are expanded
by the downloaded `indic_text` normalizer, which uses `indic-numtowords` (MIT,
shipped in the add-on's `libs/`).

## Build tools only

These are not included in the add-on:

- Python 3.13 (https://www.python.org).
- pip, used by `tools/fetch_libs.py` to download the wheels.
- torch and onnx, used only by `tools/export_zh.py` and `tools/export_fa.py`.
- Visual Studio 2022 C++ tools, CMake and Ninja, used only by `tools/build_indic.py`.
- ggml v0.29.0, fetched by CMake while building the Indic engine.

## This add-on

The add-on's own Python code is licensed under the GNU General Public License,
version 2 or later. See `COPYING.txt`.
