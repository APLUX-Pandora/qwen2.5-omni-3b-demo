# C ABI

`sdk/include/qwen25_omni.h` · `sdk/lib/libqwen25_omni.so` · Native inference with the local encrypted model package.

## Build and link

From the Demo root, compile against the shipped header and library; the library carries its PNPU runtime:

Follow the [SDK installation steps](../sdk/README.md#install) in the active Python environment before compiling. For deployments without Python, put the wheel's Runtime shared library where the system loader can find it.

```bash
runtime_dir=$(python -c "import pathlib,pandora_runtime; print(pathlib.Path(pandora_runtime.__file__).parent)")
cc -std=c99 -I sdk/include your_app.c -L sdk/lib -L"$runtime_dir" -Wl,--no-as-needed -l:libpandora_runtime.so.5 -Wl,--as-needed -Wl,-rpath,"$runtime_dir" -lqwen25_omni -Wl,-rpath,'$ORIGIN/sdk/lib' -o your_app
```

## Lifecycle

```text
Runtime → model → optional cache → request → execute → result
                                     release request → close cache → close model → close Runtime
```

For tensor input, open a processor, prepare a batch, and create the request from the batch views. Release the batch after request creation returns. The processor can be used to prepare inputs without opening the model. Supply `q25o_json_options` with the correct structure size, ABI version, and UTF-8 JSON length. Pass `NULL` as the Runtime handle to apply the default settings. To use explicit settings, see [Runtime](../sdk/RUNTIME_API.md) and [the shared C header](../sdk/include/pandora_runtime.h). Keep the supplied handle valid until model loading returns. The loaded model takes its own reference.

## Functions

| Function | Purpose | Returns |
| --- | --- | --- |
| `pandora_runtime_create`, `pandora_runtime_get_status`, `pandora_runtime_destroy` | Create a Runtime, query hardware settings, or release the caller’s reference | Status |
| `pandora_runtime_last_error` | Read the last Runtime error on this thread | Borrowed message |
| `q25o_upstream_api_revision` | Report the native tensor API revision | Revision number |
| `q25o_model_open`, `q25o_model_query`, `q25o_model_close` | Open the model, read capabilities and state, or close it | Status |
| `q25o_video_inspect` | Probe local video container metadata (`path`, `format`, `codec`, `width`, `height`, `fps`, `duration_s`, `frame_count`, `keyframe_count`, `has_audio`, `size_bytes`, `probe_ms`) without pixel decoding. | Status |
| `q25o_video_preprocess` | Plan and decode video frames (visual-only, via bundled LGPL FFmpeg in `sdk/lib/ffmpeg/`) according to `video_options` (`sampling`, `fps`, `max_frames`, `min_frames`, `start_s`, `end_s`); when `include_frames` is `true`, returns a batch handle with a `Q25O_U8` tensor `frames` of shape `[N, H, W, 3]` (read via `q25o_batch_tensor`, free via `q25o_batch_close`). Unsupported keys return `Q25O_UNSUPPORTED`; invalid ranges return `Q25O_INPUT`. | Status |
| `q25o_model_count`, `q25o_model_count_tensors` | Check token budget for messages or prepared tensors | Status |
| `q25o_processor_open`, `q25o_processor_close` | Open or close a processor for tokenization and media preprocessing | Status |
| `q25o_processor_template`, `q25o_processor_decode` | Render/tokenize messages or decode token IDs | Status |
| `q25o_processor_process`, `q25o_batch_tensor`, `q25o_batch_close` | Prepare, inspect, and release an input tensor batch | Status |
| `q25o_cache_create`, `q25o_cache_query`, `q25o_cache_reset`, `q25o_cache_close` | Create, inspect, reset, or close one model's cache | Status |
| `q25o_cache_save`, `q25o_cache_load` (`q25o_cache_fork` unsupported) | Save an idle completed cache or restore a cache; `q25o_cache_fork` is unsupported on PNPU (returns `Q25O_UNSUPPORTED` — use `q25o_cache_reset` + `cache_seed_history`) | Status |
| `q25o_request_create`, `q25o_request_create_tensors`, `q25o_request_plan` | Create a request from messages or tensors and inspect its token plan | Status |
| `q25o_request_execute`, `q25o_request_execute_v2`, `q25o_request_cancel`, `q25o_request_result`, `q25o_request_release` | Execute (text callback or structured v2 event callback), cancel, read the result, and release the request | Status |
| `q25o_last_error` | Read the last error on this thread | Borrowed JSON |
| `q25o_buffer_free` | Release an SDK-allocated result buffer | Void |

Prepared tensors are contiguous row-major views. Image inputs use unsigned 8-bit HWC RGB, and audio inputs use mono float32 at 16 kHz. Name the inputs by modality and index, such as `image_0` and `audio_0`. The result JSON contains `sequences`, `text`, `finish_reason`, and `statistics`. The C request defaults use greedy decoding (`do_sample=false`, `temperature=1.0`, `top_p=1.0`, `top_k=0`, `repetition_penalty=1.0`) and unlimited output length until EOS or the usable context limit.

### JSON options

Options are UTF-8 JSON objects. The length excludes the terminating NUL. An
optional generation value may be omitted or set to JSON `null` for its default.

| Function | Required keys | Optional keys and defaults |
| --- | --- | --- |
| `q25o_model_open` | `model_file` (string) | `mmproj_file` (string, optional for multimodal inputs), `context_length` (`"auto"` or integer in `[512, 32768]`, default `"auto"` = `8192`), `kv_cache_type` (`"auto"`, `"q8_0"`, `"f16"`, default `"auto"` = `"q8_0"`), `max_image_tokens` (`"auto"` or `[64, 4096]`, default `"auto"` = `1024`), `max_video_tokens` (`"auto"` or `[128, 4096]`, default `"auto"` = `1500`), `max_concurrency` (`[1, 64]`, default `1`), `async_init` (boolean, default `true`), `load_threads` (`[1, 8]`, default `3`; normalized to `1` when `async_init` is `false`). |
| `q25o_request_create`, `q25o_model_count` | One of `messages` (array) or `prompt` (string) | Generation options below. `cache_handle` (integer) selects a cache from this model. `images` (string or array of strings) and `audio` (string) are local paths (JPEG/PNG images, WAV/FLAC/MP3 audio) for the final user message and cannot be combined with media in `messages`. |
| `q25o_request_create_tensors`, `q25o_model_count_tensors` | None. Pass the prepared tensor views as separate C arguments. | Generation options below and `cache_handle` (integer) from the same model. |
| `q25o_cache_save` | `path` (string), a new destination directory | None |
| `q25o_cache_load` | `path` (string), a saved snapshot directory | None |
| `q25o_cache_fork` | **Unsupported on PNPU** (returns `Q25O_UNSUPPORTED`; `cache_rebuild` is `false`) | Use `q25o_cache_reset` + `cache_seed_history` instead. |
| `q25o_processor_template` | `conversation` (array), with the message structure below | `add_generation_prompt` (boolean, default `false`). When true, the last message must be from the user. Media items mark where tensors are inserted during processing. |
| `q25o_processor_process` | `text` (string), the rendered template | None. Supply media tensors as separate C arguments, in modality order with zero-based names. |
| `q25o_processor_decode` | `sequences` (array of integer token arrays) | `skip_special_tokens` (boolean, default `false`). |

Each message has a string `role` and a `content` value. Start with an optional
`system` message, then alternate `user` and `assistant`. A generation request
ends in `user`. Use a plain string for text or an ordered array of objects.
Each object has `type` equal to `text`, `image`, or `audio` and a same-named
member with its text or local media path. The template function only uses the
type for media placeholders. The processor receives media data separately. Only user messages may contain
media. Omitting an initial `system` message uses the default system prompt
`"You are a helpful assistant."`. Passing an initial `system` message replaces
it; leading and trailing whitespace is stripped before rendering, an empty or
whitespace-only string renders an empty system prompt (distinct from omitting
`system`), and template control markers such as `<|` return `Q25O_INPUT`. The first cached generation accepts an optional `system` message and either one
`user` message or full prior `user`/`assistant` history (`cache_seed_history`).
Cached continuations take one new `user` message only (passing `system` or
repeated history returns `Q25O_INPUT`). `q25o_cache_fork` is unsupported in this PNPU SDK (`cache_rebuild` is `false`,
returns `Q25O_UNSUPPORTED`); use `q25o_cache_reset` and re-seed history via
`cache_seed_history` instead.

| Generation key | Type and allowed values | Default |
| --- | --- | --- |
| `max_new_tokens` | Positive integer, subject to the context budget | `null` (unlimited until EOS or usable context limit) |
| `do_sample` | Boolean | `false` (greedy) |
| `temperature` | Finite number greater than zero when explicitly passed | `1.0` |
| `top_p` | Number in `(0, 1]` | `1.0` |
| `top_k` | Nonnegative 32-bit signed integer. Zero disables top-k filtering. | `0` |
| `repetition_penalty` | Finite number greater than zero | `1.0` |
| `frequency_penalty`, `presence_penalty` | Finite numbers in `[-2, 2]`, applied to generated tokens in the penalty window | `0.0` |
| `seed` | Integer in `[0, 4294967295]`; random seed for `do_sample=true`, ignored by greedy decoding | `null` (seed 42) |
| `use_cache` | Boolean. False recomputes context for inference. | `true` |

Omitted or `null` generation keys always resolve to the fixed universal greedy
defaults (`do_sample=false`, `temperature=1.0`, `top_p=1.0`, `top_k=0`,
`repetition_penalty=1.0`) and unlimited output length (`default_max_new_tokens=null`),
reported via `default_*` fields in `q25o_model_query` (packed model configs do
not override API defaults). Explicit non-null `temperature`, `top_p`, or `top_k`
requires `"do_sample": true`. Penalties also apply to greedy decoding. Their
window is the last 64 tokens of the request's full input (cached history and
media placeholders included) followed by the generated tokens;
`repetition_penalty` counts every token in it, the other two only generated
tokens. A request gives the same output alone or with concurrent requests.
Count calls report `fits` for the requested output budget.

