"""Ask about the bundled WAV recording via input_audio. Start the server first: sh openai/start.sh"""
import base64
import os
from pathlib import Path

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"
WAV = Path(__file__).resolve().parents[3] / "examples" / "assets" / "speech.wav"
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)
QUESTION = "What is the weather in the recording, and what activity does the speaker suggest?"

reply = client.chat.completions.create(
    model=MODEL,
    max_tokens=512,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
    messages=[
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                {
                    "type": "input_audio",
                    "input_audio": {
                        "data": base64.b64encode(WAV.read_bytes()).decode(),
                        "format": "wav",
                    },
                },
                {"type": "text", "text": QUESTION},
            ],
        },
    ],
)
print(reply.choices[0].message.content)
