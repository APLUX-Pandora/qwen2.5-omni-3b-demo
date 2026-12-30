"""Pandora LM v1 over the single native Qwen2.5-Omni C ABI."""
from collections.abc import Mapping
from dataclasses import dataclass, field
import math
import os
from pathlib import Path
import struct
import threading
import weakref

from ._backend import (_Model as _NativeModel, BusyError, ClosedError, InputError,
                  ResourceError, UnsupportedFeatureError, _freeze, _local_path)


_STATISTIC_KEYS = (
    'prompt_tokens', 'prefix_tokens', 'context_tokens', 'media_tokens',
    'image_count', 'image_tokens', 'audio_count', 'audio_tokens', 'vision_buckets',
    'context_capacity', 'context_usable_tokens', 'new_prefill_tokens',
    'cached_tokens_before', 'cached_tokens_after', 'pending_eos_prepended',
    'generated_tokens', 'generated_tokens_including_eos', 'mrope_grid_count',
    'preprocess_ms', 'vision_ms', 'vision_invoke_ms', 'video_preprocess_ms', 'video_count', 'video_frames', 'video_units', 'video_tokens', 'video_preprocess_observed_cpus', 'audio_invoke_ms_list',
    'lm_ttft_ms', 'decode_tokens_per_second', 'total_native_request_ms',
    'cached_tokens', 'prefill_tokens_per_second', 'audio_encode_ms',
    'prefill_error_threshold', 'generation_config',
)


@dataclass(frozen=True)
class GenerationResult:
    text: str
    audio: object
    finish_reason: str
    statistics: Mapping[str, object] = field(default_factory=dict, repr=False)
    thinking: str = ""
    tool_calls: list = field(default_factory=list)

    def __post_init__(self):
        values = {
            key: self.statistics[key]
            for key in _STATISTIC_KEYS
            if key in self.statistics
            and not (key in ('vision_invoke_ms', 'audio_invoke_ms_list') and not self.statistics[key])
        }
        object.__setattr__(self, 'statistics', _freeze(values))


@dataclass(frozen=True)
class VideoPreprocessResult:
    metadata: object
    bucket: str
    frame_width: int
    frame_height: int
    frame_count: int
    visual_units: int
    estimated_video_tokens: int
    has_audio: bool
    audio_included: bool
    estimated_audio_tokens: int
    effective_start_s: float
    effective_end_s: float
    timestamps_s: tuple
    frame_indices: tuple
    timings: object
    frames: object = None


@dataclass(frozen=True)
class GenerationUpdate:
    delta: str
    text: str
    finish_reason: object = None
    audio_delta: object = None
    thinking_delta: str = ""
    thinking: str = ""
    tool_call_deltas: list = field(default_factory=list)


