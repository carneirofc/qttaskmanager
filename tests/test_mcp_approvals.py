"""Tests for the human-in-the-loop approval broker.

Verifies the mocked execution never mutates anything and that requests flow
safely from a non-Qt thread.
"""
import threading
import unittest

from PySide6.QtWidgets import QApplication

from procman.mcp_approvals import ApprovalBroker, ApprovalRequest


def setUpModule():
    # A QApplication (not just QCoreApplication) so this coexists with the
    # widget test modules — only one application object may exist per process.
    if QApplication.instance() is None:
        setUpModule.app = QApplication([])


class _Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class SubmitTests(unittest.TestCase):
    def setUp(self):
        self.broker = ApprovalBroker()

    def test_submit_returns_id(self):
        rid = self.broker.submit("kill_process", {"pid": 42}, "Kill PID 42")
        self.assertTrue(rid)

    def test_new_request_is_pending(self):
        rid = self.broker.submit("kill_process", {"pid": 42}, "Kill PID 42")
        self.assertEqual(self.broker.status(rid)["status"], "pending")

    def test_status_unknown_request(self):
        self.assertIn("error", self.broker.status("nope"))

    def test_pending_lists_open_requests(self):
        rid = self.broker.submit("kill_process", {"pid": 42}, "Kill PID 42")
        self.assertIn(rid, [r.id for r in self.broker.pending()])

    def test_request_added_signal_emitted(self):
        seen = []
        self.broker.request_added.connect(lambda req: seen.append(req))
        rid = self.broker.submit("kill_process", {"pid": 7}, "Kill PID 7")
        self.assertEqual(len(seen), 1)
        self.assertIsInstance(seen[0], ApprovalRequest)
        self.assertEqual(seen[0].id, rid)


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.broker = ApprovalBroker()

    def test_approve_sets_approved_and_mock_result(self):
        rid = self.broker.submit("kill_process", {"pid": 1234}, "Kill PID 1234")
        self.broker.resolve(rid, approved=True)
        st = self.broker.status(rid)
        self.assertEqual(st["status"], "approved")
        self.assertIn("MOCK", st["result"])
        self.assertIn("1234", st["result"])

    def test_deny_sets_denied(self):
        rid = self.broker.submit("disk_cleanup", {"paths": ["a", "b"]}, "Clean 2")
        self.broker.resolve(rid, approved=False)
        self.assertEqual(self.broker.status(rid)["status"], "denied")

    def test_resolved_request_leaves_pending_queue(self):
        rid = self.broker.submit("kill_process", {"pid": 1}, "Kill PID 1")
        self.broker.resolve(rid, approved=True)
        self.assertNotIn(rid, [r.id for r in self.broker.pending()])

    def test_double_resolve_is_noop(self):
        rid = self.broker.submit("kill_process", {"pid": 1}, "Kill PID 1")
        self.broker.resolve(rid, approved=True)
        self.broker.resolve(rid, approved=False)  # ignored
        self.assertEqual(self.broker.status(rid)["status"], "approved")

    def test_all_kinds_have_mock_result(self):
        cases = {
            "kill_process": {"pid": 5},
            "disk_cleanup": {"paths": ["x"]},
            "registry_cleanup": {"keys": ["HKCU\\X"]},
            "link_cleanup": {"paths": ["y.lnk"]},
        }
        for kind, params in cases.items():
            rid = self.broker.submit(kind, params, f"do {kind}")
            self.broker.resolve(rid, approved=True)
            self.assertIn("MOCK", self.broker.status(rid)["result"], kind)


class ExpiryTests(unittest.TestCase):
    def test_pending_request_expires_after_timeout(self):
        clock = _Clock(1000.0)
        broker = ApprovalBroker(timeout=60.0, clock=clock)
        rid = broker.submit("kill_process", {"pid": 1}, "Kill PID 1")
        clock.t = 1000.0 + 61.0
        self.assertEqual(broker.status(rid)["status"], "expired")

    def test_expired_request_cannot_be_approved(self):
        clock = _Clock(1000.0)
        broker = ApprovalBroker(timeout=60.0, clock=clock)
        rid = broker.submit("kill_process", {"pid": 1}, "Kill PID 1")
        clock.t = 1000.0 + 61.0
        broker.resolve(rid, approved=True)
        self.assertEqual(broker.status(rid)["status"], "expired")


class ThreadSafetyTests(unittest.TestCase):
    def test_submit_from_worker_thread(self):
        broker = ApprovalBroker()
        result = {}

        def worker():
            result["rid"] = broker.submit("kill_process", {"pid": 9}, "Kill PID 9")

        t = threading.Thread(target=worker)
        t.start()
        t.join()
        self.assertEqual(broker.status(result["rid"])["status"], "pending")


if __name__ == "__main__":
    unittest.main()
