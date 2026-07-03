"""Tests for procman.scan_data shared helpers (pure, no Qt)."""
import os
import tempfile
import unittest
from threading import Event

from procman import scan_data


class DirSizeTests(unittest.TestCase):
    def test_reports_newest_mtime_of_files(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.txt")
            with open(path, "wb") as fh:
                fh.write(b"hello")
            stamp = 1_600_000_000.0
            os.utime(path, (stamp, stamp))

            size, files, skipped, newest = scan_data.dir_size(d, Event())

            self.assertEqual(files, 1)
            self.assertEqual(size, 5)
            self.assertAlmostEqual(newest, stamp, delta=2)

    def test_newest_mtime_is_the_max_across_files(self):
        with tempfile.TemporaryDirectory() as d:
            older, newer = 1_600_000_000.0, 1_700_000_000.0
            for name, stamp in (("old.txt", older), ("new.txt", newer)):
                p = os.path.join(d, name)
                with open(p, "wb") as fh:
                    fh.write(b"x")
                os.utime(p, (stamp, stamp))

            *_head, newest = scan_data.dir_size(d, Event())
            self.assertAlmostEqual(newest, newer, delta=2)

    def test_empty_dir_has_zero_mtime(self):
        with tempfile.TemporaryDirectory() as d:
            size, files, skipped, newest = scan_data.dir_size(d, Event())
            self.assertEqual((size, files), (0, 0))
            self.assertEqual(newest, 0.0)


if __name__ == "__main__":
    unittest.main()
