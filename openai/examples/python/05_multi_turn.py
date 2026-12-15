"""Multi-turn conversation persistence, context inspection, and /reset demo.

    python openai/examples/python/05_multi_turn.py                     save a new conversation and demo /reset
    python openai/examples/python/05_multi_turn.py <conversation-id>   load it and ask one more question
    python openai/examples/python/05_multi_turn.py <conversation-id> --delete

Start the server first: sh openai/start.sh
"""
import os
import sys

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"


def ask(conversation_id, question, max_output_tokens=512):
    response = client.responses.create(
        model=MODEL,
        conversation=conversation_id,
        input=question,
        max_output_tokens=max_output_tokens,
        temperature=0.0,
        extra_body={"repetition_penalty": 1.0},
    )
    print(f"User: {question}")
    print(f"Assistant: {response.output_text}")
    print(f"cached tokens: {response.usage.input_tokens_details.cached_tokens}")


def demo_reset():
    temp = client.conversations.create()
    try:
        ask(temp.id, "记住暗号：火星。", max_output_tokens=128)
        client.post(f"/edge_extension/conversations/{temp.id}/reset", cast_to=object)
        ctx = client.get(f"/edge_extension/conversations/{temp.id}/context", cast_to=object)
        print(f"After /reset: turns={ctx['turns']} used_tokens={ctx['used_tokens']} resets={ctx['resets']}")
        ask(temp.id, "刚才的暗号是什么？", max_output_tokens=128)
    finally:
        client.conversations.delete(temp.id)


if len(sys.argv) == 1:
    conversation = client.conversations.create()
    for text in ("我叫小秦。", "我叫什么？", "用英文回答上一题。"):
        ask(conversation.id, text)
    ctx = client.get(f"/edge_extension/conversations/{conversation.id}/context", cast_to=object)
    print(f"Context: turns={ctx['turns']} used_tokens={ctx['used_tokens']}/{ctx['usable_tokens']}")
    print(f"saved: {conversation.id}")
    demo_reset()
elif "--delete" in sys.argv:
    client.conversations.delete(sys.argv[1])
    print("deleted")
else:
    for item in client.conversations.items.list(sys.argv[1], order="asc"):
        print(f"saved {item.role}: {item.content[0].text}")
    ask(sys.argv[1], "我最开始说了什么？")
