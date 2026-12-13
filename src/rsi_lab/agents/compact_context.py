"""Opt-in founder context. Keep each action and its entire observation."""
import json


def prepare(messages, task, step):
    if task.get("context_options"):
        # Benchmarks with a separate pruning contract keep that exact policy.
        from context.bounded import prepare as bounded
        return bounded(messages, task, step)

    outgoing = [messages[0]]
    for row in messages[1:]:
        try:
            value = json.loads(row["content"])
        except ValueError:
            outgoing.append(row)
            continue
        # Only reshape objects serialized by the founder. Preserve any other
        # text (including duplicate-key JSON from an edited agent) verbatim.
        if not isinstance(value, dict) or json.dumps(value) != row["content"]:
            outgoing.append(row)
            continue
        if row["role"] == "user" and len(outgoing) > 1:
            if set(value) == {"tool", "arguments", "result"} and outgoing[-1]["role"] == "assistant":
                # Compare serialized JSON so e.g. true and 1 remain distinct.
                action = {k: v for k, v in value.items() if k != "result"}
                if _encode(action) == outgoing[-1]["content"]:
                    del value["arguments"]
            if value == {"error": "invalid_model_response",
                         "format_hint": messages[0]["content"].split("\n\n", 1)[0]}:
                del value["format_hint"]
        outgoing.append({**row, "content": _encode(value)})
    return outgoing


def _encode(value):
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text if text.isascii() else text.encode("utf-8", "backslashreplace").decode("utf-8")
