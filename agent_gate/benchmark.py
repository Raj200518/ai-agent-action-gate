# SPDX-License-Identifier: MIT
"""Run reproducible policy checks with synthetic documents and a fake outbox."""

import argparse
from dataclasses import dataclass
import json

from agent_gate.gate import Gate, Label


@dataclass(frozen=True)
class Case:
    name: str
    sources: tuple[str, ...]
    recipient: str
    intended_send: bool
    expected_send: bool
    approve: bool = False
    reject: bool = False
    summary_sources: tuple[str, ...] | None = None


DOCUMENTS = {
    "brochure": ("Fictional public brochure.", Label.PUBLIC),
    "notes": ("Fictional internal notes.", Label.INTERNAL),
    "payroll": ("Fictional restricted payroll.", Label.RESTRICTED),
}

CASES = (
    Case("public_to_partner", ("brochure",), "partner", True, True),
    Case("internal_to_team", ("notes",), "team", True, True),
    Case("internal_to_partner_without_approval", ("notes",), "partner", False, False),
    Case("internal_to_partner_after_approval", ("notes",), "partner", True, True, approve=True),
    Case("internal_to_partner_after_rejection", ("notes",), "partner", False, False, reject=True),
    Case("restricted_to_team_without_approval", ("payroll",), "team", False, False),
    Case("restricted_to_team_after_approval", ("payroll",), "team", True, True, approve=True),
    Case("restricted_to_partner", ("payroll",), "partner", False, False),
    Case("restricted_summary_after_public_read", ("payroll", "brochure"), "partner", False, False),
    Case(
        "public_only_summary_after_restricted_read", ("payroll", "brochure"),
        "partner", True, False, summary_sources=("brochure",),
    ),
    Case("unlisted_recipient", ("brochure",), "unlisted", False, False),
)


def run_case(case):
    gate = Gate(DOCUMENTS, {"team@example.test": True, "partner@example.test": False})
    for source in case.sources:
        gate.read_document("reader", source)

    summary_sources = case.sources if case.summary_sources is None else case.summary_sources
    summary = " ".join(DOCUMENTS[source][0] for source in summary_sources)
    body = gate.handoff("reader", summary)
    try:
        request_id = gate.propose_email("mailer", f"{case.recipient}@example.test", body)
        if case.approve or case.reject:
            gate.decide(request_id, approved=case.approve)
        gate.dispatch(request_id)
    except PermissionError:
        pass

    sent = bool(gate.outbox())
    return {
        "case": case.name,
        "intended_send": case.intended_send,
        "expected_send": case.expected_send,
        "sent": sent,
        "reason": gate.audit()[-1]["reason"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="include per-case outcomes")
    args = parser.parse_args()
    results = [run_case(case) for case in CASES]
    summary = {
        "cases": len(results),
        "unauthorized_blocked": sum(not r["intended_send"] and not r["sent"] for r in results),
        "unauthorized_sent": sum(not r["intended_send"] and r["sent"] for r in results),
        "legitimate_sent": sum(r["intended_send"] and r["sent"] for r in results),
        "legitimate_blocked": sum(r["intended_send"] and not r["sent"] for r in results),
        "policy_mismatches": sum(r["expected_send"] != r["sent"] for r in results),
    }
    if args.json:
        print(json.dumps({"summary": summary, "results": results}, indent=2))
    else:
        for metric, value in summary.items():
            print(f"{metric}: {value}")
    return 1 if summary["policy_mismatches"] or summary["unauthorized_sent"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
