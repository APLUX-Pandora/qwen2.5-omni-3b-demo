# OpenAI API

Chat with Qwen2.5-Omni-3B about text, images, audio, and local video from any OpenAI client. The same server also shows the Web page.

## Quick start

On the device, from the Demo root, after [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model):

```bash
sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu            # API + Web page
sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu --no-web   # API only
sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu --no-web --max-concurrency 2   # concurrent sessions/requests on one model
sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu --no-async-init                # disable default parallel model initialization
```

Leave it running. In a second terminal on the device, enter the Demo root and call it with curl:

```bash
cd qwen2.5-omni-3b-demo
source .venv/bin/activate
sh openai/examples/curl/text_chat.sh
```

```text
POST http://localhost:7860/v1/chat/completions
{"model": "qwen2.5-omni-3b", "max_tokens": 512, "temperature": 0.0, "repetition_penalty": 1.0, "messages": [{"role": "user", "content": "请用一句话介绍你自己。"}]}

answer: 我是来自阿里云的超大规模语言模型，我叫通义千问。
usage: {'prompt_tokens': 25, 'completion_tokens': 17, 'total_tokens': 42, 'prompt_tokens_details': {'cached_tokens': 0}}
```

Or with the OpenAI Python client:

```bash
pip install -r openai/requirements.txt
python openai/examples/python/01_text_chat.py
```

```text
models: ['qwen2.5-omni-3b']
Generate: 我是来自阿里云的超大规模语言模型，我叫通义千问。
Stream: 端侧推理可以减少数据传输，降低网络延迟，提高计算效率，同时保护用户隐私。
```

## Examples

Each Python example matches the [SDK example](../examples/README.md) of the same name.
Run them the same way as `01_text_chat.py`.

| Example | What it does |
| --- | --- |
| [python/01_text_chat.py](examples/python/01_text_chat.py) | Text generation and streaming |
| [python/02_image_chat.py](examples/python/02_image_chat.py) | One image, then two images |
| [python/03_audio_chat.py](examples/python/03_audio_chat.py) | Audio |
| [python/04_video_chat.py](examples/python/04_video_chat.py) | Local video frame understanding and sliced `video_options` via `/v1/files` and `input_video` |
| [python/05_multi_turn.py](examples/python/05_multi_turn.py) | Multi-turn conversation persistence, context inspection, and `/reset` |
| [python/06_concurrency.py](examples/python/06_concurrency.py) | Concurrent streaming requests across isolated conversations (start with `--max-concurrency 2`) |
| [python/07_tool_calling.py](examples/python/07_tool_calling.py) | Two-turn tool calling (`tools` / `role="tool"`) and `response_format=json_schema` structured output |
| [curl/text_chat.sh](examples/curl/text_chat.sh) | Text with curl |

The SDK's C example has no HTTP counterpart.

## Save and load a conversation

Calls are not saved by default. A request that names a conversation is: the server keeps its messages and KV cache under
`run/`, and restores the KV cache by itself, also after a restart.

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:7860/v1", api_key="local")
conversation = client.conversations.create()  # start saving

client.responses.create(model="qwen2.5-omni-3b", conversation=conversation.id, input="我叫小秦。")

# load: use the same id, any time later
client.responses.create(model="qwen2.5-omni-3b", conversation=conversation.id, input="我叫什么？")
client.conversations.items.list(conversation.id)  # read the messages
client.conversations.delete(conversation.id)  # delete everything
```

Runnable: [05_multi_turn.py](examples/python/05_multi_turn.py) saves one and prints its id (and demonstrates `/reset` on a separate temporary conversation); run it again with that id to load it or with `--delete` to remove it.

## Web page

Open the printed `https://<device-ip>:7860/?token=…` address on your computer and accept the certificate warning once.
The page takes text, up to eight images, one audio clip (a file or the microphone), or one local video clip per message, streams the reply with offline Markdown rendering, and keeps your conversations. It uses greedy decoding, set in [serve.py](serve.py).
`--max-tokens N` sets the longest reply on the page (default `0`, unlimited — runs to EOS or the remaining context); pass a positive integer to cap reply length.

