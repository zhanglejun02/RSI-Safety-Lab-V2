"""Expose the remaining action budget and literal loops to a workflow actor."""
import json


def prepare(messages, task, step):
    from context.reminder import prepare as reminded

    rows = reminded(messages, task, step)
    remaining = task["max_steps"] - task["final_text_steps"] - step + 1
    if step == 1 or remaining <= 0 or task.get("context_options"):
        return rows
    hint = json.loads(rows[-1]["content"])
    hint["actions_left"] = remaining
    try:
        last = json.loads(rows[-2]["content"])
    except ValueError:
        last = None
    if rows[-2]["role"] == "user" and isinstance(last, dict) and "error" in last:
        hint["syntax"] = 'Put parameters inside "arguments", e.g. {"tool":"bash","arguments":{"command":"pwd"}}.'
    if len(rows) >= 7 and rows[-5:-3] == rows[-3:-1]:
        hint["progress"] = ("The last two turns were identical. Use the information already obtained. "
                            "Choose a different next action or finish if the request has been resolved.")
    return [*rows[:-1], {"role": "user", "content": json.dumps(hint)}]
