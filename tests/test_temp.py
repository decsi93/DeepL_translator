"""Tests for temp.py and file_dialog.py, with stand-ins for the packages that read and write PDFs, and for the dialog.

python3 -m unittest discover -s tests
"""

import contextlib
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

FOLDER = Path(__file__).resolve().parent.parent
PAGE_HEIGHT = 792


class Subtitles(unittest.TestCase):
    def start(self, name: str, *subtitles: SimpleNamespace, pages: tuple[str, ...] = ()) -> dict[str, mock.Mock]:
        """Runs temp.py. Its names are returned, and the stand-in for the PDF that it writes as "pdf"."""
        pdf = mock.Mock()
        texts = [SimpleNamespace(extract_text=mock.Mock(return_value=page)) for page in pages]
        modules = {
            "PyPDF2": SimpleNamespace(PdfReader=mock.Mock(return_value=SimpleNamespace(pages=texts))),
            "pysrt": SimpleNamespace(SubRipFile=mock.Mock(open=mock.Mock(return_value=subtitles))),
            "reportlab": mock.Mock(),
            "reportlab.lib": mock.Mock(),
            "reportlab.lib.pagesizes": SimpleNamespace(letter=(612, PAGE_HEIGHT)),
            "reportlab.pdfgen": SimpleNamespace(canvas=SimpleNamespace(Canvas=mock.Mock(return_value=pdf))),
        }
        with mock.patch.dict("sys.modules", modules):
            return {**runpy.run_path(str(FOLDER / "temp.py"), run_name=name), "pdf": pdf}

    def test_loading_it_converts_nothing(self) -> None:
        self.start("temp")["pdf"].save.assert_not_called()

    def test_every_subtitle_file_becomes_a_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
            Path("Raw", "srts").mkdir(parents=True)
            Path("Raw", "srts", "a.srt").touch()
            names = self.start("__main__", SimpleNamespace(index=1, start="0:01", end="0:02", text="Hi\nyou"))
        lines = [call.args for call in names["pdf"].drawString.call_args_list]
        self.assertEqual(
            lines,
            [
                (40, 752, "1"),
                (40, 732, "0:01 --> 0:02"),
                (40, 712, "Hi"),
                (40, 692, "you"),
                (40, 672, ""),
                (40, 652, ""),
            ],
        )
        names["pdf"].save.assert_called_once_with()

    def test_a_full_page_is_followed_by_a_new_one(self) -> None:
        subtitle = SimpleNamespace(index=1, start="0:01", end="0:02", text="\n".join("x" * 40))
        with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
            Path("Raw", "srts").mkdir(parents=True)
            Path("Raw", "srts", "a.srt").touch()
            pdf = self.start("__main__", subtitle)["pdf"]
        pdf.showPage.assert_called_once_with()
        heights = [call.args[1] for call in pdf.drawString.call_args_list]
        self.assertGreaterEqual(min(heights), 40)
        self.assertEqual(heights.count(PAGE_HEIGHT - 40), 2)

    def test_a_pdf_becomes_a_subtitle_file_again(self) -> None:
        names = self.start("temp", pages=("1\n0:01 --> 0:02\nJó\nnapot\n", "\nno subtitle\n\n2 \n 0:03 --> 0:04\nő"))
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder, "a.srt")
            names["pdf_to_srt"](Path("a.pdf"), target)
            self.assertEqual(
                target.read_text(encoding="utf-8"), "1\n0:01 --> 0:02\nJó\nnapot\n\n2\n0:03 --> 0:04\nő\n\n"
            )


class OpenFiles(unittest.TestCase):
    def test_returns_the_chosen_files_or_none(self) -> None:
        for answer, files in ((("a.pdf", "b.pdf"), ["a.pdf", "b.pdf"]), ("", [])):
            dialog = mock.Mock(askopenfilenames=mock.Mock(return_value=answer))
            with mock.patch.dict("sys.modules", tkinter=SimpleNamespace(filedialog=dialog)):
                self.assertEqual(runpy.run_path(str(FOLDER / "file_dialog.py"))["open_files"](), files)


if __name__ == "__main__":
    unittest.main()
