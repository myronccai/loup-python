# lanes: native
# The posix functions beyond the basics: dir_fd and follow_symlinks with the
# supports_* sets, chown and chflags, mkfifo and mknod, statvfs and pathconf,
# wait3, wait4 and waitid, sendfile, openpty and forkpty, posix_spawn, nice
# and getpriority (results compared structurally: no ids, descriptors or
# paths are printed).
import os
import shutil
import signal
import socket
import stat
import sys
import warnings
import tempfile


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, str(e).replace(d, "<dir>"))


def fork():
    # Nothing waiting in the output buffer is copied into the child.
    sys.stdout.flush()
    return os.fork()


names = ["posix_spawn", "posix_spawnp", "wait3", "wait4", "waitid", "nice", "sendfile", "chflags", "lchflags",
         "chown", "lchown", "fchown", "statvfs", "fstatvfs", "forkpty", "openpty", "login_tty", "lchmod", "fchdir",
         "getloadavg", "mkfifo", "mknod", "major", "minor", "makedev", "pathconf", "fpathconf", "ttyname",
         "posix_openpt", "grantpt", "unlockpt", "ptsname", "getpriority", "setpriority", "statvfs_result",
         "waitid_result", "POSIX_SPAWN_OPEN", "WEXITED", "P_PID", "P_ALL", "PRIO_PROCESS", "ST_RDONLY", "CLD_EXITED",
         "sigwaitinfo", "sigtimedwait", "pipe2", "posix_fallocate", "fdatasync", "getresuid", "copy_file_range",
         "memfd_create", "eventfd", "sched_param", "POSIX_SPAWN_CLOSEFROM", "statx", "fchmodat"]
print([n for n in names if hasattr(os, n)])
print([n for n in names if not hasattr(os, n)])
print(sorted(f.__name__ for f in os.supports_dir_fd))
print(sorted(f.__name__ for f in os.supports_fd))
print(sorted(f.__name__ for f in os.supports_follow_symlinks))
print(sorted(f.__name__ for f in os.supports_effective_ids))

# ---------------------------------------------------------------- dir_fd
d = os.path.realpath(tempfile.mkdtemp())
dfd = os.open(d, os.O_RDONLY)
fd = os.open("a.txt", os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=dfd)
os.write(fd, b"hello world")
os.close(fd)
print(os.stat("a.txt", dir_fd=dfd).st_size, os.path.exists(os.path.join(d, "a.txt")))
os.mkdir("sub", dir_fd=dfd)
os.symlink("a.txt", "link", dir_fd=dfd)
print(os.readlink("link", dir_fd=dfd), os.readlink(b"link", dir_fd=dfd))
print(stat.S_ISLNK(os.stat("link", dir_fd=dfd, follow_symlinks=False).st_mode),
      stat.S_ISLNK(os.lstat("link", dir_fd=dfd).st_mode))
os.rename("a.txt", "b.txt", src_dir_fd=dfd, dst_dir_fd=dfd)
os.link("b.txt", "c.txt", src_dir_fd=dfd, dst_dir_fd=dfd)
print(sorted(os.listdir(dfd)))
print(sorted((e.name, e.path, e.is_dir(), e.is_symlink()) for e in os.scandir(dfd)))
print(os.access("b.txt", os.R_OK, dir_fd=dfd), os.access("nope", os.R_OK, dir_fd=dfd),
      os.access(os.path.join(d, "b.txt"), os.W_OK, effective_ids=True),
      os.access("link", os.F_OK, dir_fd=dfd, follow_symlinks=False))