class DynamicCache:
    """Lazy native KV ownership, bound to one model instance and process."""
    def __init__(self):
        self._pid = os.getpid()
        self._lock = threading.RLock()
        self._owner = self._cache = None
        self._closed = self._active = False
        self._valid = True

    def _check(self):
        if self._pid != os.getpid() or self._closed:
            raise ClosedError('Cache closed or inherited after fork')

    def _acquire(self, model, *, bind=True):
        with self._lock:
            self._check()
            if self._active:
                raise BusyError('Cache already has an active operation')
            if not self._valid:
                raise InputError('Cache failed and cannot continue; create a new DynamicCache')
            if self._owner is not None and self._owner is not model:
                raise InputError('Cache belongs to another model instance')
            if self._cache is None and bind:
                native = model._model.create_cache()
                self._owner, self._cache = model, native
                model._caches.add(self)
            self._active = True
            return self._cache

    def _release(self, *, valid=True):
        with self._lock:
            if valid is None:
                try:
                    valid = bool(self._cache.query()['valid']) if self._cache is not None else True
                except Exception:
                    valid = False
            self._valid = self._valid and valid
            self._active = False

    @classmethod
    def _from_native(cls, model, cache):
        obj = cls()
        obj._owner, obj._cache = model, cache
        model._caches.add(obj)
        return obj

    def query(self):
        """Return an immutable snapshot of this cache’s context usage and validity."""
        with self._lock:
            self._check()
            if self._active:
                raise BusyError('Cache has an active operation')
            if self._cache is None:
                return _freeze({
                    'turns': 0,
                    'logical_history_tokens': 0,
                    'system_tokens': 0,
                    'turn_tokens': (),
                    'context_capacity': 0,
                    'context_usable_tokens': 0,
                    'remaining_tokens': 0,
                    'valid': self._valid,
                })
            native = self._cache.query()
            return _freeze({
                'turns': native['turns'],
                'logical_history_tokens': native['logical_history_tokens'],
                'system_tokens': native['system_tokens'],
                'turn_tokens': native['turn_tokens'],
                'context_capacity': native['context_capacity'],
                'context_usable_tokens': native['context_usable_tokens'],
                'remaining_tokens': native['remaining_tokens'],
                'valid': bool(native['valid'] and self._valid),
            })

    def reset(self):
        """Clear conversation state (including system prompt) without touching NPU."""
        with self._lock:
            self._check()
            if self._active:
                raise BusyError('Cache has an active operation')
            if self._cache is not None:
                self._cache.reset()
            self._valid = True

    def save(self, path):
        """Save a completed cache to a new private local directory."""
        with self._lock:
            self._check()
            if self._active:
                raise BusyError('Cache has an active operation')
            if self._cache is None or not self._valid:
                raise InputError('A completed bound cache is required')
            saved = self._cache.save(_local_path(path, "snapshot"))
            return _freeze({key: saved[key] for key in ('path', 'total_bytes', 'save_ms', 'history_tokens')})

    @classmethod
    def load(cls, path, model):
        """Restore a compatible snapshot and bind the new cache to model."""
        if not isinstance(model, LanguageModel):
            raise InputError('Expected this SDK LanguageModel')
        return cls._from_native(model, model._model.load_cache(_local_path(path, "snapshot")))

    def rebuild(self, *, system=None, retain_from_turn):
        """Return a new cache with a replacement system message and a retained turn suffix."""
        with self._lock:
            self._check()
            if self._active:
                raise BusyError('Cache has an active operation')
            if self._cache is None or not self._valid:
                raise InputError('A completed bound cache is required')
            if system is not None and (not isinstance(system, str) or '<|' in system or '\0' in system):
                raise InputError('Expected system text without template control markers or NUL')
            if type(retain_from_turn) is not int or not 0 <= retain_from_turn < 2**63:
                raise InputError('Expected a nonnegative turn index')
            native = self._cache.rebuild(system=system, retain_from_turn=retain_from_turn)
            return self._from_native(self._owner, native)

    def close(self):
        with self._lock:
            if self._pid != os.getpid():
                raise ClosedError('Cache inherited after fork')
            if self._active:
                raise BusyError('Close the active stream before its cache')
            if not self._closed:
                if self._cache is not None:
                    self._cache.close()
                self._closed = True

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, *_):
        self.close()



_VIDEO_OPTIONS_KEYS = frozenset({'sampling', 'fps', 'max_frames', 'min_frames', 'start_s', 'end_s'})


