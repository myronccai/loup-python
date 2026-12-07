# The io module over loup-python's _io (CPython's _pyio, adapted): open()
# in every mode, encodings and newlines, seek and tell in text and binary
# files, buffered and raw files, file descriptors, errors and reprs,
# StringIO and BytesIO, and the ABCs io.py builds over _io.
import io
import os
import sys

root = "/tmp/lp_io_files_" + str(os.getpid())


def shown(value):
    return str(value).replace(root, "<root>")


def attempt(label, fn):
    try:
        print(label, "->", shown(repr(fn())))
    except Exception as e:
        print(label, "->", type(e).__name__, shown(e))


if os.path.isdir(root):
    for name in os.listdir(root):
        os.remove(root + "/" + name)
    os.rmdir(root)
os.mkdir(root)
path = root + "/text.txt"

print(io.open is open, open, io.DEFAULT_BUFFER_SIZE, io.SEEK_END, io.UnsupportedOperation.__mro__[1:3])
print(io.IOBase.__mro__, io.TextIOWrapper.__mro__, io.StringIO.__mro__, io.FileIO.__mro__)

# Text files.
with open(path, "w") as f:
    print(shown(repr(f)), shown(repr(f.buffer)), shown(repr(f.buffer.raw)))
    print(f.encoding, f.errors, f.line_buffering, f.newlines, f.mode, f.name == path, f.closed)
    print(f.readable(), f.writable(), f.seekable(), f.isatty(), f.fileno() > 2)
    print(f.write("first line\nsecond line\n"), f.tell())
    print("printed", 1, file=f)
    f.writelines(["a\n", "b\n"])
print(f.closed)
with open(path) as f:
    print(repr(f.read()))
with open(path) as f:
    print(repr(f.readline()), f.tell(), repr(f.read(6)), f.tell(), f.readlines())
with open(path) as f:
    lines = [line for line in f]
    print(lines, repr(f.readline()))
with open(path) as f:
    f.readline()
    mark = f.tell()
    rest = f.read()
    f.seek(mark)
    print(f.read() == rest, f.seek(0), repr(f.read(5)), f.seek(0, 2))
with open(path, "a") as f:
    f.write("appended\n")
with open(path, "r+") as f:
    print(repr(f.read(5)))
    f.seek(0)
    f.write("FIRST")
with open(path) as f:
    print(f.read().splitlines())
with open(path, "w+") as f:
    f.write("rewritten")
    f.seek(0)
    print(repr(f.read()), f.truncate(4), f.seek(0), repr(f.read()))
attempt("x on existing", lambda: open(path, "x"))
with open(root + "/new.txt", "x") as f:
    f.write("new")
print(open(root + "/new.txt").read())

# Encodings and newlines.
with open(path, "w", encoding="utf-8") as f:
    f.write("café €\n")
with open(path, "rb") as f:
    print(f.read())
with open(path, encoding="latin-1") as f:
    print(ascii(f.read()), f.encoding)
with open(path, "w", encoding="latin-1") as f:
    f.write("café\n")
with open(path, "rb") as f:
    print(f.read())
attempt("ascii strict", lambda: open(path, "w", encoding="ascii").write("é"))
with open(path, "w", encoding="ascii", errors="replace") as f:
    f.write("café")
print(open(path, "rb").read())
with open(path, "wb") as f:
    f.write(b"\xff\xfe")
attempt("bad utf-8", lambda: open(path, encoding="utf-8").read())
with open(path, "wb") as f:
    f.write(b"one\r\ntwo\rthree\nfour")
with open(path) as f:
    print(repr(f.read()), f.newlines)
with open(path, newline="") as f:
    print(f.readlines())
with open(path, newline="\r\n") as f:
    print(f.readlines())
with open(path, "w", newline="\r\n") as f:
    f.write("x\ny\n")
print(open(path, "rb").read())
with open(path, "w", newline="") as f:
    f.write("x\ny\r\n")
print(open(path, "rb").read())

# Binary files.
with open(path, "wb") as f:
    print(shown(repr(f)), f.write(b"\x00\x01binary\n"), f.write(bytearray(b"more")), f.mode)
with open(path, "rb") as f:
    print(type(f).__name__, f.read(2), f.tell(), f.peek(3)[:3], f.read1(3), f.readline(), f.read())
    print(f.seek(-4, 2), f.read(), f.seek(1), f.tell())
    buf = bytearray(5)
    print(f.readinto(buf), buf)
with open(path, "r+b") as f:
    print(type(f).__name__, f.read(3), f.seek(0), f.write(b"XY"), f.seek(0), f.read())
with open(path, "rb", buffering=0) as f:
    print(type(f).__name__, shown(repr(f)), f.read(3), f.readall(), f.read())
with open(path, "ab") as f:
    f.write(b"!")
print(open(path, "rb").read())
raw = io.FileIO(path, "r")
print(shown(repr(raw)), raw.mode, raw.closefd, raw.read(), raw.close(), raw.closed)
print(io.FileIO.closed.__doc__, "|", io.FileIO.closefd.__doc__, "|", io.FileIO.mode.__doc__)

# File descriptors.
fd = os.open(path, os.O_RDONLY)
with open(fd, "rb", closefd=False) as f:
    print(f.name == fd, f.read(2))
print(os.read(fd, 2))
os.close(fd)
fd = os.open(path, os.O_RDONLY)
f = open(fd)
print(repr(f.read(4)))
f.close()
attempt("closed fd", lambda: os.read(fd, 1))

