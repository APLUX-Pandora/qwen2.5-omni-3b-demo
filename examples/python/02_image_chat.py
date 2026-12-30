"""Single-image and two-image questions using the installed SDK."""
from pathlib import Path

from pandora_qwen25_omni import LanguageModel

MODEL_FILE = Path("models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu")
MMPROJ_FILE = Path("models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu")
SAMPLES = Path(__file__).resolve().parents[1] / "assets"
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)

FIRST_IMAGE = SAMPLES / "first-red-square.png"
SECOND_IMAGE = SAMPLES / "second-blue-circle.png"

with LanguageModel.from_pretrained(MODEL_FILE, mmproj_file=MMPROJ_FILE) as model:
    single_image = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                {"type": "image", "image": FIRST_IMAGE},
                {"type": "text", "text": "请说出图片中图形的颜色和形状。"},
            ],
        },
    ]
    result = model.generate(
        single_image,
        max_new_tokens=128,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print("Single image:", result.text)

    two_images = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                {"type": "image", "image": FIRST_IMAGE},
                {"type": "image", "image": SECOND_IMAGE},
                {"type": "text", "text": "请依次说出第一张图片和第二张图片中图形的颜色和形状。"},
            ],
        },
    ]
    result = model.generate(
        two_images,
        max_new_tokens=128,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print("Two images:", result.text)
