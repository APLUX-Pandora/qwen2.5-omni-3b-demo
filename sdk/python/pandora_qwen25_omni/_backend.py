import ctypes as C
from contextlib import nullcontext
from dataclasses import dataclass
import json
import os
import queue
import threading
from types import MappingProxyType

from ._native import library
from ._runtime import Runtime


class OmniError(RuntimeError):
    _category = "internal"   # LM contract error category
    def __init__(self, message, *, native_code=0, operation="", code=None):
        super().__init__(message)
        self.native_code, self.operation, self.code = native_code, operation, code
    @property
    def category(self):
        return self._category
class InputError(OmniError, ValueError): _category = "input"
class UnsupportedFeatureError(OmniError): _category = "unsupported"
class BusyError(OmniError): _category = "busy"
class ClosedError(OmniError): _category = "closed"
class InferenceError(OmniError): _category = "backend"
class ResourceError(OmniError): _category = "resource"
class BackendError(InferenceError): _category = "backend"
class InternalError(OmniError): _category = "internal"


@dataclass(frozen=True)
class _GenerationResult:
    text: str
    finish_reason: str
    statistics: object
    tool_calls: tuple = ()


@dataclass(frozen=True)
class _GenerationUpdate:
    text: str
    delta: str
    finish_reason: object = None
    tool_call_deltas: tuple = ()


def _flatten_tool_calls(raw):
    out = []
    for item in raw or ():
        if not isinstance(item, dict):
            continue
        fn = item.get("function") if isinstance(item.get("function"), dict) else item
        out.append({
            "id": str(item.get("id", "")),
            "name": str(fn.get("name", "")),
            "arguments": str(fn.get("arguments", "")),
        })
    return tuple(out)


def _freeze(value):
    if isinstance(value, dict): return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list): return tuple(_freeze(v) for v in value)
    return value


class _Options(C.Structure):
    _fields_ = [("struct_size", C.c_uint32), ("abi_version", C.c_uint32),
                ("data", C.c_char_p), ("size", C.c_uint64)]


class _TensorView(C.Structure):
    _fields_ = [("struct_size", C.c_uint32), ("dtype", C.c_uint32),
                ("rank", C.c_uint32), ("reserved", C.c_uint32),
                ("name", C.c_char_p), ("data", C.c_void_p),
                ("nbytes", C.c_uint64), ("shape", C.c_uint64 * 4)]


_Callback = C.CFUNCTYPE(C.c_int32, C.c_void_p, C.c_uint64, C.c_void_p)


class _HandleLease:
    """Own a native output slot before entering a potentially interrupted call."""
    def __init__(self,native,closer):
        self.native,self.closer,self.pid=native,closer,os.getpid();self.out=C.c_uint64()
    def close(self):
        if self.pid!=os.getpid(): return
        value=self.out.value
        if value:self.native.call(self.closer,value);self.out.value=0
    def __del__(self):
        try:self.close()
        except BaseException:pass

class _ManagedHandle(int):
    def __new__(cls,lease):
        value=int.__new__(cls,lease.out.value);value._lease=lease;return value

