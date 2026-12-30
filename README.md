# Qwen2.5-Omni-3B

<p align="center">
  <a href="https://huggingface.co/APLUX-Pandora/Qwen2.5-Omni-3B"><img src="https://img.shields.io/badge/Hugging%20Face-QWEN2.5--OMNI--3B-E3B800?style=for-the-badge&amp;logo=huggingface&amp;logoColor=FFD21E&amp;labelColor=555555" alt="Hugging Face: Qwen2.5-Omni-3B"></a>
  <a href="https://github.com/APLUX-Pandora/qwen2.5-omni-3b-demo"><img src="https://img.shields.io/badge/GitHub-QWEN2.5--OMNI--3B-000000?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;labelColor=555555" alt="GitHub: Qwen2.5-Omni-3B"></a>
</p>

Chat with Qwen2.5-Omni-3B on a compatible device using text, images, audio, or local video and read its streamed text replies.

Based on [Qwen2.5-Omni-3B](https://huggingface.co/Qwen/Qwen2.5-Omni-3B).

**Demo recording**

https://github.com/user-attachments/assets/2eee1b22-95d4-4225-8053-d9cce4e6c598

English walkthrough on QCS8550 (46 seconds), recorded on an earlier Web Demo interface. The demo answers a text prompt, describes an image, then previews and transcribes a spoken English clip.

## 1. Install

Clone the Demo and enter its root directory:

```bash
git clone https://github.com/APLUX-Pandora/qwen2.5-omni-3b-demo.git
cd qwen2.5-omni-3b-demo
```

### Prepare the device

Use a compatible Linux device with Aidlux LMS and the required drivers, DSP firmware and BSP/FastRPC support. The SDK includes its PNPU runtime libraries; no separate runtime installation or path configuration is required.

Check the activation:

```bash
sudo lms check
```

Continue only when it returns true.

Install the system packages the Demo needs:

```bash
sudo apt install python3-venv
```

### Install the Demo and SDK

Use Python 3.10–3.12. Create and activate the Demo environment, then install:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

This installs the SDK, the Web Demo and the Hugging Face CLI. To use only the SDK in your own application, see the [SDK installation](sdk/README.md#install).

## 2. Get the model

Download the encrypted `.pnpu` model files — a single package works across all supported devices. For a private model, run `hf auth login` first.

```bash
hf download APLUX-Pandora/Qwen2.5-Omni-3B \
  --include "targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu" \
  --include "targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu" \
  --local-dir models
```

| File | Role | Quantization |
| --- | --- | --- |
| `targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu` | Language backbone | Q4_K_M |
| `targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu` | Vision & audio projector | Q8_0 |

See [Model setup](docs/MODEL_SETUP.md) for device prerequisites, folder layout and troubleshooting.

## 3. Run the Web Demo

```bash
sh openai/start.sh \
  --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu \
  --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu
```

Open the printed `https://<device-ip>:7860/?token=…` address in your browser, accept the certificate warning once, and send text, images, a voice recording, or a local video clip. Stop it with `Ctrl+C`.

## 4. Python Usage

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

## 5. OpenAI API

Call Qwen2.5-Omni-3B from any OpenAI client. Start the server on the device (the Web Demo in section 3 is the same server; if it is already running, skip this step):

```bash
sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu            # API + Web page
sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu --no-web   # API only
```

In a second terminal on the device, from the Demo root:

```bash
source .venv/bin/activate
pip install -r openai/requirements.txt
```

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:7860/v1", api_key="local")
reply = client.chat.completions.create(
    model="qwen2.5-omni-3b",
    messages=[{"role": "user", "content": "请用一句话介绍你自己。"}],
    max_tokens=512,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
)
print(reply.choices[0].message.content)
```

More in the [OpenAI API guide](openai/README.md): `--max-concurrency`, images, audio, video, streaming, multi-turn conversations, curl, and calls from other machines.

## Documentation

- [Model setup](docs/MODEL_SETUP.md): device requirements, targets, download and folder layout
- [Python API](sdk/PYTHON_API.md): every public class, method and parameter
- [C ABI](docs/C_ABI.md): native integration
- [Examples](examples/README.md): runnable Python examples
- [OpenAI API guide](openai/README.md): the server, OpenAI client examples and access from other machines
- [Runtime](sdk/RUNTIME_API.md): CPU affinity and PNPU hardware options

## License

See [LICENSING.md](LICENSING.md), [NOTICE](NOTICE) and [LICENSES](LICENSES/).
