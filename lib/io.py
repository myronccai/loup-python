"""
    Core tools for working with text streams. Only text I/O exists in
    loup-python (no bytes, so no BytesIO).
"""

import _io

__all__ = ["StringIO", "TextIOWrapper", "TextIOBase", "IOBase", "open",
           "SEEK_SET", "SEEK_CUR", "SEEK_END", "DEFAULT_BUFFER_SIZE",
           "UnsupportedOperation"]

SEEK_SET = 0
SEEK_CUR = 1
SEEK_END = 2
DEFAULT_BUFFER_SIZE = 8192
StringIO = _io.StringIO
TextIOWrapper = _io.TextIOWrapper
TextIOBase = TextIOWrapper
IOBase = TextIOWrapper
open = open


class UnsupportedOperation(OSError, ValueError):
    pass
