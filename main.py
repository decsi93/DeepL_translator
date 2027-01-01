"""A window that lets DeepL translate documents into Hungarian."""

import tkinter as tk
from datetime import UTC, datetime
from errno import ENOENT
from logging import DEBUG, basicConfig, getLogger
from os import environ, strerror
from pathlib import Path
from secrets import token_hex
from threading import Thread
from time import sleep
from tkinter import messagebox

from deepl import DeepLClient, DeepLException, DocumentTranslationException

from file_dialog import open_files
from search import remove_finished_temps

TIMEOUT = 1800  # seconds that DeepL gets for one document


def logger() -> None:
    """Configure basic logging to capture debug messages from the DeepL library."""
    basicConfig()
    getLogger("DeepL").setLevel(DEBUG)


def clear_temps() -> None:
    """Delete the files in .In_progress."""
    for temp in Path(".In_progress").iterdir():
        remove_finished_temps(temp)


def log_error(message: str) -> None:
    """Print the message and add it to errors.log, with the time."""
    print(message)
    with Path("errors.log").open("a", encoding="utf-8") as logs:
        print(f"{message}\t{datetime.now(tz=UTC).astimezone()}", file=logs)


class App:
    """The contents of the window: a button that starts a translation, and what went wrong."""

    def __init__(self, window: tk.Tk, translator: DeepLClient) -> None:
        """Fill the window."""
        self.translator = translator
        width = window.winfo_screenwidth()

        # Input path section with labels and entry field
        tk.Label(window, text="Válaszd ki a fordítandó dokumentumokat", font=("ariel", 13)).pack()

        # Translate button
        tk.Button(
            window,
            text="Tallózás",
            font=("airel", 14),
            command=self.start,
            height=width // 350,
            width=width // 200,
        ).pack()

        # Error display (after)
        self.after_var = tk.StringVar()
        tk.Label(window, textvariable=self.after_var).pack()

        # Error display (during)
        self.during_var = tk.StringVar()
        tk.Label(window, textvariable=self.during_var).pack()

    def start(self) -> None:
        """Translate in the background, so that the window keeps responding."""
        Thread(target=self.translate).start()

    def translate(self) -> None:
        """Let the user choose documents and translate them. Show and log what goes wrong."""
        try:
            logger()
            paths = open_files()
            print("Initiating")
            for file_path in paths:
                sleep(1.5)
                print("Translating")

                self.translate_document(Path(file_path))

                print("Translate Complete\n")
                print(self.translator.get_usage())

            sleep(1)

            print("\nFinished\n")
            print(self.translator.get_usage())

        except DocumentTranslationException as error:
            self.failed_after_upload(error)

        except DeepLException as error:
            self.failed_during_upload(error)

        except OSError as error:
            message = f"Hiba történt: {error}"
            self.during_var.set(message)
            log_error(message)

    def translate_document(self, document: Path) -> None:
        """Translate the document into Done. An earlier translation stays there until the new one is complete."""
        if not document.is_file():
            raise FileNotFoundError(ENOENT, strerror(ENOENT), str(document))
        finished = Path.cwd() / "Done" / f"HU_{document.name}"
        # A new name every time, so that no other translation is in the way. The ending tells DeepL the format.
        # The document's own name isn't part of it, because that can already be as long as a name may be.
        partial = finished.with_stem(f"partial-{token_hex(8)}")
        self.translator.translate_document_from_filepath(
            input_path=str(document), output_path=str(partial), target_lang="HU", timeout_s=TIMEOUT
        )
        partial.replace(finished)

    def failed_after_upload(self, error: DocumentTranslationException) -> None:
        """Show the error, and log it with what DeepL needs to find the document again."""
        handle = error.document_handle
        if handle is None:  # DeepL doesn't have the document, for example because the quota is used up
            self.failed_during_upload(error)
            return
        message = f"Hiba történt feltöltés UTÁN: {error}"
        self.after_var.set(message)
        log_error(f"{message}id: {handle.document_id}, key: {handle.document_key}")

    def failed_during_upload(self, error: DeepLException) -> None:
        """Show and log the error."""
        message = f"Hiba történt feltöltés KÖZBEN: {error}"
        self.during_var.set(message)
        log_error(message)


def main() -> None:
    """Open the window, or say that the key is missing."""
    window = tk.Tk()
    window.title("DeepL Translator")
    window.geometry(f"{window.winfo_screenwidth() // 2}x{window.winfo_screenheight() // 4}")

    api_key = environ.get("DEEPL_API_KEY")
    if not api_key:
        messagebox.showerror("DeepL Translator", "Nincs beállítva a DEEPL_API_KEY környezeti változó. Lásd: README.md")
        message = "DEEPL_API_KEY is not set, see README.md"
        raise SystemExit(message)
    translator = DeepLClient(api_key)
    print(translator.get_usage())

    App(window, translator)
    window.mainloop()


if __name__ == "__main__":
    main()
