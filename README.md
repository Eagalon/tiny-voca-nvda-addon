# tiny-voca NVDA add-on

An NVDA speech synthesizer add-on around the [tiny-voca](https://huggingface.co/n4ze3m/tiny-voca)
family of small text-to-speech models. It uses each model's official fp32 ONNX
graph (opset 17) and the model's own front end, all running locally on the CPU.

- Author: eagalon
- Contact: eagalonvoidkeeper@gmail.com
- Download: see the [releases](https://github.com/Eagalon/tiny-voca-nvda-addon/releases)

## Models and languages

The add-on bundles **tiny-voca** (English, two voices). More packs are
downloadable from the add-on's settings panel:

| Pack | Language | Parameters | Voices | Download |
|---|---|---:|---:|---:|
| tiny-voca (`n4ze3m/tiny-voca`) | English | 4.5M | F2, M2 | bundled |
| tiny-voca English (`oddadmix/tiny-voca-english`) | English | 4.54M | 8 | 20.4 MB |
| micro-voca English (`oddadmix/micro-voca-english`) | English | 2.29M | 8 | 11.8 MB |
| tiny-voca pt-BR (`semfence/tiny-voca-ptbr`) | Brazilian Portuguese | 4.5M | 2 | 21.4 MB |
| tiny-voca Türkçe (`oddadmix/tiny-voca-turkish`) | Turkish | 4.53M | 2 | 21.4 MB |
| tiny-voca العربية (`oddadmix/tiny-voca-arabic-v2.1`) | Modern Standard Arabic | 4.5M | 8 | 108.9 MB |
| tiny-voca 中文 (`songLucasXXX/tiny-voca-zh`) | Mandarin Chinese | 4.5M | 2 | 21.4 MB |
| tiny-voca Tiếng Việt (`datmt24/tiny-voca-vi`) | Vietnamese | 4.77M | 3 | 14.3 MB |
| tiny-voca فارسی (`oddadmix/tiny-voca-persian`) | Persian | 4.6M | 2 | 21.4 MB |
| tiny-voca Indic (`RL10x/tiny-voca-indic-30m`) | 14 Indic languages | 29.5M | 14 | ~43 MB |

Downloaded packs are stored in `%APPDATA%\nvda\tinyVocaTts\models`; every file
is pinned by size and SHA256 in `models.json`.

Front ends per language:

- English: dizione (bundled).
- Brazilian Portuguese: dizione-ptbr (downloaded with the pack).
- Turkish: eSpeak NG (bundled), mapped to the model's phoneme set.
- Modern Standard Arabic: CATT diacritizer + MSA rules (downloaded with the pack).
- Mandarin Chinese: jieba + pypinyin + cn2an (bundled), with an ONNX export of
  the original Chinese checkpoint.
- Vietnamese: the model's deterministic rule-based Northern Vietnamese G2P
  (downloaded with the pack; includes its English lexicon for loanwords).
- Persian: eSpeak NG's Persian voice (bundled), mapped to the model's 41-symbol
  inventory. The upstream ByT5 G2P is not shipped.
- Indic 30M: the model's native C++/GGUF engine (`tts_m14.exe`), with its m22
  front end and the model's Python number/date normalizer. The driver starts
  the engine as a local server and sends normalized sentences to `/speak`.

The smaller Hindi 5M model is not included; the 30M pack's `hi_f` covers Hindi
along with the other 13 Indic voices. The Egyptian Arabic and Arabic
code-switching variants need a forked eSpeak build or a CATT+dizione pipeline.
Other Arabic sizes (micro/nano/Saudi) share the Arabic front end and can be
added to the catalog later.

## Build

The build host needs CPython 3.13 on Windows x64, matching NVDA 2026.x.

```powershell
py -3.13 tools/fetch_model.py      # bundled ONNX graph, config and phonemizer
py -3.13 tools/fetch_dizione.py    # vendored dizione source
py -3.13 tools/fetch_libs.py       # numpy, onnxruntime, eSpeak, Chinese/Indic front-end deps
py -3.13 tools/fetch_indic.py      # Indic 30M C++ source, q8 GGUF, licenses, normalizer
py -3.13 tools/build_indic.py      # tts_m14.exe (Visual Studio 2022 + CMake + Ninja)
py -3.13 tools/make_manifest.py    # render addon/manifest.ini
py -3.13 tools/package.py          # build dist/tinyVocaTts-1.4.0.nvda-addon
```

The model and runtime payloads are gitignored; the fetch scripts reproduce
them. `fetch_model.py` verifies the published SHA256 of `model.onnx`.

The Chinese ONNX is an export of the original checkpoint, not a published file.
`tools/export_zh.py` is the exporter; it needs torch, onnx, the checkpoint and
the model source on `PYTHONPATH`. The exported graph is attached to the GitHub
release and pinned in `models.json` like any other pack.

The Persian ONNX is also an export: `frontends/persian/export.py` is the
model's exporter with the `voicing_gate` path added. Copy it over
`tiny_voca/export.py` in the Persian source, then run `tools/export_fa.py`
(torch and onnx required). Attach `tiny-voca-persian.onnx` and
`tiny-voca-persian.json` to the release. The Vietnamese model is published on
Hugging Face, so it needs no export.

The Indic 30M pack uses the model's own C++/GGUF engine instead of an ONNX
graph. `tools/build_indic.py` builds `tts_m14.exe` with the static MSVC runtime
and without OpenMP; `tools/fetch_indic.py` fetches the pinned source and the
39.3 MB q8 GGUF. Attach `tts_m14.exe` to the release; the GGUF, config and
licenses come from Hugging Face, and the normalizer comes from this repository.

## Validate

```powershell
py -3.13 tools/validate.py                    # AST check + catalog schema
py -3.13 tools/stub_harness.py                # real driver, stubbed NVDA
py -3.13 tools/test_updates.py --online        # release-check helpers
py -3.13 tools/verify_reference.py            # vendor WAV parity (English)
py -3.13 tools/verify_catalog.py              # catalog hashes
py -3.13 tools/verify_catalog.py --download micro-voca-english
py -3.13 tools/package.py                     # package structure assertions
```

`stub_harness.py` drives the real driver through English (bundled + two packs),
Brazilian Portuguese, Turkish, Arabic (CATT), Chinese, Vietnamese, Persian and
Indic (the native `tts_m14.exe`), including voice switching, indexes, break
pauses, cancellation, lazy model switching and the bundled fallback. It does
not need a live NVDA.

## Layout

```
addon/
  manifest.ini                     rendered from buildVars.py
  doc/en/readme.md, readme.html
  globalPlugins/tinyVocaTts/
    __init__.py                    settings panel: choose and download packs
    download.py                    pinned HTTPS download and SHA256 verify
    updates.py                     GitHub release check for the settings panel
  synthDrivers/tinyVocaTts/
    __init__.py                    SynthDriver: queue, worker, chunking
    engine.py                      ONNX session and audio shaping
    indic.py                       native tts_m14.exe server bridge
    g2p.py                         dizione and per-pack front-end loader
    catalog.py                     voices, from the pack's own metadata
    registry.py                    model catalog, paths, installed detection
    models.json                    bundled and downloadable model packs
    text.py                        language-aware sentence splitting
    dizione/                       vendored dizione (Apache-2.0)
    model/                         bundled model.onnx, config.json, phonemizer
    libs/                          numpy, onnxruntime, espeakng_loader, Chinese/Indic deps
frontends/arabic/                  patched Arabic/CATT files used by the pack
frontends/persian/                 Persian eSpeak front end and exporter
frontends/vietnamese/              Vietnamese config used by the pack
frontends/indic/                   Indic number/date normalizer
.github/workflows/build-indic.yml  builds tts_m14.exe on windows-latest
buildVars.py
manifest.ini.tpl
tools/
  fetch_model.py
  fetch_dizione.py
  fetch_libs.py
  fetch_indic.py
  build_indic.py
  export_zh.py
  export_fa.py
  make_manifest.py
  package.py
  validate.py
  stub_harness.py
  test_updates.py
  verify_reference.py
  verify_catalog.py
```

## Design notes

- Every pack's ONNX graph takes `tokens`, `stress`, `voice`, `speed`,
  `pitch_shift` and `pitch_range`, and returns `audio` plus `durations`.
- Vocab ids include `<bos>` and `<eos>`. `voice` is the index in the pack's
  `voices`/`speakers` list, in the model's own order.
- `registry.readMetadata` accepts the n4ze3m nested config, the oddadmix flat
  config and the ONNX export's `model.json`.
- A custom pack ships a `frontend/` package. It is loaded by path under a
  private name with relative imports; only its `vendor/` directory and the
  add-on's `libs/` go on `sys.path`, so front-end files such as the Arabic
  `numbers.py` cannot shadow the standard library. The path entries are removed
  after import. Lazy dependencies are imported eagerly while the path is there.
- `models.json` packs may set `frontend.env` (e.g. `TINY_VOCA_FRONTEND=zh`) for
  the import and `frontend.eager` for lazy dependencies.
- The language code on each pack drives NVDA voice tags and the sentence
  splitter (Arabic `؟`, Chinese `。！？`, and so on).
- The models plan a pause of roughly 20 to 32 frames (about 220 to 350 ms) at
  the start of every utterance. It is trimmed from every chunk together with
  residual low-amplitude silence, then both ends get a 5 ms fade.
- Changing the model in the settings panel writes the `tinyVocaTts.model`
  config key and reloads the synthesizer. The driver also re-checks the key
  on its worker, so a change applies even without the reload.
- Vietnamese packs set `engine: "vietnamese"` and use a different graph
  contract: `phoneme_ids`, `tone_ids`, `syl_pos`, `voice_id`, `speed`,
  `pitch_shift`, `pause` and a `stress` table `[1, T, 3]`, returning `audio`
  and `durations`. Its pitch is in semitones, not log F0, and speed is clamped
  to the model's 0.7-1.5 range.
- Persian packs use the standard graph with an eSpeak NG front end. A pack may
  set `gain` (Persian uses 3.0) to lift a quiet export.
- The settings panel checks GitHub releases on a worker thread and compares the
  latest tag with the installed version; it never blocks NVDA.
- Indic packs set `engine: "indic"`. The driver starts `tts_m14.exe --serve`
  on a free 127.0.0.1 port, posts normalized text to `/speak`, and converts the
  16-bit WAV to float32. The 30M model spans 14 languages, so each voice carries
  its own `language` tag in `models.json`; the pack's default is `hi-IN`.
- The Indic executable is built with the static MSVC runtime and without
  OpenMP, so it needs no VC++ redistributable. eSpeak NG is passed to it from
  the add-on's `libs/espeakng_loader`. Pitch is not exposed by the native
  engine, so that pack ignores the Pitch slider.

## Not verified

- Loading inside a live NVDA session.
- Downloading a model from the settings panel inside a live NVDA session.
- Audio quality by ear over a long reading session.
- Coexistence with other synthesizer add-ons.

Install the built `.nvda-addon` and restart NVDA to test it.

## Licensing

The add-on's own code is GPL-2.0-or-later; see `COPYING.txt`. The model packs,
front ends, eSpeak NG, numpy, onnxruntime and the Chinese dependencies keep
their own licenses; see `THIRD_PARTY_NOTICES.md`.

The Vietnamese model and G2P are Apache-2.0; its English lexicon is derived from
CMUdict (BSD-style). The Persian model is Apache-2.0; its eSpeak front end uses
the bundled eSpeak NG (GPL-3.0). The upstream Persian ByT5 G2P is not shipped.

The Indic 30M model and its `tts_m14.exe` engine are Apache-2.0; the engine
statically links ggml and cpp-httplib (MIT). Its normalizer is Apache-2.0 and
uses `indic-numtowords` (MIT). eSpeak NG remains GPL-3.0.
