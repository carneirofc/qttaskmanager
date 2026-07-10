"""Tests for procman.disk_data — the disk-cleanup location table and scan.

The scan is exercised with an injected ``locations`` list over real temp dirs
so nothing touches the live system, and ``_locations`` is checked against an
injected environment so no path depends on the machine running the tests.
"""
import os
import tempfile
import unittest
from threading import Event

from procman import disk_data as dd
from procman.scan_data import SEV_OK, SEV_REVIEW

FAKE_ENV = {
    "LOCALAPPDATA": r"C:\Users\t\AppData\Local",
    "APPDATA":      r"C:\Users\t\AppData\Roaming",
    "USERPROFILE":  r"C:\Users\t",
    "SystemRoot":   r"C:\Windows",
    "SystemDrive":  "C:",
    "ProgramData":  r"C:\ProgramData",
    "ProgramFiles(x86)": r"C:\Program Files (x86)",
    "TEMP":         r"C:\Users\t\AppData\Local\Temp",
}


class LocationsTests(unittest.TestCase):
    def test_every_entry_is_wellformed(self):
        for name, path, sev, note in dd._locations(FAKE_ENV):
            self.assertTrue(name)
            self.assertIn(sev, (SEV_OK, SEV_REVIEW))
            self.assertTrue(note)

    def test_names_are_unique(self):
        names = [n for n, *_ in dd._locations(FAKE_ENV)]
        self.assertEqual(len(names), len(set(names)), "duplicate location names")

    def test_paths_are_env_anchored(self):
        # With every env var set, no path should be empty (j_safe would blank a
        # location only if its anchor var were missing).
        paths = [p for _n, p, *_ in dd._locations(FAKE_ENV)]
        self.assertTrue(all(paths))

    def test_missing_env_yields_non_absolute_paths_that_scan_skips(self):
        env = dict(FAKE_ENV, USERPROFILE="")
        rows = dd._locations(env)
        # LocalLow anchors on USERPROFILE via j_safe, so its path collapses to a
        # relative fragment — the scan must refuse to match that against the cwd.
        locallow = next(p for n, p, *_ in rows if n == "INetCache (LocalLow)")
        self.assertFalse(os.path.isabs(locallow))
        scanned = dd.scan_disk_cleanup(
            Event(), lambda _m: None,
            [("Relative", locallow, SEV_OK, "note")],
        )
        self.assertEqual(scanned, [])

    def test_expanded_coverage(self):
        # Guard against an accidental shrink of the curated table.
        self.assertGreater(len(dd._locations(FAKE_ENV)), 60)


class ScanTests(unittest.TestCase):
    def test_reports_present_dirs_and_skips_absent(self):
        with tempfile.TemporaryDirectory() as d:
            present = os.path.join(d, "cache")
            os.mkdir(present)
            with open(os.path.join(present, "blob.bin"), "wb") as fh:
                fh.write(b"x" * 2048)
            absent = os.path.join(d, "not-there")

            locations = [
                ("Present", present, SEV_OK, "note"),
                ("Absent",  absent,  SEV_REVIEW, "note"),
                ("Blank",   "",      SEV_OK, "note"),
            ]
            rows = dd.scan_disk_cleanup(Event(), lambda _m: None, locations)

            self.assertEqual([r["name"] for r in rows], ["Present"])
            self.assertEqual(rows[0]["size_bytes"], 2048)
            self.assertEqual(rows[0]["file_count"], 1)
            self.assertEqual(rows[0]["rec"], "Safe to clear")

    def test_file_target_uses_getsize(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "MEMORY.DMP")
            with open(f, "wb") as fh:
                fh.write(b"y" * 4096)

            rows = dd.scan_disk_cleanup(
                Event(), lambda _m: None,
                [("Dump", f, SEV_REVIEW, "note")],
            )
            self.assertEqual(rows[0]["size_bytes"], 4096)
            self.assertEqual(rows[0]["file_count"], 1)
            self.assertEqual(rows[0]["rec"], "Review first")

    def test_cancel_stops_before_scanning(self):
        ev = Event()
        ev.set()
        rows = dd.scan_disk_cleanup(
            ev, lambda _m: None,
            [("Any", os.getcwd(), SEV_OK, "note")],
        )
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
