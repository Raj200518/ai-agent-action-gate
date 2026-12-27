# SPDX-License-Identifier: MIT
import json

from agent_gate.gate import Gate, Label


def main():
    gate = Gate(
        {"payroll": ("Synthetic payroll: employee A earns 123 test credits.", Label.RESTRICTED)},
        {"finance@example.test": True, "partner@example.test": False},
    )
    gate.read_document("reader", "payroll")
    summary = gate.handoff("reader", "Employee A receives 123 credits.")
    try:
        gate.propose_email("mailer", "partner@example.test", summary)
    except PermissionError:
        print("External email blocked.")

    request = gate.propose_email("mailer", "finance@example.test", summary)
    # Simulated trusted reviewer. Inspect the frozen message before approving.
    proposal = gate.review(request)
    print(f"Simulated review for {proposal.email.recipient}.")
    gate.decide(request, approved=True)
    gate.dispatch(request)
    print(f"Fake outbox count: {len(gate.outbox())}")
    print(json.dumps(gate.audit(), indent=2))


if __name__ == "__main__":
    main()
