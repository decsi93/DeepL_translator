"""main.py takes the DeepL key from the environment. The window and DeepL are stand-ins: nothing is opened or sent."""
import contextlib
import io
import os
import runpy
import sys
import unittest
from pathlib import Path
from unittest import mock

MAIN = Path(__file__).resolve().parent.parent / "main.py"


def start(**environment: str) -> mock.Mock:
    """Starts main.py and returns the stand-in for deepl.Translator."""
    window, deepl = mock.MagicMock(), mock.MagicMock()
    window.Tk.return_value.winfo_screenwidth.return_value = window.Tk.return_value.winfo_screenheight.return_value = 1000
    modules = {"tkinter": window, "deepl": deepl, "file_dialog": mock.MagicMock(), "search": mock.MagicMock()}
    with mock.patch.dict(sys.modules, modules), mock.patch.dict(os.environ, environment, clear=True), contextlib.redirect_stdout(io.StringIO()):
        try:
            runpy.run_path(str(MAIN))
        except SystemExit:
            window.messagebox.showerror.assert_called_once()
    return deepl.Translator


class Key(unittest.TestCase):
    def test_comes_from_the_environment(self):
        start(DEEPL_API_KEY="made-up").assert_called_once_with("made-up")

    def test_without_it_the_program_says_so_and_stops(self):
        start().assert_not_called()


if __name__ == "__main__":
    unittest.main()
