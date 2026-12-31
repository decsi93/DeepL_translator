"""Find, watermark and delete the documents that the translator works with."""

from pathlib import Path

from pymupdf import Document


def search(search_keys: list[str]) -> list[str]:
    """Search for PDF files in the folder Raw, based on a list of search keys.

    Args:
        search_keys: A list of file names or keywords to search for.

    Returns:
        A list of full paths to matching PDF files.

    """
    source_pdfs = [f for f in (Path.cwd() / "Raw").iterdir() if f.name.endswith(".pdf")]  # Get only PDF files
    return [str(file) for search_key in search_keys for file in source_pdfs if search_key in file.name]


def file_type(file_names: str, file_extension: str) -> list[str]:
    """Split file names, add the extension where it is missing, and drop repeats.

    Args:
        file_names: One file name, or several separated by semicolons.
        file_extension: The extension that every name gets, such as ".pdf".

    Returns:
        A sorted list of unique file names.

    """
    names = remove_trailing_semicolon(file_names).split(";")
    return sorted({name if name.endswith(file_extension) else name + file_extension for name in names})


def remove_trailing_semicolon(names: str) -> str:
    """Return the text without the semicolon at its end, if there is one."""
    return names.removesuffix(";")


def watermarking(document: str, watermark: str = "watermark.png") -> None:
    """Put the watermark on every page of a PDF in .In_progress and save the result in Done."""
    if Path(document).name != document:
        message = f"{document} is not the name of a file in .In_progress"
        raise ValueError(message)
    with Document(str(Path.cwd() / ".In_progress" / document)) as file:
        for page in file:
            # insert an image watermark from a file name to fit the page bounds
            page.insert_image(page.bound(), filename=watermark, overlay=True)

        file.save(str(Path.cwd() / "Done" / document))  # save the document with a new filename


def remove_finished_temps(file_path: Path) -> None:
    """Delete the file."""
    file_path.unlink()


"""
test_files = 1;2;3;4;5;6;7;8;9;10;11;12;13;14;15;16;17;18;19;20;
test_files = "1.pdf;2.pdf;3.pdf;5.pdf;6.pdf;7.pdf;9.pdf;10.pdf
;11.pdf;12.pdf;13.pdf;14.pdf;15.pdf;16.pdf;17.pdf;18.pdf;19.pdf;20.pdf;"

test_files = "a;b;c;d;e;f;g;"
print(pdfs(test_files))
"""
