"""Tests for procman.installed_data — installed-program inventory + orphan
heuristic. Pure functions (no Qt); the registry reads are smoke-tested only.
"""
import unittest

from procman import installed_data as inst


class NormalizeTests(unittest.TestCase):
    def test_lowercases_and_strips_non_alnum(self):
        self.assertEqual(inst.normalize("Google LLC"), "googlellc")

    def test_drops_punctuation(self):
        self.assertEqual(inst.normalize("Node.js"), "nodejs")

    def test_trims_and_removes_symbols(self):
        self.assertEqual(inst.normalize("  Zoom!  "), "zoom")

    def test_empty(self):
        self.assertEqual(inst.normalize(""), "")


class ProgramTokensTests(unittest.TestCase):
    def test_splits_display_name_into_words(self):
        toks = inst.program_tokens("Google Chrome")
        self.assertIn("google", toks)
        self.assertIn("chrome", toks)

    def test_drops_publisher_stopwords(self):
        toks = inst.program_tokens("Zoom", publisher="Zoom Video Communications, Inc.")
        self.assertIn("zoom", toks)
        self.assertNotIn("inc", toks)

    def test_drops_short_tokens(self):
        # "7" is too short to be a useful token; the concatenated form survives.
        toks = inst.program_tokens("7-Zip")
        self.assertNotIn("7", toks)
        self.assertIn("zip", toks)

    def test_includes_install_location_basename(self):
        toks = inst.program_tokens("", install_location=r"C:\Program Files\Obsidian")
        self.assertIn("obsidian", toks)

    def test_full_concatenated_name_is_a_token(self):
        toks = inst.program_tokens("Google Chrome")
        self.assertIn("googlechrome", toks)


class IsOrphanedTests(unittest.TestCase):
    TOKENS = {"discord", "google", "chrome", "obsidian"}

    def test_matching_folder_is_not_orphaned(self):
        self.assertFalse(inst.is_orphaned("Discord", self.TOKENS))

    def test_case_insensitive_match(self):
        self.assertFalse(inst.is_orphaned("DISCORD", self.TOKENS))

    def test_generous_substring_match(self):
        # Folder 'Google' is contained in installed token 'googlechrome'.
        self.assertFalse(inst.is_orphaned("Google", {"googlechrome"}))

    def test_unmatched_folder_is_orphaned(self):
        self.assertTrue(inst.is_orphaned("SomeDefunctVendor", self.TOKENS))

    def test_system_folder_never_orphaned(self):
        self.assertFalse(inst.is_orphaned("Microsoft", self.TOKENS))

    def test_empty_inventory_flags_nothing(self):
        # No inventory (registry unreadable) → 'unknown', so never flag.
        self.assertFalse(inst.is_orphaned("SomeDefunctVendor", set()))

    def test_blank_name_is_not_orphaned(self):
        self.assertFalse(inst.is_orphaned("", self.TOKENS))


class InventoryTests(unittest.TestCase):
    def test_installed_programs_returns_list_of_dicts(self):
        progs = inst.installed_programs()
        self.assertIsInstance(progs, list)
        self.assertTrue(progs, "expected at least one installed program on this box")
        row = progs[0]
        for key in ("name", "publisher", "install_location"):
            self.assertIn(key, row)

    def test_installed_tokens_is_nonempty_set(self):
        toks = inst.installed_tokens()
        self.assertIsInstance(toks, set)
        self.assertTrue(toks)


if __name__ == "__main__":
    unittest.main()