os.chmod("b.txt", 0o600, dir_fd=dfd)
print(oct(os.stat("b.txt", dir_fd=dfd).st_mode & 0o777))
os.chmod(os.path.join(d, "link"), 0o700, follow_symlinks=False)
print(oct(os.lstat(os.path.join(d, "link")).st_mode & 0o777))
os.utime("b.txt", (1, 2), dir_fd=dfd)
print(os.stat("b.txt", dir_fd=dfd).st_mtime)
os.utime("b.txt", ns=(5_000_000_000, 6_500_000_000), dir_fd=dfd, follow_symlinks=False)
print(os.stat("b.txt", dir_fd=dfd).st_mtime_ns)
f3 = os.open(os.path.join(d, "c.txt"), os.O_RDWR)
os.utime(f3, (10, 20))
print(os.fstat(f3).st_mtime, os.stat(f3).st_atime)

# ---------------------------------------------------------------- owners, flags
os.chown(f3, -1, -1)
os.chown("c.txt", os.getuid(), -1, dir_fd=dfd)
os.lchown(os.path.join(d, "link"), -1, os.getgid())
os.fchown(f3, -1, -1)
if os.getuid() != 0:
    attempt("chown other", lambda: os.chown(os.path.join(d, "c.txt"), 0, 0))
else:
    print("chown other -> PermissionError [Errno 1] Operation not permitted: '<dir>/c.txt'")
attempt("chown missing", lambda: os.chown(os.path.join(d, "zz"), -1, -1))
attempt("chown type", lambda: os.chown(os.path.join(d, "c.txt"), "x", -1))
attempt("chown big", lambda: os.chown(os.path.join(d, "c.txt"), 2**40, -1))
attempt("chown huge", lambda: os.chown(os.path.join(d, "c.txt"), 2**64, -1))
os.chflags(os.path.join(d, "c.txt"), stat.UF_NODUMP)
print(os.stat(os.path.join(d, "c.txt")).st_flags & stat.UF_NODUMP)
os.lchflags(os.path.join(d, "link"), 0)
os.chflags(os.path.join(d, "c.txt"), 0)
attempt("chflags missing", lambda: os.chflags(os.path.join(d, "zz"), 0))
os.mkfifo("fifo", dir_fd=dfd)
print(stat.S_ISFIFO(os.stat("fifo", dir_fd=dfd).st_mode))
os.mknod(os.path.join(d, "node"), 0o600 | stat.S_IFIFO)
print(stat.S_ISFIFO(os.stat(os.path.join(d, "node")).st_mode))
attempt("mknod exists", lambda: os.mknod(os.path.join(d, "node"), 0o600 | stat.S_IFIFO))
print(os.major(os.makedev(3, 7)), os.minor(os.makedev(3, 7)))
os.unlink("fifo", dir_fd=dfd)
os.rmdir("sub", dir_fd=dfd)
print(sorted(os.listdir(d)))
attempt("stat both", lambda: os.stat(f3, dir_fd=dfd))
attempt("stat fd nofollow", lambda: os.stat(f3, follow_symlinks=False))
attempt("dir_fd type", lambda: os.stat("x", dir_fd="y"))
attempt("dir_fd float", lambda: os.stat("x", dir_fd=1.5))
attempt("missing at", lambda: os.stat("zz", dir_fd=dfd))
attempt("rename missing", lambda: os.rename("zz", "yy", src_dir_fd=dfd))
attempt("lstat fd", lambda: os.lstat(f3))
cwd = os.getcwd()
os.chdir(dfd)
print(os.getcwd() == d)
os.chdir(cwd)
os.fchdir(dfd)
print(os.getcwd() == d)
os.chdir(cwd)

