"""Tests for setup.py, with a stand-in for Windows' attrib.

python3 -m unittest discover -s tests
"""

import contextlib
import io
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import override
from unittest import mock

SETUP = Path(__file__).resolve().parent.parent / "setup.py"


class Setup(unittest.TestCase):
    @override
    def setUp(self) -> None:
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(contextlib.chdir(folder))

    def start(self, error: Exception | None = None) -> tuple[mock.Mock, str]:
        """Runs setup.py. Returns the stand-in for subprocess.run and what was printed."""
        run, output = mock.Mock(side_effect=error), io.StringIO()
        with mock.patch("subprocess.run", run), contextlib.redirect_stdout(output):
            runpy.run_path(str(SETUP), run_name="__main__")
        self.assertEqual({path.name for path in Path().iterdir()}, {"Raw", "Done", ".In_progress"})
        return run, output.getvalue()

    def test_importing_it_creates_nothing(self) -> None:
        runpy.run_path(str(SETUP), run_name="setup")
        self.assertEqual(list(Path().iterdir()), [])

    def test_hides_only_the_folder_with_a_dot(self) -> None:
        run, output = self.start()
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], [r"C:\Windows\System32\attrib.exe", "+h", ".In_progress"])
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        self.assertNotIn("shell", run.call_args.kwargs)
        self.assertTrue(run.call_args.kwargs["check"])  # without it, a failure of attrib goes unnoticed
        self.assertEqual(output, "")

    def test_leaves_existing_folders_alone(self) -> None:
        self.start()
        run, _ = self.start()
        run.assert_not_called()

    def test_what_attrib_said_is_printed(self) -> None:
        _, output = self.start(subprocess.CalledProcessError(1, "attrib", "nothing changed", "denied"))
        self.assertEqual(output.splitlines()[1:], ["Output: nothing changed", "Error: denied"])

    def test_a_folder_that_cannot_be_hidden_is_reported(self) -> None:
        for error in (
            subprocess.CalledProcessError(1, "attrib", "", "denied"),
            subprocess.TimeoutExpired("attrib", 30),
            FileNotFoundError("no attrib"),
        ):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
                _, output = self.start(error)
                self.assertIn(f"Error occurred: {error}", output)


if __name__ == "__main__":
    unittest.main()
