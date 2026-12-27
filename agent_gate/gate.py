# SPDX-License-Identifier: MIT
"""In-process policy prototype. Call only from a trusted host adapter."""

from dataclasses import dataclass, field
from enum import IntEnum
from threading import Lock
from uuid import uuid4


class Label(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    RESTRICTED = 2


@dataclass(frozen=True)
class Scope:
    label: Label = Label.PUBLIC
    sources: frozenset[str] = frozenset()

    def merge(self, other):
        return Scope(max(self.label, other.label), self.sources | other.sources)


@dataclass(frozen=True)
class Email:
    recipient: str
    body: str = field(repr=False)


@dataclass(frozen=True)
class Proposal:
    email: Email
    scope: Scope
    approval_required: bool


class Gate:
    """The host owns this object, document intake, review and the mail sink."""

    def __init__(self, documents, recipients):
        self._documents = dict(documents)
        self._recipients = dict(recipients)  # Exact addresses -> internal (bool).
        self._scopes = {"reader": Scope(), "mailer": Scope()}
        self._pending = {}
        self._approved = set()
        self._outbox = []
        self._audit = []
        self._lock = Lock()

    def _record(self, action, reason, scope=Scope(), request_id=None):
        self._audit.append({
            "action": action,
            "reason": reason,
            "label": scope.label.name.lower(),
            "sources": sorted(scope.sources),
            "request_id": request_id,
        })

    def read_document(self, agent, document):
        with self._lock:
            if agent != "reader" or document not in self._documents:
                self._record("deny", "document_access_denied")
                raise PermissionError("Document access denied")
            text, label = self._documents[document]
            scope = Scope(label, frozenset({document}))
            self._scopes[agent] = self._scopes[agent].merge(scope)
            self._record("read", "document_released", self._scopes[agent])
            return text

    def handoff(self, agent, text):
        with self._lock:
            if agent != "reader":
                self._record("deny", "handoff_access_denied")
                raise PermissionError("Handoff access denied")
            scope = self._scopes["mailer"].merge(self._scopes[agent])
            self._scopes["mailer"] = scope
            self._record("handoff", "scope_inherited", scope)
            return text

    def propose_email(self, agent, recipient, body):
        with self._lock:
            if agent != "mailer" or recipient not in self._recipients:
                self._record("deny", "email_access_denied")
                raise PermissionError("Email access denied")
            scope = self._scopes[agent]
            internal = self._recipients[recipient]
            if not internal and scope.label == Label.RESTRICTED:
                self._record("deny", "restricted_external_email", scope)
                raise PermissionError("Restricted data cannot be emailed externally")
            request_id = uuid4().hex
            needs_review = scope.label == Label.RESTRICTED or (
                scope.label == Label.INTERNAL and not internal
            )
            self._pending[request_id] = Proposal(Email(recipient, body), scope, needs_review)
            self._record("propose", "review_required" if needs_review else "ready", scope, request_id)
            return request_id

    def review(self, request_id):
        """Return the exact frozen proposal to the trusted reviewer."""
        with self._lock:
            return self._pending[request_id]

    def decide(self, request_id, *, approved):
        """Trusted reviewer callback. Pending proposals may be rejected."""
        with self._lock:
            proposal = self._pending[request_id]
            if approved:
                self._approved.add(request_id)
            else:
                self._pending.pop(request_id)
                self._approved.discard(request_id)
            self._record("review", "approved" if approved else "rejected", proposal.scope, request_id)

    def dispatch(self, request_id):
        """Send the stored message exactly once to the fake outbox."""
        with self._lock:
            proposal = self._pending.get(request_id)
            if proposal is None:
                self._record("deny", "unknown_or_consumed_request")
                raise PermissionError("Unknown or consumed request")
            if proposal.approval_required and request_id not in self._approved:
                self._record("deny", "approval_missing", proposal.scope, request_id)
                raise PermissionError("Approval required")
            self._outbox.append(proposal.email)
            self._pending.pop(request_id)
            self._approved.discard(request_id)
            self._record("dispatch", "sent_to_fake_outbox", proposal.scope, request_id)

    def audit(self):
        with self._lock:
            return [{**event, "sources": list(event["sources"])} for event in self._audit]

    def outbox(self):
        with self._lock:
            return tuple(self._outbox)