### JSON results

| Function | Fields |
| --- | --- |
| `q25o_model_query` | Model capabilities in `inputs`, `outputs`, `multi_turn`, `cross_turn_cache`, `cache_seed_history`, `cache_query`, `cache_snapshot`, `cache_rebuild`, `cache_reset`, `cache_turn_rollback`, `thinking`, `thinking_history`, `default_system_prompt`, `token_count`, `generation_statistics`, `text_streaming`, `max_images_per_message`, `max_audio_per_message`, `max_video_per_message`, `video_formats`, `video_preprocessing`, `mixed_image_audio`, `multimodal_messages`, `generation_parameters`, `use_cache_values`, and `do_sample_values`. The loaded model reports `target`, `lm_shards`, `position_revision`, `encrypted_graphs_required`, `max_concurrency`, `async_init`, `context_capacity`, `context_usable_tokens`, and `context_buckets`. Generation defaults use the `default_` prefix. The worker reports `cpu_ids`, `model_worker_tid`, `worker_observed_cpu_ids`, and `worker_affinity_match`. |
| `q25o_request_plan` | Integer `input_tokens`, `cached_tokens`, `new_prefill_tokens`, `context_capacity`, and `context_usable_tokens`. Read before executing the request. |
| `q25o_model_count`, `q25o_model_count_tensors` | Plan fields plus `media_tokens`, `image_tokens`, `audio_tokens`, `reserved_output_tokens`, and boolean `fits`. The message path also returns `image_count`, `audio_count`, `vision_buckets`, `vision_bucket`, and `prefix_tokens`. |
| `q25o_request_result` | `text` (newly generated text), `sequences` (input and generated token IDs), `finish_reason` (`stop`, `length`, or `cancelled`), and `statistics` (object). |
| `q25o_cache_query` | `valid`, `turns`, `logical_history_tokens`, `system_tokens`, `turn_tokens` (array of per-turn token counts from oldest to newest satisfying `system_tokens + sum(turn_tokens) == logical_history_tokens`), `pending_eos_tokens`, backend occupancy `n_past`, `context_capacity`, `context_usable_tokens`, `remaining_tokens`, `history_bytes`, `kv_logical_payload_bytes` and `kv_capacity_logical_payload_bytes`. `snapshot_restore` holds restore diagnostics when available. |
| `q25o_cache_save` | `path`, `total_bytes`, `save_ms`, `turns`, `n_past`, and `history_tokens`. |
| `q25o_processor_template` | `text` (rendered template) and `input_ids` (integer token array). |
| `q25o_processor_decode` | Array of strings, one per input sequence. |

