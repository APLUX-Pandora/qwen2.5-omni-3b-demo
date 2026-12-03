"""Save a conversation on the server, and load it again later, also after a server restart.

    python openai/examples/python/conversation.py                     new conversation, saved; prints its id
    python openai/examples/python/conversation.py <conversation-id>   load it and ask one more question
    python openai/examples/python/conversation.py <conversation-id> --delete

Only requests with a conversation (or store=True) are saved. The server keeps the messages and the KV cache, and
restores the KV cache by itself. Start the server first: sh openai/start.sh
"""
import os
import sys

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"


def ask(conversation_id, question):
    response = client.responses.create(model=MODEL, conversation=conversation_id, input=question, max_output_tokens=512)
    print(f"User: {question}")
    print(f"Assistant: {response.output_text}")
    print(f"cached tokens: {response.usage.input_tokens_details.cached_tokens}")


if len(sys.argv) == 1:
    conversation = client.conversations.create()
    for text in ("我叫小秦。", "我叫什么？", "用英文回答上一题。"):
        ask(conversation.id, text)
    print(f"saved: {conversation.id}")
elif "--delete" in sys.argv:
    client.conversations.delete(sys.argv[1])
    print("deleted")
else:
    for item in client.conversations.items.list(sys.argv[1], order="asc"):
        print(f"saved {item.role}: {item.content[0].text}")
    ask(sys.argv[1], "我最开始说了什么？")
