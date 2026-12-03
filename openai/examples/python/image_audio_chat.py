"""Combine two images, audio and text in one ordered user message. Start the server first: sh openai/start.sh"""
import base64
import os
from pathlib import Path

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"
ASSETS = Path(__file__).resolve().parents[3] / "examples" / "assets"
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)
QUESTION = "请依次描述两张图的颜色和形状，再转写音频中的英文。"


def image(name):
    data = base64.b64encode((ASSETS / name).read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + data}}


def audio(name):
    data = base64.b64encode((ASSETS / name).read_bytes()).decode()
    return {"type": "input_audio", "input_audio": {"data": data, "format": "wav"}}


reply = client.chat.completions.create(
    model=MODEL,
    max_tokens=512,
    messages=[
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                image("first-red-square.png"),
                audio("speech.wav"),
                image("second-blue-circle.png"),
                {"type": "text", "text": QUESTION},
            ],
        },
    ],
)
print(reply.choices[0].message.content)
