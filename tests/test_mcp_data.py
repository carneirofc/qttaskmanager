"""Tests for procman.mcp_data — pure read-only psutil views (no Qt)."""
import os
import unittest

from procman import mcp_data


class SystemMetricsTests(unittest.TestCase):
    def test_has_expected_keys(self):
        m = mcp_data.system_metrics()
        for key in (
            "cpu_percent", "per_cpu", "cpu_count", "memory", "swap",
            "disks", "net_io", "boot_time", "uptime_seconds", "process_count",
        ):
            self.assertIn(key, m)

    def test_per_cpu_matches_count(self):
        m = mcp_data.system_metrics()
        self.assertEqual(len(m["per_cpu"]), m["cpu_count"])

    def test_memory_shape(self):
        mem = mcp_data.system_metrics()["memory"]
        for key in ("total", "available", "used", "percent"):
            self.assertIn(key, mem)

    def test_uptime_positive(self):
        self.assertGreater(mcp_data.system_metrics()["uptime_seconds"], 0)


class ListProcessesTests(unittest.TestCase):
    def test_returns_list_of_dicts(self):
        rows = mcp_data.list_processes()
        self.assertIsInstance(rows, list)
        self.assertTrue(rows)
        self.assertIn("pid", rows[0])
        self.assertIn("name", rows[0])

    def test_limit_is_honored(self):
        rows = mcp_data.list_processes(limit=3)
        self.assertLessEqual(len(rows), 3)

    def test_includes_own_process(self):
        rows = mcp_data.list_processes(limit=100000, sort_by="pid")
        pids = {r["pid"] for r in rows}
        self.assertIn(os.getpid(), pids)

    def test_sort_by_pid_is_ascending(self):
        rows = mcp_data.list_processes(sort_by="pid", limit=100000)
        pids = [r["pid"] for r in rows]
        self.assertEqual(pids, sorted(pids))

    def test_sort_by_cpu_is_descending(self):
        rows = mcp_data.list_processes(sort_by="cpu", limit=100000)
        cpus = [r["cpu"] for r in rows]
        self.assertEqual(cpus, sorted(cpus, reverse=True))

    def test_name_filter_substring(self):
        # Every returned row must contain the needle (case-insensitive).
        any_name = mcp_data.list_processes(limit=1)[0]["name"]
        needle = any_name[:3].lower()
        if not needle:
            self.skipTest("process name too short to filter")
        rows = mcp_data.list_processes(name=needle, limit=100000)
        self.assertTrue(all(needle in r["name"].lower() for r in rows))

    def test_min_mem_filter(self):
        rows = mcp_data.list_processes(min_mem_mb=1.0, limit=100000)
        self.assertTrue(all(r["mem_mb"] >= 1.0 for r in rows))

    def test_bad_sort_by_falls_back(self):
        # Unknown sort key must not raise.
        rows = mcp_data.list_processes(sort_by="bogus")
        self.assertIsInstance(rows, list)


class ProcessDetailTests(unittest.TestCase):
    def test_own_process(self):
        d = mcp_data.process_detail(os.getpid())
        self.assertEqual(d["pid"], os.getpid())
        self.assertIn("name", d)
        self.assertIn("memory", d)
        self.assertNotIn("error", d)

    def test_bad_pid_returns_error(self):
        d = mcp_data.process_detail(2_000_000_000)
        self.assertIn("error", d)


class ListConnectionsTests(unittest.TestCase):
    def test_returns_list(self):
        conns = mcp_data.list_connections()
        self.assertIsInstance(conns, list)

    def test_pid_filter(self):
        conns = mcp_data.list_connections(pid=os.getpid())
        self.assertTrue(all(c["pid"] == os.getpid() for c in conns))

    def test_state_filter_is_case_insensitive(self):
        conns = mcp_data.list_connections(state="listen")
        self.assertTrue(all(c["state"].upper() == "LISTEN" for c in conns))


if __name__ == "__main__":
    unittest.main()
