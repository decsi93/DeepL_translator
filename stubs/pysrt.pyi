# The part of pysrt that temp.py uses. It has no types of its own.
from collections import UserList
from typing import Self

class SubRipTime: ...

class SubRipItem:
    index: int
    start: SubRipTime
    end: SubRipTime
    text: str

class SubRipFile(UserList[SubRipItem]):
    @classmethod
    def open(cls, path: str = "", encoding: str | None = None) -> Self: ...
