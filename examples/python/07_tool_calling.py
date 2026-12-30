"""Tool calling (multi-turn with DynamicCache) and JSON Schema structured output.

Run from the Demo root: python examples/python/07_tool_calling.py
"""
import json
from pathlib import Path

from pandora_qwen25_omni import DynamicCache, LanguageModel

MODEL_FILE = Path("models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu")
MMPROJ_FILE = Path("models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu")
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
                "temp_c": {"type": "integer"},
                "condition": {"type": "string"},
            },
            "required": ["city", "temp_c", "condition"],
            "additionalProperties": False,
        },
    },
}


def execute_tool(name: str, arguments_json: str) -> str:
    args = json.loads(arguments_json)
    if name == "get_weather":
        city = args.get("city", "Unknown")
        return json.dumps({"city": city, "temp_c": 22, "condition": "sunny"})
    return json.dumps({"error": f"unknown tool: {name}"})


with LanguageModel.from_pretrained(MODEL_FILE, mmproj_file=MMPROJ_FILE) as model:
    # 1. Two-turn tool-calling loop with DynamicCache KV reuse
    with DynamicCache() as cache:
        turn1 = model.generate(
            [{"role": "user", "content": QUESTION}],
            tools=TOOLS,
            tool_choice="auto",
            past_key_values=cache,
            max_new_tokens=128,
            do_sample=False,
            repetition_penalty=1.0,
        )
        print("Turn 1 finish_reason:", turn1.finish_reason)
        print("Turn 1 tool_calls:", json.dumps(list(turn1.tool_calls), ensure_ascii=False))

        if turn1.tool_calls:
            tool_messages = []
            for tc in turn1.tool_calls:
                fn = tc["function"] if "function" in tc else tc
                tool_output = execute_tool(fn["name"], fn["arguments"])
                print(f"Tool result ({fn['name']}):", tool_output)
                tool_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "name": fn["name"],
                        "content": tool_output,
                    }
                )
            turn2 = model.generate(
                tool_messages,
                tools=TOOLS,
                past_key_values=cache,
                max_new_tokens=128,
                do_sample=False,
                repetition_penalty=1.0,
            )
            print("Turn 2 cached_tokens:", turn2.statistics.get("cached_tokens"))
            print("Turn 2 answer:", turn2.text)

    # 2. Grammar-constrained JSON Schema structured output
    structured = model.generate(
        [{"role": "user", "content": SCHEMA_PROMPT}],
        response_format=WEATHER_SCHEMA,
        max_new_tokens=96,
        do_sample=False,
        repetition_penalty=1.0,
    )
    parsed = json.loads(structured.text)
    print("Structured JSON:", json.dumps(parsed, ensure_ascii=False))
