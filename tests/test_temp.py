"""Tests for temp.py and file_dialog.py, with stand-ins for the packages that read and write PDFs, and for the dialog.

python3 -m unittest discover -s tests
"""

import contextlib
import runpy
import tempfile
import unittest
from errno import EACCES
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

FOLDER = Path(__file__).resolve().parent.parent
PAGE_HEIGHT = 792


class Subtitles(unittest.TestCase):
    def start(
        self, name: str, *subtitles: SimpleNamespace, pages: tuple[str | mock.Mock, ...] = ()
    ) -> dict[str, mock.Mock]:
        """Runs temp.py. Its names are returned, and the stand-in for the PDF that it writes as "pdf"."""
        pdf = mock.Mock()
        self.canvas = mock.Mock(return_value=pdf)
        self.open = mock.Mock(side_effect=lambda name: self.read(name, subtitles))
        texts = [
            SimpleNamespace(extract_text=mock.Mock(return_value=page)) if isinstance(page, str) else page
            for page in pages
        ]
        modules = {
            "PyPDF2": SimpleNamespace(PdfReader=mock.Mock(return_value=SimpleNamespace(pages=texts))),
            "pysrt": SimpleNamespace(SubRipFile=mock.Mock(open=self.open)),
            "reportlab": mock.Mock(),
            "reportlab.lib": mock.Mock(),
            "reportlab.lib.pagesizes": SimpleNamespace(letter=(612, PAGE_HEIGHT)),
            "reportlab.pdfgen": SimpleNamespace(canvas=SimpleNamespace(Canvas=self.canvas)),
        }
        with mock.patch.dict("sys.modules", modules):
            return {**runpy.run_path(str(FOLDER / "temp.py"), run_name=name), "pdf": pdf}

    def read(self, name: str, subtitles: tuple[SimpleNamespace, ...]) -> tuple[SimpleNamespace, ...]:
        """Stands in for pysrt, which reads UTF-8."""
        Path(name).read_text(encoding="utf-8")
        return subtitles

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
        self.open.assert_called_once_with(str(Path("Raw", "srts", "a.srt")))
        self.canvas.assert_called_once_with(str(Path("Raw", "a.srt.pdf")), pagesize=(612, PAGE_HEIGHT))

    def test_files_that_cannot_be_read_are_named_and_the_others_converted(self) -> None:
        with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
            Path("Raw", "srts", "folder").mkdir(parents=True)
            Path("Raw", "srts", "good.srt").touch()
            for name in ("a.srt", "z.srt"):
                Path("Raw", "srts", name).write_bytes("ő".encode("cp1250"))
            with self.assertRaises(SystemExit) as stopped:
                self.start("__main__")
        self.assertEqual(sorted(line.split(":")[0] for line in str(stopped.exception).splitlines()), ["a.srt", "z.srt"])
        self.canvas.return_value.save.assert_called_once_with()

    def test_a_file_that_cannot_be_opened_is_named_and_the_others_converted(self) -> None:
        def read(name: str, subtitles: tuple[SimpleNamespace, ...]) -> tuple[SimpleNamespace, ...]:
            if Path(name).name == "locked.srt":
                raise PermissionError(EACCES, "denied", name)
            return subtitles

        with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder), mock.patch.object(self, "read", read):
            Path("Raw", "srts").mkdir(parents=True)
            for name in ("a.srt", "locked.srt", "z.srt"):
                Path("Raw", "srts", name).touch()
            with self.assertRaises(SystemExit) as stopped:
                self.start("__main__")
        self.assertRegex(str(stopped.exception), r"^locked\.srt: .*denied.*$")
        self.assertEqual(self.canvas.return_value.save.call_count, 2)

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
            source, target = Path(folder, "a.pdf"), Path(folder, "a.srt")
            source.touch()
            names["pdf_to_srt"](source, target)
            self.assertEqual(
                target.read_text(encoding="utf-8"), "1\n0:01 --> 0:02\nJó\nnapot\n\n2\n0:03 --> 0:04\nő\n\n"
            )

    def test_a_pdf_that_cannot_be_read_leaves_the_subtitle_file_alone(self) -> None:
        broken = mock.Mock(extract_text=mock.Mock(side_effect=ValueError("not a PDF")))
        names = self.start("temp", pages=(broken,))
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, "a.pdf"), Path(folder, "a.srt")
            target.write_text("earlier", encoding="utf-8")
            for error in (FileNotFoundError, ValueError):  # it isn't there; then it is, but can't be read
                with self.assertRaises(error):
                    names["pdf_to_srt"](source, target)
                source.touch()
            self.assertEqual(target.read_text(encoding="utf-8"), "earlier")


class OpenFiles(unittest.TestCase):
    def test_returns_the_chosen_files_or_none(self) -> None:
        for answer, files in ((("a.pdf", "b.pdf"), ["a.pdf", "b.pdf"]), ("", [])):
            dialog = mock.Mock(askopenfilenames=mock.Mock(return_value=answer))
            with mock.patch.dict("sys.modules", tkinter=SimpleNamespace(filedialog=dialog)):
                self.assertEqual(runpy.run_path(str(FOLDER / "file_dialog.py"))["open_files"](), files)
            self.assertEqual(dialog.askopenfilenames.call_args.kwargs["initialdir"], "Raw")


if __name__ == "__main__":
    unittest.main()
