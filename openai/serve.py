"""Qwen2.5-Omni 3B Web Demo and OpenAI-compatible API, served by pandora-openai.

    sh openai/start.sh [--no-web] [--port 7860] [--max-tokens 0] [--max-concurrency 1] [--no-async-init] [--api-key-file FILE] [--host 127.0.0.1]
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="0.0.0.0", help="bind address; 127.0.0.1 serves this machine only")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--models", default=str(ROOT / "models"))
    parser.add_argument("--store-dir", default=str(ROOT / "run"), help="private conversation storage")
    parser.add_argument("--no-web", action="store_true", help="serve the API only, without the Web page")
    parser.add_argument("--max-tokens", type=_non_negative_int, default=0,
                        help="longest Web page reply in tokens (0: unlimited; default: 0)")
    parser.add_argument("--max-concurrency", type=_positive_int, default=1,
                        help="maximum concurrent sessions/requests on one loaded model (default: 1)")
    parser.add_argument("--async-init", dest="async_init", action="store_true", default=True,
                        help="enable asynchronous multi-shard Genie initialization (default: enabled)")
    parser.add_argument("--no-async-init", dest="async_init", action="store_false",
                        help="disable asynchronous Genie initialization (use synchronous loading)")
    parser.add_argument("--api-key-file", default=None, help="file holding the API key for OpenAI clients on other machines")
    parser.add_argument("--tls-cert", default=None, help="your own certificate instead of the automatic one")
    parser.add_argument("--tls-key", default=None)
    args = parser.parse_args()

    # Recommended generation from models.json (upstream Qwen/Qwen2.5-Omni-3B defaults to greedy decoding).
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
    with LanguageModel.from_pretrained(args.models, max_concurrency=args.max_concurrency, async_init=args.async_init) as model:
        serve(model, model_id="qwen2.5-omni-3b", host=args.host, port=args.port, web=None if args.no_web else web,
              store_dir=args.store_dir, api_key_file=args.api_key_file, tls_cert=args.tls_cert, tls_key=args.tls_key)


if __name__ == "__main__":
    main()
