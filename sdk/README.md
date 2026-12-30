# Qwen2.5-Omni-3B SDK

Load the encrypted Qwen2.5-Omni-3B PNPU model and generate text from ordered text, image, audio, and local video messages.

## What's included

| Path | Content |
| --- | --- |
| `pandora_qwen25_omni/` | Python package (`from pandora_qwen25_omni import LanguageModel`) |
| `include/` | C headers (`qwen25_omni.h`, `pandora_runtime.h`) |
| `lib/` | Prebuilt PNPU native library (`libqwen25_omni.so`), Hexagon DSP runtime libraries (`lib/pnpu/`), and bundled LGPL FFmpeg libraries (`lib/ffmpeg/`) |
| `SHA256SUMS` | Checksums of the shipped files |

## Install

In your application's activated Python 3.10–3.12 environment, from the Demo root:

```bash
python -m pip install sdk/wheels/pandora_runtime-*.whl
python -m pip install ./sdk
```

The device must pass `sudo lms check`. The SDK does not install LMS or drivers and does not download models; see [Get the model](../README.md#2-get-the-model).

## Usage

Omitting sampling parameters defaults to greedy decoding. Recommended sampling profiles:

| Mode | `do_sample` | `repetition_penalty` |
| --- | --- | --- |
| Default (Text / Vision / Audio / Video) | `False` | `1.0` |

```python
from pandora_qwen25_omni import LanguageModel

with LanguageModel.from_pretrained(
    "models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu",
    mmproj_file="models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu",
    context_length=8192,
) as model:
    result = model.generate(
        [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": "examples/assets/shapes.png"},
                    {"type": "text", "text": "What shapes and colours are in this image?"},
                ],
            }
        ],
        do_sample=False,
        repetition_penalty=1.0,
    )
    print(result.text)
```

## Documentation

- [Python API](PYTHON_API.md)
- [Runtime](RUNTIME_API.md)
- [C ABI](../docs/C_ABI.md)
- [Examples](../examples/README.md)
- [Licensing](../LICENSING.md)
