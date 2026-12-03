# Examples

## Overview

| Example | What it shows |
| --- | --- |
| [python/text_chat.py](python/text_chat.py) | Ask a text question. |
| [python/image_chat.py](python/image_chat.py) | Ask a question about a red square, then compare it with a blue circle. |
| [python/audio_chat.py](python/audio_chat.py) | Ask about the weather and suggested activity in the WAV recording. |
| [python/image_audio_chat.py](python/image_audio_chat.py) | Send two images, a WAV recording, and text in an ordered user message. |
| [python/kv_cache_chat.py](python/kv_cache_chat.py) | Reuse one `DynamicCache` across three turns. Pass one new question each time. |
| [python/concurrent_chat.py](python/concurrent_chat.py) | Run concurrent streaming turns across isolated `DynamicCache` sessions on one loaded model (`max_concurrency=2`). |
| [c/infer_tensors.c](c/infer_tensors.c) | Prepare input tensors, generate text, and read the result through the C ABI. |

The media examples use the geometric images and English speech in [assets](assets/).

## Before you run

Complete [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model). Run every command from the Demo root in the activated environment. Stop the Web Demo first; examples and the Web Demo share the NPU.

## Python examples

### text_chat.py

Ask a text question.

```bash
python examples/python/text_chat.py
```

Output:

```text
我是来自阿里云的超大规模语言模型，我叫通义千问。
```

### image_chat.py

Ask a question about a red square, then compare it with a blue circle.

```bash
python examples/python/image_chat.py
```

Output:

```text
Single image: 这个图形是红色的，形状是一个正方形。如果还有其他问题，欢迎随时问我。
Two images: 第一张图片里是红色的正方形，第二张图片里是蓝色的圆形。如果还有啥疑问，尽管跟我说哈。
```

### audio_chat.py

Ask about the weather and suggested activity in the WAV recording.

```bash
python examples/python/audio_chat.py
```

Output:

```text
The weather is sunny today. The speaker suggests taking a walk in the park. If you want to know more about the park or the weather, feel free to ask.
```

### image_audio_chat.py

Send two images, a WAV recording, and text in an ordered user message.

```bash
python examples/python/image_audio_chat.py
```

Output:

```text
第一张图是红色的正方形，第二张图是蓝色的圆形。嗯，那音频里的英文是：The weather is sunny today. Let's take a walk in the park.如果还有啥想聊的，随时跟我说哈。
```

### kv_cache_chat.py

Reuse one `DynamicCache` across three turns. Pass one new question each time.

```bash
python examples/python/kv_cache_chat.py
```

Output:

```text
User: 我叫小秦。
Assistant: 你好，小秦！很高兴认识你。有什么我可以帮助你的吗？
User: 我叫什么？
Assistant: 你叫小秦。
User: 用英文回答上一题。
Assistant: My name is Xiao Qin.
```

### concurrent_chat.py

Run concurrent streaming turns across two isolated `DynamicCache` sessions on one loaded model (`max_concurrency=2`).

```bash
python examples/python/concurrent_chat.py
```

Output:

```text
max_concurrency: 2
[Session A] User: 我叫小秦。
[Session A] Assistant (15 chunks): 你好，小秦！很高兴认识你。有什么我可以帮助你的吗？
[Session A] User: 我叫什么？
[Session A] Assistant (5 chunks): 你叫小秦。
[Session B] User: 我叫小王。
[Session B] Assistant (9 chunks): 你好，小王。很高兴认识你。
[Session B] User: 我叫什么？
[Session B] Assistant (5 chunks): 你叫小王。
```

## C example

### infer_tensors.c

Prepare the inputs for a short greeting and read the generated text and token IDs.

Build against the headers and prebuilt library in `sdk/`:

```bash
runtime_dir=$(python -c 'from pathlib import Path; import pandora_runtime; print(Path(pandora_runtime.__file__).parent)') && \
cc -std=c99 -Wall -Wextra -Werror -I sdk/include examples/c/infer_tensors.c \
  -L sdk/lib -lqwen25_omni -L"$runtime_dir" \
  -Wl,--no-as-needed -l:libpandora_runtime.so.5 -Wl,--as-needed \
  -Wl,-rpath-link,"$runtime_dir" -Wl,-rpath,"$runtime_dir" \
  -Wl,-rpath,'$ORIGIN/../../sdk/lib' -o examples/c/infer_tensors
examples/c/infer_tensors models
```

Output:

```text
C_RESULT_JSON={"finish_reason":"stop","sequences":[151644,8948,198,2610,525,264,10950,17847,13,151645,198,151644,872,198,9707,151645,198,151644,77091,198,9707,0,2585,646,358,7789,498,3351,30,151645],"statistics":{...},"text":"Hello! How can I assist you today?"}
```

See [C ABI](../docs/C_ABI.md) for ownership and error handling.
