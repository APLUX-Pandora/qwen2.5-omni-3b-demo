"""Tool calling and JSON Schema structured output with the OpenAI Python client.

Start the server first: sh openai/start.sh
Run from the Demo root: python openai/examples/python/07_tool_calling.py
"""
import json
import os

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"
QUESTION = "What is the current weather in Tokyo? Use the get_weather tool."
SCHEMA_PROMPT = (
    "Extract the city, temperature in Celsius, and weather condition from this sentence: "
    "Tokyo is sunny and 22 degrees Celsius."
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get the current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name, e.g. Tokyo"},
                },
                "required": ["city"],
                "additionalProperties": False,
            },
        },
    }
]

WEATHER_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "weather_report",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
                "temperature_c": {"type": "integer"},
                "condition": {"type": "string"},
            },
            "required": ["city", "temperature_c", "condition"],
            "additionalProperties": False,
        },
    },
}


def run_local_tool(name, arguments_json):
    args = json.loads(arguments_json) if arguments_json else {}
    if name == "get_weather":
        city = args.get("city", "Unknown")
        return json.dumps({"city": city, "temperature_c": 22, "condition": "sunny"})
    return json.dumps({"error": f"unknown tool: {name}"})


# 1. Two-turn tool calling loop via /v1/chat/completions
messages = [{"role": "user", "content": QUESTION}]
turn1 = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=TOOLS,
    tool_choice="auto",
    max_tokens=256,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
)
choice1 = turn1.choices[0]
print("Turn 1 finish_reason:", choice1.finish_reason)
tool_calls = choice1.message.tool_calls or []
print(
    "Turn 1 tool_calls:",
    json.dumps(
        [{"id": tc.id, "name": tc.function.name, "arguments": tc.function.arguments} for tc in tool_calls],
        ensure_ascii=False,
    ),
)

messages.append(choice1.message.model_dump(exclude_none=True))
for tc in tool_calls:
    messages.append({
        "role": "tool",
        "tool_call_id": tc.id,
        "content": run_local_tool(tc.function.name, tc.function.arguments),
    })

turn2 = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=TOOLS,
    max_tokens=256,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
)
print("Turn 2 answer:", turn2.choices[0].message.content)

# 2. Structured Output with response_format=json_schema
structured = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "user", "content": SCHEMA_PROMPT}],
    response_format=WEATHER_SCHEMA,
    max_tokens=128,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
)
parsed = json.loads(structured.choices[0].message.content)
print("Structured JSON:", json.dumps(parsed, ensure_ascii=False))
