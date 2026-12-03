# Qwen2.5-Omni-3B SDK

Load the encrypted Qwen2.5-Omni-3B model and generate text from ordered text, image, and audio messages.

## What's included

| Path | Content |
| --- | --- |
| `pandora_qwen25_omni/` | Python package (`from pandora_qwen25_omni import LanguageModel`) |
| `include/` | C header |
| `lib/` | Prebuilt native library with its QNN runtime |
| `SHA256SUMS` | Checksums of the shipped files |

## Install

In your application's activated Python 3.10–3.12 environment, from the Demo root:

```bash
python -m pip install sdk/wheels/pandora_runtime-*.whl
python -m pip install ./sdk
```

The device must pass `sudo lms check`. The SDK does not install LMS or drivers and does not download models; see [Get the model](../README.md#2-get-the-model).

## Usage

```python
from pandora_qwen25_omni import LanguageModel

with LanguageModel.from_pretrained("models") as model:
    messages = [{"role": "user", "content": "请用一句话介绍你自己。"}]
    result = model.generate(
        messages,
        max_new_tokens=512,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print(result.text)
```

The Demo requests up to 512 new tokens with greedy decoding. When sampling parameters are omitted, the SDK uses the packed Genie model defaults (currently greedy: `temp=0`, `top-k=1`, `top-p=1.0`). Omitting a `system` message uses the default system prompt `"You are a helpful assistant."`; add an initial `{"role": "system", "content": "..."}` message to customize it, or pass an empty or whitespace-only string for an empty system prompt. See the Python API reference for the full SDK defaults.

## Documentation

- [Python API](PYTHON_API.md)
- [C ABI](../docs/C_ABI.md)
- [Examples](../examples/README.md)
- [Licensing](../LICENSING.md)