class _Native:
    def __init__(self):
        self.lib = library()
        H, O, P = C.c_uint64, C.POINTER(_Options), C.POINTER(C.c_void_p)
        signatures = {
            "model_open": [C.c_void_p, O, C.POINTER(H)], "model_query": [H, P], "model_close": [H],
            "cache_save": [H,O,P], "cache_load": [H,O,C.POINTER(H)], "model_count": [H,O,P], "cache_fork": [H,O,C.POINTER(H)],
            "request_create": [H, O, C.POINTER(H)], "request_plan": [H,P],
            "cache_create": [H,C.POINTER(H)], "cache_query": [H,P], "cache_reset": [H], "cache_close": [H], "request_execute": [H, _Callback, C.c_void_p], "request_execute_v2": [H, _Callback, C.c_void_p],
            "request_cancel": [H], "request_result": [H, P], "request_release": [H],
            "video_inspect": [H, O, P], "video_preprocess": [H, O, P, C.POINTER(H)],
            "batch_tensor": [H, C.c_uint32, C.POINTER(_TensorView)], "batch_close": [H],
        }
        for name, args in signatures.items():
            f = getattr(self.lib, "q25o_" + name); f.argtypes, f.restype = args, C.c_int32
        self.lib.q25o_last_error.argtypes = []; self.lib.q25o_last_error.restype = C.c_char_p
        self.lib.q25o_buffer_free.argtypes = [C.c_void_p]; self.lib.q25o_buffer_free.restype = None
    def call(self, name, *args):
        lease=getattr(args[0],"_lease",None) if args else None
        closing=lease is not None and name==lease.closer
        if closing and not lease.out.value:return
        rc = getattr(self.lib, "q25o_" + name)(*args)
        if closing and rc in (0,4):lease.out.value=0;return
        if rc:
            raw = self.lib.q25o_last_error()
            data = json.loads(raw.decode()) if raw else {}
            cls = {1: InputError, 2: UnsupportedFeatureError, 3: BusyError, 4: ClosedError,
                   5: InferenceError, 6: ResourceError, 7: BackendError, 8: InternalError
                   }.get(rc, InternalError)
            raise cls(data.get("message", "Native inference failed"), native_code=data.get("native_code", 0), operation=data.get("operation") or name, code=data.get("error_code"))
    def create(self, name, values, *prefix):
        try: data = json.dumps(values, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError, UnicodeError) as exc: raise InputError("Invalid request encoding") from exc
        options = _Options(C.sizeof(_Options), 1, data, len(data))
        return self.allocate(name,*prefix,C.byref(options))
    def allocate(self,name,*args):
        closer={"model_open":"model_close","cache_create":"cache_close","cache_load":"cache_close","cache_fork":"cache_close","request_create":"request_release"}[name]
        lease=_HandleLease(self,closer)
        try:
            self.call(name,*args,C.byref(lease.out))
            return _ManagedHandle(lease)
        except BaseException:
            try:lease.close()
            except BaseException:pass
            raise
    def query(self, name, handle):
        out = C.c_void_p()
        try:
            self.call(name,handle,C.byref(out))
            return json.loads(C.string_at(out).decode("utf-8"))
        finally:
            if out.value:self.lib.q25o_buffer_free(out)


def _local_path(path, label):
    try:
        value = os.fspath(path)
        if not isinstance(value, str) or not value or '://' in value or '\0' in value:
            raise ValueError('Expected a nonempty local path')
        value.encode('utf-8')
    except (TypeError, ValueError) as error:
        raise InputError(f'Expected a nonempty local {label} path') from error
    return value


