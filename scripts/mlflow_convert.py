"""Send the stored explainer traces to an MLflow server, once per file state.

Usage: uv run python -m scripts.mlflow_convert [URL]   (default http://127.0.0.1:5050)
"""

import json
import sys
import urllib.error
import urllib.request
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from hindsight.config import Config

DEFAULT_URL = "http://127.0.0.1:5050"
SENT_DIR = Path("data/mlflow/sent")
EXPERIMENT = "0"
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
STATUS = {"UNSET": 0, "OK": 1, "ERROR": 2}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    url = (args[0] if args else DEFAULT_URL).rstrip("/")
    root = Config.load().traces
    failed = False
    for path in sorted(root.glob("*/*/*.jsonl")):
        record = SENT_DIR / path.relative_to(root)
        if _recorded(record) == path.stat().st_size:
            continue
        data = path.read_bytes()
        try:
            spans = _complete_spans(data)
            body = json.dumps(otlp(spans)).encode() if spans else None
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"warning: {path}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        if body is None:
            continue
        try:
            _post(url, body)
        except urllib.error.HTTPError as e:
            failed = True
            print(f"error: {path}: HTTP {e.code} {e.reason}", file=sys.stderr)
            continue
        except OSError as e:
            print(f"error: cannot send to {url}: {e}", file=sys.stderr)
            return 1
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(str(len(data)))
        print(f"sent {path} ({len(spans)} spans)")
    return 1 if failed else 0


def _recorded(record: Path) -> int | None:
    try:
        return int(record.read_text())
    except OSError, ValueError:
        return None


def _complete_spans(data: bytes) -> list[dict[str, Any]]:
    complete = data[: data.rfind(b"\n") + 1]
    return [json.loads(line) for line in complete.splitlines() if line.strip()]


def _post(url: str, body: bytes) -> None:
    request = urllib.request.Request(
        f"{url}/v1/traces",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-mlflow-experiment-id": EXPERIMENT,
        },
    )
    with urllib.request.urlopen(request, timeout=30):
        pass


def otlp(spans: list[dict[str, Any]]) -> dict[str, Any]:
    conversation = _conversation(spans)
    return {
        "resourceSpans": [
            {
                "resource": {"attributes": _attributes({"service.name": "hindsight"})},
                "scopeSpans": [
                    {
                        "scope": {"name": "hindsight.explain"},
                        "spans": [_span(span, conversation) for span in spans],
                    }
                ],
            }
        ]
    }


def chat_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """OpenAI-style chat messages from OpenTelemetry gen_ai messages."""
    chat: list[dict[str, Any]] = []
    for message in messages:
        texts: list[str] = []
        thinking: list[str] = []
        calls: list[dict[str, Any]] = []
        for part in message["parts"]:
            match part["type"]:
                case "text":
                    texts.append(part.get("content", ""))
                case "thinking" | "reasoning":
                    thinking.append(part.get("content", ""))
                case "tool_call":
                    function = {
                        "name": part["name"],
                        "arguments": _text(part.get("arguments", {})),
                    }
                    calls.append(
                        {"id": part["id"], "type": "function", "function": function}
                    )
                case "tool_call_response":
                    chat.append(
                        {
                            "role": "tool",
                            "tool_call_id": part["id"],
                            "name": part.get("name"),
                            "content": _text(part.get("result", "")),
                        }
                    )
                case _:
                    texts.append(_text(part))
        if texts or thinking or calls:
            entry: dict[str, Any] = {
                "role": message["role"],
                "content": "\n\n".join(texts),
            }
            if thinking:
                entry["reasoning"] = "\n\n".join(thinking)
            if calls:
                entry["tool_calls"] = calls
            chat.append(entry)
    return chat


def system_messages(attributes: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The run's instructions, which pydantic-ai keeps out of the gen_ai messages."""
    parts = json.loads(attributes.get("gen_ai.system_instructions", "[]"))
    return chat_messages([{"role": "system", "parts": parts}])


def _conversation(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The last model request and its answer: each request repeats the history before it."""
    chats = [s for s in spans if "gen_ai.input.messages" in s["attributes"]]
    return _span_messages(chats[-1]) if chats else []


def _span_messages(span: dict[str, Any]) -> list[dict[str, Any]]:
    attributes = span["attributes"]
    return chat_messages(
        json.loads(attributes["gen_ai.input.messages"])
        + json.loads(attributes.get("gen_ai.output.messages", "[]"))
    )


def _span(span: dict[str, Any], conversation: list[dict[str, Any]]) -> dict[str, Any]:
    name, attributes = span["name"], dict(span["attributes"])
    if "gen_ai.input.messages" in attributes:
        attributes |= {
            "mlflow.chat.messages": json.dumps(_span_messages(span)),
            "mlflow.spanInputs": json.dumps(""),
            "mlflow.spanOutputs": json.dumps(""),
        }
    elif name == "explain" or "metadata" in attributes:
        if name == "explain":
            move = attributes
        else:
            move = json.loads(attributes["metadata"])
            conversation = system_messages(attributes) + conversation
        name = f"explain {move['game']} ply {move['ply']}"
        users = [m["content"] for m in conversation if m["role"] == "user"]
        last = conversation[-1] if conversation else {}
        answer = last.get("content", "") if last.get("role") == "assistant" else ""
        attributes |= {
            "mlflow.chat.messages": json.dumps(conversation),
            "mlflow.spanInputs": json.dumps(users[0] if users else ""),
            "mlflow.spanOutputs": json.dumps(answer),
        }
    result = {
        "traceId": _hex(span["context"]["trace_id"]),
        "spanId": _hex(span["context"]["span_id"]),
        "name": name,
        "startTimeUnixNano": _nanos(span["start_time"]),
        "endTimeUnixNano": _nanos(span["end_time"]),
        "attributes": _attributes(attributes),
        "events": [
            {
                "name": event["name"],
                "timeUnixNano": _nanos(event["timestamp"]),
                "attributes": _attributes(event.get("attributes") or {}),
            }
            for event in span.get("events", [])
        ],
        "status": {
            "code": STATUS[span["status"]["status_code"]],
            "message": span["status"].get("description", ""),
        },
    }
    if span["parent_id"]:
        result["parentSpanId"] = _hex(span["parent_id"])
    return result


def _hex(id: str) -> str:
    return id.removeprefix("0x")


def _nanos(stamp: str) -> str:
    micros = (datetime.fromisoformat(stamp) - EPOCH) // timedelta(microseconds=1)
    return str(micros * 1000)


def _text(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _attributes(values: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"key": k, "value": _value(v)} for k, v in values.items() if v is not None]


def _value(value: Any) -> dict[str, Any]:
    match value:
        case bool():
            return {"boolValue": value}
        case int():
            return {"intValue": str(value)}
        case float():
            return {"doubleValue": value}
        case list():
            return {"arrayValue": {"values": [_value(v) for v in value]}}
        case _:
            return {"stringValue": _text(value)}


if __name__ == "__main__":
    sys.exit(main())
