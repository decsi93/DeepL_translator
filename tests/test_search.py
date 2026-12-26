"""Tests for search.py. main.py is left out: loading it opens a window and signs in to DeepL.

    python3 -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
with mock.patch.dict(sys.modules, pymupdf=mock.Mock()):  # only watermarking needs it
    import search


class FileType(unittest.TestCase):
    def test_one_name(self):
        self.assertEqual(search.file_type("manual", ".pdf"), ["manual.pdf"])
        self.assertEqual(search.file_type("manual.pdf;", ".pdf"), ["manual.pdf"])

    def test_several_names_without_repeats(self):
        self.assertEqual(sorted(search.file_type("a.pdf;b.pdf;a.pdf;", ".pdf")), ["a.pdf", "b.pdf"])

    @unittest.expectedFailure  # the list is changed while it is being read, so every other name is skipped
    def test_every_name_gets_the_extension(self):
        self.assertEqual(sorted(search.file_type("a;b;c", ".pdf")), ["a.pdf", "b.pdf", "c.pdf"])


class Search(unittest.TestCase):
    def test_finds_pdfs_by_part_of_the_name(self):
        with mock.patch.object(search, "listdir", return_value=["gbx370.pdf", "gbx370.docx", "wcp1a.pdf"]):
            found = search.search(["gbx"])
            self.assertEqual(len(found), 1)
            self.assertTrue(found[0].endswith("gbx370.pdf"))
            self.assertEqual(search.search(["nothing"]), [])


class RemoveFinishedTemps(unittest.TestCase):
    def test_uses_the_command_of_the_system(self):
        for system, command in (("Windows", "del"), ("Linux", "rm")):
            with mock.patch.object(search, "system", return_value=system), mock.patch.object(search, "run") as run:
                search.remove_finished_temps("x.pdf")
            self.assertEqual(run.call_args.args[0], [command, "x.pdf"])


if __name__ == "__main__":
    unittest.main()
