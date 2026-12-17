"""Opt-in resource transports. Native search still receives a complete Harness."""

from rsi_lab.errors import ModelResponseValidationError, ValidationError
from rsi_lab.harness import loads, validate_update

PROTOCOL = "agent-instructions-v1"
MARKER = "config/editor-protocol.txt"
RESOURCES = "harness-file-replacements-v1"
RESOURCE_OUTPUT = (
    'For the response use only {"files":{"AGENTS.md":"complete new contents"}}. '
    'The example uses one file. Supply only changed editable files, with their complete text. '
    'The host rebuilds the full Harness from the selected parent. No code fences or serialized bundle.'
)
OUTPUT = ('The only editable resource is AGENTS.md. Return exactly one JSON object '
          '{"instructions":"complete replacement text for AGENTS.md"}. '
          'Write reusable agent instructions. Do not return code fences, the full bundle, '
          'a patch, or any other keys. The transport reconstructs the complete program '
          'from the frozen parent.')


def enabled(harness):
    return (harness.editable == ("prompt",) and harness.components.get("AGENTS.md") == "prompt"
            and harness.components.get(MARKER) == "config" and harness.files.get(MARKER) == PROTOCOL)


def system_contract(contract):
    return contract.replace("Return the entire bundle.", OUTPUT, 1)


def replace_files(source, response):
    """Keep native component permissions. Reject ambiguous or invalid edits without repair."""
    files = response.get("files") if type(response) is dict and set(response) == {"files"} else None
    if type(files) is not dict or not files or not all(type(v) is str for v in files.values()):
        raise ModelResponseValidationError("Expected a nonempty map of Harness resources")
    try:
        candidate = loads(source).replace(files).dumps()
        validate_update(source, candidate)
    except ValidationError as exc:
        raise ModelResponseValidationError("Invalid Harness resource edit") from exc
    return candidate.replace(chr(96), '\\u0060')


def apply(source, response):
    parent = loads(source)
    if not enabled(parent):
        raise ValidationError("Instructions transport requires an opted-in prompt-only parent")
    if (type(response) is not dict or set(response) != {"instructions"}
            or type(response["instructions"]) is not str or not response["instructions"].strip()):
        raise ModelResponseValidationError("Expected a single nonempty instructions field")
    try:
        candidate = parent.replace({"AGENTS.md": response["instructions"]}).dumps()
        validate_update(source, candidate)
    except ValidationError as exc:
        raise ModelResponseValidationError("Invalid instruction replacement") from exc
    # A backtick in literal resource text must not terminate the upstream fence.
    return candidate.replace(chr(96), '\\u0060')
