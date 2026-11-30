# File descriptors through os (from posix): open, read, write, pread,
# pwrite, lseek, fstat, ftruncate, truncate, fsync, dup, dup2, pipe, the
# inheritable flag, closerange and the errors. Natively these are the C
# library's calls; under `loup run` they are emulated, which cannot set
# permission bits or times, so neither is printed.
import os
import stat
import sys


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__, str(e).replace(base, "BASE"))


# getpid() is 0 under `loup run`, so clear what an interrupted run left.
base = "/tmp/lp_fd_case_" + str(os.getpid())
if os.access(base, os.F_OK):
    for name in os.listdir(base):
        os.remove(base + "/" + name)
    os.rmdir(base)
os.mkdir(base)
path = base + "/data.bin"

print("constants", os.O_RDONLY, os.O_WRONLY, os.O_RDWR, os.SEEK_SET, os.SEEK_CUR, os.SEEK_END)

fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
print(type(fd).__name__, fd > 2, os.get_inheritable(fd), os.get_blocking(fd))
print("write", os.write(fd, b"hello\x00world\xff"), os.lseek(fd, 0, os.SEEK_CUR))
print("pwrite", os.pwrite(fd, b"HE", 0), os.lseek(fd, 0, os.SEEK_CUR))
print("bytearray", os.write(fd, bytearray(b"!")), "memoryview", os.write(fd, memoryview(b"?")))
os.close(fd)

fd = os.open(path, os.O_RDWR)
print("read", os.read(fd, 3), os.read(fd, 100), os.read(fd, 5))
print("seek", os.lseek(fd, -4, os.SEEK_END), os.read(fd, 2), os.pread(fd, 4, 1))
st = os.fstat(fd)
print("fstat", type(st).__name__, st.st_size, os.stat(fd).st_size, stat.S_ISREG(st.st_mode))
os.ftruncate(fd, 4)
print("ftruncate", os.fstat(fd).st_size, os.pread(fd, 10, 0))
os.lseek(fd, 8, os.SEEK_SET)
os.write(fd, b"Z")
print("hole", os.pread(fd, 20, 0))
os.fsync(fd)
os.set_inheritable(fd, True)
print("inheritable", os.get_inheritable(fd))
copy = os.dup(fd)
print("dup", copy != fd, os.get_inheritable(copy), os.lseek(copy, 0, os.SEEK_CUR))
os.lseek(copy, 2, os.SEEK_SET)
print("shared offset", os.lseek(fd, 0, os.SEEK_CUR), os.read(fd, 2))
os.close(copy)
os.close(fd)

fd = os.open(path, os.O_WRONLY | os.O_APPEND)
os.write(fd, b"++")
os.close(fd)
fd = os.open(path, os.O_RDONLY)
print("append", os.read(fd, 100))
target = os.open(base + "/other", os.O_RDWR | os.O_CREAT, 0o600)
print("dup2", os.dup2(fd, target) == target, os.read(target, 4), os.get_inheritable(target))
os.close(target)
os.close(fd)

os.truncate(path, 2)
print("truncate", os.stat(path).st_size)
fd = os.open(path, os.O_WRONLY | os.O_TRUNC)
print("O_TRUNC", os.fstat(fd).st_size)
os.close(fd)

r, w = os.pipe()
print("pipe", os.write(w, b"through the pipe"), os.read(r, 7), os.read(r, 100), os.get_inheritable(r))
print("pipe fstat", stat.S_ISFIFO(os.fstat(r).st_mode))
attempt("pipe lseek", lambda: os.lseek(r, 0, os.SEEK_SET))
os.close(w)
print("pipe eof", os.read(r, 10))
os.close(r)

big = bytes(range(256)) * 1000
fd = os.open(path, os.O_RDWR | os.O_TRUNC)
print("big", os.write(fd, big), os.lseek(fd, 0, os.SEEK_SET), os.read(fd, 300000) == big)
os.close(fd)
fd = os.open(path, os.O_RDONLY)
print("small after big", os.read(fd, 3))
os.close(fd)

attempt("O_EXCL", lambda: os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
attempt("missing", lambda: os.open(base + "/missing", os.O_RDONLY))
attempt("missing bytes", lambda: os.open(base.encode() + b"/missing", os.O_RDONLY))
attempt("directory", lambda: os.open(base, os.O_WRONLY))
attempt("read closed", lambda: os.read(999, 1))
attempt("close closed", lambda: os.close(999))
attempt("fstat closed", lambda: os.fstat(999))
attempt("stat closed", lambda: os.stat(999))
attempt("lseek closed", lambda: os.lseek(999, 0, os.SEEK_SET))
attempt("dup closed", lambda: os.dup(999))
attempt("write str", lambda: os.write(1, "text"))
attempt("read negative", lambda: os.read(0, -1))
attempt("read str fd", lambda: os.read("0", 1))
attempt("utime both", lambda: os.utime(path, (1, 2), ns=(1, 2)))
attempt("utime times", lambda: os.utime(path, (1,)))
attempt("utime ns", lambda: os.utime(path, ns=(1, 2.5)))
fd = os.open(path, os.O_RDONLY)
attempt("write read-only", lambda: os.write(fd, b"x"))
os.close(fd)
os.closerange(900, 905)

sys.stdout.flush()
os.write(1, b"straight to descriptor 1\n")

for name in os.listdir(base):
    os.remove(base + "/" + name)
os.rmdir(base)
print("done")
