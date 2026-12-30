# Python API

`pandora_qwen25_omni` · Generate text from ordered text, images, and audio.

## Quick start

Follow the repository README for [installation](../README.md#1-install) and
[model download](../README.md#2-get-the-model). Run this example from the delivery
root in the same activated repository-local `.venv`, with the model files verified. It loads the local package, prints the answer
and closes the model when the context ends.

```python
from pandora_qwen25_omni import LanguageModel

with LanguageModel.from_pretrained(
    "models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu",
    mmproj_file="models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu",
) as model:
    messages = [{"role": "user", "content": "请用一句话介绍你自己。"}]
    result = model.generate(
        messages,
        max_new_tokens=512,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print(result.text)
```

The import name is `pandora_qwen25_omni`. Text, local images and audio can be combined in
ordered messages. Responses contain text. Basic use lets the SDK manage Runtime
configuration. Complete runnable scenarios are in the [examples index](../examples/README.md).

## API overview

Generation options apply to the current call. Synchronous generation returns
when the answer completes. Streaming returns a managed iterator whose updates
arrive during generation.

| Public entry | Use | Return | Example or detailed contract |
| --- | --- | --- | --- |
| `LanguageModel.from_pretrained(model_file, *, mmproj_file=None, runtime=None, max_concurrency=1, async_init=True, load_threads=3, context_length="auto", kv_cache_type="auto", max_image_tokens="auto", max_video_tokens="auto")` | Load encrypted `.pnpu` model files | `LanguageModel` | [Text chat](../examples/python/01_text_chat.py), [Concurrent chat](../examples/python/06_concurrency.py) |
| `model.generate(messages, *, max_new_tokens=None, do_sample=None, temperature=None, top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None, frequency_penalty=None, seed=None, thinking=False, return_audio=False, past_key_values=None, video_options=None)` | Generate a complete answer from ordered messages | `GenerationResult` | [Image chat](../examples/python/02_image_chat.py), [Video chat](../examples/python/04_video_chat.py) |
| `model.generate_stream(messages, *, max_new_tokens=None, do_sample=None, temperature=None, top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None, frequency_penalty=None, seed=None, thinking=False, return_audio=False, past_key_values=None, video_options=None)` | Consume answer increments from ordered messages | Managed stream with `stream.result` | [Streaming](#streaming-and-early-exit) |
| `DynamicCache()` | Create an empty cache for explicit cross-turn reuse | `DynamicCache` | [Multi-turn chat](../examples/python/05_multi_turn.py) |
| `cache.query()`, `cache.reset()` (`cache.rebuild(...)` unsupported) | Inspect cache usage or clear the cache; `cache.rebuild()` is unsupported on PNPU (raises `UnsupportedFeatureError` — use `cache.reset()` + `cache_seed_history`) | Read-only mapping or `None` | [Context management](#context-management-and-snapshots) |
| `cache.save(path)`, `DynamicCache.load(path, model)` | Save and restore a completed conversation | Read-only save metrics or new `DynamicCache` | [Context management](#context-management-and-snapshots) |
| `model.count_tokens(messages, *, thinking=False, return_audio=False, past_key_values=None, max_new_tokens=None, video_options=None)` | Plan the token budget before generation | Read-only mapping | [Token planning](#token-planning) |
| `model.inspect_video(path)` | Probe local video container metadata without decoding pixels | `dict` | [Video input and preprocessing](#video-input-and-preprocessing) |
| `model.preprocess_video(path, *, video_options=None, include_frames=False)` | Plan and decode video frames without invoking the vision encoder or LM | `VideoPreprocessResult` | [Video input and preprocessing](#video-input-and-preprocessing) |
| `model.capabilities` | Inspect supported inputs, outputs, generation controls, streaming and cache support | Recursively read-only mapping | [Inputs and limits](#ordered-messages-and-media) |
| `model.close()`, `cache.close()`, `stream.close()` | Release the corresponding owned resource | `None` | [Results and cleanup](#results-and-cleanup) |

## Parameters

### Loading

| Parameter | Type and default | Meaning and restrictions |
| --- | --- | --- |
| `model_file` | Required local `str` or text-valued `os.PathLike` | Path to encrypted main `.pnpu` model file. Unencrypted or tampered files raise `InputError`. |
| `mmproj_file` | Optional local `str` or `os.PathLike` (default `None`) | Path to encrypted multimodal `.pnpu` projector file (required for image, audio, and video inputs). |
| `runtime` | This SDK's `Runtime` or `None` | `None` creates a model-owned default Runtime. An explicit Runtime is caller-owned. See [Runtime](RUNTIME_API.md). |
| `max_concurrency` | Positive `int` in `[1, 64]` (default `1`) | Maximum concurrent sessions/requests sharing one loaded model instance (`1` uses the single-stream path; `> 1` enables single-instance multi-slot scheduling with isolated multi-`DynamicCache` turns, exclusive multimodal encoder arbitration, and concurrent-safe snapshots). Inactive concurrent sessions stay in host memory and swap into the NPU on slice boundaries without increasing device virtual address space. Exposed in `model.capabilities["max_concurrency"]`. |
| `async_init` | `bool` (default `True`) | Enables parallel model initialization by default. Pass `async_init=False` to force serial loading (`capabilities["load_threads"]` becomes `1`). Non-boolean values raise `InputError`. |
| `load_threads` | `int` in `[1, 8]` (default `3`) | Parallel initialization thread count when `async_init=True`. |
| `context_length` | `"auto"` or `int` in `[512, 32768]` (default `"auto"`) | Context window size (`"auto"` resolves to `8192`). |
| `kv_cache_type` | `"auto"`, `"q8_0"`, or `"f16"` (default `"auto"`) | KV cache precision (`"auto"` resolves to `"q8_0"`). |
| `max_image_tokens` | `"auto"` or `int` in `[64, 4096]` (default `"auto"`) | Maximum visual tokens per image (`"auto"` resolves to `1024`). |
| `max_video_tokens` | `"auto"` or `int` in `[128, 4096]` (default `"auto"`) | Maximum visual tokens per video (`"auto"` resolves to `1500`). |

The loader opens the explicit encrypted `.pnpu` main model file (`model_file`)
and optional multimodal projector file (`mmproj_file`), initializing the
language model and multimodal contexts once and reusing them until the model
is closed. Prepare the local `.pnpu` files using the
[model setup guide](../docs/MODEL_SETUP.md#folder-layout).

### Ordered messages and media

`messages` is required. Pass a nonempty list or tuple of dictionaries containing
exactly `role` and `content`. An optional initial `system` message precedes
alternating `user` and `assistant` messages. The final message is `user`.
Plain text content is a string. Mixed content is an ordered list or tuple of
items containing `type` and its matching field.

| Item | Value | Example |
| --- | --- | --- |
| `text` | String without template control markers such as `<|` | `{"type": "text", "text": "Describe both pictures."}` |
| `image` | Local JPEG/PNG path as `str` or text-valued `os.PathLike` | `{"type": "image", "image": "examples/assets/first-red-square.png"}` |
| `video` | Local video file path (`mp4`, `mov`, `mkv`, `webm`, `avi`; visual frames only, decoded via bundled LGPL FFmpeg in `sdk/lib/ffmpeg/`; pass audio separately via `audio` items) with optional per-item `video_options` (`sampling`, `fps`, `max_frames`, `min_frames`, `start_s`, `end_s`) | `{"type": "video", "video": "examples/assets/shapes_speech.mp4"}` |
| `audio` | Local WAV, FLAC, or MP3 path as `str` or text-valued `os.PathLike` | `{"type": "audio", "audio": "examples/assets/speech.wav"}` |

Media belongs in user messages. Item order determines media placement. The SDK
prepares inputs and decodes the generated answer. When no leading `system`
message is supplied, the SDK uses the default system prompt
`"You are a helpful assistant."`. Pass an initial `{"role": "system", "content": "..."}`
message on the first turn to customize it (the bundled image/audio examples use
the original Omni multimodal system prompt). Leading and trailing whitespace in
the system prompt is stripped before rendering; passing an empty or
whitespace-only string renders an empty system prompt rather than using the
default. Template control markers such as `<|` raise `InputError`. With
`past_key_values`, a `system` message is accepted only on the first turn
(passing one on a cached continuation raises `InputError`). `cache.rebuild()`
is unsupported in this PNPU SDK (`capabilities["cache_rebuild"] == False`,
raises `UnsupportedFeatureError`); use `cache.reset()` and re-seed history with
`cache_seed_history` to change the system prompt or trim turns. Instructions and response-language preferences can be
expressed in message text.

- Each user message accepts up to eight images and one audio file, within the
  shared context budget. See [single/multiple images](../examples/python/02_image_chat.py),
  [audio](../examples/python/03_audio_chat.py) and [video](../examples/python/04_video_chat.py).
- Images must be JPEG or PNG, at most 40 megapixels each. The model uses fixed
  image-size buckets. Per-request resizing or visual-token-budget controls are
  outside the public generation interface.
- Audio accepts WAV, FLAC, or MP3 files with 1–8 channels at 8–192 kHz.
  The SDK downmixes and resamples to mono 16 kHz as needed. Duration must be
  0.025–20 seconds. A conforming PCM16 or float32 WAV is used as supplied.
- The context window is configurable via `context_length` (`"auto"` resolves to
  `8192`, range `[512, 32768]`), with `context_usable_tokens == context_capacity`.
  Input, media, history and reserved output share that budget.
  Over-budget requests fail; the SDK does not compress, summarize, or implicitly
  truncate history or drop media.
- Each call handles one conversation. Generated speech, remote media URLs
  and multi-sample batching are unsupported.

### Generation parameters

`generate()` and `generate_stream()` accept the same keyword-only controls.
Omitted values or `None` resolve to the defaults below for each call. Request
overrides apply only to that call.

| Parameter | Type | Default / allowed values | Effect |
| --- | --- | --- | --- |
| `max_new_tokens` | `int` or `None` | `None` (default) imposes no artificial short cap and generates until EOS or the context usable limit. Explicit values must be a positive integer fitting the shared context budget. | Maximum newly generated text tokens, excluding input. |
| `do_sample` | `bool` or `None` | `None` resolves to `False` (fixed greedy default; not overridden by packed model configs). | Select greedy decoding or sampling. |
| `temperature` | Finite `int`/`float` or `None` | `None` resolves to `1.0`. Explicit values must be positive and require `do_sample=True`. | Scale the sampling distribution. |
| `top_p` | Finite `int`/`float` or `None` | `None` resolves to `1.0`. Range `(0, 1]`; explicit values require `do_sample=True`. | Cumulative-probability filter. `1` disables filtering. |
| `top_k` | `int` or `None` | `None` resolves to `0` (disabled). Range `0..2147483647`; explicit values require `do_sample=True`. | Ranked candidate filter. `0` disables filtering. |
| `repetition_penalty` | Finite `int`/`float` or `None` | `None` resolves to `1.0` (disabled). Must be positive. | Penalize every token in the penalty window (below). `1` disables the penalty. |
| `presence_penalty` | Finite `int`/`float` or `None` | `None` resolves to `0.0` (disabled). Range `[-2, 2]`. | Subtract a fixed amount from generated tokens in the penalty window (OpenAI semantics). |
| `frequency_penalty` | Finite `int`/`float` or `None` | `None` resolves to `0.0` (disabled). Range `[-2, 2]`. | Subtract an amount per occurrence of generated tokens in the penalty window (OpenAI semantics). |
| `seed` | `int` or `None` | `None` resolves to `42`. Range `0..4294967295`. | Random seed for `do_sample=True`; the same seed and input give the same text. Ignored by greedy decoding. |
| `thinking` | `bool` | `False`. This model accepts only `False`. | `True` raises `UnsupportedFeatureError`. Result `thinking` remains `""`. |
| `return_audio` | `bool` | `False`. This model accepts only `False`. | `True` raises `UnsupportedFeatureError`. Result audio remains `None`. |
| `past_key_values` | This SDK's `DynamicCache` or `None` | `None` starts an independent request. | Pass a cache explicitly for cross-turn reuse. |

Booleans are rejected for numeric controls. Explicit `temperature`, `top_p` or
`top_k` with effective `do_sample=False` raises `InputError`, even when the
explicit value matches its default. Set `do_sample=True` on the same call.
Penalties also apply to greedy decoding: the logits are penalized before the
argmax. The penalty window is the last 64 tokens of the request's full input
(system prompt, cached history, this turn, chat template tokens and media
placeholders) followed by the tokens generated so far; `repetition_penalty`
counts every token in it, `presence_penalty` and `frequency_penalty` only the
generated ones. Each call starts from its own seed and an empty window, so the
same request gives the same text alone or alongside concurrent requests. Omitted or `None` sampling arguments always resolve to the fixed universal
greedy defaults (`default_do_sample=False`, `default_temperature=1.0`,
`default_top_p=1.0`, `default_top_k=0`, `default_repetition_penalty=1.0`) and
unlimited output length (`default_max_new_tokens=None`) in `model.capabilities`;
packed model configurations do not override API defaults. The upstream
`Qwen/Qwen2.5-Omni-3B` `generation_config.json` / `config.json` (Thinker) do not
specify recommended sampling values. With `do_sample=True`, sampling is active using the default `temperature=1.0`,
`top_p=1.0`, and `top_k=0` unless overridden; passing any individual sampling
override (`temperature`, `top_p`, or `top_k`) with `do_sample=True` enables
sampling without needing to pair `temperature` and `top_k`. Unsupported generation keywords raise `TypeError`.
Select the controls declared in `model.capabilities`.

Within an open model, request sampling with the desired overrides:

```python
result = model.generate(
    [{"role": "user", "content": "Name three fruits briefly."}],
    max_new_tokens=256,
    do_sample=True,
    temperature=0.7,
    top_p=0.9,
    top_k=20,
    repetition_penalty=1.1,
)
print(result.text)
```


### Token planning

`model.count_tokens(...)` uses the same messages, media sizing and
`max_new_tokens` default as generation. Pass `past_key_values` to include
its cached turns. Counting reserves the model while it prepares inputs but
runs no inference and leaves the cache unchanged, including an unbound cache.

The returned mapping contains `fits` (boolean), `input_tokens` (total logical
input including history, media and fixed prefix), `cached_tokens` (reused
prefix/history), `new_prefill_tokens`, `prefix_tokens`, `reserved_output_tokens`,
`context_capacity` and `context_usable_tokens`. It also reports `media_tokens`,
`image_count`, `audio_count`, `image_tokens`, `audio_tokens`, `vision_buckets`
(ordered bucket names) and `vision_bucket` (first bucket or empty string).
Counts are integers. `fits=False` means the request exceeds the usable budget,
including input longer than the context; that is not an error. Invalid input,
cache binding or output budget raises `InputError`. See [Errors](#errors).

`model.capabilities` declares `default_system_prompt` (`"You are a helpful assistant."`),
`thinking_history` (`"upstream"`), and the boolean flags `multi_turn`, `cross_turn_cache`,
`cache_seed_history` (`True`: an empty cache accepts optional system and multi-turn
history on its first call), `cache_query`, `cache_snapshot`, `cache_rebuild` (`False` — unsupported on PNPU; use `cache.reset()` + `cache_seed_history`), `cache_reset`,
`cache_turn_rollback`, `thinking` (`False`), `token_count` and `generation_statistics`,
plus `inputs`, `outputs`, `image_formats`, `audio_formats`, `max_images_per_message`,
`max_audio_per_message`, `context_capacity` and `context_usable_tokens`.

## Results and cleanup

### `GenerationResult`

`generate()` returns an immutable `GenerationResult`. Streaming produces
immutable `GenerationUpdate` values and provides its final `GenerationResult`
through `stream.result` after completion or successful close.

| Field | Type | Meaning |
| --- | --- | --- |
| `result.text` | `str` | New answer text for this call. |
| `result.thinking` | `str` | Empty string (`""`); this model does not emit thinking text. |
| `result.audio` | `None` | This model outputs text. |
| `result.finish_reason` | `str` | `stop` for normal completion, `length` for an output-budget stop, or `cancelled` for confirmed cancellation. |
| `result.statistics` | Read-only mapping | Token usage, timings and effective generation settings for this request. Native timings of the turn: `lm_ttft_ms`, `prefill_tokens_per_second`, `decode_tokens_per_second`, `cached_tokens`, `new_prefill_tokens`, `generated_tokens`, `vision_ms`, `audio_encode_ms` and `total_native_request_ms` (keys present when measured). |
| `update.delta` | `str` | Unicode text added by this update. |
| `update.text` | `str` | Cumulative generated text. |
| `update.finish_reason` | `None` or `str` | `None` during generation, then the actual terminal reason. |
| `update.thinking_delta` | `str` | Empty string (`""`); this model does not emit thinking text. |
| `update.thinking` | `str` | Empty string (`""`); this model does not emit thinking text. |
| `update.audio_delta` | `None` | This model streams text. |

A fully consumed stream delivers exactly one terminal update. Concatenated text
increments agree with the final answer. Reading `stream.result` before completion
or close raises `BusyError`. Inference errors propagate as exceptions.


Statistics are detached from the model and can be read after closing it. Counts
include `context_tokens` and `new_prefill_tokens`, which correspond to the token
plan, plus prompt, media, generated and cached token counts. Timing fields use
milliseconds. Standalone dialogs and the caches that reuse them measure
`lm_ttft_ms` from query submission through sampling the first token.
`decode_tokens_per_second` measures the rate between the first and last sampled
tokens when at least two are sampled. Profiled dialogs report the backend's
token timings. `generation_config` contains the resolved generation options.
Fields depend on the input and the stages completed, so check for a key before
reading an optional metric.

### Errors

| Exception | Typical cause | Caller action |
| --- | --- | --- |
| `InputError` | Invalid structure, path, numeric value, budget or a failed cache. Context-limit rejections set `code="context_length_exceeded"`. | Correct the request or shorten/rebuild history. Use a new cache after a failed one. |
| `UnsupportedFeatureError` | Unsupported media format, speech output or backend control. | Use a capability supported by the loaded model. |
| `BusyError` | An active operation owns the model/cache, or the final result is unavailable. | Finish/close the owning operation before retrying. |
| `ClosedError` | A closed resource or a handle inherited after fork. | Create resources in the current process. |
| `InferenceError` | Native inference failure. | Preserve the error, close affected resources and reopen the model as needed. |
| `ResourceError` | Model package resources are missing, invalid, or unreadable. | Check the model directory and download the target for your device. |
| `BackendError` | The native backend rejected a setting or operation. | Check the Runtime settings and capture the backend diagnostics. |
| `InternalError` | Unexpected SDK failure. | Capture the error and release the affected resources. |
| `TypeError` | Unknown public keyword or calling the model constructor directly. | Use a documented signature and `from_pretrained()`. |

SDK-specific errors derive from `OmniError`. Native errors can expose `operation`,
`native_code` and optional `code` (such as `"context_length_exceeded"`). Keep these
diagnostics with the failing request. Every SDK
exception has a read-only `category` attribute (`input`, `unsupported`, `busy`,
`closed`, `resource`, `backend`, `internal`); both `InferenceError` (code 5) and
`BackendError` (code 7) share the `backend` category.

### Lifecycle

#### Streaming and early exit

A short normal-streaming example keeps the model open until the stream closes:

```python
with LanguageModel.from_pretrained(
    "models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu",
    mmproj_file="models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu",
) as model:
    with model.generate_stream(
        [{"role": "user", "content": "Explain on-device AI briefly."}],
        max_new_tokens=512,
        do_sample=False,
        repetition_penalty=1.0,
    ) as stream:
        for update in stream:
            print(update.delta, end="", flush=True)
    print()
```

For early exit, leave the stream context after the first nonempty increment:

```python
with LanguageModel.from_pretrained(
    "models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu",
    mmproj_file="models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu",
) as model:
    with model.generate_stream(
        [{"role": "user", "content": "Write a long story about a robot."}],
        max_new_tokens=512,
        do_sample=False,
        repetition_penalty=1.0,
    ) as stream:
        for update in stream:
            print(update.delta, end="", flush=True)
            if update.delta:
                break
    result = stream.result
    print(result.text, result.finish_reason)
```

Closing requests cancellation and waits for in-flight native work before releasing
its resources. An interrupted request reports `cancelled`; `result.text` is the
answer kept in the cache, which is everything the backend produced before
cancellation took effect and may extend past the updates already consumed.
Applications should display `result.text` after `close()` so the shown answer
matches the cache. A stream closed before its first iteration never runs and
leaves the cache unchanged. A request that already finished keeps its actual
terminal result.
A release failure raises an exception. Retry close before reusing or releasing
related resources. The stream is single-use and single-consumer.

#### Cache state and ownership

Create `DynamicCache()` for a new conversation and pass the same object as
`past_key_values` on each turn. It starts empty and binds to the model instance
and process on first use. The first cached call accepts an optional system and either one user message or
complete prior user/assistant history (`cache_seed_history=True`). Later calls pass
only the new user message and its media.
Repeated history and a replacement system in a continuation are rejected.

A `stop` result commits the turn. A `length` result or a cancellation also keeps
the turn (`capabilities["cache_turn_rollback"]`): the cache holds the user message
and `result.text` (everything the backend produced before the limit or
cancellation took effect), closed as an assistant message. After cancellation,
`result.text` may extend past the streamed updates already consumed, so
applications should display `result.text` after `close()` to stay aligned with
the cache. A cancellation before any text keeps the user message with an empty
answer. A recoverable execution failure rolls the turn back: the cache returns to
the state before that turn and stays usable for the next user message. An input
validation error before execution also preserves the cache. If the cache cannot
be kept or rolled back, `cache.query()` reports `valid=False`; start a new cache
from application history. See the [multi-turn example](../examples/python/05_multi_turn.py).

Without `past_key_values`, calls are independent. Applications can explicitly
supply complete user/assistant history for an uncached multi-turn conversation.

Finish streams, close caches, close models, then close any caller-owned Runtime.
Models release their default Runtime. Explicit Runtime objects stay caller-owned.
Model and cache contexts call `close()` on exit. Repeated successful close is
safe. When `max_concurrency=1`, overlapping requests on the same model raise `BusyError`; when `max_concurrency > 1`, concurrent requests on separate caches (or stateless calls) are allowed, while overlapping requests on the same cache or premature close of an active model/cache raise `BusyError`. Cross-model caches are rejected. Handles inherited after fork are
rejected. Create SDK objects independently in the destination process.



### Video input and preprocessing

The model supports local video input (`"video"` in `capabilities["inputs"]`) in `"frames"` preprocessing mode, extracting visual frames only (`temporal_patch_size=2`, two frames per visual unit; `audio_included` is `False` and `estimated_audio_tokens` is `0`). If a video has an audio track, pass it separately via an `"audio"` content item.

| Method | Purpose | Return |
| --- | --- | --- |
| `model.inspect_video(path)` | Fast container metadata probe without pixel decoding (`format`, `codec`, `width`, `height`, `fps`, `duration_s`, `frame_count`, `keyframe_count`, `has_audio`, `size_bytes`, `probe_ms`) | `dict` |
| `model.preprocess_video(path, *, video_options=None, include_frames=False)` | Plan and decode video frames without invoking the vision encoder or LM; when `include_frames=True`, populates `frames` as an RGB8 `numpy.ndarray` of shape `(N, H, W, 3)` | `VideoPreprocessResult` |
| `model.count_tokens(messages, *, video_options=None, ...)` | Estimate prompt and video/audio token budgets via container probing and frame planning without pixel decoding | Read-only mapping |

`generate()`, `generate_stream()`, `count_tokens()`, and `preprocess_video()` accept `video_options: dict | None = None` (and per-item `"video_options"` inside a `"video"` content item overrides request-level options):

| Key | Type | Default | Range / values | Notes |
| --- | --- | --- | --- | --- |
| `sampling` | `str` | `"fps"` | `"fps"`, `"uniform"`, `"keyframes"` | Frame sampling strategy |
| `fps` | `float` | `1.0` | `[0.05, 60.0]` | Target sampling rate for `"fps"` mode |
| `max_frames` | `int` | `16` | `[2, 32]` | Maximum decoded frames (paired into `max_frames // 2` visual units) |
| `min_frames` | `int` | `2` | `[1, 32]`, `<= max_frames` | Minimum decoded frames (aligned to a multiple of 2) |
| `start_s` | `float \| None` | `None` | `>= 0.0` | Optional clip start time in seconds |
| `end_s` | `float \| None` | `None` | `> 0.0`, `> start_s` | Optional clip end time in seconds |

Unsupported or cross-mode keys (such as `target_canvases`, `group_size`, `images_per_group`) raise `UnsupportedFeatureError`. Invalid types or out-of-range values raise `InputError`. When a video is processed, `result.statistics` includes `video_preprocess_ms`, `video_count`, `video_frames`, `video_units`, and `video_tokens`.

#### Context management and snapshots

| Operation | Parameters and result |
| --- | --- |
| `cache.query()` | Returns a read-only mapping with `turns`, `logical_history_tokens`, `system_tokens`, `turn_tokens` (read-only tuple of per-turn token counts from oldest to newest, including chat template tokens, satisfying `system_tokens + sum(turn_tokens) == logical_history_tokens`), `context_capacity`, `context_usable_tokens`, `remaining_tokens`, and `valid` (on an unbound cache all counts are `0` and `turn_tokens` is `()`; on a bound cache after `reset()`, `turns`, `logical_history_tokens`, and `system_tokens` are `0` and `turn_tokens` is `()`, while `context_capacity`, `context_usable_tokens`, and `remaining_tokens` reflect the bound model's capacity). |
| `cache.reset()` | Clears the entire conversation (including the system prompt and all turns) immediately without invoking the NPU, leaving the cache empty and `valid=True` (recovers a previously invalidated cache). With `max_concurrency > 1`, only clears this cache's slot without affecting other sessions. Raises `BusyError` while an operation is active on this cache/model or `ClosedError` on a closed cache. Combine with `cache.query()` and `cache_seed_history` to trim and re-seed history explicitly. |
| `cache.save(path)` | Pass a new local directory path as a `str` or text-valued `os.PathLike`. The idle cache must have a completed turn. Returns read-only `path` (absolute destination string), `total_bytes`, `save_ms` and `history_tokens`. An existing or unwritable destination raises `ResourceError`. |
| `DynamicCache.load(path, model)` | Pass the saved directory path and an open `LanguageModel` with the matching model package. Returns a separate cache bound to that model instance in the calling process, ready for the next user message. Loading restores the exact KV cache and image positions without recomputing history; it takes milliseconds when the model has an idle conversation slot (closed caches return theirs). Snapshots saved by earlier SDK versions still load. An unavailable directory raises `ResourceError`. An invalid or incompatible snapshot raises `InputError`. |
| `cache.rebuild(*, system=None, retain_from_turn)` | **Unsupported on PNPU** (`capabilities["cache_rebuild"] == False`). Calling it raises `UnsupportedFeatureError`. Use `cache.reset()` followed by re-seeding trimmed history via `cache_seed_history` instead. |

Snapshots contain private conversation data. Save them in a private location
and load snapshots from trusted sources. Keep the directory intact and manage
its lifetime separately from the model and cache. A snapshot can be loaded in a
new process with a matching model package. Cache handles remain process-local.

Query, reset, save, and load require the relevant resources to be idle and
raise `BusyError` during a conflicting operation or `ClosedError` for a closed
or inherited handle (`cache.rebuild()` always raises `UnsupportedFeatureError`
on PNPU). Close each cache returned by `DynamicCache.load()` separately,
before closing the model. Read-only mappings are ordinary Python values and
require no release.

## Advanced

### Complete examples and Runtime

The [examples index](../examples/README.md) links seven numbered, directly
runnable Python scripts covering text and streaming (`01_text_chat.py`),
single/multiple images (`02_image_chat.py`), audio (`03_audio_chat.py`),
video chat and preprocessing (`04_video_chat.py`), multi-turn KV cache and
context reset (`05_multi_turn.py`), concurrent sessions (`06_concurrency.py`),
and tool calling and structured output (`07_tool_calling.py`). The [SDK integration guide](README.md) links back to
this reference. Hardware configuration and explicit Runtime ownership are described
in [Runtime](RUNTIME_API.md).

### C integration

The [C ABI guide](../docs/C_ABI.md), [public header](include/qwen25_omni.h)
and [C example](../examples/c/infer_chat.c) cover direct native integration.

### Tool calling and structured output

`model.capabilities` reports `tools=True`, `parallel_tool_calls=True`, `tool_format="qwen3"`, and `response_format=["text", "json_object", "json_schema"]`.

`generate()` and `generate_stream()` accept the following optional keyword arguments (omitting them has zero overhead and preserves identical greedy output):

| Parameter | Type | Default | Effect |
| --- | --- | --- | --- |
| `tools` | `list[dict] \| None` | `None` | OpenAI-format function tool definitions (`{"type": "function", "function": {"name", "description", "parameters"}}`). |
| `tool_choice` | `str \| dict \| None` | `None` (`"auto"`) | `"auto"`, `"none"`, `"required"`, or `{"type": "function", "function": {"name": "..."}}`. |
| `parallel_tool_calls` | `bool \| None` | `None` (`True`) | Set `False` to constrain generation to at most one tool call per turn. |
| `response_format` | `dict \| None` | `None` (`{"type": "text"}`) | `{"type": "text"}`, `{"type": "json_object"}`, or `{"type": "json_schema", "json_schema": {"name": "...", "schema": {...}}}`. Cannot be combined with active `tools`. |

- **Results and streaming**: `GenerationResult.tool_calls` returns a flat list of `{"id", "name", "arguments"}` dicts and sets `finish_reason="tool_calls"` when tool calls are emitted. During `generate_stream()`, `GenerationUpdate.tool_call_deltas` yields streaming deltas `[{"index", "id", "name", "arguments"}]`.
- **Multi-turn KV cache reuse**: After a turn finishes with `finish_reason="tool_calls"`, `DynamicCache` commits the turn normally. Pass the tool result(s) as `[{"role": "tool", "tool_call_id": tc["id"], "name": tc["name"], "content": "..."}]` on the next call with the same `past_key_values=cache` to reuse the cached KV (`cached_tokens > 0`). Stateless multi-turn requests also accept `assistant` messages with `tool_calls` followed by `role="tool"` messages.
- **Token counting**: `count_tokens(..., tools=..., tool_choice=..., parallel_tool_calls=...)` includes the rendered tools system prompt in `input_tokens`.
- **Recommended sampling**: Upstream `Qwen/Qwen2.5-Omni-3B` `generation_config.json` and `README.md` specify no sampling overrides and default to greedy decoding (`do_sample=False, repetition_penalty=1.0`). Omitting sampling parameters in SDK/API calls always uses the fixed universal greedy default and unlimited output length.

### Per-request `prefill_error_threshold`

`generate()` and `generate_stream()` accept `prefill_error_threshold: int | None = None` alongside sampling parameters (integer range `0..99`; `None` or `0` disables adaptive residual compensation for full-speed prefill; `1..99` sets the activation quantization L1 relative error percentage threshold, e.g. `10` or `20` for higher precision). Each request applies the value statelessly without reloading, resets to `0` when omitted or `None`, works with both greedy and sampled decoding, and reports the effective integer in `result.statistics["prefill_error_threshold"]`. Passing a non-integer, boolean, or out-of-range value raises `InputError`.
