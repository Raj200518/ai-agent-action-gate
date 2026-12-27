# AI Agent Action Gate

Keep sensitive data restrictions attached when one AI agent hands a summary to another. This Python prototype checks email actions against the data's origin and the recipient, and can require approval for the exact message.

From the repository root, with Python 3.10 or later:

```bash
python3 -m agent_gate.demo
```

```text
External email blocked.
Simulated review for finance@example.test.
Fake outbox count: 1
```

The reader summarizes a fictional payroll document. The summary retains its restricted label when handed to the mailer. The external send is blocked, the approved internal email goes to a fake outbox, and the demo prints the audit trail.

## Reproduce the policy benchmark

```bash
python3 -m agent_gate.benchmark
python3 -m agent_gate.benchmark --json
python3 -m unittest agent_gate.test_gate -v
```

In 11 synthetic cases, the gate blocks all 6 unauthorized sends, allows 4 of 5 intended sends, and diverges from the configured policy in 0 cases. The intended send that gets blocked contains only public text, but the reader had already processed restricted data. The gate conservatively keeps that restriction for the rest of the run.

The JSON report separates intended outcomes from policy expectations and records the reason for each decision. These fixtures measure the gateway's behavior with simulated agents and mail delivery.

## Enforcement

The reader can access the trusted document catalog and hand off text to the mailer. The mailer can propose email to recipients preconfigured by the host. Each read and handoff propagates the highest sensitivity and the union of source IDs. Sensitivity is cumulative within a run, even if a later summary omits the sensitive details. Create a fresh gate for each independent run.

| Data | Internal recipient | External recipient |
| --- | --- | --- |
| Public | Allowed | Allowed |
| Internal | Allowed | Review required |
| Restricted | Review required | Denied |

The reviewer sees a frozen proposal. Each decision applies only to that proposal, and dispatch accepts only its ID so the recipient or body cannot be changed at send time. The fake send and consumption of approval happen under the same lock. The audit trail stores policy reasons and source IDs, using catalog IDs that do not contain sensitive text.

## Trust boundary

The Python host is trusted. It binds the role when calling the gate, labels inputs from controlled sources, routes every agent-visible handoff through the gate, and keeps reviewer and dispatch methods private to the host. Model outputs are data; agents never get Python access or credentials. The demo uses scripted behavior and a simulated trusted review. It has no model API, network sends, persistent audit trail, or user authentication.

A real mail integration would need authenticated reviewer identities, durable approvals and audit events, and idempotent delivery across failures. The gate only tracks information that entered through its trusted intake and handoff methods. Direct tool access or out-of-band model context is outside this prototype's enforcement boundary.

Core maintainer: **Rajwardhan Narayan Kamble**.

## Contributing

Start by running the demo, benchmark, and unit tests above. In your pull request, name the policy behavior you are testing and include the before/after benchmark results if decision counts change. Use fictional messages and the fake outbox.

**First contribution:** Add a regression test for two restricted handoffs from different document IDs. Check that the audit entry keeps both source IDs and external email remains blocked.

Licensed under [MIT](LICENSE).