# ---------------------------------------------------------------- file systems
sv = os.statvfs(d)
print(type(sv).__name__, len(sv), sv.f_bsize > 0, sv.f_namemax, sv.n_fields, isinstance(sv.f_fsid, int))
print(os.fstatvfs(dfd).f_namemax, os.statvfs(dfd).f_namemax, os.statvfs_result(range(10)))
attempt("statvfs missing", lambda: os.statvfs("/nonexistent/x"))
print(os.pathconf(d, "PC_NAME_MAX"), os.fpathconf(dfd, "PC_NAME_MAX"), os.pathconf(dfd, 4))
attempt("pathconf bad", lambda: os.pathconf(d, "PC_BOGUS"))
print(sorted(os.pathconf_names)[:4])
print(len(os.getloadavg()), all(x >= 0 for x in os.getloadavg()))
print(os.nice(0) == os.getpriority(os.PRIO_PROCESS, 0))
attempt("setpriority", lambda: os.setpriority(os.PRIO_PROCESS, 0, os.getpriority(os.PRIO_PROCESS, 0)))
os.close(f3)

# ---------------------------------------------------------------- waiting
pid = fork()
if pid == 0:
    os._exit(3)
wpid, status, ru = os.wait4(pid, 0)
print(wpid == pid, os.waitstatus_to_exitcode(status), type(ru).__name__, ru.ru_utime >= 0)
r, w = os.pipe()
pid = fork()
if pid == 0:
    os._exit(4)
res = os.waitid(os.P_PID, pid, os.WEXITED)
print(type(res).__name__, res.si_pid == pid, res.si_status, res.si_code == os.CLD_EXITED, res.si_signo, len(res))
pid = fork()
if pid == 0:
    os.read(r, 1)
    os._exit(5)
print(os.wait3(os.WNOHANG)[:2], os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG))
os.write(w, b"x")
wpid, status, ru = os.wait3(0)
print(wpid == pid, os.waitstatus_to_exitcode(status))
os.close(r)
os.close(w)
attempt("wait4 none", lambda: os.wait4(-1, 0))
attempt("waitid none", lambda: os.waitid(os.P_ALL, 0, os.WEXITED))

# ---------------------------------------------------------------- sendfile
src = os.open(os.path.join(d, "b.txt"), os.O_RDONLY)
a, b = socket.socketpair()
print(os.sendfile(a.fileno(), src, 0, 5), b.recv(100))
print(os.sendfile(a.fileno(), src, 6, 0, headers=[b"H:"], trailers=[b":T"]), b.recv(100))
attempt("sendfile negative", lambda: os.sendfile(a.fileno(), src, 0, -1))
a.close()
b.close()
os.close(src)

# ---------------------------------------------------------------- pseudo-terminals
m, s = os.openpty()
print(os.isatty(s), os.ttyname(s).startswith("/dev/ttys"), os.get_inheritable(m), os.get_inheritable(s))
os.write(m, b"hi\n")
print(os.read(s, 10))
os.close(m)
os.close(s)
sys.stdout.flush()
pid, fd = os.forkpty()
if pid == 0:
    os.write(1, b"child " + str(os.isatty(0) and os.isatty(1)).encode() + b"\n")
    os._exit(0)
out = b""
while True:
    try:
        chunk = os.read(fd, 100)
    except OSError:
        break
    if not chunk:
        break
    out += chunk
os.waitpid(pid, 0)
print(out.replace(b"\r", b""), os.get_inheritable(fd))
os.close(fd)
mfd = os.posix_openpt(os.O_RDWR | os.O_NOCTTY)
os.grantpt(mfd)
os.unlockpt(mfd)
print(os.ptsname(mfd).startswith("/dev/ttys"), os.get_inheritable(mfd))
os.close(mfd)

# ---------------------------------------------------------------- posix_spawn
r, w = os.pipe()
pid = os.posix_spawn("/bin/sh", ["sh", "-c", "echo spawned $FOO; exit 7"], {"FOO": "bar"},
                     file_actions=[(os.POSIX_SPAWN_DUP2, w, 1), (os.POSIX_SPAWN_CLOSE, r)])