Generation statistics include `context_tokens`, `new_prefill_tokens`,
`media_tokens`, and `generation_config` with the resolved sampling settings
when generation is reached. Further timing, token and cache counters depend on
the request and how far execution progressed.


### Token planning and cache operations

Message and tensor count calls reserve the model while preparing input. They
run no inference and leave cache history unchanged. Use `fits` to check the
usable budget; input longer than the context reports `fits=false`. Invalid
options, cache binding or output budget return `Q25O_INPUT`.

Save requires an idle, valid cache with a completed turn and a new destination
directory. If the destination cannot be written, save returns `Q25O_RESOURCE`
and leaves the output pointer null. Load accepts a directory saved from the
matching model package, including in a previous process. An unavailable
snapshot directory returns `Q25O_RESOURCE`. An incompatible or invalid
snapshot returns `Q25O_INPUT`. Both saving and loading require the model directory's
`SHA256SUMS` file. If it is missing or unreadable, the operation returns `Q25O_RESOURCE`.
Snapshots contain private conversation data. Keep the directory intact in a
private location and load snapshots from trusted sources.

Reset (`q25o_cache_reset`) requires an idle, open cache and clears the entire
conversation (including the system prompt and all turns) immediately without
invoking the NPU, restoring `valid=true` on an invalidated cache. With
`max_concurrency > 1`, it clears only the target cache's slot without affecting
other active sessions. Calling it during an active request returns `Q25O_BUSY`.

