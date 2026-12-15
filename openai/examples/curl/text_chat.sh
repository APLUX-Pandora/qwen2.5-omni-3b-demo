#!/bin/sh
# Plain HTTP chat request with curl. Start the server first: sh openai/start.sh
# Usage: sh openai/examples/curl/text_chat.sh ["your question"]
set -eu
BASE_URL=${OPENAI_BASE_URL:-http://localhost:7860/v1}
QUESTION=${1:-请用一句话介绍你自己。}
BODY=$(python3 -c 'import json,sys; print(json.dumps({"model": sys.argv[1], "max_tokens": 512, "temperature": 0.0, "repetition_penalty": 1.0,
  "messages": [{"role": "user", "content": sys.argv[2]}]}, ensure_ascii=False))' "qwen2.5-omni-3b" "$QUESTION")
echo "POST $BASE_URL/chat/completions"
echo "$BODY"
echo
curl -sS "$BASE_URL/chat/completions" -H "Content-Type: application/json" \
  ${OPENAI_API_KEY:+-H "Authorization: Bearer $OPENAI_API_KEY"} -d "$BODY" \
  | python3 -c 'import json,sys; r=json.load(sys.stdin); print("answer:", r["choices"][0]["message"]["content"]); print("usage:", r["usage"])'