# Errors.
attempt("missing file", lambda: open(root + "/nope.txt"))
attempt("directory", lambda: open(root))
attempt("bad mode", lambda: open(path, "rw"))
attempt("bad mode char", lambda: open(path, "q"))
attempt("binary encoding", lambda: open(path, "rb", encoding="utf-8"))
attempt("binary newline", lambda: open(path, "rb", newline=""))
attempt("unbuffered text", lambda: open(path, "r", buffering=0))
attempt("bad newline", lambda: open(path, newline="x"))
attempt("unknown encoding", lambda: open(path, encoding="no-such-codec"))
attempt("bad file", lambda: open(1.5))
closed = open(path)
closed.close()
attempt("read closed", lambda: closed.read())
attempt("write read-only", lambda: open(path).write("x"))
attempt("read write-only", lambda: open(root + "/w.txt", "w").read())
attempt("str to binary", lambda: open(root + "/b.bin", "wb").write("text"))
attempt("bytes to text", lambda: open(root + "/t.txt", "w").write(b"bytes"))
attempt("fileno StringIO", lambda: io.StringIO().fileno())
attempt("seek StringIO", lambda: io.StringIO("ab").seek(1, 1))

# StringIO.
s = io.StringIO("first\nsecond\nthird")
print(s.readline(), s.tell(), s.read(3), s.readlines(), repr(s.read()))
print(s.seek(0), s.write("FIRST"), s.getvalue())
print(s.seek(0, 2), s.write("\nfourth"), s.getvalue().splitlines())
print(s.truncate(5), s.getvalue(), s.tell(), s.seek(8), s.write("!"), repr(s.getvalue()))
print(s.readable(), s.writable(), s.seekable(), s.closed, s.encoding, s.errors, s.line_buffering, s.newlines)
s.close()
attempt("closed StringIO", lambda: s.getvalue())
for newline in (None, "", "\n", "\r", "\r\n"):
    t = io.StringIO(newline=newline)
    t.write("a\nb\r\nc\rd")
    t.seek(0)
    print(repr(newline), repr(t.getvalue()), t.readlines(), t.newlines)
print(list(io.StringIO("x\ny\n")), io.StringIO(None).getvalue() == "")
with io.StringIO() as cm:
    cm.write("in with")
    print(cm.getvalue())
print(cm.closed)

# BytesIO.
b = io.BytesIO(b"hello\nworld")
print(b.read(3), b.readline(), b.tell(), b.read(), b.seek(0), b.read1(2), b.getvalue())
print(b.seek(0, 2), b.write(b"!"), b.getvalue(), bytes(b.getbuffer()), b.truncate(5), b.getvalue())
data = bytearray(3)
b.seek(1)
print(b.readinto(data), data, b.readable(), b.writable(), b.seekable())

# TextIOWrapper over BytesIO, and the ABCs.
raw_bytes = io.BytesIO()
w = io.TextIOWrapper(raw_bytes, encoding="utf-8", newline="\n")
w.write("wrapped é\n")
w.flush()
print(raw_bytes.getvalue(), w.buffer is raw_bytes)
print(isinstance(open(path), io.IOBase), isinstance(open(path), io.TextIOBase), isinstance(open(path, "rb"), io.BufferedIOBase),
      isinstance(open(path, "rb", buffering=0), io.RawIOBase), isinstance(io.StringIO(), io.TextIOBase),
      isinstance(io.BytesIO(), io.BufferedIOBase), isinstance(io.StringIO(), io.BufferedIOBase))
print(issubclass(io.FileIO, io.RawIOBase), issubclass(io.BytesIO, io.IOBase), io.text_encoding(None), io.text_encoding("latin-1"))
with io.open_code(path) as code_file:
    print(type(code_file).__name__, code_file.read(2))
d = io.IncrementalNewlineDecoder(None, translate=True)
print(repr(d.decode("a\r")), repr(d.decode("\nb", final=True)), d.newlines)

# print() and the standard streams: print(file=f) writes each piece and
# calls flush(); print() follows sys.stdout when the program replaces it.
class Recorder:
    def __init__(self):
        self.calls = []

    def write(self, text):
        self.calls.append(text)
        return len(text)

    def flush(self):
        self.calls.append("<flush>")


recorder = Recorder()
print("a", 1, sep="-", end="!\n", file=recorder, flush=True)
print(recorder.calls)
saved = sys.stdout
sys.stdout = io.StringIO()
print("captured", 2)
captured = sys.stdout.getvalue()
sys.stdout = None
print("goes nowhere")
sys.stdout = saved
print(repr(captured), shown(repr(sys.stdout)), sys.stdout.encoding, sys.stdout.errors, sys.stderr.errors)
print(sys.excepthook is sys.__excepthook__, sys.excepthook)

for name in sorted(os.listdir(root)):
    os.remove(root + "/" + name)
os.rmdir(root)
print(os.path.isdir(root))

print("== StringIO lines in every newline mode, and readlines' hint")
for sio_newline in (None, "", "\n", "\r", "\r\n"):
    for sio_text in ("a\nb\r\nc\rd", "\r\n\r\n", "x\r", "\n\rq\n", ""):
        lines_seen = list(io.StringIO(sio_text, newline=sio_newline))
        sized = io.StringIO(sio_text, newline=sio_newline)
        pieces = [sized.readline(2), sized.readline(), sized.readline(0), sized.readline(1), sized.tell()]
        print(repr(sio_newline), repr(sio_text), lines_seen, pieces)
for hint in (None, -1, 0, 1, 2, 3, 4, 5, 100):
    print(hint, io.StringIO("ab\ncd\nef\n").readlines(hint), io.BytesIO(b"ab\ncd\nef\n").readlines(hint))
