# Examples

## Overview

| Example | What it shows |
| --- | --- |
| [python/01_text_chat.py](python/01_text_chat.py) | Ask a text question and stream a text reply. |
| [python/02_image_chat.py](python/02_image_chat.py) | Ask a question about a red square, then compare it with a blue circle. |
| [python/03_audio_chat.py](python/03_audio_chat.py) | Ask about the weather and suggested activity in the WAV recording. |
| [python/04_video_chat.py](python/04_video_chat.py) | Probe a local video clip, ask a visual question, preprocess a time slice, count tokens, and query the slice. |
| [python/05_multi_turn.py](python/05_multi_turn.py) | Reuse one `DynamicCache` across three turns, inspect context usage (`system_tokens` / `turn_tokens`), and reset context with `reset()`. |
| [python/06_concurrency.py](python/06_concurrency.py) | Run concurrent streaming turns across isolated `DynamicCache` sessions on one loaded model (`max_concurrency=2`). |
| [python/07_tool_calling.py](python/07_tool_calling.py) | Run a two-turn tool-calling loop with `DynamicCache` KV reuse and a `json_schema` structured output query. |

The media examples use the geometric images, English speech, and video clip in [assets](assets/).

## Before you run

Complete [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model). Run every command from the Demo root in the activated environment. Stop the Web Demo first; examples and the Web Demo share the NPU.

## Python examples

### 1. Text chat and streaming

```bash
python examples/python/01_text_chat.py
```

```text
Generate: 我是来自阿里云的大规模语言模型，我叫通义千问。
Stream: 端侧推理的优点在于它可以在本地设备上进行计算，从而减少数据传输和延迟，提高计算效率和隐私保护。
```

### 2. Image chat

```bash
python examples/python/02_image_chat.py
```

```text
Single image: 嗯，这个图形是红色的，形状是一个正方形。如果还有其他关于图形的问题，你可以再跟我说哦。
Two images: 第一张图片是一个红色的正方形。第二张图片是一个蓝色的圆形。如果还有其他问题，欢迎随时问我。
```

### 3. Audio chat

```bash
python examples/python/03_audio_chat.py
```

```text
The weather is sunny today. The speaker suggests taking a walk in the park. So, it sounds like a great day for a walk! What do you think? Are you planning to go for a walk?
```

### 4. Video chat and preprocessing

```bash
python examples/python/04_video_chat.py
```

```text
Inspect: mp4 h264 448x448 duration=4.00s has_audio=True
Full video: In the video, there are two shapes. One is a red square and the other is a blue circle. What do you think about these shapes? Do you have any other questions about the video?
Preprocess: frames=4 units=2 est_tokens=512 ms=9.1 rgb_shape=(4, 448, 448, 3)
Token plan: input=597 usable=8192 fits=True
Sliced video: In the first half of the video, there's a red square. It's a simple, solid red square on a white background. What do you think about the design? Do you like the contrast between the red and the white?
```

### 5. Multi-turn KV cache and reset

```bash
python examples/python/05_multi_turn.py
```

```text
User: 我叫小秦。
Assistant: 你好，小秦！很高兴认识你。有什么我可以帮助你的吗？
User: 我叫什么？
Assistant: 你好，小秦！很高兴认识你。有什么我可以帮助你的吗？
User: 用英文回答上一题。
Assistant: Hello, Xiaoqin! How can I assist you today?
Context: turns=3 used=100 system=11 turn_tokens=[30, 29, 30] remaining=8092
After reset: turns=0 used=0 valid=True
After reset reply: KV 缓存重置用于清除缓存中的数据，以确保缓存的准确性和一致性。
```

### 6. Concurrent sessions

```bash
python examples/python/06_concurrency.py
```

```text
=== Session A ===
User: 我叫小秦。
Assistant (15 chunks): 你好，小秦！很高兴认识你。有什么我可以帮助你的吗？
User: 我叫什么？
Assistant (15 chunks): 你好，小秦！很高兴认识你。有什么我可以帮助你的吗？
=== Session B ===
User: 我叫小王。
Assistant (15 chunks): 你好，小王！很高兴认识你。有什么我可以帮助你的吗？
User: 我叫什么？
Assistant (5 chunks): 你叫小王。
```

### 7. Tool calling and structured output

```bash
python examples/python/07_tool_calling.py
```

```text
Turn 1 finish_reason: tool_calls
Turn 1 tool_calls: [{"id": "call_90a1b2c30001", "name": "get_weather", "arguments": "{\"city\":\"Tokyo\"}"}]
Tool result (get_weather): {"city": "Tokyo", "temp_c": 22, "condition": "sunny"}
Turn 2 cached_tokens: 189
Turn 2 answer: The current weather in Tokyo is sunny with a temperature of 22 degrees Celsius.
Structured JSON: {"city": "Tokyo", "temp_c": 22, "condition": "sunny"}
```