Fork (`q25o_cache_fork`) is unsupported in this PNPU SDK (`cache_rebuild` is
`false` in `q25o_model_query`) and always returns `Q25O_UNSUPPORTED`. To rebuild
or trim conversation history with a different system prompt, call
`q25o_cache_reset` and re-seed the retained history via `cache_seed_history` on
the next request. Context-limit failures return `Q25O_INPUT` with
`error_code="context_length_exceeded"` in `q25o_last_error()`. Invalid input or
an unusable cache returns `Q25O_INPUT`, and an existing save destination returns
`Q25O_RESOURCE`. An active operation returns `Q25O_BUSY`. A closed handle or a
call from a forked process returns `Q25O_CLOSED`. Close each cache returned by
`q25o_cache_load` separately. Free each returned JSON buffer with
`q25o_buffer_free`.

### Tool calling and structured output

- `q25o_model_query` reports `tools: true`, `parallel_tool_calls: true`, `tool_format: "qwen3"`, and `response_format: ["text", "json_object", "json_schema"]`.
- `q25o_request_create` accepts optional `tools` (OpenAI function-tool array), `tool_choice` (`"auto"`, `"none"`, `"required"`, or `{"type":"function","function":{"name":"..."}}`), `parallel_tool_calls` (boolean, default `true`), and `response_format` (`{"type":"text"}`, `{"type":"json_object"}`, or `{"type":"json_schema","json_schema":{"name":"...","schema":{...}}}`). Active `tools` (`tool_choice != "none"`) and structured `response_format` cannot be combined in the same request (`Q25O_INPUT`).
- `messages` supports historical `assistant` messages with `tool_calls` (both OpenAI nested and flat formats) and `role: "tool"` messages (including continuation turns on an active `DynamicCache` after `finish_reason: "tool_calls"`).
- `q25o_model_count` accepts `tools`, `tool_choice`, and `parallel_tool_calls` and accounts for the rendered tools system prompt tokens.
- `q25o_request_execute_v2(request, event_cb, user)` is the backward-compatible v2 execution entry point; it streams borrowed UTF-8 JSON events (`{"type":"text_delta","delta":"..."}` and `{"type":"tool_call_delta","index":0,"id":"...","name":"...","arguments":"..."}`). `q25o_request_execute` keeps its original signature and behavior unchanged.
- `q25o_request_result` includes `tool_calls` (array) and sets `finish_reason` to `"tool_calls"` when one or more tool calls are produced and generation stops normally.

## Error codes

