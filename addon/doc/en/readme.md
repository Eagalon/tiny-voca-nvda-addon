# tiny-voca TTS

tiny-voca TTS is an NVDA synthesizer add-on that runs the tiny-voca neural
text-to-speech models entirely on your computer. It bundles the original
two-voice model and can download two eight-voice English models from its
settings. All models produce 24 kHz audio on the CPU.

## Requirements

- NVDA 2026.1 or later, 64-bit.
- Windows x64.
- About 116 MB of free disk space once installed; the download is about 49 MB.
  Each downloaded model adds about 12 MB (micro-voca English) or 20 MB
  (tiny-voca English).

## Installation

1. Open the `.nvda-addon` file, or press Enter on it in Explorer.
2. Confirm the installation and restart NVDA.
3. Open NVDA menu, Preferences, Settings, Speech, then choose **tiny-voca TTS**
   in the Synthesizer list and press OK.

## Models

The add-on ships with **tiny-voca**, the original model with two voices:
**F2** (Female) and **M2** (Male).

Two more English models can be downloaded from inside NVDA:

- **tiny-voca English**: eight voices in four styles (assistant, news, story
  and promo), one female and one male each. 4.54M parameters, about 20.4 MB.
- **micro-voca English**: the same eight voices in a 2.29M-parameter model,
  about 11.8 MB. Smaller and faster, with slightly lower quality.

To download a model:

1. Open NVDA menu, Preferences, Settings, then **tiny-voca TTS**.
2. In **Model packs**, select the model and press **Download**.
3. Wait for the progress bar to finish.
4. Choose the model in the **Model** list and press OK.

Downloaded models are stored in `%APPDATA%\nvda\tinyVocaTts\models`. Every file
is checked against a pinned SHA256 before it is used. The **Remove** button
deletes a downloaded model; change to another model first if it is active.

Other tiny-voca variants exist for Arabic, Turkish, Portuguese and Chinese.
They use different phoneme inventories and front ends, so they are not
compatible with this English add-on and are not offered here.

## Voices

The voice list depends on the selected model.

- **tiny-voca**: F2 (Female), M2 (Male).
- **tiny-voca English** and **micro-voca English**: a000 (Assistant, female),
  am6 (Assistant, male), nf2 (News, female), nm2 (News, male), sf1 (Story,
  female), sm3 (Story, male), pf4 (Promo, female), pm2 (Promo, male).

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
- Text is converted to phonemes by dizione, the models' own dictionary and
  small G2P front end, which is bundled with the add-on.
- All English packs share the bundled dizione data and the bundled numpy and
  onnxruntime runtime. A downloaded pack adds only its ONNX graph and small
  metadata files.
- Synthesis runs on a background thread, so NVDA stays responsive.
- Leading and trailing silence is trimmed from every sentence before playback,
  because the models otherwise add about a quarter of a second of silence to
  each announcement.

## Limitations

- English only. Other languages are pronounced with English phonemes.
- The training audio was synthetic, so the voices can sound slightly synthetic.
- The same text is always read the same way; there is no prosody sampling.
- Numbers, abbreviations and homographs depend on dizione.
- Audio is generated one sentence at a time; there is no streaming.

## What was not verified

- Loading inside a live NVDA session on the build host.
- Downloading a model from the settings panel inside a live NVDA session.
- Long-session stability.
- Behaviour when installed alongside other synthesizer add-ons.

## Licensing

- The add-on's own code: GNU General Public License, version 2 or later.
- tiny-voca, by Muhammed Nazeem (n4ze3m): Apache License 2.0.
- tiny-voca English and micro-voca English, by oddadmix: Apache License 2.0.
- dizione: Apache License 2.0.
- numpy: BSD 3-Clause License.
- onnxruntime: MIT License.
- The phonemizer data is derived from the CMU Pronouncing Dictionary and
  homograph data; see the `LICENSE.cmudict` and `LICENSE.homograph-data` files
  next to it.

## Contact

- Email: eagalonvoidkeeper@gmail.com
- Source: https://github.com/Eagalon/tiny-voca-nvda-addon

## Acknowledgements

The original tiny-voca model was created by Muhammed Nazeem (n4ze3m):
https://huggingface.co/n4ze3m/tiny-voca

The eight-voice English models were created by oddadmix:
https://huggingface.co/oddadmix/tiny-voca-english and
https://huggingface.co/oddadmix/micro-voca-english
