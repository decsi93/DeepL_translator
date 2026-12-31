"""main.py with stand-ins for the window and DeepL: nothing is opened or sent.

python3 -m unittest discover -s tests
"""

import contextlib
import io
import os
import runpy
import sys
import tempfile
import unittest
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

MAIN = Path(__file__).resolve().parent.parent / "main.py"


class DeepLError(Exception):
    """Stands in for deepl.DeepLException."""


class DocumentError(DeepLError):
    """Stands in for deepl.DocumentTranslationException."""

    def __init__(self, message: str, document_handle: object) -> None:
        super().__init__(message)
        self.document_handle = document_handle


class AtOnce:
    """Stands in for Thread: start() runs the target right away."""

    def __init__(self, target: Callable[[], None]) -> None:
        self.start = target


class Program:
    """main.py in an empty folder. The user chooses these files and DeepL answers with this error."""

    def __init__(self, folder: str, files: list[str], error: Exception | None) -> None:
        self.folder = Path(folder).resolve()
        self.output = io.StringIO()
        self.client = mock.MagicMock()
        self.client.translate_document_from_filepath.side_effect = error
        self.deepl = SimpleNamespace(
            DeepLClient=mock.Mock(return_value=self.client),
            DeepLException=DeepLError,
            DocumentTranslationException=DocumentError,
        )
        self.after, self.during = mock.Mock(), mock.Mock()
        self.tk = mock.MagicMock()
        self.tk.StringVar.side_effect = [self.after, self.during]
        self.window = self.tk.Tk.return_value
        self.window.winfo_screenwidth.return_value = 1400
        self.window.winfo_screenheight.return_value = 1000
        self.window.mainloop.side_effect = self.click
        self.modules = {
            "tkinter": self.tk,
            "deepl": self.deepl,
            "file_dialog": SimpleNamespace(open_files=lambda: files),
            "search": mock.MagicMock(),
        }

    def run(self, **environment: str) -> None:
        """Starts the program. As soon as its window is open, the user clicks the button."""
        with (
            mock.patch.dict(sys.modules, self.modules),
            mock.patch.dict(os.environ, environment, clear=True),
            mock.patch("threading.Thread", AtOnce),
            mock.patch("time.sleep"),
            contextlib.chdir(self.folder),
            contextlib.redirect_stdout(self.output),
        ):
            runpy.run_path(str(MAIN), run_name="__main__")

    def button(self) -> dict[str, Callable[[], None]]:
        options: dict[str, Callable[[], None]] = self.tk.Button.call_args.kwargs
        return options

    def click(self) -> None:
        self.button()["command"]()

    def sent(self) -> list[dict[str, str | int]]:
        """The documents that went to DeepL."""
        return [call.kwargs for call in self.client.translate_document_from_filepath.call_args_list]

    def log(self) -> str:
        return (self.folder / "errors.log").read_text(encoding="utf-8")


class WithProgram(unittest.TestCase):
    def program(self, *files: str, error: Exception | None = None) -> Program:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Program(folder.name, list(files), error)


class Key(WithProgram):
    def test_comes_from_the_environment(self) -> None:
        program = self.program()
        program.run(DEEPL_API_KEY="made-up")
        program.deepl.DeepLClient.assert_called_once_with("made-up")

    def test_without_it_the_program_says_so_and_stops(self) -> None:
        program = self.program()
        with self.assertRaises(SystemExit) as stopped:
            program.run()
        self.assertEqual(str(stopped.exception), "DEEPL_API_KEY is not set, see README.md")
        program.tk.messagebox.showerror.assert_called_once()
        program.deepl.DeepLClient.assert_not_called()


class Window(WithProgram):
    def test_importing_the_program_opens_nothing(self) -> None:
        program = self.program()
        with mock.patch.dict(sys.modules, program.modules):
            runpy.run_path(str(MAIN), run_name="main")
        program.tk.Tk.assert_not_called()

    def test_its_size_follows_the_screen(self) -> None:
        program = self.program()
        program.run(DEEPL_API_KEY="made-up")
        program.window.geometry.assert_called_once_with("700x250")
        self.assertEqual((program.button()["height"], program.button()["width"]), (4, 7))


class Translate(WithProgram):
    def test_every_chosen_file_goes_to_done(self) -> None:
        program = self.program("/x/a.pdf", "/y/b.docx")
        program.run(DEEPL_API_KEY="made-up")
        done = program.folder / "Done"
        self.assertEqual(
            program.sent(),
            [
                {
                    "input_path": "/x/a.pdf",
                    "output_path": str(done / "HU_a.pdf"),
                    "target_lang": "HU",
                    "timeout_s": 1800,
                },
                {
                    "input_path": "/y/b.docx",
                    "output_path": str(done / "HU_b.docx"),
                    "target_lang": "HU",
                    "timeout_s": 1800,
                },
            ],
        )
        self.assertIn("Finished", program.output.getvalue())

    def test_an_earlier_translation_makes_way_for_the_new_one(self) -> None:
        program = self.program("a.pdf")
        earlier = program.folder / "Done" / "HU_a.pdf"
        earlier.parent.mkdir()
        earlier.touch()
        there = []
        program.client.translate_document_from_filepath.side_effect = lambda **_: there.append(earlier.exists())
        program.run(DEEPL_API_KEY="made-up")
        self.assertEqual(there, [False])

    def test_the_log_has_the_time_with_its_zone(self) -> None:
        program = self.program("a.pdf", error=DeepLError("no connection"))
        program.run(DEEPL_API_KEY="made-up")
        self.assertIsNotNone(datetime.fromisoformat(program.log().strip().split("\t")[1]).tzinfo)

    def test_nothing_chosen_sends_nothing(self) -> None:
        program = self.program()
        program.run(DEEPL_API_KEY="made-up")
        self.assertEqual(program.sent(), [])

    def test_an_error_after_the_upload_is_shown_and_logged_with_the_document(self) -> None:
        handle = SimpleNamespace(document_id="D1", document_key="K1")
        program = self.program("a.pdf", error=DocumentError("quota", handle))
        program.run(DEEPL_API_KEY="made-up")
        program.after.set.assert_called_once_with("Hiba történt feltöltés UTÁN: quota")
        program.during.set.assert_not_called()
        self.assertRegex(program.log(), r"^Hiba történt feltöltés UTÁN: quotaid: D1, key: K1\t\d{4}-\d\d-\d\d ")

    def test_a_document_error_without_a_document_is_shown_and_logged(self) -> None:
        program = self.program("a.pdf", error=DocumentError("no such file", None))
        program.run(DEEPL_API_KEY="made-up")
        program.after.set.assert_called_once_with("Hiba történt feltöltés UTÁN: no such file")
        self.assertRegex(program.log(), r"^Hiba történt feltöltés UTÁN: no such file\t")

    def test_any_other_error_of_deepl_is_shown_and_logged(self) -> None:
        program = self.program("a.pdf", error=DeepLError("no connection"))
        program.run(DEEPL_API_KEY="made-up")
        program.during.set.assert_called_once_with("Hiba történt feltöltés KÖZBEN: no connection")
        program.after.set.assert_not_called()
        self.assertRegex(program.log(), r"^Hiba történt feltöltés KÖZBEN: no connection\t")


if __name__ == "__main__":
    unittest.main()
