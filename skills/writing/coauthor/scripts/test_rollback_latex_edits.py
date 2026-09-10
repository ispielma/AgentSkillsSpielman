#!/usr/bin/env python3

from pathlib import Path
import importlib.util
import unittest


SCRIPT = Path(__file__).with_name("rollback_latex_edits.py")
SPEC = importlib.util.spec_from_file_location("rollback_latex_edits", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class RollbackTests(unittest.TestCase):
    def test_replacement_uses_old_text(self):
        self.assertEqual(MODULE.rollback(r"A \edit[former]{latter} phrase."), "A former phrase.")

    def test_insertion_is_rejected(self):
        self.assertEqual(MODULE.rollback(r"A\edit{ new} phrase."), "A phrase.")

    def test_deletion_is_rejected(self):
        self.assertEqual(MODULE.rollback(r"A\delete{ retained} phrase."), "A retained phrase.")

    def test_balanced_latex_groups_are_preserved(self):
        source = r"\edit[old $f_{i,j}$]{new $g_{i,j}$}"
        self.assertEqual(MODULE.rollback(source), r"old $f_{i,j}$")

    def test_nested_markup_rolls_back_recursively(self):
        source = r"\delete{A \edit[before]{after}}"
        self.assertEqual(MODULE.rollback(source), "A before")

    def test_longer_command_name_is_not_matched(self):
        source = r"\editor{unchanged}"
        self.assertEqual(MODULE.rollback(source), source)

    def test_malformed_replacement_fails(self):
        with self.assertRaises(MODULE.MarkupError):
            MODULE.rollback(r"\edit[old]")


if __name__ == "__main__":
    unittest.main()
