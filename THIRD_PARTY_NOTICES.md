# Third-party notices

This add-on ships some components and can download two more model packs at the
user's request. Build-only tools are listed last.

## Shipped in the add-on

| Component | Version | License | Source |
|---|---|---|---|
| tiny-voca model (`model/model.onnx`, `model/config.json`) | 0.2.0 | Apache-2.0 | https://huggingface.co/n4ze3m/tiny-voca |
| dizione (`dizione/`) | 0.1.0 (front-end version 4) | Apache-2.0 | https://github.com/n4ze3m/dizione |
| dizione built data (`model/phonemizer/`) | config fingerprint `c729f235e10daa1a08ce7711169c1cb93fb552b3c24eecb16527513d7b69d4da` | see the LICENSE files in that directory | https://huggingface.co/n4ze3m/tiny-voca |
| numpy | 2.5.5 | BSD-3-Clause | https://numpy.org |
| onnxruntime | 1.32.0 | MIT | https://onnxruntime.ai |

The model's phonemizer data is derived from the CMU Pronouncing Dictionary and
from homograph data. Their license texts ship as
`model/phonemizer/LICENSE.cmudict` and
`model/phonemizer/LICENSE.homograph-data`.

The dizione license text ships as `dizione/LICENSE`. numpy's and
onnxruntime's license texts ship as `libs/numpy-LICENSE.txt`,
`libs/onnxruntime-LICENSE.txt` and `libs/onnxruntime-ThirdPartyNotices.txt`.

## Downloaded at runtime

These packs are not part of the `.nvda-addon`. The add-on downloads them only
when the user presses Download in its settings, and each pack's own `LICENSE`
file is included in the download.

| Component | Parameters | License | Source |
|---|---:|---|---|
| tiny-voca English | 4.54M | Apache-2.0 | https://huggingface.co/oddadmix/tiny-voca-english |
| micro-voca English | 2.29M | Apache-2.0 | https://huggingface.co/oddadmix/micro-voca-english |

Every downloaded file is pinned by size and SHA256 in
`addon/synthDrivers/tinyVocaTts/models.json`.

## Build tools only

These are not included in the add-on:

- Python 3.13 (https://www.python.org).
- pip, used by `tools/fetch_libs.py` to download the wheels.

## This add-on

The add-on's own Python code is licensed under the GNU General Public License,
version 2 or later. See `COPYING.txt`.
