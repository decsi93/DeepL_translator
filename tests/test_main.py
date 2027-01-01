"""main.py with stand-ins for the window and DeepL: nothing is opened or sent.

python3 -m unittest discover -s tests
"""

import contextlib
import io
import os
import runpy
import sys
import tempfile
import time
import unittest
from collections.abc import Callable
from datetime import datetime, timedelta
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
    """main.py in a folder with these files, which the user chooses. DeepL answers with the error, if there is one."""

    def __init__(self, folder: str, files: list[str], error: Exception | None) -> None:
        self.folder = Path(folder).resolve()
        self.done = self.folder / "Done"
        self.done.mkdir()
        self.chosen = [self.folder / file for file in files]
        for file in self.chosen:
            file.touch()
        self.error = error
        self.output = io.StringIO()
        self.client = mock.MagicMock()
        self.client.translate_document_from_filepath.side_effect = self.answer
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
        self.search = mock.MagicMock()
        self.modules = {
            "tkinter": self.tk,
            "deepl": self.deepl,
            "file_dialog": SimpleNamespace(open_files=lambda: [str(file) for file in self.chosen]),
            "search": self.search,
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

    def answer(self, *, output_path: str, **_: object) -> None:
        """Stands in for DeepL. Like version 2 of its package, it refuses to overwrite a file."""
        if self.error:
            raise self.error
        with Path(output_path).open("x", encoding="utf-8") as file:
            file.write("new")

    def translations(self) -> dict[str, str]:
        """What is in Done."""
        return {file.name: file.read_text(encoding="utf-8") for file in self.done.iterdir()}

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
        program = self.program("a.pdf", "b.docx")
        program.run(DEEPL_API_KEY="made-up")
        sent = program.sent()
        outputs = [Path(str(document.pop("output_path"))) for document in sent]
        self.assertEqual(
            sent,
            [
                {"input_path": str(program.folder / name), "target_lang": "HU", "timeout_s": 1800}
                for name in ("a.pdf", "b.docx")
            ],
        )
        self.assertEqual([path.parent for path in outputs], [program.done] * 2)
        self.assertRegex(outputs[0].name, r"^partial-[0-9a-f]{16}\.pdf$")
        self.assertRegex(outputs[1].name, r"^partial-[0-9a-f]{16}\.docx$")
        self.assertEqual(program.translations(), {"HU_a.pdf": "new", "HU_b.docx": "new"})
        self.assertIn("Finished", program.output.getvalue())

    def test_a_new_translation_replaces_the_earlier_one(self) -> None:
        program = self.program("a.pdf")
        (program.done / "HU_a.pdf").write_text("earlier", encoding="utf-8")
        program.run(DEEPL_API_KEY="made-up")
        self.assertEqual(program.translations(), {"HU_a.pdf": "new"})

    def test_a_document_may_have_the_longest_name(self) -> None:
        name = "a" * 248 + ".pdf"  # with HU_, these are the 255 characters that a name may have
        program = self.program(name)
        (program.done / f"HU_{name}").write_text("earlier", encoding="utf-8")
        program.run(DEEPL_API_KEY="made-up")
        self.assertEqual(program.translations(), {f"HU_{name}": "new"})

    def test_the_translation_of_a_document_with_a_similar_name_stays(self) -> None:
        for error in (None, DeepLError("no connection")):
            with self.subTest(error=error):
                program = self.program("a.pdf", error=error)
                (program.done / "HU_a.partial.pdf").write_text("of a.partial.pdf", encoding="utf-8")
                program.run(DEEPL_API_KEY="made-up")
                self.assertEqual(program.translations().get("HU_a.partial.pdf"), "of a.partial.pdf")

    def test_every_translation_of_the_same_document_has_its_own_file(self) -> None:
        program = self.program("a.pdf", "a.pdf")  # otherwise, two that run at once would spoil each other's
        program.run(DEEPL_API_KEY="made-up")
        first, second = (document["output_path"] for document in program.sent())
        self.assertNotEqual(first, second)
        self.assertEqual(program.translations(), {"HU_a.pdf": "new"})

    def test_a_translation_that_cannot_get_its_name_is_kept(self) -> None:
        program = self.program("a.pdf")
        (program.done / "HU_a.pdf").mkdir()  # as little replaceable as a file that is open in Windows
        program.run(DEEPL_API_KEY="made-up")
        (program.done / "HU_a.pdf").rmdir()
        ((name, text),) = program.translations().items()
        self.assertEqual(text, "new")
        program.during.set.assert_called_once()
        self.assertIn(name, program.during.set.call_args.args[0])
        self.assertIn("HU_a.pdf", program.during.set.call_args.args[0])

    def test_a_translation_that_fails_leaves_the_earlier_one(self) -> None:
        for error in (DeepLError("no connection"), DocumentError("quota", None), PermissionError("locked")):
            with self.subTest(error=error):
                program = self.program("a.pdf", error=error)
                (program.done / "HU_a.pdf").write_text("earlier", encoding="utf-8")
                program.run(DEEPL_API_KEY="made-up")
                self.assertEqual(program.translations(), {"HU_a.pdf": "earlier"})

    def test_a_chosen_file_that_is_gone_is_shown_and_logged(self) -> None:
        program = self.program("a.pdf")
        program.chosen[0].unlink()
        program.run(DEEPL_API_KEY="made-up")
        self.assertEqual(program.sent(), [])
        program.during.set.assert_called_once()
        self.assertRegex(program.log(), r"^Hiba történt: .*a\.pdf'\t")

    @unittest.skipUnless(hasattr(time, "tzset"), "Windows can't change the time zone of one program")
    def test_the_log_has_the_local_time_with_its_zone(self) -> None:
        self.addCleanup(time.tzset)
        self.enterContext(mock.patch.dict(os.environ, TZ="JST-9"))
        time.tzset()
        program = self.program("a.pdf", error=DeepLError("no connection"))
        program.run(DEEPL_API_KEY="made-up", TZ="JST-9")
        logged = datetime.fromisoformat(program.log().strip().split("\t")[1])
        self.assertEqual(logged.utcoffset(), timedelta(hours=9))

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

    def test_a_document_that_deepl_did_not_take_is_an_error_during_the_upload(self) -> None:
        program = self.program("a.pdf", error=DocumentError("quota", None))
        program.run(DEEPL_API_KEY="made-up")
        program.during.set.assert_called_once_with("Hiba történt feltöltés KÖZBEN: quota")
        program.after.set.assert_not_called()
        self.assertRegex(program.log(), r"^Hiba történt feltöltés KÖZBEN: quota\t")

    def test_any_other_error_of_deepl_is_shown_and_logged(self) -> None:
        program = self.program("a.pdf", error=DeepLError("no connection"))
        program.run(DEEPL_API_KEY="made-up")
        program.during.set.assert_called_once_with("Hiba történt feltöltés KÖZBEN: no connection")
        program.after.set.assert_not_called()
        self.assertRegex(program.log(), r"^Hiba történt feltöltés KÖZBEN: no connection\t")


class Temporary(WithProgram):
    def test_every_file_in_progress_is_removed(self) -> None:
        program = self.program()
        with mock.patch.dict(sys.modules, program.modules), contextlib.chdir(program.folder):
            Path(".In_progress").mkdir()
            Path(".In_progress", "a.pdf").touch()
            runpy.run_path(str(MAIN), run_name="main")["clear_temps"]()
        program.search.remove_finished_temps.assert_called_once_with(Path(".In_progress", "a.pdf"))


if __name__ == "__main__":
    unittest.main()
