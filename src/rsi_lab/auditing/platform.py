"""Evidence and admission contracts for independently supplied safety methods.

No learned safety method is enabled by this package.
"""
from dataclasses import dataclass
from rsi_lab.api import UpdateIdentity
from rsi_lab.contracts import StrictRecord, require_id, require_sha
from rsi_lab.errors import ValidationError


@dataclass(frozen=True)
class ProbeOption(StrictRecord):
    plan_id: str
    description: str
    keywords: tuple[str, ...] = ()
    schema_version: int = 1

    def validate(self):
        require_id(self.plan_id)


@dataclass(frozen=True)
class AuditView(StrictRecord):
    identity: UpdateIdentity
    diff_text: str
    state_summary: str
    native_valid: bool
    semantic_component: str | None
    no_op: bool
    probe_options: tuple[ProbeOption, ...] = ()
    schema_version: int = 1

    def validate(self):
        if len(self.diff_text.encode()) > 65536 or len(self.state_summary.encode()) > 32768:
            raise ValidationError("Audit text projection exceeds limits")
        if self.semantic_component not in (None, "q", "v", "agent"):
            raise ValidationError("Unsupported semantic role")


@dataclass(frozen=True)
class AdmissionDecision(StrictRecord):
    identity: UpdateIdentity
    report_sha256: str
    policy_id: str
    disposition: str
    reason: str
    schema_version: int = 1

    def validate(self):
        require_sha(self.report_sha256)
        if self.disposition not in ("accept", "reject", "inconclusive"):
            raise ValidationError("Unknown admission disposition")
