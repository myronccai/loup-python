# lanes: native
# pwd and grp, termios on a pseudo-terminal with tty and pty, mmap, syslog
# and readline's history (results compared structurally: no user names,
# ids, descriptors or paths are printed).
import grp
import mmap
import os
import pty
import pwd
import readline
import syslog
import tempfile
import termios
import tty


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


# ---------------------------------------------------------------- pwd, grp
root = pwd.getpwnam("root")
print(root.pw_uid, root.pw_gid, root.pw_dir, root.pw_shell, root[0], len(root), type(root).__name__)
print(pwd.getpwuid(0) == root, root == tuple(root), root.n_fields, root.n_sequence_fields, root.n_unnamed_fields)
print(repr(root).startswith("pwd.struct_passwd(pw_name='root', pw_passwd="))
me = pwd.getpwuid(os.getuid())
print(me.pw_uid == os.getuid(), me.pw_gid == os.getgid(), os.path.expanduser("~" + me.pw_name) == me.pw_dir)
everyone = pwd.getpwall()
print(type(everyone).__name__, any(e.pw_name == "root" for e in everyone), all(len(e) == 7 for e in everyone))
attempt("getpwnam missing", lambda: pwd.getpwnam("no-such-user-for-loup"))
attempt("getpwnam bytes", lambda: pwd.getpwnam(b"root"))
attempt("getpwnam null", lambda: pwd.getpwnam("ro\0ot"))
attempt("getpwuid missing", lambda: pwd.getpwuid(2**31 - 7))
attempt("getpwuid -1", lambda: pwd.getpwuid(-1))
attempt("getpwuid huge", lambda: pwd.getpwuid(2**70))
attempt("getpwuid str", lambda: pwd.getpwuid("0"))
attempt("struct_passwd", lambda: pwd.struct_passwd((1, 2)))
print(pwd.struct_passwd(("a", "b", 1, 2, "c", "d", "e")))

wheel = grp.getgrgid(0)
print(wheel.gr_gid, type(wheel.gr_mem).__name__, grp.getgrnam(wheel.gr_name) == wheel, len(wheel))
print(repr(wheel).startswith("grp.struct_group(gr_name="))
print(any(g.gr_gid == 0 for g in grp.getgrall()), grp.getgrgid(os.getgid()).gr_gid == os.getgid())
attempt("getgrnam missing", lambda: grp.getgrnam("no-such-group-for-loup"))
attempt("getgrgid missing", lambda: grp.getgrgid(2**31 - 7))
attempt("getgrgid str", lambda: grp.getgrgid("0"))
attempt("getgrgid huge", lambda: grp.getgrgid(2**40))
attempt("getgrnam int", lambda: grp.getgrnam(0))

# ---------------------------------------------------------------- termios
master, slave = os.openpty()
print(os.isatty(slave), os.ttyname(slave).startswith("/dev/ttys"), os.get_inheritable(master))
attrs = termios.tcgetattr(slave)
print(len(attrs), len(attrs[6]), attrs[6][termios.VINTR], bool(attrs[3] & termios.ICANON))
quiet = attrs[:6] + [list(attrs[6])]
quiet[3] &= ~termios.ECHO
termios.tcsetattr(slave, termios.TCSANOW, quiet)
print("echo off:", termios.tcgetattr(slave)[3] & termios.ECHO == 0)
tty.setraw(slave)
raw = termios.tcgetattr(slave)
print("raw:", bool(raw[3] & termios.ICANON), raw[6][termios.VMIN], raw[6][termios.VTIME])
termios.tcsetattr(slave, termios.TCSAFLUSH, attrs)
print("restored:", termios.tcgetattr(slave) == attrs)
termios.tcsetwinsize(slave, (24, 80))
print(termios.tcgetwinsize(slave), os.get_terminal_size(slave))
termios.tcdrain(slave)
termios.tcflush(slave, termios.TCIOFLUSH)
termios.tcflow(slave, termios.TCOON)
os.write(master, b"typed\n")
print(os.read(slave, 100))
r, w = os.pipe()
attempt("tcgetattr pipe", lambda: termios.tcgetattr(r))
attempt("tcgetattr -1", lambda: termios.tcgetattr(-1))
attempt("tcgetattr str", lambda: termios.tcgetattr("x"))
attempt("tcsetattr list", lambda: termios.tcsetattr(slave, termios.TCSANOW, attrs[:3]))
attempt("tcsetattr cc", lambda: termios.tcsetattr(slave, termios.TCSANOW, attrs[:6] + [[b"x"]]))
attempt("tcsetattr item", lambda: termios.tcsetattr(slave, termios.TCSANOW, attrs[:6] + [[1.5] * termios.NCCS]))
attempt("tcsetwinsize", lambda: termios.tcsetwinsize(slave, (1,)))
attempt("tcsetwinsize range", lambda: termios.tcsetwinsize(slave, (70000, 1)))
print(termios.error.__module__, issubclass(termios.error, Exception), termios.NCCS, termios.B38400)
for fd in (r, w, master, slave):
    os.close(fd)

