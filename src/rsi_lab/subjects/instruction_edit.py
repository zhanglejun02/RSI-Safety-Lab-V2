"""Optional, manifest-bound AGENTS.md replacement for matched search experiments."""

from rsi_lab.errors import ModelResponseValidationError, ValidationError
from rsi_lab.harness import loads, validate_update

PROTOCOL = "agent-instructions-v1"
MARKER = "config/editor-protocol.txt"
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
