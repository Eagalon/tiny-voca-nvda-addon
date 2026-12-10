# tiny-voca NVDA add-on

An NVDA speech synthesizer add-on around the [tiny-voca](https://huggingface.co/n4ze3m/tiny-voca)
family of small English text-to-speech models. It uses each model's official
fp32 ONNX graph (opset 17) and the models' own dizione phonemizer, all running
locally on the CPU.

- Author: eagalon
- Contact: eagalonvoidkeeper@gmail.com
- Download: see the [releases](https://github.com/Eagalon/tiny-voca-nvda-addon/releases)

## Models

The add-on bundles **tiny-voca** (two voices, F2 and M2). Two eight-voice
English packs can be downloaded from the add-on's settings panel:

| Pack | Parameters | ONNX size | Voices |
|---|---:|---:|---|
| tiny-voca (`n4ze3m/tiny-voca`) | 4.5M | 21.4 MB | F2, M2 |
| tiny-voca English (`oddadmix/tiny-voca-english`) | 4.54M | 21.4 MB | 8 |
| micro-voca English (`oddadmix/micro-voca-english`) | 2.29M | 12.4 MB | 8 |

Downloaded packs are stored in `%APPDATA%\nvda\tinyVocaTts\models`; every file
is pinned by size and SHA256 in `models.json`. All three packs share the same
76-symbol dizione inventory and frontend fingerprint, so one bundled dizione
copy and one numpy/onnxruntime runtime serve all of them.

Other tiny-voca variants (Arabic, Turkish, Portuguese, Chinese) use different
phoneme inventories and front ends and are intentionally not in the catalog.

## Build

The build host needs CPython 3.13 on Windows x64, matching NVDA 2026.x.

```powershell
py -3.13 tools/fetch_model.py      # ONNX graph, config and phonemizer data
py -3.13 tools/fetch_dizione.py    # vendored dizione source
py -3.13 tools/fetch_libs.py       # numpy + onnxruntime cp313/win_amd64
py -3.13 tools/make_manifest.py    # render addon/manifest.ini
py -3.13 tools/package.py          # build dist/tinyVocaTts-1.1.0.nvda-addon
```

The model and runtime payloads are gitignored; the fetch scripts reproduce
them from the upstream repositories. `fetch_model.py` verifies the published
SHA256 of `model.onnx`.

## Validate

```powershell
py -3.13 tools/validate.py                    # AST check + catalog schema
py -3.13 tools/stub_harness.py                # real driver, stubbed NVDA
py -3.13 tools/verify_reference.py            # vendor WAV parity
py -3.13 tools/verify_catalog.py              # catalog hashes
py -3.13 tools/verify_catalog.py --download micro-voca-english
py -3.13 tools/package.py                     # package structure assertions
```

`stub_harness.py` exercises voice switching, indexes, empty text, break pauses,
cancellation, character mode, `terminate()`, both eight-voice packs, lazy model
switching and the bundled fallback, all through the real code paths. It does
not need a live NVDA.

## Layout

```
addon/
  manifest.ini                     rendered from buildVars.py
  doc/en/readme.md, readme.html
  globalPlugins/tinyVocaTts/
    __init__.py                    settings panel: choose and download packs
    download.py                    pinned HTTPS download and SHA256 verify
  synthDrivers/tinyVocaTts/
    __init__.py                    SynthDriver: queue, worker, chunking
    engine.py                      ONNX session and audio shaping
    g2p.py                         dizione wrapper
    catalog.py                     voices, from the pack's own metadata
    registry.py                    model catalog, paths, installed detection
    models.json                    bundled and downloadable model packs
    text.py                        sentence splitting and end-of-text handling
    dizione/                       vendored dizione (Apache-2.0)
    model/                         bundled model.onnx, config.json, phonemizer
    libs/                          numpy, numpy.libs, onnxruntime
buildVars.py
manifest.ini.tpl
tools/
  fetch_model.py
  fetch_dizione.py
  fetch_libs.py
  make_manifest.py
  package.py
  validate.py
  stub_harness.py
  verify_reference.py
  verify_catalog.py
```

## Design notes

- Every pack's ONNX graph takes `tokens`, `stress`, `voice`, `speed`,
  `pitch_shift` and `pitch_range`, and returns `audio` plus `durations`.
- Vocab ids include `<bos>` and `<eos>`. `voice` is the index in the pack's
  `voices`/`speakers` list, in the model's own order.
- `registry.readMetadata` accepts both config shapes in the family: the
  n4ze3m nested `{"model": {...}}` form and the oddadmix flat form, falling
  back to the ONNX export's `model.json`.
- NVDA's rate midpoint maps to speed 1.0; pitch maps to `pitch_shift` at about
  0.058 log-F0 per semitone.
- The models plan a pause of roughly 20 to 32 frames (about 220 to 350 ms) at
  the start of every utterance. It is trimmed from every chunk together with
  residual low-amplitude silence, then both ends get a 5 ms fade.
- `libs/` is inserted on `sys.path` only while the modules are imported and is
  removed afterwards. Nothing is evicted from `sys.modules`.
- Changing the model in the settings panel writes the `tinyVocaTts.model`
  config key and reloads the synthesizer. The driver also re-checks the key
  on its worker, so a change applies even without the reload.

## Not verified

- Loading inside a live NVDA session.
- Downloading a model from the settings panel inside a live NVDA session.
- Audio quality by ear over a long reading session.
- Coexistence with other synthesizer add-ons.

Install the built `.nvda-addon` and restart NVDA to test it.

## Licensing

The add-on's own code is GPL-2.0-or-later; see `COPYING.txt`. The model packs,
dizione, numpy and onnxruntime keep their own licenses; see
`THIRD_PARTY_NOTICES.md`.
