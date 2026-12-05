# OpenAI API

Chat with Qwen2.5-Omni-3B about text, images and audio from any OpenAI client. The same server also shows the Web page.

## Quick start

On the device, from the Demo root, after [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model):

```bash
sh openai/start.sh            # API + Web page (default)
sh openai/start.sh --no-web   # API only
sh openai/start.sh --no-web --max-concurrency 2   # concurrent sessions/requests on one model
```

Leave it running. In a second terminal on the device, enter the Demo root and call it with curl:

```bash
cd qwen2.5-omni-3b-demo
source .venv/bin/activate
sh openai/examples/curl/text_chat.sh
```

```text
POST http://localhost:7860/v1/chat/completions
{"model": "qwen2.5-omni-3b", "max_tokens": 512, "messages": [{"role": "user", "content": "请用一句话介绍你自己。"}]}

answer: 我是来自阿里云的超大规模语言模型，我叫通义千问。
usage: {'prompt_tokens': 25, 'completion_tokens': 17, 'total_tokens': 42, 'prompt_tokens_details': {'cached_tokens': 3}}
```

Or with the OpenAI Python client:

```bash
pip install -r openai/requirements.txt
python openai/examples/python/text_chat.py
```

```text
models: ['qwen2.5-omni-3b']
answer: 我是来自阿里云的超大规模语言模型，我叫通义千问。
```

## Examples

Each example asks the same question, with the same media, as the [SDK example](../examples/README.md) of the same name.
Run them the same way as `text_chat.py`.

| Example | What it does |
| --- | --- |
| [python/text_chat.py](examples/python/text_chat.py) | Text, streamed |
| [python/image_chat.py](examples/python/image_chat.py) | One image, then two images |
| [python/audio_chat.py](examples/python/audio_chat.py) | Audio |
| [python/image_audio_chat.py](examples/python/image_audio_chat.py) | Two images and audio in one message |
| [python/conversation.py](examples/python/conversation.py) | Multi-turn; save the conversation and load it later (SDK: `kv_cache_chat.py`) |
| [python/concurrent_chat.py](examples/python/concurrent_chat.py) | Concurrent streaming requests across isolated conversations (start with `--max-concurrency 2`) |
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

Runnable: [conversation.py](examples/python/conversation.py) saves one and prints its id; run it again with that id to load it.

## Web page

Open the printed `https://<device-ip>:7860/?token=…` address on your computer and accept the certificate warning once.
The page takes text, up to eight images and one audio clip per message (a file or the microphone), streams the reply, and
keeps your conversations. It uses greedy decoding, set in [serve.py](serve.py).
`--max-tokens N` sets the longest reply on the page (default `0`, unlimited — runs to EOS or the remaining context); pass a positive integer to cap reply length.

## Call it from another machine

Start the server with an API key of your choice in a file:

```text
sh openai/start.sh --api-key-file <key-file>
```

On the other machine, clone this repository, install the client dependency (`pip install -r openai/requirements.txt`), copy `run/tls/cert.pem` from the device, then run any example there:

```text
export SSL_CERT_FILE=<path-to>/cert.pem
export OPENAI_BASE_URL=https://<device-ip>:7860/v1
export OPENAI_API_KEY=<your-key>
python openai/examples/python/text_chat.py
```

## Limits

- Context: 8192 tokens (8160 usable). Each message takes up to eight PNG or JPEG images and one audio clip of up to 20 seconds (WAV, FLAC or MP3).
- Text replies only: no speech output, video, reasoning, tools or structured output. Unsupported parameters are rejected with `unsupported_parameter`.
- System prompt: defaults to `"You are a helpful assistant."` when omitted. Customize it with an initial `system` or `developer` message in Chat Completions, or `instructions` in Responses; an empty or whitespace-only value sends an empty system prompt instead of the default.
- Sampling and length: omitting sampling parameters and `max_tokens` uses the universal SDK defaults — greedy decoding (`do_sample=False`, `temperature=1.0`, `top_p=1.0`, `top_k=0`, `repetition_penalty=1.0`, no presence or frequency penalty, `seed` 42) and unlimited output length until EOS or the usable context limit. Pass `temperature > 0` (or `top_p`/`top_k`) to enable sampling, `seed` to choose the random stream, `presence_penalty` / `frequency_penalty` (−2 to 2) or `repetition_penalty` to discourage repeats, or `max_tokens` / `max_output_tokens` to cap reply length. The same request gives the same reply alone or alongside concurrent requests.
- Concurrency: defaults to `--max-concurrency 1` (one request at a time; up to 16 wait in order for 300 s). Pass `--max-concurrency N` (up to `64`) to run up to `N` concurrent streams and sessions on one loaded model, with per-conversation serialization and automatic LRU disk-snapshot eviction/restore. On 32-bit DSP PD platforms the runtime uses `hot_slots=1` (zero extra DSP virtual address space; only large-VA platforms such as IQ10 keep multiple hot DSP slots simultaneously).

See [HTTP_API.md](HTTP_API.md) for every endpoint, field and error.
