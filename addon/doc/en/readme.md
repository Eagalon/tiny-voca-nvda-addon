# tiny-voca TTS

tiny-voca TTS is an NVDA synthesizer add-on that runs the tiny-voca neural
text-to-speech model entirely on your computer. It has two American English
voices, F2 and M2, and produces 24 kHz audio on the CPU. No network connection
is used after installation.

## Requirements

- NVDA 2026.1 or later, 64-bit.
- Windows x64.
- About 116 MB of free disk space once installed. The download is about 49 MB.

## Installation

1. Open the `.nvda-addon` file, or press Enter on it in Explorer.
2. Confirm the installation and restart NVDA.
3. Open NVDA menu, Preferences, Settings, Speech, then choose **tiny-voca TTS**
   in the Synthesizer list and press OK.

## Voices

- **F2** (Female)
- **M2** (Male)

Both voices are American English. Switching the NVDA voice also selects the
speaker.

## Settings

- **Rate**: 0 to 100. The midpoint is the model's natural pace. The range is
  about 0.6x to 1.8x.
- **Pitch**: 0 to 100. The midpoint is the model's natural pitch; the ends are
  about six semitones down or up.
- **Volume**: 0 to 100. Applied to the audio samples before playback.

## How it works

- The waveform comes from the model's official fp32 ONNX graph (opset 17,
  4.5M parameters). It runs on the CPU.
- Text is converted to phonemes by dizione, the model's own dictionary and
  small G2P front end, which is bundled with the add-on.
- Synthesis runs on a background thread, so NVDA stays responsive.
- Leading and trailing silence is trimmed from every sentence before playback,
  because the model otherwise adds about a quarter of a second of silence to
  each announcement.

## Limitations

- English only. Other languages are pronounced with English phonemes.
- The training audio was synthetic, so the voice can sound slightly synthetic.
- The same text is always read the same way; there is no prosody sampling.
- Numbers, abbreviations and homographs depend on dizione.
- Audio is generated one sentence at a time; there is no streaming.

## What was not verified

- Loading inside a live NVDA session on the build host.
- Long-session stability.
- Behaviour when installed alongside other synthesizer add-ons.

## Licensing

- The add-on's own code: GNU General Public License, version 2 or later.
- tiny-voca model weights and ONNX graph: Apache License 2.0.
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

The tiny-voca model was created by Muhammed Nazeem (n4ze3m):
https://huggingface.co/n4ze3m/tiny-voca
