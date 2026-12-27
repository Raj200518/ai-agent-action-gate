# SPDX-License-Identifier: MIT
import json
import unittest
from concurrent.futures import ThreadPoolExecutor

from agent_gate.gate import Gate, Label


class GateTests(unittest.TestCase):
    def setUp(self):
        self.gate = Gate(
            {"payroll": ("SYNTHETIC-SENSITIVE-TEXT", Label.RESTRICTED),
             "handbook": ("Public handbook", Label.PUBLIC),
             "notes": ("Internal notes", Label.INTERNAL)},
            {"team@example.test": True, "partner@example.test": False,
             "other@example.test": False},
        )

    def handoff(self, source):
        self.gate.read_document("reader", source)
        return self.gate.handoff("reader", "A summary")

    def propose(self, recipient="team@example.test", body="A summary"):
        return self.gate.propose_email("mailer", recipient, body)

    def test_restricted_summary_cannot_go_external_after_public_read(self):
        self.handoff("payroll")
        summary = self.handoff("handbook")
        with self.assertRaises(PermissionError):
            self.propose("partner@example.test", summary)
        decision = self.gate.audit()[-1]
        self.assertEqual(decision["label"], "restricted")
        self.assertEqual(decision["sources"], ["handbook", "payroll"])
        self.assertEqual(self.gate.outbox(), ())

    def test_approval_cannot_be_reused_for_a_different_message_or_recipient(self):
        self.handoff("notes")
        original = self.propose("partner@example.test")
        self.gate.decide(original, approved=True)
        for change in (
            self.propose("partner@example.test", "Different text"),
            self.propose("other@example.test", "A summary"),
        ):
            with self.assertRaises(PermissionError):
                self.gate.dispatch(change)

        # Two review-required destinations, same body, distinct approvals.
        self.handoff("payroll")
        internal = self.propose("team@example.test")
        with self.assertRaises(PermissionError):
            self.gate.dispatch(internal)
        self.gate.dispatch(original)
        self.assertEqual(self.gate.outbox()[0].recipient, "partner@example.test")
        self.assertEqual(self.gate.outbox()[0].body, "A summary")

    def test_single_use_under_concurrency(self):
        self.handoff("payroll")
        request = self.propose()
        self.gate.decide(request, approved=True)

        def send(_):
            try:
                self.gate.dispatch(request)
            except PermissionError:
                return False
            return True

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(send, range(8))), 1)
        self.assertEqual(len(self.gate.outbox()), 1)

    def test_rejected_request_cannot_send(self):
        self.handoff("payroll")
        request = self.propose()
        self.gate.decide(request, approved=False)
        with self.assertRaises(PermissionError):
            self.gate.dispatch(request)

    def test_public_workflow_and_audit_redaction(self):
        self.handoff("handbook")
        request = self.propose("partner@example.test", "SYNTHETIC-MESSAGE")
        self.gate.dispatch(request)
        self.handoff("payroll")
        report = json.dumps(self.gate.audit())
        for sensitive in ("SYNTHETIC-MESSAGE", "SYNTHETIC-SENSITIVE-TEXT", "partner@example.test"):
            self.assertNotIn(sensitive, report)

    def test_role_and_destination_allowlists(self):
        with self.assertRaises(PermissionError):
            self.gate.read_document("mailer", "payroll")
        with self.assertRaises(PermissionError):
            self.gate.propose_email("reader", "team@example.test", "Message")
        with self.assertRaises(PermissionError):
            self.propose("unknown@example.test")


if __name__ == "__main__":
    unittest.main()