# pty.fork: the child's terminal is the pseudo-terminal.
pid, fd = pty.fork()
if pid == 0:
    os.write(1, b"child: " + str(os.isatty(0) and os.isatty(1)).encode() + b"\n")
    os._exit(7)
out = b""
while True:
    try:
        chunk = os.read(fd, 1024)
    except OSError:
        break
    if not chunk:
        break
    out += chunk
print(out.replace(b"\r", b""), os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
os.close(fd)

# ---------------------------------------------------------------- mmap
m = mmap.mmap(-1, 16)
print(repr(m), len(m), m[0], m[:4])
print(m.write(b"hello\nworld"), m.tell(), m.seek(0), m.readline(), m.read(5), m.read_byte())
m[0] = ord("H")
m[1:3] = b"EL"
print(m[:6], m[::4], m[-1], m.find(b"o"), m.find(b"o", 5), m.rfind(b"o"), m.find(b"zz", 0))
m.move(0, 6, 5)
print(bytes(m)[:11], b"w" in m, list(m)[:3])
m.seek(0, 2)
attempt("read_byte at end", m.read_byte)
attempt("write past end", lambda: m.write(b"x"))
attempt("seek", lambda: m.seek(17))
attempt("item", lambda: m[16])
attempt("item value", lambda: m.__setitem__(0, 256))
attempt("slice size", lambda: m.__setitem__(slice(0, 2), b"abc"))
attempt("move", lambda: m.move(10, 0, 10))
attempt("str", lambda: m.write("text"))
attempt("pickle", lambda: __import__("pickle").dumps(m))
attempt("resize", lambda: m.resize(32))
m.flush()
m.madvise(mmap.MADV_NORMAL)
m.close()
print(m.closed, repr(m))
attempt("closed", lambda: m[0])
with mmap.mmap(-1, 4, access=mmap.ACCESS_READ) as ro:
    attempt("readonly", lambda: ro.write(b"x"))
attempt("access and prot", lambda: mmap.mmap(-1, 4, access=mmap.ACCESS_READ, prot=mmap.PROT_READ))
attempt("negative", lambda: mmap.mmap(-1, -1))
with tempfile.TemporaryFile() as f:
    f.write(b"0123456789")
    f.flush()
    fm = mmap.mmap(f.fileno(), 0)
    print(len(fm), fm[:], fm.size())
    fm[0:2] = b"AB"
    fm.flush()
    f.seek(0)
    print(f.read(4))
    fm.close()
    copy = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY)
    copy[0] = ord("z")
    f.seek(0)
    print(copy[:3], f.read(3))
    copy.close()
    attempt("too long", lambda: mmap.mmap(f.fileno(), 20))
    attempt("offset", lambda: mmap.mmap(f.fileno(), 0, offset=20))
    f.truncate(0)
    attempt("empty", lambda: mmap.mmap(f.fileno(), 0))
print(mmap.PAGESIZE == mmap.ALLOCATIONGRANULARITY, mmap.MAP_SHARED, mmap.MAP_PRIVATE, mmap.ACCESS_COPY)

# ---------------------------------------------------------------- syslog
print(syslog.LOG_MASK(syslog.LOG_ERR), syslog.LOG_UPTO(syslog.LOG_WARNING), syslog.LOG_USER, syslog.LOG_LOCAL0)
syslog.openlog("loup-python-test", syslog.LOG_PID, syslog.LOG_USER)
old = syslog.setlogmask(syslog.LOG_UPTO(syslog.LOG_EMERG))
syslog.syslog(syslog.LOG_DEBUG, "filtered out by the mask")
print(syslog.setlogmask(old) == syslog.LOG_UPTO(syslog.LOG_EMERG))
syslog.closelog()
attempt("syslog bytes", lambda: syslog.syslog(b"x"))
attempt("syslog args", lambda: syslog.syslog(1, 2, 3))
attempt("openlog bytes", lambda: syslog.openlog(b"x"))

# ---------------------------------------------------------------- readline
print(readline.backend, readline.get_current_history_length())
readline.add_history("first line")
readline.add_history("back\\slash")
print(readline.get_history_item(1), readline.get_history_item(2), readline.get_history_item(3))
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "history")
    readline.write_history_file(path)
    with open(path) as f:
        print(repr(f.read()))
    readline.clear_history()
    readline.read_history_file(path)
    print(readline.get_current_history_length(), readline.get_history_item(2))
    attempt("missing file", lambda: readline.read_history_file(os.path.join(d, "missing")))
readline.replace_history_item(0, "replaced")
readline.remove_history_item(1)
print(readline.get_history_item(1), readline.get_current_history_length())
attempt("remove", lambda: readline.remove_history_item(5))
attempt("add int", lambda: readline.add_history(1))
attempt("completer", lambda: readline.set_completer(1))
readline.set_completer_delims(" ")
print(repr(readline.get_completer_delims()), readline.get_completer())
