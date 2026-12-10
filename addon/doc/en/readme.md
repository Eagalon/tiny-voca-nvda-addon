# tiny-voca TTS

tiny-voca TTS is an NVDA synthesizer add-on that runs the tiny-voca family of
neural text-to-speech models entirely on your computer. It ships with the
original English model and can download English, Brazilian Portuguese, Turkish,
Modern Standard Arabic and Mandarin Chinese model packs from its settings. All
models produce 24 kHz audio on the CPU.

## Requirements

- NVDA 2026.1 or later, 64-bit.
- Windows x64.
- About 150 MB of free disk space once installed; the download is about 60 MB.
  Downloaded model packs add about 12-21 MB each, except Arabic, whose pack is
  about 109 MB because it includes the CATT diacritizer.

## Installation

1. Open the `.nvda-addon` file, or press Enter on it in Explorer.
2. Confirm the installation and restart NVDA.
3. Open NVDA menu, Preferences, Settings, Speech, then choose **tiny-voca TTS**
   in the Synthesizer list and press OK.

## Models

The add-on ships with **tiny-voca**, the original English model with two voices:
**F2** (Female) and **M2** (Male).

More packs can be downloaded from inside NVDA:

| Pack | Language | Voices | Download |
|---|---|---|---|
| tiny-voca English | English | 8 | 20.4 MB |
| micro-voca English | English | 8 | 11.8 MB |
| tiny-voca pt-BR | Brazilian Portuguese | 2 | 21.4 MB |
| tiny-voca Türkçe | Turkish | 2 | 21.4 MB |
| tiny-voca العربية | Modern Standard Arabic | 8 | 108.9 MB |
| tiny-voca 中文 | Mandarin Chinese | 2 | 21.4 MB |

To download a model:

1. Open NVDA menu, Preferences, Settings, then **tiny-voca TTS**.
2. In **Model packs**, select the model and press **Download**.
3. Wait for the progress bar to finish.
4. Choose the model in the **Model** list and press OK.

Downloaded models are stored in `%APPDATA%\nvda\tinyVocaTts\models`. Every file
is checked against a pinned SHA256 before it is used. The **Remove** button
deletes a downloaded model; change to another model first if it is active.

The languages and front ends are:

- **English**: dizione, the model family's dictionary plus unknown-word G2P.
- **Brazilian Portuguese**: dizione-ptbr, a Portuguese dictionary and rule-based
  G2P derived from the Montreal Forced Aligner dictionary.
- **Turkish**: eSpeak NG's Turkish voice, mapped to the model's phoneme set.
- **Modern Standard Arabic**: CATT diacritization followed by a rule-based MSA
  pronunciation front end.
- **Mandarin Chinese**: jieba segmentation plus pypinyin initials, finals and
  tones, including third-tone sandhi and erhua.

Other tiny-voca variants exist but are not offered here: Persian needs a ByT5
G2P model (torch and transformers), the multilingual Indic model ships only
GGUF/PyTorch and an Epitran/eSpeak stack, and the Egyptian Arabic and Arabic
code-switching models need a forked eSpeak build or a CATT+dizione pipeline.
Other Arabic sizes (micro, nano, Saudi) share the same front end and can be
added to the catalog later; only the full eight-voice MSA model is listed.

## Voices

The voice list depends on the selected model.

- **tiny-voca**: F2 (Female), M2 (Male).
- **tiny-voca English** and **micro-voca English**: a000 (Assistant, female),
  am6 (Assistant, male), nf2 (News, female), nm2 (News, male), sf1 (Story,
  female), sm3 (Story, male), pf4 (Promo, female), pm2 (Promo, male).
- **tiny-voca pt-BR**: F_s4 (Female), M_sm4 (Male).
- **tiny-voca Türkçe**: tr_male (Male), tr_female (Female).
- **tiny-voca العربية**: the same eight voice codes as the English packs.
- **tiny-voca 中文**: F (Female), M (Male).

## Settings

- **Model**: the active model pack.
- **Rate**: 0 to 100. The midpoint is the model's natural pace. The range is
  about 0.6x to 1.8x.
- **Pitch**: 0 to 100. The midpoint is the model's natural pitch; the ends are
  about six semitones down or up.
- **Volume**: 0 to 100. Applied to the audio samples before playback.

## How it works

- The waveform comes from each model's official fp32 ONNX graph (opset 17).
  It runs on the CPU.
- Every pack declares its own front end in `models.json`. English packs use the
  bundled dizione data; other packs download their front-end code with the
  model (Arabic also downloads the CATT ONNX models).
- Synthesis runs on a background thread, so NVDA stays responsive.
- Leading and trailing silence is trimmed from every sentence before playback,
  because the models otherwise add about a quarter of a second of silence to
  each announcement.

## Limitations

- Each model speaks only its own language; the bundled voices are English.
- The training audio was synthetic, so the voices can sound slightly synthetic.
- The same text is always read the same way; there is no prosody sampling.
- Numbers, abbreviations and homographs depend on the front end for that
  language.
- Audio is generated one sentence at a time; there is no streaming.

## What was not verified

- Loading inside a live NVDA session on the build host.
- Downloading a model from the settings panel inside a live NVDA session.
- Long-session stability.
- Behaviour when installed alongside other synthesizer add-ons.

## Licensing

- The add-on's own code: GNU General Public License, version 2 or later.
- tiny-voca, by Muhammed Nazeem (n4ze3m): Apache License 2.0.
- tiny-voca English, micro-voca English, tiny-voca Arabic, micro-voca Arabic,
  nano-voca Arabic and tiny-voca Turkish, by oddadmix: Apache License 2.0.
- tiny-voca pt-BR, by SemFence: Apache License 2.0; its lexicon is
  CC BY 4.0 (Montreal Forced Aligner dictionary).
- tiny-voca zh, by songLucasXXX: Apache License 2.0.
- dizione and dizione-ptbr: Apache License 2.0.
- CATT: Apache License 2.0.
- eSpeak NG: GNU General Public License 3.0.
- numpy: BSD 3-Clause License.
- onnxruntime: MIT License.
- jieba, pypinyin, cn2an, proces: MIT License.
- The English phonemizer data is derived from the CMU Pronouncing Dictionary
  and homograph data; see the `LICENSE.cmudict` and
  `LICENSE.homograph-data` files next to it.

## Contact

- Email: eagalonvoidkeeper@gmail.com
- Source: https://github.com/Eagalon/tiny-voca-nvda-addon

## Acknowledgements

The original tiny-voca model was created by Muhammed Nazeem (n4ze3m):
https://huggingface.co/n4ze3m/tiny-voca

The English, Arabic and Turkish variants were created by oddadmix:
https://huggingface.co/oddadmix

The Brazilian Portuguese model was created by SemFence:
https://huggingface.co/semfence/tiny-voca-ptbr

The Chinese model was created by songLucasXXX:
https://huggingface.co/songLucasXXX/tiny-voca-zh
