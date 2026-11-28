"""
    Core tools for working with streams: text (StringIO, TextIOWrapper) and
    binary (BytesIO, and the Buffered* classes binary open() returns).
"""

import _io

__all__ = ["StringIO", "BytesIO", "TextIOWrapper", "BufferedReader", "BufferedWriter",
           "BufferedRandom", "TextIOBase", "IOBase", "open",
           "SEEK_SET", "SEEK_CUR", "SEEK_END", "DEFAULT_BUFFER_SIZE",
           "UnsupportedOperation"]

SEEK_SET = 0
SEEK_CUR = 1
SEEK_END = 2
DEFAULT_BUFFER_SIZE = 8192
StringIO = _io.StringIO
BytesIO = _io.BytesIO
TextIOWrapper = _io.TextIOWrapper
BufferedReader = _io.BufferedReader
BufferedWriter = _io.BufferedWriter
BufferedRandom = _io.BufferedRandom
TextIOBase = TextIOWrapper
IOBase = TextIOWrapper
open = open


class UnsupportedOperation(OSError, ValueError):
    pass
