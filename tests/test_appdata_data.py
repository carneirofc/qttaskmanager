"""Tests for procman.appdata_data — orphan/age/size classification and the
injectable scan (pure; roots/tokens/now are injected so no real AppData walk).
"""
import os
import tempfile
import unittest
from threading import Event

from procman import appdata_data as ad
from procman.scan_data import SEV_INFO, SEV_REVIEW

NOW = 1_700_000_000.0
DAY = 86_400.0


class AgeTextTests(unittest.TestCase):
    def test_zero_mtime_is_dash(self):
        self.assertEqual(ad.age_text(0.0, NOW), "—")

    def test_recent_is_today(self):
        self.assertEqual(ad.age_text(NOW - 10, NOW), "today")

    def test_days(self):
        self.assertEqual(ad.age_text(NOW - 5 * DAY, NOW), "5 days ago")

    def test_months(self):
        self.assertEqual(ad.age_text(NOW - 90 * DAY, NOW), "3 months ago")

    def test_years(self):
        self.assertEqual(ad.age_text(NOW - 800 * DAY, NOW), "2 years ago")


class ClassifyTests(unittest.TestCase):
    def test_orphaned_is_review(self):
        sev, status = ad.classify(True, 10, NOW - DAY, NOW)
        self.assertEqual(sev, SEV_REVIEW)
        self.assertEqual(status, "Orphaned?")

    def test_large_and_stale_is_review(self):
        big = 2 * 1024**3
        sev, status = ad.classify(False, big, NOW - 300 * DAY, NOW)
        self.assertEqual(sev, SEV_REVIEW)
        self.assertEqual(status, "Large & stale")

    def test_large_but_recent_is_ok(self):
        big = 2 * 1024**3
        sev, status = ad.classify(False, big, NOW - DAY, NOW)
        self.assertEqual(sev, SEV_INFO)
        self.assertEqual(status, "OK")

    def test_small_and_stale_is_ok(self):
        sev, status = ad.classify(False, 10, NOW - 300 * DAY, NOW)
        self.assertEqual(sev, SEV_INFO)


class ScanAppDataTests(unittest.TestCase):
    def _make_tree(self, parent, name, stamp):
        d = os.path.join(parent, name)
        os.makedirs(d)
        p = os.path.join(d, "f.dat")
        with open(p, "wb") as fh:
            fh.write(b"x")
        os.utime(p, (stamp, stamp))
        return d

    def test_orphan_and_known_rows(self):
        with tempfile.TemporaryDirectory() as root:
            self._make_tree(root, "KnownApp", NOW - DAY)
            self._make_tree(root, "DefunctApp", NOW - 400 * DAY)

            rows = ad.scan_appdata(
                Event(), lambda s: None,
                roots=[("Local", root, "children")],
                tokens={"knownapp"}, now=NOW,
            )
            by = {r["app"]: r for r in rows}

            self.assertEqual(by["KnownApp"]["status"], "OK")
            self.assertEqual(by["KnownApp"]["severity"], SEV_INFO)
            self.assertEqual(by["DefunctApp"]["status"], "Orphaned?")
            self.assertEqual(by["DefunctApp"]["severity"], SEV_REVIEW)

    def test_row_has_expected_keys(self):
        with tempfile.TemporaryDirectory() as root:
            self._make_tree(root, "App", NOW - DAY)
            rows = ad.scan_appdata(
                Event(), lambda s: None,
                roots=[("Local", root, "children")], tokens=set(), now=NOW,
            )
            for key in ("app", "root", "path", "size_h", "size_bytes",
                        "items", "mtime", "age_h", "status", "severity"):
                self.assertIn(key, rows[0])

    def test_dotfolders_mode_only_dot_dirs_and_never_orphaned(self):
        with tempfile.TemporaryDirectory() as root:
            self._make_tree(root, ".gradle", NOW - 400 * DAY)
            self._make_tree(root, "Documents", NOW - DAY)

            rows = ad.scan_appdata(
                Event(), lambda s: None,
                roots=[("Profile", root, "dotfolders")],
                tokens=set(), now=NOW,
            )
            names = {r["app"] for r in rows}
            self.assertIn(".gradle", names)
            self.assertNotIn("Documents", names)
            # Dot-folders are never flagged orphaned (rarely in uninstall keys).
            self.assertNotEqual(rows[0]["status"], "Orphaned?")


if __name__ == "__main__":
    unittest.main()
