"""The dialog in which the user chooses the documents to translate."""

from tkinter import filedialog as fd


def open_files() -> list[str]:
    """Return the paths of the chosen files, or none if the user cancels."""
    filetypes = (("documents", "*.DOCX *.PPTX *.XLSX *.PDF *.HTML *.TXT *.STR"), ("All files", "*.*"))
    return list(fd.askopenfilenames(filetypes=filetypes, initialdir="Raw"))
