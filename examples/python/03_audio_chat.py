"""Ask about the bundled audio and print the text answer."""
from pathlib import Path

from pandora_qwen25_omni import LanguageModel

MODEL_FILE = Path("models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu")
MMPROJ_FILE = Path("models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu")
SAMPLES = Path(__file__).resolve().parents[1] / "assets"
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)

AUDIO = SAMPLES / "speech.wav"
QUESTION = "What is the weather in the recording, and what activity does the speaker suggest?"

messages = [
    {"role": "system", "content": SYSTEM},
    {
        "role": "user",
        "content": [
            {"type": "audio", "audio": AUDIO},
            {"type": "text", "text": QUESTION},
        ],
    },
]
with LanguageModel.from_pretrained(MODEL_FILE, mmproj_file=MMPROJ_FILE) as model:
    result = model.generate(
        messages,
        max_new_tokens=128,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print(result.text)
