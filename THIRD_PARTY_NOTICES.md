# Third-party notices

This add-on bundles the following components. The first section covers the
parts that ship inside the `.nvda-addon`; the second covers build tools only.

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

## Build tools only

These are not included in the add-on:

- Python 3.13 (https://www.python.org).
- pip, used by `tools/fetch_libs.py` to download the wheels.

## This add-on

The add-on's own Python code is licensed under the GNU General Public License,
version 2 or later. See `COPYING.txt`.
