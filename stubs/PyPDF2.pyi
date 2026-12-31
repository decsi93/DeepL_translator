# The part of PyPDF2 that temp.py uses. The workflows don't install it: it is no longer maintained.
from collections.abc import Sequence

class PageObject:
    def extract_text(self) -> str: ...

class PdfReader:
    def __init__(self, stream: str) -> None: ...
    @property
    def pages(self) -> Sequence[PageObject]: ...
