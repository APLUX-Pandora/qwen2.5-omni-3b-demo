"""Qwen2.5-Omni 3B Web Demo and OpenAI-compatible API, served by pandora-openai.

    sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu \
      --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu
"""
import argparse
from pathlib import Path

from pandora_openai import WebConfig, serve
from pandora_qwen25_omni import LanguageModel

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "examples" / "assets"


def _non_negative_int(value):
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError("must be 0 (unlimited) or a positive integer")
    return n


def _positive_int(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return n


def _auto_or_int(value):
    if value == "auto":
        return "auto"
    return int(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model-file", required=True,
                        help="path to encrypted main .pnpu model file")
    parser.add_argument("--mmproj-file", default=None,
                        help="path to encrypted multimodal .pnpu mmproj file (for image/audio/video)")
    parser.add_argument("--context-length", type=_auto_or_int, default="auto",
                        help="context length: auto (8192) or integer")
    parser.add_argument("--kv-cache-type", choices=("auto", "q8_0", "f16"), default="auto",
                        help="KV cache precision: auto (q8_0), q8_0, or f16")
    parser.add_argument("--max-image-tokens", type=_auto_or_int, default="auto",
                        help="max visual tokens per image: auto (1024) or integer")
    parser.add_argument("--max-video-tokens", type=_auto_or_int, default="auto",
                        help="max visual tokens per video: auto (1500) or integer")
    parser.add_argument("--load-threads", type=_positive_int, default=3,
                        help="parallel initialization threads when async_init is enabled (default: 3)")
    parser.add_argument("--host", default="0.0.0.0", help="bind address; 127.0.0.1 serves this machine only")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--store-dir", default=str(ROOT / "run"), help="private conversation storage")
    parser.add_argument("--no-web", action="store_true", help="serve the API only, without the Web page")
    parser.add_argument("--max-tokens", type=_non_negative_int, default=0,
                        help="longest Web page reply in tokens (0: unlimited; default: 0)")
    parser.add_argument("--max-concurrency", type=_positive_int, default=1,
                        help="maximum concurrent sessions/requests on one loaded model (default: 1)")
    parser.add_argument("--async-init", dest="async_init", action="store_true", default=True,
                        help="enable parallel/asynchronous initialization (default: enabled)")
    parser.add_argument("--no-async-init", dest="async_init", action="store_false",
                        help="disable parallel/asynchronous initialization (use serial loading)")
    parser.add_argument("--api-key-file", default=None, help="file holding the API key for OpenAI clients on other machines")
    parser.add_argument("--tls-cert", default=None, help="your own certificate instead of the automatic one")
    parser.add_argument("--tls-key", default=None)
    args = parser.parse_args()

    # Recommended generation (upstream Qwen/Qwen2.5-Omni-3B defaults to greedy decoding).
    web = WebConfig(
        title="Qwen2.5-Omni 3B",
        description="Text chat with images, audio, and local video frames; text replies.",
        max_tokens=args.max_tokens or None,
        temperature=0.0,
        repetition_penalty=1.0,
        examples=[
            {"title": "Text chat", "text": "Introduce yourself in two sentences."},
            {"title": "Describe an image", "text": "What shapes and colours are in this image?",
             "media": [str(ASSETS / "shapes.png")]},
            {"title": "Compare two images", "text": "Name the colour and shape in each image, in order.",
             "media": [str(ASSETS / "first-red-square.png"), str(ASSETS / "second-blue-circle.png")]},
            {"title": "Audio question", "text": "What does the speaker say?", "media": [str(ASSETS / "speech.wav")]},
            {"title": "Video question", "text": "Describe the shapes and colors shown in the video.",
             "media": [str(ASSETS / "shapes_speech.mp4")]},
        ],
    )
    with LanguageModel.from_pretrained(
        args.model_file,
        mmproj_file=args.mmproj_file,
        context_length=args.context_length,
        kv_cache_type=args.kv_cache_type,
        max_image_tokens=args.max_image_tokens,
        max_video_tokens=args.max_video_tokens,
        max_concurrency=args.max_concurrency,
        async_init=args.async_init,
        load_threads=args.load_threads,
    ) as model:
        serve(model, model_id="qwen2.5-omni-3b", host=args.host, port=args.port, web=None if args.no_web else web,
              store_dir=args.store_dir, api_key_file=args.api_key_file, tls_cert=args.tls_cert, tls_key=args.tls_key)


if __name__ == "__main__":
    main()