class _Model:
    def __init__(self): raise TypeError("Use _Model.from_pretrained")
    @classmethod
    def from_pretrained(cls, model_file, *, mmproj_file=None,
                        runtime=None, max_concurrency=1, async_init=True, load_threads=3,
                        context_length="auto", kv_cache_type="auto", max_image_tokens="auto",
                        max_video_tokens="auto"):
        if runtime is not None and not isinstance(runtime, Runtime):
            raise InputError("Runtime provider mismatch")
        if runtime is not None:
            rt_kind = getattr(runtime, "_backend_kind", None)
            if rt_kind == "qnn":
                raise UnsupportedFeatureError("Runtime(qnn=...) is not supported by this PNPU SDK")
        if type(max_concurrency) is not int or max_concurrency < 1 or max_concurrency > 64:
            raise InputError("max_concurrency must be an integer in [1, 64]")
        if type(async_init) is not bool:
            raise InputError("async_init must be bool")
        if type(load_threads) is not int or load_threads < 1 or load_threads > 8:
            raise InputError("load_threads must be an integer in [1, 8]")
        if model_file is None:
            raise InputError("model_file pointing to an encrypted .pnpu package is required")
        if context_length != "auto" and (type(context_length) is not int or not (512 <= context_length <= 32768)):
            raise InputError("context_length must be 'auto' or an integer in [512, 32768]")
        if kv_cache_type not in ("auto", "q8_0", "f16"):
            raise InputError("kv_cache_type must be 'auto', 'q8_0', or 'f16'")
        if max_image_tokens != "auto" and (type(max_image_tokens) is not int or not (64 <= max_image_tokens <= 4096)):
            raise InputError("max_image_tokens must be 'auto' or an integer in [64, 4096]")
        if max_video_tokens != "auto" and (type(max_video_tokens) is not int or not (128 <= max_video_tokens <= 4096)):
            raise InputError("max_video_tokens must be 'auto' or an integer in [128, 4096]")
        values = {
            "model_file": _local_path(model_file, "PNPU model file"),
            "max_concurrency": max_concurrency,
            "async_init": async_init,
            "load_threads": load_threads,
            "context_length": context_length,
            "kv_cache_type": kv_cache_type,
            "max_image_tokens": max_image_tokens,
            "max_video_tokens": max_video_tokens,
        }
        if mmproj_file is not None:
            values["mmproj_file"] = _local_path(mmproj_file, "PNPU mmproj file")

        obj = object.__new__(cls)
        obj._pid, obj._closed = os.getpid(), True
        obj._close_lock = threading.Lock()
        obj._native = _Native()
        try:
            with (nullcontext() if runtime is None else runtime.borrow_handle()) as native_handle:
                obj._handle = obj._native.create("model_open", values, native_handle)
            obj._closed = False
            obj._capabilities = obj._native.query("model_query", obj._handle)
        except BaseException:
            if not obj._closed:
                obj.close()
            raise
        return obj
    def _check(self):
        if self._pid != os.getpid() or self._closed: raise ClosedError("Model is closed or inherited after fork")
    @property
    def capabilities(self):
        self._check()
        return _freeze(self._capabilities)
    def _request_values(self, messages, past_key_values, **options):
        self._check()
        values = dict(messages=messages, **options)
        if past_key_values is not None:
            if not isinstance(past_key_values, _Cache) or past_key_values._model is not self:
                raise InputError("past_key_values belongs to another model")
            past_key_values._check()
            values["cache_handle"] = past_key_values._handle
        return values

    def generate_stream(self, *, messages, past_key_values=None, **options):
        values = self._request_values(messages, past_key_values, **options)
        return _Stream(self, values, past_key_values)

    def inspect_video(self, path):
        self._check()
        payload = {"path": _local_path(path, "video file")}
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        opts = _Options(C.sizeof(_Options), 1, data, len(data))
        result = C.c_void_p()
        try:
            self._native.call("video_inspect", self._handle, C.byref(opts), C.byref(result))
            return json.loads(C.string_at(result).decode("utf-8"))
        finally:
            if result.value:
                self._native.lib.q25o_buffer_free(result)

    def preprocess_video(self, path, *, video_options=None, include_frames=False):
        self._check()
        if type(include_frames) is not bool:
            raise InputError("include_frames must be a boolean")
        payload = {"path": _local_path(path, "video file"), "include_frames": include_frames}
        if video_options is not None:
            payload["video_options"] = video_options
        try:
            data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise InputError("Invalid video_options encoding") from exc
        opts = _Options(C.sizeof(_Options), 1, data, len(data))
        result = C.c_void_p()
        batch = C.c_uint64(0)
        try:
            self._native.call("video_preprocess", self._handle, C.byref(opts), C.byref(result),
                              C.byref(batch) if include_frames else None)
            meta = json.loads(C.string_at(result).decode("utf-8"))
            frames = None
            if include_frames and batch.value:
                import numpy as np
                view = _TensorView()
                self._native.call("batch_tensor", batch.value, C.c_uint32(0), C.byref(view))
                shape = tuple(int(view.shape[i]) for i in range(view.rank))
                raw = C.string_at(view.data, view.nbytes)
                frames = np.frombuffer(raw, dtype=np.uint8).reshape(shape).copy()
            return meta, frames
        finally:
            if result.value:
                self._native.lib.q25o_buffer_free(result)
            if batch.value:
                try:
                    self._native.call("batch_close", batch.value)
                except BaseException:
                    pass


    def count_tokens(self, *, messages, past_key_values=None, max_new_tokens=None, video_options=None,
                     tools=None, tool_choice=None, parallel_tool_calls=None):
        extra = {"max_new_tokens": max_new_tokens}
        if video_options is not None:
            extra["video_options"] = video_options
        if tools is not None:
            extra["tools"] = tools
        if tool_choice is not None:
            extra["tool_choice"] = tool_choice
        if parallel_tool_calls is not None:
            extra["parallel_tool_calls"] = parallel_tool_calls
        values = self._request_values(messages, past_key_values, **extra)
        try:
            data = json.dumps(values, ensure_ascii=False, allow_nan=False).encode('utf-8')
        except (TypeError, ValueError) as exc:
            raise InputError('Invalid request encoding') from exc
        opts=_Options(C.sizeof(_Options),1,data,len(data));result=C.c_void_p()
        try:
            self._native.call('model_count',self._handle,C.byref(opts),C.byref(result))
            return _freeze(json.loads(C.string_at(result).decode('utf-8')))
        finally:self._native.lib.q25o_buffer_free(result)
    def load_cache(self, path):
        """Load a completed local snapshot without historical inference.

        The model package must match the snapshot. Returns a new owned _Cache;
        close it before closing its model.
        """
        self._check()
        handle=self._native.create("cache_load",dict(path=path),self._handle)
        return _Cache._from_handle(self,handle)
    def create_cache(self):
        self._check()
        return _Cache(self)
    def close(self):
        if self._pid != os.getpid(): raise ClosedError("Model inherited after fork")
        with self._close_lock:
            if not self._closed:
                self._native.call("model_close", self._handle); self._closed = True
    def __enter__(self): self._check(); return self
    def __exit__(self, *_): self.close()


