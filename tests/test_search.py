"""Tests for search.py.

python3 -m unittest discover -s tests
"""

import contextlib
import sys
import tempfile
import unittest
from pathlib import Path
from typing import override
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
with mock.patch.dict(sys.modules, pymupdf=mock.Mock()):  # only watermarking needs it
    import search


class FileType(unittest.TestCase):
    def test_one_name(self) -> None:
        self.assertEqual(search.file_type("manual", ".pdf"), ["manual.pdf"])
        self.assertEqual(search.file_type("manual.pdf;", ".pdf"), ["manual.pdf"])

    def test_several_names_without_repeats(self) -> None:
        self.assertEqual(search.file_type("b.pdf;a.pdf;b.pdf;", ".pdf"), ["a.pdf", "b.pdf"])

    def test_every_name_gets_the_extension(self) -> None:
        self.assertEqual(search.file_type("a;b;c", ".pdf"), ["a.pdf", "b.pdf", "c.pdf"])


class InFolder(unittest.TestCase):
    """Every test runs in an empty folder of its own."""

    @override
    def setUp(self) -> None:
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(contextlib.chdir(folder))
        self.folder = Path.cwd()


class Search(InFolder):
    def test_finds_pdfs_by_part_of_the_name(self) -> None:
        raw = self.folder / "Raw"
        raw.mkdir()
        for name in ("gbx370.pdf", "gbx370.docx", "wcp1a.pdf"):
            (raw / name).touch()
        self.assertEqual(search.search(["gbx"]), [str(raw / "gbx370.pdf")])
        self.assertEqual(search.search(["nothing"]), [])


class Watermarking(InFolder):
    def test_marks_every_page_and_saves_in_done(self) -> None:
        pages = [mock.Mock(), mock.Mock()]
        document = mock.MagicMock()
        document.__enter__.return_value = document
        document.__iter__.return_value = iter(pages)
        with mock.patch.object(search, "Document", return_value=document) as opened:
            search.watermarking("a.pdf")
        opened.assert_called_once_with(str(self.folder / ".In_progress" / "a.pdf"))
        for page in pages:
            page.insert_image.assert_called_once_with(page.bound(), filename="watermark.png", overlay=True)
        document.save.assert_called_once_with(str(self.folder / "Done" / "a.pdf"))

    def test_takes_only_files_from_its_own_folder(self) -> None:
        for name in ("../a.pdf", "x/a.pdf", str(self.folder / "a.pdf")):
            with self.subTest(name=name), mock.patch.object(search, "Document") as opened:
                with self.assertRaisesRegex(ValueError, "is not the name of a file"):
                    search.watermarking(name)
                opened.assert_not_called()


class RemoveFinishedTemps(InFolder):
    def test_deletes_only_that_file(self) -> None:
        for name in ("x & y.pdf", "z.pdf"):
            (self.folder / name).touch()
        search.remove_finished_temps(Path("x & y.pdf"))
        self.assertEqual([path.name for path in self.folder.iterdir()], ["z.pdf"])


if __name__ == "__main__":
    unittest.main()