| Code | Meaning | What the caller should do |
| --- | --- | --- |
| `Q25O_OK` | Success | Use the returned result. |
| `Q25O_INPUT` | Invalid input or budget | Correct the request. |
| `Q25O_UNSUPPORTED` | The operation or input is unsupported | Use supported media or settings. |
| `Q25O_BUSY` | The resource is still in use | Finish or release the active operation before retrying. |
| `Q25O_CLOSED` | The handle is closed or inherited across processes | Open a new handle in this process. |
| `Q25O_INFERENCE` | Inference failed during execution | Copy the error and release the affected resources. |
| `Q25O_RESOURCE` | Model resources are missing, invalid, or unreadable | Check the model directory and download the target for your device. |
| `Q25O_BACKEND` | The inference backend rejected a setting or operation | Check the Runtime settings and capture the backend diagnostics. |
| `Q25O_INTERNAL` | Unexpected SDK failure | Capture the error and release the affected resources. |

With `use_cache=true`, a cache stays valid after a `length` or `cancelled`
result: the turn is kept with the user message and the result `text` (everything
the backend produced before the limit or cancellation took effect), so the next
turn continues from that `text` (`cache_turn_rollback`). With `use_cache=false`,
a `length` or `cancelled` turn is not kept and `q25o_cache_query` reports
`valid=false`. After a recoverable execution failure with `use_cache=true`, the
turn is rolled back and the cache is at the state before it. `q25o_cache_query`
reports `valid`. Error JSON from
`q25o_last_error` carries `category` (`input`, `unsupported`, `busy`, `closed`,
`resource`, `backend`, `internal`) next to `message`, `code`, `native_code` and
`operation`.

## Threads and ownership

Handles are process-local. With `max_concurrency=1` (default), requests reserve their model until released; with `max_concurrency > 1`, multiple threads may create and execute concurrent requests on the same model instance while each individual cache remains serialized (`Q25O_BUSY` on concurrent use of the same cache). The text callback runs on the model worker and borrows UTF-8 bytes until it returns. A nonzero callback return requests cancellation. Use the caller thread for blocking model or cache operations.

Processor input views are synchronous borrows. A batch owns the views returned by `q25o_batch_tensor` until the batch closes. Request creation copies its input tensors. Do not close a batch while another thread is borrowing a view.

### Failure and ownership

Initialize each handle output to `0` and each JSON buffer output to `NULL`.
A failed call leaves the initialized output empty. A successful call transfers
ownership of the output to the caller.

| Output | Release after success |
| --- | --- |
| Model from `q25o_model_open` | `q25o_model_close` |
| Cache from `q25o_cache_create` or `q25o_cache_load` (`q25o_cache_fork` is unsupported on PNPU and returns `Q25O_UNSUPPORTED`) | `q25o_cache_close` |
| Request from `q25o_request_create` or `q25o_request_create_tensors` | `q25o_request_release` |
| Processor from `q25o_processor_open` | `q25o_processor_close` |
| Batch from `q25o_processor_process` | `q25o_batch_close` |
| JSON buffer from query, count, plan, result, save, template, or decode | `q25o_buffer_free` |

`q25o_batch_tensor` leaves the view unchanged on failure. On success it borrows
the batch's storage. `q25o_last_error()` returns borrowed, thread-local UTF-8 JSON
after a failure. The object has `message` (string), `code` (SDK status integer),
`native_code` (integer, zero if unavailable), and `operation` (string, possibly empty).
An empty string means there is no recorded error. Copy the borrowed data before
another SDK call on the same thread.

## Example

A complete program is in [examples/c/infer_chat.c](../examples/c/infer_chat.c).

### Single-library PNPU layout and options

`libqwen25_omni.so` statically merges the native PNPU inference core with audio and video preprocessing, and loads the Hexagon DSP runtime libraries from `sdk/lib/pnpu/` at runtime.

- `q25o_model_open` requires `"model_file"` pointing to an encrypted `.pnpu` package (unencrypted or tampered files return `Q25O_INPUT`). Legacy `"model_dir"`, `"target"`, or non-PNPU `"backend"` fields return `Q25O_UNSUPPORTED`.
- `q25o_request_create` accepts optional `"prefill_error_threshold"` (`0..99`, default `0`) alongside sampling parameters.
