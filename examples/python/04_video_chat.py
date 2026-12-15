"""Audiovisual video chat, container probing, frame preprocessing, and time-sliced inference."""
from pathlib import Path

from pandora_qwen25_omni import LanguageModel

ROOT = Path(__file__).resolve().parents[2]
VIDEO = ROOT / "examples" / "assets" / "shapes_speech.mp4"
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)

with LanguageModel.from_pretrained(ROOT / "models") as model:
    meta = model.inspect_video(VIDEO)
    print(
        f"Inspect: {meta['format']} {meta['codec']} {meta['width']}x{meta['height']} "
        f"duration={meta['duration_s']:.2f}s has_audio={meta['has_audio']}"
    )

    full = model.generate(
        [
            {"role": "system", "content": SYSTEM},
            {
                "role": "user",
                "content": [
                    {"type": "video", "video": VIDEO},
                    {"type": "text", "text": "What shapes appear in the video and what does the speaker say?"},
                ],
            },
        ],
        max_new_tokens=256,
        do_sample=False,
    )
    stats = full.statistics
    print("Full video:", full.text)
    print(
        f"frames={stats.get('video_frames')} units={stats.get('video_units')} "
        f"video_preprocess_ms={stats.get('video_preprocess_ms', 0.0):.1f}"
    )

    slice_opts = {"sampling": "fps", "fps": 2.0, "max_frames": 4, "start_s": 2.0, "end_s": 4.0, "use_audio": False}
    prep = model.preprocess_video(VIDEO, video_options=slice_opts, include_frames=True)
    print(
        f"Preprocess [2s..4s]: frames={prep.frame_count} units={prep.visual_units} "
        f"est_video_tokens={prep.estimated_video_tokens} shape={tuple(prep.frames.shape)} "
        f"bucket={prep.bucket}"
    )

    slice_messages = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                {"type": "video", "video": VIDEO},
                {"type": "text", "text": "What color and shape appear in this clip?"},
            ],
        },
    ]
    plan = model.count_tokens(slice_messages, video_options=slice_opts, max_new_tokens=128)
    print(f"Token plan: input_tokens={plan['input_tokens']} video_tokens={plan['video_tokens']} fits={plan['fits']}")

    sliced = model.generate(slice_messages, video_options=slice_opts, max_new_tokens=128, do_sample=False, repetition_penalty=1.0)
    print("Sliced answer:", sliced.text)