def _validate_video_options(video_options, base=None):
    if video_options is None:
        return None
    if not isinstance(video_options, dict):
        raise InputError('video_options must be a dict')
    for key in video_options:
        if key not in _VIDEO_OPTIONS_KEYS:
            raise UnsupportedFeatureError(f'Unsupported video_options key: {key}')
    out = {}
    if 'sampling' in video_options and video_options['sampling'] is not None:
        val = video_options['sampling']
        if not isinstance(val, str) or val not in ('fps', 'uniform', 'keyframes'):
            raise InputError('video_options.sampling must be one of fps, uniform, keyframes')
        out['sampling'] = val
    if 'fps' in video_options and video_options['fps'] is not None:
        val = video_options['fps']
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or not (0.05 <= val <= 60.0):
            raise InputError('video_options.fps must be in [0.05, 60.0]')
        out['fps'] = float(val)
    max_f = base.get('max_frames', 16) if base else 16
    if 'max_frames' in video_options and video_options['max_frames'] is not None:
        val = video_options['max_frames']
        if type(val) is not int or not (2 <= val <= 32):
            raise InputError('video_options.max_frames must be an integer in [2, 32]')
        max_f = val
        out['max_frames'] = val
    min_f = base.get('min_frames', 2) if base else 2
    if 'min_frames' in video_options and video_options['min_frames'] is not None:
        val = video_options['min_frames']
        if type(val) is not int or not (1 <= val <= 32):
            raise InputError('video_options.min_frames must be an integer in [1, 32]')
        min_f = val
        out['min_frames'] = val
    if min_f > max_f:
        raise InputError('video_options.min_frames cannot exceed max_frames')
    start_s = base.get('start_s') if base else None
    if 'start_s' in video_options and video_options['start_s'] is not None:
        val = video_options['start_s']
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0:
            raise InputError('video_options.start_s must be >= 0')
        start_s = float(val)
        out['start_s'] = start_s
    end_s = base.get('end_s') if base else None
    if 'end_s' in video_options and video_options['end_s'] is not None:
        val = video_options['end_s']
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val <= 0:
            raise InputError('video_options.end_s must be > 0')
        end_s = float(val)
        out['end_s'] = end_s
    if start_s is not None and end_s is not None and end_s <= start_s:
        raise InputError('video_options.end_s must be greater than start_s')
    return out


def _messages(messages, video_options=None, *, continuation=False):
    if not isinstance(messages, (list, tuple)) or not messages:
        raise InputError('messages must be a nonempty ordered sequence')
    result, prev_role = [], None
    for index, message in enumerate(messages):
        if not isinstance(message, dict) or 'role' not in message:
            raise InputError('Expected role/content messages')
        role = message['role']
        extra_keys = set(message) - {'role', 'content'}
        if role == 'assistant':
            if not extra_keys <= {'thinking', 'tool_calls'}:
                raise InputError('Expected role/content messages')
            if 'thinking' in message and message['thinking'] is not None and not isinstance(message['thinking'], str):
                raise InputError('Assistant thinking must be a string')
            if 'tool_calls' in message and message['tool_calls'] is not None:
                if not isinstance(message['tool_calls'], (list, tuple)):
                    raise InputError('Assistant tool_calls must be a list')
            content = '' if message.get('content') is None else message['content']
        elif role == 'tool':
            if not extra_keys <= {'tool_call_id', 'name'} or 'content' not in message:
                raise InputError('Expected tool role/content messages')
            if 'tool_call_id' in message and message['tool_call_id'] is not None and not isinstance(message['tool_call_id'], str):
                raise InputError('tool_call_id must be a string')
            if 'name' in message and message['name'] is not None and not isinstance(message['name'], str):
                raise InputError('tool name must be a string')
            content = message['content']
        elif role in ('system', 'user'):
            if extra_keys or 'content' not in message:
                raise InputError('Expected role/content messages')
            content = message['content']
        else:
            raise InputError('Invalid message role')
        if continuation:
            if role in ('system', 'assistant'):
                raise InputError('Continuation requires new user or tool message(s)')
            if index > 0 and (prev_role != 'tool' or role != 'tool'):
                raise InputError('Continuation requires one user message or one or more tool messages')
        else:
            if index == 0:
                if role not in ('system', 'user'):
                    raise InputError('Invalid message role order')
            elif prev_role == 'system':
                if role != 'user':
                    raise InputError('Invalid message role order')
            elif prev_role == 'user':
                if role != 'assistant':
                    raise InputError('Invalid message role order')
            elif prev_role == 'assistant':
                if role not in ('user', 'tool'):
                    raise InputError('Invalid message role order')
            elif prev_role == 'tool':
                if role not in ('tool', 'assistant'):
                    raise InputError('Invalid message role order')
        prev_role = role
        if isinstance(content, str):
            content = [{'type': 'text', 'text': content}]
        if not isinstance(content, (list, tuple)):
            raise InputError('Expected text or ordered typed content')
        parts, images, audios, videos = [], 0, 0, 0
        for part in content:
            if not isinstance(part, dict):
                raise InputError('Expected a typed content item')
            kind = part.get('type')
            if kind == 'video':
                extra = set(part) - {'type', 'video', 'video_options'}
                if extra or 'video' not in part:
                    raise InputError('Expected type="video", video path, and optional video_options')
                if role != 'user':
                    raise InputError('Media belongs in user messages')
                videos += 1
                if videos > 1:
                    raise InputError('At most one video per user message')
                item = {'type': 'video', 'video': part['video']}
                if 'video_options' in part and part['video_options'] is not None:
                    item['video_options'] = _validate_video_options(part['video_options'], base=video_options)
                parts.append(item)
                continue
            if kind not in ('text', 'image', 'audio') or set(part) != {'type', kind}:
                raise InputError('Expected type and its matching text/image/audio/video field')
            value = part[kind]
            if kind == 'text':
                if not isinstance(value, str) or '<|' in value:
                    raise InputError('Expected text without template control markers')
            else:
                if role != 'user':
                    raise InputError('Media belongs in user messages')
                images += kind == 'image'
                audios += kind == 'audio'
                if images > 8 or audios > 1:
                    raise InputError('At most eight images and one audio per user message')
            parts.append({'type': kind, kind: value})
        # Check the message's media limits before opening any files.
        for part in parts:
            kind = part['type']
            if kind != 'text':
                part[kind] = _local_media(part[kind], kind)
        entry = dict(role=role, content=parts)
        if role == 'assistant' and message.get('tool_calls') is not None:
            entry['tool_calls'] = list(message['tool_calls'])
        if role == 'tool':
            if message.get('tool_call_id') is not None:
                entry['tool_call_id'] = message['tool_call_id']
            if message.get('name') is not None:
                entry['name'] = message['name']
        result.append(entry)
    if result[-1]['role'] not in ('user', 'tool'):
        raise InputError('Last message must be user or tool')
    return result


