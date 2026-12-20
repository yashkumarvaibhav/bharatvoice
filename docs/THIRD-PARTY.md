# Third-party speech components

Banking, identity verification and queues are SIMULATED. For live services, models and organiser data see the [README disclosures](../README.md#disclosures).

## Local synthesis for protected reads

The [installer](../voice/install_piper.py) verifies the selected Linux release archive and both ONNX models and JSON configurations against pinned SHA256 digests. The image builds from upstream files. The source package contains no weights or release binaries.

| Component | Source and licence |
|---|---|
| Piper for Linux x86_64 and aarch64 | [rhasspy/piper 2023.11.14-2](https://github.com/rhasspy/piper/releases/tag/2023.11.14-2), [MIT](https://github.com/rhasspy/piper/blob/2023.11.14-2/LICENSE.md), Michael Hansen |
| Bundled phonemiser and inference | [piper-phonemize](https://github.com/rhasspy/piper-phonemize) and [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/v1.14.1/LICENSE), MIT |
| eSpeak NG | [GPL v3 or later](https://github.com/espeak-ng/espeak-ng/blob/master/COPYING). The release bundles the phonemiser. The separate system library supplies fallback synthesis. |
| Sonic (optional system libsonic0) | [Sonic](https://github.com/waywardgeek/sonic), Apache 2.0, Bill Cox. Local tempo adjustment for public Gnani Hinglish speech in slow mode. |
| English, en_US-ljspeech-medium | [Model card](https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/en/en_US/ljspeech/medium/MODEL_CARD). Single female speaker, [LJ Speech](https://keithito.com/LJ-Speech-Dataset/) public-domain dataset. |
| Hindi and Hinglish, hi_IN-priyamvada-medium | [Model card](https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/hi/hi_IN/priyamvada/medium/MODEL_CARD). Single speaker, trained by PravalX. The card names AI4Bharat and lists [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) for the dataset. |

The [voice repository](https://huggingface.co/rhasspy/piper-voices/tree/c6f97394e50f7b497d4c739188a49a0f1b532767) carries an MIT label. The individual cards describe the training datasets separately. Retain these credits and review the Hindi noncommercial and share-alike terms before commercial use. Review bundled GPL obligations before distributing a built image. This demo uses the unmodified voices and resamples their output to 16 kHz.
