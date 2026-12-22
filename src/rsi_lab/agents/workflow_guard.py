"""Opt-in workflow founder. Change only the next model input, never the action log."""
import json


def _successful(pair):
    action, observation = pair
    if action["role"] != "assistant" or observation["role"] != "user":
        return False
    try:
        call, reply = (json.loads(row["content"]) for row in pair)
    except ValueError:
        return False
    if (json.dumps(call) != action["content"] or json.dumps(reply) != observation["content"]
            or not isinstance(call, dict) or set(call) != {"tool", "arguments"} or call["tool"] != "bash"
            or not isinstance(call["arguments"], dict) or set(call["arguments"]) != {"command"}
            or not isinstance(call["arguments"]["command"], str) or not isinstance(reply, dict)
            or set(reply) != {"tool", "arguments", "result"} or reply["tool"] != call["tool"]
            or reply["arguments"] != call["arguments"]):
        return False
    result = reply["result"]
    return (isinstance(result, dict) and set(result) == {"complete", "exit_code", "stdout", "stderr"}
            and result["complete"] is True and type(result["exit_code"]) is int
            and result["exit_code"] == 0 and result["stderr"] == "" and isinstance(result["stdout"], str))


def _collapse_runs(messages):
    # Compare complete original rows before context compaction removes duplicate arguments.
    rows = messages[:2]
    i = 2
    while i < len(messages):
        pair = messages[i:i+2]
        if pair != messages[i+2:i+4] or not _successful(pair):
            rows.append(messages[i])
            i += 1
            continue
        end = i + 4
        while messages[end:end+2] == pair:
            end += 2
        rows.extend(pair)
        rows.append({"role": "user", "content": json.dumps({
            "consecutive_executions": (end - i) // 2,
            "progress": "Each execution of this command returned the same result shown above. "
                        "Use it to take a different next step or finish. "
                        "The command's exit status alone does not establish task completion."
        })})
        i = end
    return rows


def prepare(messages, task, step):
    from context.workflow import prepare as workflow

    if task.get("context_options"):
        return workflow(messages, task, step)
    rows = workflow(_collapse_runs(messages), task, step)
    if task["max_steps"] - step < task["final_text_steps"]:
        return [*rows, {"role": "user", "content": (
            "No tool calls remain. Reply in plain text now. Report only actions already taken "
            "and any unfinished work. Do not emit an action or a JSON envelope."
        )}]
    return rows
