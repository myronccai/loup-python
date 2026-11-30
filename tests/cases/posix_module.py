# The C modules CPython's os is built on: posix (stat, listdir, scandir,
# mkdir, rmdir, remove, rename, access, environ, fspath, stat_result),
# errno and _collections, and sys.flags, sys.audit and sys.prefix. Only
# what loup-python also knows under `loup run` is printed (not times,
# inodes or directory sizes).
import _collections
import collections
import errno
import posix
import stat
import sys


def attempt(label, fn):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "->", type(e).__name__, getattr(e, "errno", None), getattr(e, "strerror", None))


def remove_tree(path):
    if not posix.access(path, posix.F_OK):
        return
    for name in posix.listdir(path):
        full = path + "/" + name
        if stat.S_ISDIR(posix.lstat(full).st_mode):
            remove_tree(full)
        else:
            posix.remove(full)
    posix.rmdir(path)


# getpid() is 0 under `loup run`, so clear what an interrupted run left.
base = "/tmp/lp_posix_case_" + str(posix.getpid())
remove_tree(base)
posix.mkdir(base)
data = base + "/data.txt"
with open(data, "w") as f:
    f.write("hello")
posix.mkdir(base + "/sub")

st = posix.stat(data)
print(type(st).__name__, type(st).__module__, stat.S_ISREG(st.st_mode), stat.S_ISDIR(st.st_mode))
print(oct(stat.S_IMODE(st.st_mode)), st.st_size, st[6] == st.st_size, len(st), st.st_nlink)
print(stat.S_ISDIR(posix.stat(base + "/sub").st_mode), stat.S_ISDIR(posix.lstat(base).st_mode))
print(sorted(posix.listdir(base)), sorted(posix.listdir(base.encode())))
entries = sorted(posix.scandir(base), key=lambda e: e.name)
print([(e.name, e.is_dir(), e.is_file(), e.is_symlink()) for e in entries])
print(entries[0].path == base + "/data.txt", repr(entries[0]), entries[0].stat().st_size)
print(posix.access(data, posix.F_OK), posix.access(base + "/nothing", posix.F_OK))

attempt("stat missing", lambda: posix.stat(base + "/nothing"))
attempt("mkdir existing", lambda: posix.mkdir(base + "/sub"))
attempt("mkdir no parent", lambda: posix.mkdir(base + "/no/parent"))
attempt("rmdir file", lambda: posix.rmdir(data))
attempt("remove missing", lambda: posix.remove(base + "/nothing"))
attempt("stat ''", lambda: posix.stat(""))
attempt("stat 3.5", lambda: posix.stat(3.5))

posix.rename(data, base + "/moved.txt")
print(sorted(posix.listdir(base)))
posix.remove(base + "/moved.txt")
posix.rmdir(base + "/sub")
posix.rmdir(base)
attempt("listdir removed", lambda: posix.listdir(base))


class Place:
    def __fspath__(self):
        return "/some/where"


print(posix.fspath("a"), posix.fspath(b"b"), posix.fspath(Place()))
attempt("fspath(3)", lambda: posix.fspath(3))
print(isinstance(posix.environ, dict), b"PATH" in posix.environ, type(next(iter(posix.environ))).__name__)
print(posix.strerror(2), posix.strerror(13), posix.error is OSError)
print(posix.stat_result(range(10)))
attempt("stat_result((1, 2))", lambda: posix.stat_result((1, 2)))
print(posix.terminal_size((80, 24)), posix.terminal_size((80, 24)).lines)

print(errno.ENOENT, errno.EEXIST, errno.errorcode[errno.ENOENT], errno.errorcode[errno.EACCES])
print(_collections.deque is collections.deque, collections.deque.__module__, collections.defaultdict.__module__)
counts = {}
_collections._count_elements(counts, "abracadabra")
print(sorted(counts.items()))

print(sys.flags.optimize, sys.flags.dont_write_bytecode, sys.flags.utf8_mode, sys.flags.int_max_str_digits)
events = []
sys.addaudithook(lambda event, args: events.append((event, args)) if event.startswith("case.") else None)
sys.audit("case.event", 1, "two")
sys.audit("other.event")
print(events, isinstance(sys.prefix, str), sys.prefix == sys.base_prefix, sys.platlibdir)
print(sys.getfilesystemencoding(), sys.getfilesystemencodeerrors(), "posix" in sys.builtin_module_names)

# OSError(errno, strerror[, filename[, winerror[, filename2]]]).
for args in [(2, "No such file or directory", "f"), (17, "File exists"), (13, "Permission denied", "a", None, "b"),
             ("plain",), (99, "x", "f"), (2, "no filename", None)]:
    e = OSError(*args)
    print(type(e).__name__, str(e), e.errno, e.strerror, e.filename, e.filename2, e.args)


class MyError(OSError):
    pass


print(type(MyError(2, "x")).__name__, str(FileNotFoundError(2, "gone", "p")), type(IOError(2, "x")).__name__)