def _local_media(value, kind):
    value = _local_path(value, "media file")
    try:
        if not Path(value).is_file():
            raise InputError('Media file does not exist')
        if kind == 'image':
            from PIL import Image
            try:
                with Image.open(value) as image:
                    if image.format not in ('JPEG', 'PNG'):
                        raise UnsupportedFeatureError('Expected JPEG or PNG')
                    if image.width * image.height > 40_000_000:
                        raise InputError('Image exceeds 40 megapixels')
                    image.verify()
            except Image.DecompressionBombError as error:
                raise InputError('Image exceeds 40 megapixels') from error
            except (SyntaxError, ValueError, struct.error) as error:
                if isinstance(error, InputError):
                    raise
                raise InputError('Invalid image file') from error
    except (OSError, RuntimeError) as error:
        if isinstance(error, (InputError, UnsupportedFeatureError, ResourceError)):
            raise
        raise InputError('Invalid media file') from error
    return value


class LanguageModel:
    def __init__(self):
        raise TypeError('Use LanguageModel.from_pretrained')

    @classmethod
    def from_pretrained(cls, model_file, *, mmproj_file=None,
                        runtime=None, max_concurrency=1, async_init=True, load_threads=3,
                        context_length="auto", kv_cache_type="auto", max_image_tokens="auto",
                        max_video_tokens="auto"):
        obj = object.__new__(cls)
        obj._lock = threading.RLock()
        obj._caches = weakref.WeakSet()
        obj._active_streams = 0
        obj._model = _NativeModel.from_pretrained(
            model_file,
            mmproj_file=mmproj_file,
            runtime=runtime,
            max_concurrency=max_concurrency,
            async_init=async_init,
            load_threads=load_threads,
            context_length=context_length,
            kv_cache_type=kv_cache_type,
            max_image_tokens=max_image_tokens,
            max_video_tokens=max_video_tokens,
        )
        return obj

    @property
    def capabilities(self):
        values = dict(self._model.capabilities)
        values.update(api='LM v2', outputs=['text'], audio_output=False, multi_turn=True,
                      cache_seed_history=True, thinking=False, thinking_history='upstream',
                      default_system_prompt=values.get('default_system_prompt', 'You are a helpful assistant.'),
                      tools=True, parallel_tool_calls=True, tool_format='qwen3',
                      response_format=['text', 'json_object', 'json_schema'],
                      audio_streaming=False, video_input=('video' in values.get('inputs', ())),
                      streaming=bool(values.get('text_streaming')), cross_turn_cache=True,
                      max_concurrency=int(values.get('max_concurrency', 1)),
                      async_init=bool(values.get('async_init', True)),
                      cache_query=True, cache_snapshot=True,
                      cache_rebuild=bool(values.get('cache_rebuild', True)),
                      cache_reset=True, cache_turn_rollback=True,
                      token_count=True, generation_statistics=True,
                      generation_parameters=[name for name in
                          ('max_new_tokens','do_sample','temperature','top_p','top_k','repetition_penalty',
                           'presence_penalty','frequency_penalty','seed','prefill_error_threshold')
                          if name in values.get('generation_parameters', ())])
        return _freeze(values)

    def _options(self, max_new_tokens, do_sample, temperature, top_p, top_k,
                 repetition_penalty, return_audio, thinking=False, presence_penalty=None,
                 frequency_penalty=None, seed=None, prefill_error_threshold=None):
        self._model._check()
        if thinking is not False:
            raise UnsupportedFeatureError('Thinking mode is not delivered by this model')
        if return_audio is not False:
            raise UnsupportedFeatureError('Speech output is not delivered by this model')
        supported = self._model.capabilities.get('generation_parameters', ())
        eff_pet = prefill_error_threshold
        for name, value in [('max_new_tokens', max_new_tokens), ('do_sample', do_sample),
                            ('temperature', temperature), ('top_p', top_p), ('top_k', top_k),
                            ('repetition_penalty', repetition_penalty), ('presence_penalty', presence_penalty),
                            ('frequency_penalty', frequency_penalty), ('seed', seed),
                            ('prefill_error_threshold', eff_pet)]:
            if value is not None and name not in supported:
                raise UnsupportedFeatureError('Native backend cannot control ' + name)
        if do_sample is not None and type(do_sample) is not bool:
            raise InputError('do_sample must be bool')
        effective_do_sample = False if do_sample is None else do_sample
        if not effective_do_sample and any(value is not None for value in (temperature, top_p, top_k)):
            raise InputError('temperature/top_p/top_k require do_sample=True for this call')
        if max_new_tokens is not None and (type(max_new_tokens) is not int or max_new_tokens <= 0):
            raise InputError('max_new_tokens must be a positive integer')
        for name, value in [('temperature', temperature), ('top_p', top_p),
                            ('repetition_penalty', repetition_penalty)]:
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0):
                raise InputError('Invalid ' + name)
        if top_p is not None and top_p > 1:
            raise InputError('top_p must be in (0,1]')
        if top_k is not None and (type(top_k) is not int or not 0 <= top_k <= 2147483647):
            raise InputError('top_k must be a nonnegative int32')
        for name, value in [('presence_penalty', presence_penalty), ('frequency_penalty', frequency_penalty)]:
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                      or not math.isfinite(value) or not -2 <= value <= 2):
                raise InputError(name + ' must be in [-2, 2]')
        if seed is not None and (type(seed) is not int or not 0 <= seed <= 4294967295):
            raise InputError('seed must be an int in [0, 4294967295]')
        if eff_pet is not None and (type(eff_pet) is not int or not 0 <= eff_pet <= 99):
            raise InputError('prefill_error_threshold must be an int in [0, 99]')
        return {name: value for name, value in {
            "max_new_tokens": max_new_tokens,
            "do_sample": do_sample,
            "temperature": temperature,
            "top_p": top_p,
            "top_k": top_k,
            "repetition_penalty": repetition_penalty,
            "presence_penalty": presence_penalty,
            "frequency_penalty": frequency_penalty,
            "seed": seed,
            "prefill_error_threshold": eff_pet,
        }.items() if value is not None}

    def generate(self, messages, *, max_new_tokens=None, do_sample=None, temperature=None,
                 top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None,
                 frequency_penalty=None, seed=None, prefill_error_threshold=None,
                 thinking=False, return_audio=False,
                 past_key_values=None, video_options=None, tools=None, tool_choice=None,
                 parallel_tool_calls=None, response_format=None):
        with self.generate_stream(messages, max_new_tokens=max_new_tokens, do_sample=do_sample,
                                  temperature=temperature, top_p=top_p, top_k=top_k,
                                  repetition_penalty=repetition_penalty, presence_penalty=presence_penalty,
                                  frequency_penalty=frequency_penalty, seed=seed,
                                  prefill_error_threshold=prefill_error_threshold,
                                  thinking=thinking,
                                  return_audio=return_audio, past_key_values=past_key_values,
                                  video_options=video_options, tools=tools, tool_choice=tool_choice,
                                  parallel_tool_calls=parallel_tool_calls,
                                  response_format=response_format) as stream:
            for _ in stream:
                pass
            return stream.result

    def generate_stream(self, messages, *, max_new_tokens=None, do_sample=None, temperature=None,
                        top_p=None, top_k=None, repetition_penalty=None, presence_penalty=None,
                        frequency_penalty=None, seed=None, prefill_error_threshold=None,
                        thinking=False,
                        return_audio=False, past_key_values=None, video_options=None,
                        tools=None, tool_choice=None, parallel_tool_calls=None,
                        response_format=None):
        options = self._options(max_new_tokens, do_sample, temperature, top_p, top_k,
                                repetition_penalty, return_audio, thinking=thinking,
                                presence_penalty=presence_penalty, frequency_penalty=frequency_penalty,
                                seed=seed, prefill_error_threshold=prefill_error_threshold)
        if parallel_tool_calls is not None and type(parallel_tool_calls) is not bool:
            raise InputError('parallel_tool_calls must be bool')
        if tools is not None:
            options["tools"] = tools
        if tool_choice is not None:
            options["tool_choice"] = tool_choice
        if parallel_tool_calls is not None:
            options["parallel_tool_calls"] = parallel_tool_calls
        if response_format is not None:
            options["response_format"] = response_format
        vopts = _validate_video_options(video_options) if video_options is not None else None
        if vopts is not None:
            options["video_options"] = vopts
        cache = past_key_values
        if cache is not None and not isinstance(cache, DynamicCache):
            raise InputError('Expected this SDK DynamicCache')
        continuation = bool(cache is not None and cache._cache is not None and cache.query().get('turns', 0) > 0)
        messages = _messages(messages, video_options=vopts, continuation=continuation)
        native = cache._acquire(self) if cache is not None else None
        try:
            # Native request creation has already decoded the media when it returns.
            stream = self._model.generate_stream(messages=messages, past_key_values=native, **options)
        except BaseException:
            if cache is not None:
                cache._release()
            raise
        with self._lock:
            self._active_streams += 1
        return _GenerationStream(stream, cache, self)

    def inspect_video(self, path):
        """Probe local video container metadata without decoding pixels."""
        return self._model.inspect_video(path)

    def preprocess_video(self, path, *, video_options=None, include_frames=False):
        """Plan and decode video frames without invoking the vision encoder or LM."""
        opts = _validate_video_options(video_options) if video_options is not None else None
        meta, frames = self._model.preprocess_video(path, video_options=opts, include_frames=include_frames)
        return VideoPreprocessResult(
            metadata=_freeze(meta["metadata"]),
            bucket=meta["bucket"],
            frame_width=int(meta["frame_width"]),
            frame_height=int(meta["frame_height"]),
            frame_count=int(meta["frame_count"]),
            visual_units=int(meta["visual_units"]),
            estimated_video_tokens=int(meta["estimated_video_tokens"]),
            has_audio=bool(meta["has_audio"]),
            audio_included=bool(meta["audio_included"]),
            estimated_audio_tokens=int(meta["estimated_audio_tokens"]),
            effective_start_s=float(meta["effective_start_s"]),
            effective_end_s=float(meta["effective_end_s"]),
            timestamps_s=tuple(meta["timestamps_s"]),
            frame_indices=tuple(meta["frame_indices"]),
            timings=_freeze(meta["timings"]),
            frames=frames,
        )

    def count_tokens(self, messages, *, thinking=False, return_audio=False,
                     past_key_values=None, max_new_tokens=None, video_options=None,
                     tools=None, tool_choice=None, parallel_tool_calls=None):
        """Plan the token budget for a request without running inference or binding an empty cache."""
        self._options(max_new_tokens, None, None, None, None, None, return_audio, thinking=thinking)
        if parallel_tool_calls is not None and type(parallel_tool_calls) is not bool:
            raise InputError('parallel_tool_calls must be bool')
        vopts = _validate_video_options(video_options) if video_options is not None else None
        cache = past_key_values
        if cache is not None and not isinstance(cache, DynamicCache):
            raise InputError('Expected this SDK DynamicCache')
        continuation = bool(cache is not None and cache._cache is not None and cache.query().get('turns', 0) > 0)
        messages = _messages(messages, video_options=vopts, continuation=continuation)
        native = cache._acquire(self, bind=False) if cache is not None else None
        try:
            return self._model.count_tokens(messages=messages, past_key_values=native,
                                            max_new_tokens=max_new_tokens, video_options=vopts,
                                            tools=tools, tool_choice=tool_choice,
                                            parallel_tool_calls=parallel_tool_calls)
        finally:
            if cache is not None:
                cache._release()

    def close(self):
        with self._lock:
            if self._active_streams > 0:
                raise BusyError('Close active streams before closing the model')
            for cache in list(self._caches):
                with cache._lock:
                    if cache._active:
                        raise BusyError('Close active cache operations before closing the model')
                    if not cache._closed:
                        if cache._cache is not None:
                            try:
                                cache._cache.close()
                            except ClosedError:
                                pass
                            cache._cache = None
                        cache._owner = None
                        cache._closed = True
            self._caches.clear()
            self._model.close()

    def __enter__(self):
        self._model._check()
        return self

    def __exit__(self, *_):
        self.close()