class _Cache:
    """One owned native dialog. Completed turns append KV; omit this object to start a new conversation."""
    def __init__(self, model):
        model._check()
        self._model, self._native, self._pid = model, model._native, os.getpid()
        self._closed = True; self._close_lock = threading.Lock()
        self._handle = self._native.allocate("cache_create",model._handle); self._closed = False
    def _check(self):
        if self._pid != os.getpid() or self._closed: raise ClosedError("Cache is closed or inherited after fork")
        self._model._check()
    def query(self):
        self._check(); return _freeze(self._native.query("cache_query", self._handle))
    def reset(self):
        self._check(); self._native.call("cache_reset", self._handle)
    @classmethod
    def _from_handle(cls,model,handle):
        obj=object.__new__(cls)
        obj._model,obj._native,obj._pid=model,model._native,model._pid
        obj._handle,obj._closed,obj._close_lock=handle,False,threading.Lock()
        return obj
    def save(self,path):
        """Atomically save an EOS-completed cache to a new private directory.

        Includes KV, exact token/media ledger and positional state. Snapshots
        contain conversation data; they are not encrypted model artifacts.
        Returns save time and file-size statistics. Existing paths are rejected.
        """
        self._check()
        data=json.dumps(dict(path=path),ensure_ascii=False).encode("utf-8")
        opts=_Options(C.sizeof(_Options),1,data,len(data));out=C.c_void_p()
        try:
            self._native.call("cache_save",self._handle,C.byref(opts),C.byref(out))
            return _freeze(json.loads(C.string_at(out).decode("utf-8")))
        finally: self._native.lib.q25o_buffer_free(out)
    def rebuild(self, *, system=None, retain_from_turn):
        """Rebuild a completed suffix with a new system header in a new cache.

        Retained token IDs/media embeddings are copied exactly; positions and KV
        are recomputed. History selection policy belongs to callers.
        """
        self._check()
        payload = dict(retain_from_turn=retain_from_turn)
        if system is not None:
            payload["system"] = system
        handle=self._native.create("cache_fork",payload,self._handle)
        obj=object.__new__(_Cache)
        obj._model,obj._native,obj._pid=self._model,self._native,self._pid
        obj._handle,obj._closed,obj._close_lock=handle,False,threading.Lock()
        return obj
    def close(self):
        if self._pid != os.getpid(): raise ClosedError("Cache inherited after fork")
        with self._close_lock:
            if not self._closed:
                self._native.call("cache_close",self._handle); self._closed=True
    def __enter__(self): self._check(); return self
    def __exit__(self,*_): self.close()


