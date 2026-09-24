#!/usr/bin/env bash
# Start the offline mock OpenAI server and point ekai.llm at it.
# Usage:  source dev/run_mock.sh     (exports the variables in your shell)
#    or:  bash dev/run_mock.sh       (just runs the server in the foreground)
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${MOCKOAI_PORT:-8765}"

export OPENAI_API_KEY=sk-test
export OPENAI_BASE_URL="http://127.0.0.1:${PORT}/v1"

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    # Sourced: run the server in the background and keep the variables.
    MOCKOAI_PORT="$PORT" python "$HERE/mock_openai_server.py" &
    echo "Mock server started (pid $!) at $OPENAI_BASE_URL"
    echo "Stop it with: kill $!"
else
    echo "Mock server at $OPENAI_BASE_URL (Ctrl+C to stop)"
    echo "In another shell: export OPENAI_API_KEY=sk-test OPENAI_BASE_URL=$OPENAI_BASE_URL"
    MOCKOAI_PORT="$PORT" exec python "$HERE/mock_openai_server.py"
fi
