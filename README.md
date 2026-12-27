# AI Agent Action Gate

A standard-library Python prototype for keeping data restrictions attached as two simulated agents pass information between them. The demo uses a synthetic document and an in-memory email outbox.

From the workspace root:

```bash
python3 -m agent_gate.demo
python3 -m unittest agent_gate.test_gate -v
```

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

Licensed under [MIT](LICENSE).
