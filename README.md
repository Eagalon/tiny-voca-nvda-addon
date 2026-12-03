# tiny-voca NVDA add-on

An NVDA speech synthesizer add-on around [tiny-voca](https://huggingface.co/n4ze3m/tiny-voca),
a 4.5M-parameter, two-voice English TTS model. It uses the model's official
fp32 ONNX graph (opset 17) and the model's own dizione phonemizer, both running
locally on the CPU.

- Author: eagalon
- Contact: eagalonvoidkeeper@gmail.com
- Download: see the [releases](https://github.com/Eagalon/tiny-voca-nvda-addon/releases)

## Build

The build host needs CPython 3.13 on Windows x64, matching NVDA 2026.x.

```powershell
py -3.13 tools/fetch_model.py      # ONNX graph, config and phonemizer data
py -3.13 tools/fetch_dizione.py    # vendored dizione source
py -3.13 tools/fetch_libs.py       # numpy + onnxruntime cp313/win_amd64
py -3.13 tools/make_manifest.py    # render addon/manifest.ini
py -3.13 tools/package.py          # build dist/tinyVocaTts-1.0.0.nvda-addon
```

The model and runtime payloads are gitignored; the fetch scripts reproduce
them from the upstream repositories. `fetch_model.py` verifies the published
SHA256 of `model.onnx`.

## Validate

```powershell
py -3.13 tools/validate.py         # static AST undefined-name check
py -3.13 tools/stub_harness.py     # drive the real driver against a stubbed NVDA
py -3.13 tools/package.py          # package structure assertions
```

`stub_harness.py` exercises voice switching, indexes, empty text, break pauses,
cancellation, character mode and `terminate()` through the real code paths. It
does not need a live NVDA.

## Layout

```
addon/
  manifest.ini                     rendered from buildVars.py
  doc/en/readme.md, readme.html
  synthDrivers/tinyVocaTts/
    __init__.py                    SynthDriver: queue, worker, chunking
    engine.py                      ONNX session and audio shaping
    g2p.py                         dizione wrapper
    catalog.py                     voices
    text.py                        sentence splitting and end-of-text handling
    dizione/                       vendored dizione (Apache-2.0)
    model/                         model.onnx, config.json, phonemizer data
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
```


## Design notes

- The model's ONNX graph takes `tokens`, `stress`, `voice`, `speed`,
  `pitch_shift` and `pitch_range`, and returns `audio` plus `durations`.
- Vocab ids include `<bos>` and `<eos>`; `voice` is 0 for F2 and 1 for M2.
- NVDA's rate midpoint maps to the model's natural speed of 1.0; pitch maps to
  `pitch_shift` at about 0.058 log-F0 per semitone.
- The model plans a pause of roughly 20 to 32 frames (about 220 to 350 ms) at
  the start of every utterance. It is trimmed from every chunk together with
  residual low-amplitude silence, then both ends get a 5 ms fade.
- `libs/` is inserted on `sys.path` only while the modules are imported and is
  removed afterwards. Nothing is evicted from `sys.modules`.

## Not verified

- Loading inside a live NVDA session.
- Audio quality by ear over a long reading session.
- Coexistence with other synthesizer add-ons.

Install the built `.nvda-addon` and restart NVDA to test it.

## Licensing

The add-on's own code is GPL-2.0-or-later; see `COPYING.txt`. The model,
dizione, numpy and onnxruntime keep their own licenses; see
`THIRD_PARTY_NOTICES.md`.
