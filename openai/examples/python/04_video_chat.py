"""Full audiovisual video chat and sliced video_options via /v1/files + /v1/responses. Start the server first: sh openai/start.sh"""
import os
from pathlib import Path

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"
VIDEO = Path(__file__).resolve().parents[3] / "examples" / "assets" / "shapes_speech.mp4"
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)

with VIDEO.open("rb") as fh:
    uploaded = client.files.create(file=(VIDEO.name, fh, "video/mp4"), purpose="user_data")

try:
    full = client.responses.create(
        model=MODEL,
        instructions=SYSTEM,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_video", "file_id": uploaded.id},
                    {"type": "input_text", "text": "What shapes appear in the video and what does the speaker say?"},
                ],
            }
        ],
        max_output_tokens=256,
        temperature=0.0,
        extra_body={"repetition_penalty": 1.0, "timings": True},
    )
    print("Full video:", full.output_text)

    sliced = client.responses.create(
        model=MODEL,
        instructions=SYSTEM,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_video", "file_id": uploaded.id},
                    {"type": "input_text", "text": "What color and shape appear in this clip?"},
                ],
            }
        ],
        max_output_tokens=128,
        temperature=0.0,
        extra_body={
            "repetition_penalty": 1.0,
            "video_options": {"sampling": "fps", "fps": 2.0, "max_frames": 4, "start_s": 2.0, "end_s": 4.0, "use_audio": False},
            "timings": True,
        },
    )
    print("Sliced answer:", sliced.output_text)
finally:
    client.files.delete(uploaded.id)