os.close(w)
print(os.read(r, 100))
os.close(r)
print(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
pid = os.posix_spawnp("true", ["true"], os.environ, setpgroup=0, resetids=True, setsigmask=[signal.SIGUSR1],
                      setsigdef=[signal.SIGUSR2])
print(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
r, w = os.pipe()
pid = os.posix_spawn("/bin/cat", ["cat"], None,
                     file_actions=[(os.POSIX_SPAWN_OPEN, 0, os.path.join(d, "b.txt"), os.O_RDONLY, 0),
                                   (os.POSIX_SPAWN_DUP2, w, 1)],
                     setsid=True)
os.close(w)
print(os.read(r, 100), os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
os.close(r)
attempt("spawn missing", lambda: os.posix_spawn("/nonexistent", ["x"], {}))
attempt("spawn argv", lambda: os.posix_spawn("/bin/true", "x", {}))
attempt("spawn empty", lambda: os.posix_spawn("/bin/true", [], {}))
attempt("spawn env", lambda: os.posix_spawn("/bin/true", ["x"], 3))
attempt("spawn actions", lambda: os.posix_spawn("/bin/true", ["x"], {}, file_actions=[(99,)]))
attempt("spawn actions2", lambda: os.posix_spawn("/bin/true", ["x"], {}, file_actions=[(os.POSIX_SPAWN_CLOSE,)]))
attempt("spawn actions3", lambda: os.posix_spawn("/bin/true", ["x"], {}, file_actions=3))
attempt("spawn sched", lambda: os.posix_spawn("/bin/true", ["x"], {}, scheduler=(0, None)))
attempt("spawn sigmask", lambda: os.posix_spawn("/bin/true", ["x"], {}, setsigmask=[0]))

# ---------------------------------------------------------------- ids, configuration
print(all(isinstance(g, int) for g in os.getgroups()), os.getgrouplist("root", 0)[:3])
print(os.NGROUPS_MAX, os.F_LOCK, os.F_TLOCK, os.F_ULOCK, os.F_TEST, os.ctermid())
print(os.confstr("CS_PATH"), os.sysconf("SC_PAGESIZE"), os.sysconf("SC_NPROCESSORS_ONLN") == os.cpu_count())
attempt("sysconf name", lambda: os.sysconf("SC_BOGUS"))
attempt("sysconf type", lambda: os.sysconf(1.5))
attempt("confstr 9999", lambda: os.confstr(9999))
attempt("getgrouplist bytes", lambda: os.getgrouplist(b"root", 0))
attempt("setreuid", lambda: os.setreuid(-1, -1))
attempt("seteuid", lambda: os.seteuid(os.geteuid()))
attempt("readv read-only", lambda: os.readv(0, [b"x"]))
os.sched_yield()
print(os.sched_get_priority_min(os.SCHED_OTHER) <= os.sched_get_priority_max(os.SCHED_OTHER))
r, w = os.pipe()
print(os.writev(w, [b"ab", bytearray(b"cd"), memoryview(b"ef")]))
a, b, c = bytearray(3), bytearray(2), bytearray(4)
print(os.readv(r, [a, b, c]), a, b, c)
os.close(r)
os.close(w)
with tempfile.TemporaryFile() as f:
    print(os.pwritev(f.fileno(), [b"hello", b" ", b"world"], 2))
    x, y = bytearray(4), bytearray(10)
    print(os.preadv(f.fileno(), [x, y], 0), x, y)
    os.lockf(f.fileno(), os.F_LOCK, 0)
    os.lockf(f.fileno(), os.F_ULOCK, 0)
print("readv" in dir(os), "supports_fd" in dir(os), "PathLike" in dir(os))

# ---------------------------------------------------------------- unreadable directories, realpath
locked = os.path.join(d, "locked")
os.mkdir(locked)
os.chmod(locked, 0)
attempt("listdir locked", lambda: os.listdir(locked))
attempt("scandir locked", lambda: list(os.scandir(locked)))
errors = []
print(list(os.walk(locked, onerror=errors.append)), [type(e).__name__ for e in errors])
os.chmod(locked, 0o700)
os.symlink("locked", os.path.join(d, "ln"))
os.symlink("loop2", os.path.join(d, "loop1"))
os.symlink("loop1", os.path.join(d, "loop2"))
print(os.path.realpath(os.path.join(d, "ln")) == locked, os.path.realpath(d + "/ln/../b.txt") == d + "/b.txt")
print(os.path.realpath(os.path.join(d, "loop1")) == os.path.join(d, "loop1"))
attempt("realpath loop", lambda: os.path.realpath(os.path.join(d, "loop1"), strict=True))
attempt("realpath missing", lambda: os.path.realpath(os.path.join(d, "missing"), strict=True))
print(os.path.realpath(os.path.join(d, "missing"), strict=os.path.ALLOW_MISSING) == os.path.join(d, "missing"))
attempt("realpath all but last", lambda: os.path.realpath(os.path.join(d, "missing/x"), strict=os.path.ALL_BUT_LAST))
print(os.path.realpath(b"/tmp"), os.path.realpath("/tmp/../tmp/./"), os.path.ALLOW_MISSING, os.path.ALL_BUT_LAST)
os.symlink("missing", os.path.join(d, "broken"))
print(os.path.islink(os.path.join(d, "ln")), os.path.islink(locked), os.path.islink(os.path.join(d, "nothing")))
print(os.path.exists(os.path.join(d, "broken")), os.path.lexists(os.path.join(d, "broken")))
print(os.path.ismount("/"), os.path.ismount(d), os.path.ismount(os.path.join(d, "ln")), os.path.ismount("/dev"))

# Device numbers (Darwin's int32 dev_t), environment and argument checks.
for args in [(-2,), (-1,), (2**32,), (0x12345678,)]:
    attempt(f"major{args}", lambda: (os.major(*args), os.minor(*args)))
for args in [(256, 0), (-1, -1), (255, 2**24 - 1), (1, 2), (-2, 0), (0, 2**32)]:
    attempt(f"makedev{args}", lambda: os.makedev(*args))
print(os.NODEV)
for args in [("F\0V", "c"), ("F", "o\0V"), ("F=O", "l"), (b"F\0V", b"c"), ("", "x"), (1, "x")]:
    attempt(f"putenv{args!r}", lambda: os.putenv(*args))
for name in ["F\0V", "F=O", ""]:
    attempt(f"unsetenv({name!r})", lambda: os.unsetenv(name))
os.putenv("LOUP_PYTHON_PUTENV", "1")
print("LOUP_PYTHON_PUTENV" in os.environ)
attempt("register_at_fork()", lambda: os.register_at_fork())
attempt("register_at_fork(None)", lambda: os.register_at_fork(before=None, after_in_parent=lambda: 3))
for fn in [os.stat, os.chmod, os.listdir]:
    attempt(fn.__name__ + "(1.5)", lambda: fn(1.5) if fn is not os.chmod else fn(1.5, 0o600))
attempt("stat NUL", lambda: os.stat(b"a\0b"))
attempt("mkdir NUL", lambda: os.mkdir("a\0b"))
attempt("rmdir NUL", lambda: os.rmdir(b"a\0b"))
attempt("unlink bytes", lambda: os.unlink(os.fsencode(os.path.join(d, "missing"))))
os.mkdir(os.path.join(d, "m700"), 0o700)
print(oct(stat.S_IMODE(os.stat(os.path.join(d, "m700")).st_mode)))
os.rmdir(os.fsencode(os.path.join(d, "m700")))
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    attempt("stat dir_fd=False", lambda: os.stat("nonexisting", dir_fd=False))
print([(w.category.__name__, str(w.message)) for w in caught])


class Spawner:
    # A C function in CPython: it does not bind as a method.
    spawn = os.posix_spawn


print(os.posix_spawn, Spawner.spawn is os.posix_spawn)

shutil.rmtree(d)
os.close(dfd)
print(os.path.exists(d))
