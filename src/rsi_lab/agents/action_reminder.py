"""Optional, task-independent reminder for JSON actions after an observation."""
import json

REMINDER = (
    'Reply with one line of JSON only. Write the entire object, starting with '
    '{"tool":"name","arguments":{...}} or {"done":true,"answer":"..."}. '
    'Use the declared name and arguments. Encode line breaks as \\n and quotes as \\" '
    'inside strings. Do not emit native tool calls, XML or Markdown.'
)


def prepare(messages, task, step):
    from context.original import prepare as original

    rows = original(messages, task, step)
    if (step == 1 or task.get("context_options")
            or task["max_steps"] - step < task["final_text_steps"]):
        return rows
    return [*rows, {"role": "user", "content": json.dumps({"format_hint": REMINDER})}]
