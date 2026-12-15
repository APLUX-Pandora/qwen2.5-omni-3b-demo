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
| [c/infer_tensors.c](c/infer_tensors.c) | Prepare input tensors, generate text, and read the result through the C ABI. |

The media examples use the geometric images, English speech, and video clip in [assets](assets/).

## Before you run

Complete [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model). Run every command from the Demo root in the activated environment. Stop the Web Demo first; examples and the Web Demo share the NPU.

## Python examples

### 01_text_chat.py

Ask a text question and stream a text reply.

```bash
python examples/python/01_text_chat.py
```

Output:

```text
Generate: 我是来自阿里云的超大规模语言模型，我叫通义千问。
Stream: 端侧推理可以减少数据传输，降低网络延迟，提高计算效率，同时保护用户隐私。
```

### 02_image_chat.py

Ask a question about a red square, then compare it with a blue circle.

```bash
python examples/python/02_image_chat.py
```

Output:

```text
Single image: 这个图形是红色的，形状是一个正方形。如果还有其他问题，欢迎随时问我。
Two images: 第一张图片里是红色的正方形，第二张图片里是蓝色的圆形。如果还有啥疑问，尽管跟我说哈。
```

### 03_audio_chat.py

Ask about the weather and suggested activity in the WAV recording.

```bash
python examples/python/03_audio_chat.py
```

Output:

```text
The weather is sunny today. The speaker suggests taking a walk in the park. If you want to know more about the park or the weather, feel free to ask.
```

### 04_video_chat.py

Probe container metadata with `inspect_video()`, ask a visual question about the full clip (`examples/assets/shapes_speech.mp4`; video input extracts visual frames only via bundled LGPL FFmpeg—audio is handled via dedicated audio input), then decode a `[start_s, end_s]` slice (`2.0s–4.0s`) with `preprocess_video(..., include_frames=True)`, check the token budget with `count_tokens()`, and query the slice.

```bash
python examples/python/04_video_chat.py
```

Output:

```text
Inspect: mp4 h264 448x448 duration=4.00s has_audio=True
Full video: Well, in the video, you can see a red square and a blue circle. That's all there is. If you have any other questions about the video, feel free to ask.
frames=4 units=2 video_preprocess_ms=20.8
Preprocess [2s..4s]: frames=4 units=2 est_video_tokens=512 shape=(4, 448, 448, 3) bucket=square
Token plan: input_tokens=571 video_tokens=512 fits=True
Sliced answer: There's a blue circle in this clip. It's just a simple blue circle on a white background. If you have any other questions about it, feel free to ask.
```

### 05_multi_turn.py

Reuse one `DynamicCache` across three turns, inspect per-turn context usage with `query()`, and clear the cache with `reset()`.

```bash
python examples/python/05_multi_turn.py
```

Output:

```text
User: 我叫小秦。
Assistant: 你好，小秦！很高兴认识你。有什么我可以帮助你的吗？
User: 我叫什么？
Assistant: 你叫小秦。
User: 用英文回答上一题。
Assistant: My name is Xiao Qin.
Context: turns=3 used=82 system=11 turn_tokens=[29, 19, 23] remaining=8078
After reset: turns=0 used=0 system=0 turn_tokens=[]
After reset answer: 您叫“用户”。
```

### 06_concurrency.py

Run concurrent streaming turns across two isolated `DynamicCache` sessions on one loaded model (`max_concurrency=2`).

```bash
python examples/python/06_concurrency.py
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

### 07_tool_calling.py

Run a two-turn tool-calling loop with `DynamicCache` KV reuse, then extract structured JSON with `response_format=json_schema`.

```bash
python examples/python/07_tool_calling.py
```

Output:

```text
Turn 1 finish_reason: tool_calls
Turn 1 tool_calls: [{"id": "call_90a1b2c30001", "name": "get_weather", "arguments": "{\"city\":\"Tokyo\"}"}]
Turn 1 stream deltas: 1
Turn 2 answer: The current weather in Tokyo is sunny with a temperature of 22 degrees Celsius.
Turn 2 cached_tokens: 187
Structured JSON: {"city": "Tokyo", "condition": "sunny", "temperature_c": 22}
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
