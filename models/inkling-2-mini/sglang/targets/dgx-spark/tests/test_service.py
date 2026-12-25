"""Opt-in live API qualification; no inference dependencies on the host."""
import base64
import json
import os
from pathlib import Path
import struct
import urllib.error
import urllib.request
import zlib

import pytest


pytestmark = pytest.mark.skipif(
    os.getenv("INKLING_SERVICE_TESTS") != "1", reason="requires a ready Inkling service"
)
BASE_URL = os.getenv("INKLING_BASE_URL", "http://127.0.0.1:30000")


def record(name, value):
    if directory := os.getenv("INKLING_TEST_ARTIFACTS"):
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{name}.json").write_text(json.dumps(value, indent=2) + "\n")


def request(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE_URL + path, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        return urllib.request.urlopen(req, timeout=240)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")
        pytest.fail(f"{path} returned HTTP {exc.code}: {body}")


def chat(name, messages, **kwargs):
    payload = {
        "model": "inkling-2-mini", "messages": messages,
        "temperature": 0, "max_tokens": 1024,
        "chat_template_kwargs": {"reasoning_effort": "minimal"}, **kwargs,
    }
    with request("/v1/chat/completions", payload) as response:
        result = json.load(response)
    record(name, {"request": payload, "response": result})
    assert result["choices"][0]["finish_reason"] != "length", result
    return result["choices"][0]["message"]


def test_readiness_and_model():
    with request("/health") as response:
        assert response.status == 200
    with request("/v1/models") as response:
        models = json.load(response)
    record("models", models)
    assert "inkling-2-mini" in {model["id"] for model in models["data"]}


def test_text_chat():
    result = chat("chat", [{"role": "user", "content": "What is 17 + 25? Reply with just the number."}])
    assert result["content"].strip() == "42", result


def test_streaming_chat():
    payload = {
        "model": "inkling-2-mini", "stream": True, "temperature": 0,
        "max_tokens": 1024, "chat_template_kwargs": {"reasoning_effort": "minimal"},
        "messages": [{"role": "user", "content": "Reply with exactly: Inkling streaming ready"}],
    }
    events = []
    done = False
    with request("/v1/chat/completions", payload) as response:
        for line in response:
            if not line.startswith(b"data: "):
                continue
            data = line[6:].strip()
            if data == b"[DONE]":
                done = True
                break
            events.append(json.loads(data))
    record("streaming", {"request": payload, "events": events, "done": done})
    content = "".join(c["delta"].get("content") or "" for e in events for c in e.get("choices", []))
    assert done and content.strip() == "Inkling streaming ready", content
    assert any(c.get("finish_reason") == "stop" for e in events for c in e.get("choices", []))


def red_image_url():
    def chunk(kind, data):
        return struct.pack("!I", len(data)) + kind + data + struct.pack("!I", zlib.crc32(kind + data))

    # A deterministic 128px solid red PNG, using only the Python standard library.
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack("!2I5B", 128, 128, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress((b"\x00" + b"\xff\x00\x00" * 128) * 128))
    png += chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


def test_image_input():
    message = {"role": "user", "content": [
        {"type": "text", "text": "What is the dominant color in this image? Reply with one color word."},
        {"type": "image_url", "image_url": {"url": red_image_url()}},
    ]}
    result = chat("image", [message])
    assert result["content"].strip().lower().rstrip(".") == "red", result


def test_tool_call():
    tools = [{"type": "function", "function": {
        "name": "get_weather", "description": "Get the current weather for a city.",
        "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
    }}]
    messages = [{"role": "user", "content": "Use get_weather to look up the weather in London."}]
    result = chat("tool-call", messages,
                  tools=tools, tool_choice="auto")
    assert result.get("tool_calls"), result
    call = result["tool_calls"][0]
    assert call["function"]["name"] == "get_weather", result
    assert json.loads(call["function"]["arguments"])["city"].lower() == "london", result
    # Send the standard API message back unchanged, including JSON-string arguments.
    answer = chat("tool-result", [*messages, result, {
        "role": "tool", "tool_call_id": call["id"],
        "content": "London: 18 degrees Celsius and sunny.",
    }], tools=tools, tool_choice="auto")
    assert "18" in (answer.get("content") or ""), answer
