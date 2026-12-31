"""Turn subtitle files into PDFs, which DeepL can translate, and back."""

import re
from errno import ENOENT
from os import strerror
from pathlib import Path

from PyPDF2 import PdfReader
from pysrt import SubRipFile
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

MARGIN = 40
LINE_HEIGHT = 20
BLOCK_LINES = 3  # a subtitle has a number, its times and at least one line of text


def srt_to_pdf(srt_file: Path, pdf_file: Path) -> None:
    """Write the subtitles to a PDF, one line of the file per line. If they can't be read, write nothing."""
    c = canvas.Canvas(str(pdf_file), pagesize=letter)
    _, height = letter
    c.setFont("Helvetica", 12)

    y = height - MARGIN
    for subtitle in SubRipFile.open(str(srt_file)):
        text = f"{subtitle.index}\n{subtitle.start} --> {subtitle.end}\n{subtitle.text}\n\n"
        for line in text.split("\n"):
            if y < MARGIN:
                c.showPage()
                c.setFont("Helvetica", 12)
                y = height - MARGIN
            c.drawString(MARGIN, y, line)
            y -= LINE_HEIGHT

    c.save()


def pdf_to_srt(pdf_file: Path, srt_file: Path) -> None:
    """Write the subtitles in a PDF back to a subtitle file. If the PDF can't be read, write nothing."""
    if not pdf_file.is_file():
        raise FileNotFoundError(ENOENT, strerror(ENOENT), str(pdf_file))
    content = "".join(page.extract_text() + "\n" for page in PdfReader(str(pdf_file)).pages)

    with srt_file.open("w", encoding="utf-8") as f:
        for block in re.split(r"\n\s*\n", content.strip()):
            lines = block.strip().split("\n")
            if len(lines) < BLOCK_LINES:
                continue
            index, timecodes, *text = lines
            f.write(f"{index.strip()}\n{timecodes.strip()}\n{'\n'.join(text).strip()}\n\n")


def main() -> None:
    """Turn every subtitle file in Raw/srts into a PDF in Raw. Name the ones that can't be read or written."""
    failed = []
    for srt in Path("Raw", "srts").iterdir():
        if not srt.is_file():
            continue
        try:
            srt_to_pdf(srt_file=srt, pdf_file=Path("Raw", f"{srt.name}.pdf"))
        except (OSError, UnicodeDecodeError) as error:
            failed.append(f"{srt.name}: {error}")
    if failed:
        raise SystemExit("\n".join(failed))


if __name__ == "__main__":
    main()