class _GenerationStream:
    def __init__(self, stream, cache, owner=None):
        self._stream, self._cache, self._owner = stream, cache, owner
        self._counted = owner is not None
        self._result = None
        self._closed = False
        self._text = ""
        self._lock = threading.RLock()

    def __iter__(self):
        return self

    def __next__(self):
        if self._closed:
            raise StopIteration
        try:
            update = next(self._stream)
        except BaseException:
            self.close()
            raise
        with self._lock:
            if self._closed:
                raise StopIteration
            self._text = update.text
            if update.finish_reason is not None:
                self._finish()
            return GenerationUpdate(update.delta, update.text, update.finish_reason, tool_call_deltas=list(update.tool_call_deltas))

    def _finish(self):
        raw = self._stream.result
        text = raw.text   # cancelled: the answer the cache keeps (cache_turn_rollback)
        self._result = GenerationResult(text, None, raw.finish_reason, raw.statistics, tool_calls=list(raw.tool_calls))
        try:
            self._stream.close()
        finally:
            if self._stream._closed:
                self._closed = True
                if self._counted and self._owner is not None:
                    with self._owner._lock:
                        self._owner._active_streams = max(0, self._owner._active_streams - 1)
                    self._counted = False
                if self._cache is not None:
                    self._cache._release(valid=None)

    @property
    def result(self):
        if self._result is None:
            raise BusyError('Consume or close the stream before reading result')
        return self._result

    def close(self):
        with self._lock:
            if self._closed:
                return
            try:
                self._stream.close()  # Cancels and joins the real native worker.
            except BaseException:
                if self._stream._closed:
                    self._closed = True
                    if self._counted and self._owner is not None:
                        with self._owner._lock:
                            self._owner._active_streams = max(0, self._owner._active_streams - 1)
                        self._counted = False
                    if self._cache is not None:
                        self._cache._release(valid=None)
                raise
            raw = self._stream._result
            if raw is not None:
                text = raw.text   # cancelled: the answer the cache keeps (cache_turn_rollback)
                self._result = GenerationResult(text, None, raw.finish_reason, raw.statistics, tool_calls=list(raw.tool_calls))
            else:
                self._result = GenerationResult('', None, 'cancelled')
            self._closed = True
            if self._counted and self._owner is not None:
                with self._owner._lock:
                    self._owner._active_streams = max(0, self._owner._active_streams - 1)
                self._counted = False
            if self._cache is not None:
                self._cache._release(valid=None)

    def __enter__(self):
        self._stream._check_pid()
        return self

    def __exit__(self, *_):
        self.close()