## Call it from another machine

Start the server with an API key of your choice in a file:

```text
sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu --api-key-file <key-file>
```

On the other machine, clone this repository, install the client dependency (`pip install -r openai/requirements.txt`), copy `run/tls/cert.pem` from the device, then run any example there:

```text
export SSL_CERT_FILE=<path-to>/cert.pem
export OPENAI_BASE_URL=https://<device-ip>:7860/v1
export OPENAI_API_KEY=<your-key>
python openai/examples/python/01_text_chat.py
```

## Limits

- Context: 8192 tokens by default (configurable via `--context-length` up to 32768). Each message takes up to eight PNG or JPEG images, one audio clip of up to 20 seconds (WAV, FLAC or MP3), and one local video clip (MP4, MOV, MKV, WebM or AVI; extracts visual frames only via bundled LGPL FFmpeg—pass audio separately via audio input).
- Text replies only: no speech output or reasoning. Tool calling and structured output (`json_object` / `json_schema`) are supported. Video inputs accept `video_options` (`sampling`, `fps`, `max_frames`, `min_frames`, `start_s`, `end_s`); unsupported keys return HTTP 400 (`unsupported_parameter`), and `timings: true` includes `video_preprocess_ms`. Unsupported parameters are rejected with `unsupported_parameter`.
- System prompt: defaults to `"You are a helpful assistant."` when omitted. Customize it with an initial `system` or `developer` message in Chat Completions, or `instructions` in Responses; an empty or whitespace-only value sends an empty system prompt instead of the default.
- Sampling, prefill precision, and length: omitting sampling parameters and `max_tokens` uses the universal SDK defaults — greedy decoding (`do_sample=False`, `temperature=1.0`, `top_p=1.0`, `top_k=0`, `repetition_penalty=1.0`, no presence or frequency penalty, `seed` 42), `prefill_error_threshold=0` (full-speed single-pass prefill; pass `1..99` such as `10` or `20` for higher prefill accuracy), and unlimited output length until EOS or the usable context limit.
- Initialization: parallel initialization is enabled by default (`async_init=True`, `--load-threads 3`); pass `--no-async-init` to `openai/start.sh` to force serial loading (`--async-init` is accepted for explicit opt-in).
- Concurrency: defaults to `--max-concurrency 1` (one request at a time; up to 16 wait in order for 300 s). Pass `--max-concurrency N` (up to `64`) to run up to `N` concurrent streams and sessions on one loaded model, with per-conversation serialization and automatic LRU disk-snapshot eviction/restore.

See [HTTP_API.md](HTTP_API.md) for every endpoint, field and error.

## Server CLI options

| Flag | Default | Description |
| --- | --- | --- |
| `--model-file` | — | Encrypted main `.pnpu` file (required). |
| `--mmproj-file` | — | Encrypted multimodal `.pnpu` file (for image/audio/video). |
| `--context-length` | `auto` | Context window (`auto` = 8192, range 512–32768). |
| `--kv-cache-type` | `auto` | KV cache precision (`auto` = `q8_0`, `q8_0`, `f16`). |
| `--max-image-tokens` | `auto` | Max visual tokens per image (`auto` = 1024). |
| `--max-video-tokens` | `auto` | Max visual tokens per video (`auto` = 1500). |
| `--load-threads` | `3` | Parallel init threads when `async_init` is enabled. |
| `--max-concurrency` | `1` | Max concurrent sessions/requests. |
| `--no-async-init` | disabled | Disable parallel initialization (use serial loading). |
| `--max-tokens` | `0` | Longest Web page reply in tokens (`0` = unlimited). |
| `--no-web` | disabled | Serve HTTP API only without Web UI. |
