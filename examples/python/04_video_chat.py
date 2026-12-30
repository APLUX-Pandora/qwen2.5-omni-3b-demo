"""Audiovisual video chat, container probing, frame preprocessing, and time-sliced inference."""
from pathlib import Path

from pandora_qwen25_omni import LanguageModel

ROOT = Path(__file__).resolve().parents[2]
VIDEO = ROOT / "examples" / "assets" / "shapes_speech.mp4"
MODEL_FILE = Path("models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu")
MMPROJ_FILE = Path("models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu")
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)

with LanguageModel.from_pretrained(MODEL_FILE, mmproj_file=MMPROJ_FILE) as model:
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
                    {"type": "text", "text": "What shapes and colors appear in the video?"},
                ],
            },
        ],
        max_new_tokens=128,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print("Full video:", full.text)

    slice_opts = {"sampling": "uniform", "max_frames": 4, "start_s": 0.0, "end_s": 3.0}
    prep = model.preprocess_video(VIDEO, video_options=slice_opts, include_frames=True)
    print(
        f"Preprocess: frames={prep.frame_count} units={prep.visual_units} "
        f"est_tokens={prep.estimated_video_tokens} ms={prep.timings['total_ms']:.1f} "
        f"rgb_shape={prep.frames.shape if prep.frames is not None else None}"
    )

    sliced_messages = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                {"type": "video", "video": VIDEO},
                {"type": "text", "text": "Describe the shape and color in the first half of the video."},
            ],
        },
    ]
    plan = model.count_tokens(sliced_messages, video_options=slice_opts, max_new_tokens=128)
    print(f"Token plan: input={plan['input_tokens']} usable={plan['context_usable_tokens']} fits={plan['fits']}")

    sliced = model.generate(
        sliced_messages,
        video_options=slice_opts,
        max_new_tokens=128,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print("Sliced video:", sliced.text)
