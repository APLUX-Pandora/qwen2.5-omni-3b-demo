# Licensing scope

| Component | Terms |
|---|---|
| APLUX-authored Web/business code, examples, public C header and thin Python binding | Apache-2.0 where designated; third-party portions excluded |
| Bundled `pandora-runtime` wheel and `pandora-openai` wheel | Apache-2.0 (each wheel carries its own license and notices) |
| Statically linked OpenSSL (`libcrypto`) | Apache-2.0. See [OpenSSL notices](sdk/python/pandora_qwen25_omni/LICENSES/OpenSSL-NOTICE.txt) and [Apache-2.0](sdk/python/pandora_qwen25_omni/LICENSES/Apache-2.0.txt). |
| Bundled FFmpeg 6.1.2 shared libraries (`sdk/lib/ffmpeg/`: `libavutil.so.58`, `libswscale.so.7`, `libavcodec.so.60`, `libavformat.so.60`) | LGPL-2.1-or-later (loaded dynamically via `dlopen()`, replaceable in-place or via `PANDORA_VIDEO_FFMPEG_DIR`). See [FFmpeg notice](sdk/lib/ffmpeg/NOTICE.txt) and [LGPL-2.1](LICENSES/LGPL-2.1.txt). |
| APLUX proprietary contributions to the compiled SDK core | Pandora Model SDK terms, only to the extent APLUX has the rights to license them |
| Bundled dr_libs (dr_wav, dr_flac, dr_mp3), FP16, {fmt}, OpenCV, nlohmann JSON, libpng, libjpeg-turbo and zlib | Their respective upstream terms (dr_libs under Public Domain / MIT-0; FP16 and {fmt} under MIT). Notices accompany the installed SDK; see [dr_libs](sdk/python/pandora_qwen25_omni/LICENSES/dr_libs-LICENSE), [FP16](LICENSES/FP16.txt) and [{fmt}](LICENSES/fmt.txt) |
| Tokenizer | The tokenizer includes Qualcomm's Genie C wrapper under applicable Qualcomm terms and Hugging Face Tokenizers under Apache-2.0. See the [Apache-2.0 text](sdk/python/pandora_qwen25_omni/LICENSES/Apache-2.0.txt) and [tokenizer dependency notices](sdk/python/pandora_qwen25_omni/LICENSES/Tokenizer-Third-Party-Notices.txt). |
| Qwen model weights and derivatives, supplied separately on Hugging Face | Qwen Research License and applicable upstream terms. The Qwen Research License permits non-commercial research and evaluation. |
| Bundled Qualcomm QNN runtime | See the [vendor license](sdk/lib/qnn248/LICENSE.pdf) and [third-party notices](sdk/lib/qnn248/NOTICE.txt) |
| Aidlux LMS, FastRPC, driver and DSP firmware | Device prerequisites under their own terms |
| Preset text/images, speech, and video examples (`shapes_speech.mp4`) | Project-authored text and geometric images. The synthetic WAV (`speech.wav`) and audiovisual clip (`shapes_speech.mp4`) use the Carnegie Mellon University Flite kal16 voice. See [sample sources](examples/assets/SOURCES.json) and the [Flite notice](LICENSES/Flite.txt). |
| Separately installed Python dependencies (`Pillow`, `numpy`, `huggingface_hub`, `openai`) | Installed separately from PyPI under their respective upstream licenses (not bundled). |

See the full texts for [Apache-2.0](LICENSES/Apache-2.0.txt), [LGPL-2.1](LICENSES/LGPL-2.1.txt), [Pandora Chinese](LICENSES/Pandora-Model-SDK.zh-CN.txt), [Pandora English](LICENSES/Pandora-Model-SDK.en.txt), [Qwen Research License](LICENSES/Qwen-Research-LICENSE.txt).