class _Stream:
    def __init__(self, model, values, cache=None, *, request_handle=None):
        self._cache = cache
        self._model, self._native, self._pid = model, model._native, os.getpid()
        self._handle = request_handle if request_handle is not None else self._native.create("request_create", values, model._handle)
        self._queue, self._done, self._closing = queue.Queue(16), threading.Event(), threading.Event()
        self._thread = None; self._error = None; self._result = None
        self._text = ""; self._closed = False; self._terminal = False
        self._close_lock = threading.Lock()
    def _check_pid(self):
        if self._pid != os.getpid(): raise ClosedError("Stream inherited after fork")
    def _run(self):
        @_Callback
        def callback(data, size, _):
            try:
                ev = json.loads(C.string_at(data, size).decode("utf-8"))
                while not self._closing.is_set():
                    try: self._queue.put(ev, timeout=.05); return 0
                    except queue.Full: continue
                return 1
            except BaseException as exc:
                self._error = exc; return 1
        try:
            self._native.call("request_execute_v2", self._handle, callback, None)
            d = self._native.query("request_result", self._handle)
            self._native_result = d
            self._result = _GenerationResult(
                d["text"],
                d["finish_reason"],
                _freeze(d["statistics"]),
                _flatten_tool_calls(d.get("tool_calls")),
            )
        except BaseException as exc: self._error = exc
        finally: self._done.set()
    def __iter__(self): return self
    def __next__(self):
        self._check_pid()
        if self._closed or self._terminal: raise StopIteration
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="qwen25-omni-stream", daemon=False)
            try:
                self._thread.start()
            except BaseException:
                # An unstarted thread cannot be joined. Retain any thread that
                # did start so close still waits before releasing the request.
                if self._thread.ident is None:
                    self._thread = None
                raise
        while True:
            try: ev = self._queue.get(timeout=.05)
            except queue.Empty:
                if not self._done.is_set(): continue
                if self._error is not None: raise self._error
                cancelled = self._result is not None and self._result.finish_reason == "cancelled"
                if self._result is None: raise InferenceError("Missing native terminal result")
                matches = (self._result.text.startswith(self._text) if cancelled else self._text == self._result.text)
                if not matches: raise InferenceError("Streaming text disagrees with native result")
                self._terminal = True
                return _GenerationUpdate(self._text, "", self._result.finish_reason)
            etype = ev.get("type")
            if etype == "text_delta":
                delta = ev.get("delta", "")
                if delta:
                    self._text += delta
                    return _GenerationUpdate(self._text, delta)
            elif etype == "tool_call_delta":
                tc_delta = {
                    "index": int(ev.get("index", 0)),
                    "id": str(ev.get("id", "")),
                    "name": str(ev.get("name", "")),
                    "arguments": str(ev.get("arguments", "")),
                }
                return _GenerationUpdate(self._text, "", None, (tc_delta,))
    @property
    def result(self):
        self._check_pid()
        if not self._done.is_set(): raise BusyError("Stream result is not available")
        if self._error is not None: raise self._error
        if self._result is None: raise InferenceError("Missing native terminal result")
        return self._result
    def close(self):
        self._check_pid()
        with self._close_lock:
            if self._closed: return
            self._closing.set()
            cancel_error = None
            if self._thread is not None:
                try:
                    if not self._done.is_set():
                        self._native.call("request_cancel", self._handle)
                except BaseException as exc:
                    cancel_error = exc
                finally:
                    # A failed abort is not proof that native execution ended.
                    self._thread.join()
            try:
                self._native.call("request_release", self._handle)
            except BaseException as release_error:
                if cancel_error is not None:
                    raise cancel_error from release_error
                raise
            self._closed = True
            if cancel_error is not None: raise cancel_error
            if self._error is not None: raise self._error
    def __enter__(self): self._check_pid(); return self
    def __exit__(self, *_): self.close()
