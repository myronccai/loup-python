"""
    Operating system interfaces, following CPython's os module for the
    parts loup-python can provide (POSIX only; no process control).

    It is loup-python's own, smaller than CPython's os.py, which takes
    about 60 ms to import natively. What it does not define itself (stat,
    the file descriptor calls, the O_* and SEEK_* constants, ...) it takes
    from posix on first use, through the module's __getattr__, so that
    `import os` does not load posix (about 14 ms).
"""

import _os
import sys
import posixpath as path

__all__ = ["name", "sep", "altsep", "curdir", "pardir", "extsep", "pathsep", "linesep",
           "defpath", "devnull", "environ", "getenv", "getcwd", "listdir", "mkdir",
           "makedirs", "remove", "unlink", "rmdir", "removedirs", "rename", "replace",
           "walk", "fspath", "PathLike", "path", "system", "cpu_count", "getpid",
           "strerror", "sep", "scandir", "DirEntry"]

name = "posix"
sep = path.sep
altsep = path.altsep
curdir = path.curdir
pardir = path.pardir
extsep = path.extsep
pathsep = path.pathsep
defpath = path.defpath
devnull = path.devnull
linesep = "\n"
error = OSError
sys.modules["os.path"] = path


def _make_path_like() -> type:
    """
        CPython's os.PathLike, an ABC whose structural check finds
        __fspath__. It is made on first use of os.PathLike (through the
        module __getattr__), so importing os does not import abc.

        :returns: The class.
    """
    import abc
    from types import GenericAlias

    class PathLike(abc.ABC):

        """Abstract base class for implementing the file system path protocol."""

        __slots__ = ()

        @abc.abstractmethod
        def __fspath__(self):
            """Return the file system path representation of the object."""
            raise NotImplementedError

        @classmethod
        def __subclasshook__(cls, subclass):
            if cls is PathLike:
                for klass in subclass.__mro__:
                    if "__fspath__" in klass.__dict__:
                        if klass.__dict__["__fspath__"] is None:
                            return NotImplemented
                        return True
                return NotImplemented
            return NotImplemented

        __class_getitem__ = classmethod(GenericAlias)

    PathLike.__module__ = "os"
    PathLike.__qualname__ = "PathLike"
    return PathLike


def fspath(path_obj: object) -> str:
    """
        The str form of a path-like object.

        :param path_obj: A str or an object with __fspath__.

        :returns: The path.
        :raises: TypeError
    """
    result = path._fspath(path=path_obj)
    return result


class _Environ:
    """
        Mapping view of environment variables. Lookups read the real
        environment; assignments are kept in this process only (the C
        library's environment is not changed), and programs this one starts
        get the environment as this mapping shows it (_child_environ).
    """

    def __init__(self):
        self._overlay = {}
        self._deleted = set()
        self._base = None

    def _snapshot(self) -> dict:
        """
            The environment the process started with, read on first use.
        """
        if self._base is None:
            base = {}
            for key, value in _os.environ():
                base[key.decode("utf-8", "replace")] = value.decode("utf-8", "replace")
            self._base = base
        result = self._base
        return result

    def __getitem__(self, key: str) -> str:
        value = self.get(key)
        if value is None:
            raise KeyError(key)
        return value

    def get(self, key: str, default: object = None) -> object:
        if key in self._deleted:
            return default
        if key in self._overlay:
            result = self._overlay[key]
            return result
        value = _os.getenv(key)
        if value is None:
            return default
        return value

    def __setitem__(self, key: str, value: str) -> None:
        if not isinstance(key, str):
            raise TypeError("str expected, not " + type(key).__name__)
        if not isinstance(value, str):
            raise TypeError("str expected, not " + type(value).__name__)
        self._overlay[key] = value
        self._deleted.discard(key)
        return

    def __delitem__(self, key: str) -> None:
        if self.get(key) is None:
            raise KeyError(key)
        self._overlay.pop(key, None)
        self._deleted.add(key)
        return

    def __contains__(self, key: object) -> bool:
        result = isinstance(key, str) and self.get(key) is not None
        return result

    def setdefault(self, key: str, value: str) -> str:
        if key not in self:
            self[key] = value
        result = self[key]
        return result

    def pop(self, key: str, *default: object) -> object:
        value = self.get(key)
        if value is None:
            if len(default) > 0:
                return default[0]
            raise KeyError(key)
        del self[key]
        return value

    def popitem(self) -> tuple:
        names = self.keys()
        if len(names) == 0:
            raise KeyError("popitem(): dictionary is empty")
        key = names[-1]
        value = self.pop(key)
        result = (key, value)
        return result

    def keys(self) -> list:
        names = [key for key in self._snapshot() if key not in self._deleted and key not in self._overlay]
        names.extend(self._overlay)
        return names

    def __iter__(self):
        for key in self.keys():
            yield key

    def __len__(self) -> int:
        result = len(self.keys())
        return result

    def values(self) -> list:
        result = [self[key] for key in self.keys()]
        return result

    def items(self) -> list:
        result = [(key, self[key]) for key in self.keys()]
        return result

    def update(self, other: object = (), /, **kwds: object) -> None:
        pairs = other.items() if hasattr(other, "keys") else other
        for key, value in pairs:
            self[key] = value
        for key, value in kwds.items():
            self[key] = value
        return

    def clear(self) -> None:
        for key in self.keys():
            del self[key]
        return

    def copy(self) -> dict:
        result = dict(self.items())
        return result

    def __eq__(self, other: object) -> bool:
        if isinstance(other, (dict, _Environ)):
            result = dict(self.items()) == dict(other.items())
            return result
        return NotImplemented

    def __or__(self, other: object) -> dict:
        if not isinstance(other, (dict, _Environ)):
            return NotImplemented
        result = self.copy()
        result.update(other)
        return result

    def __ror__(self, other: object) -> dict:
        if not isinstance(other, (dict, _Environ)):
            return NotImplemented
        result = dict(other)
        result.update(self.items())
        return result

    def __ior__(self, other: object) -> "_Environ":
        self.update(other)
        return self

    def __repr__(self) -> str:
        parts = ", ".join(f"{key!r}: {value!r}" for key, value in self.items())
        text = f"environ({{{parts}}})"
        return text


environ = _Environ()


def getenv(key: str, default: object = None) -> object:
    """
        The value of an environment variable, or default.
    """
    result = environ.get(key, default)
    return result


def putenv(key: str, value: str) -> None:
    environ[key] = value
    return


def unsetenv(key: str) -> None:
    environ.pop(key, None)
    return


def getcwd() -> str:
    """
        The current working directory.
    """
    result = _os.getcwd()
    return result


def listdir(path_name: object = ".") -> list:
    """
        Names of the entries in a directory, sorted.

        :raises: FileNotFoundError
    """
    names = _os.listdir(fspath(path_obj=path_name))
    result = sorted(names)
    return result


def mkdir(path_name: object, mode: int = 0o777, *, dir_fd: object = None) -> None:
    """
        Creates a directory.

        :raises: FileExistsError
    """
    _os.mkdir(fspath(path_obj=path_name))
    return


def makedirs(name: object, mode: int = 0o777, exist_ok: bool = False) -> None:
    """
        Creates a directory and any missing parents.

        :raises: FileExistsError
    """
    name = fspath(path_obj=name)
    head, tail = path.split(name)
    if tail == "":
        head, tail = path.split(head)
    if head != "" and tail != "" and not path.exists(head):
        makedirs(name=head, exist_ok=True)
    if path.isdir(name):
        if not exist_ok:
            raise FileExistsError(17, "File exists", name)
        return
    mkdir(path_name=name)
    return


def remove(path_name: object, *, dir_fd: object = None) -> None:
    """
        Deletes a file.

        :raises: FileNotFoundError
    """
    _os.remove(fspath(path_obj=path_name))
    return


unlink = remove


def rmdir(path_name: object, *, dir_fd: object = None) -> None:
    """
        Deletes an empty directory.

        :raises: FileNotFoundError, OSError
    """
    _os.rmdir(fspath(path_obj=path_name))
    return


def removedirs(name: object) -> None:
    """
        Deletes a directory and then its empty parents.
    """
    name = fspath(path_obj=name)
    rmdir(path_name=name)
    head, tail = path.split(name)
    if tail == "":
        head, tail = path.split(head)
    while head != "" and tail != "":
        try:
            rmdir(path_name=head)
        except OSError:
            break
        head, tail = path.split(head)
    return


def rename(src: object, dst: object) -> None:
    """
        Renames a file or directory.

        :raises: FileNotFoundError
    """
    _os.rename(fspath(path_obj=src), fspath(path_obj=dst))
    return


replace = rename


def walk(top: object, topdown: bool = True, onerror: object = None, followlinks: bool = False):
    """
        Yields (dirpath, dirnames, filenames) for each directory in a tree.
    """
    top = fspath(path_obj=top)
    try:
        names = listdir(path_name=top)
    except OSError as err:
        if onerror is not None:
            onerror(err)
        return
    dirs = []
    nondirs = []
    for entry in names:
        if path.isdir(path.join(top, entry)):
            dirs.append(entry)
        else:
            nondirs.append(entry)
    if topdown:
        yield top, dirs, nondirs
        for entry in dirs:
            yield from walk(path.join(top, entry), topdown, onerror, followlinks)
    else:
        for entry in dirs:
            yield from walk(path.join(top, entry), topdown, onerror, followlinks)
        yield top, dirs, nondirs


class DirEntry:
    """
        An entry produced by scandir().
    """

    def __init__(self, directory: str, entry_name: str):
        self.name = entry_name
        self.path = path.join(directory, entry_name)

    def is_dir(self, *, follow_symlinks: bool = True) -> bool:
        result = path.isdir(self.path)
        return result

    def is_file(self, *, follow_symlinks: bool = True) -> bool:
        result = path.isfile(self.path)
        return result

    def is_symlink(self) -> bool:
        return False

    def __fspath__(self) -> str:
        return self.path

    def __repr__(self) -> str:
        text = f"<DirEntry {self.name!r}>"
        return text


class _ScandirIterator:
    def __init__(self, entries: list):
        self._entries = entries

    def __iter__(self) -> object:
        result = iter(self._entries)
        return result

    def __enter__(self) -> "_ScandirIterator":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def close(self) -> None:
        return


def scandir(path_name: object = ".") -> _ScandirIterator:
    """
        Iterator of DirEntry objects for a directory.
    """
    directory = fspath(path_obj=path_name)
    entries = [DirEntry(directory=directory, entry_name=n) for n in listdir(path_name=directory)]
    result = _ScandirIterator(entries=entries)
    return result


def system(command: str) -> int:
    """
        Runs a shell command and returns its exit status, as wait() reports
        it.
    """
    import posix
    result = posix.system(command)
    return result


def cpu_count() -> object:
    """
        The number of CPUs, or None if it is not known (under `loup run`).
    """
    count = _os.cpu_count()
    if count <= 0:
        return None
    return count


def process_cpu_count() -> object:
    """
        The number of CPUs this process may use (all of them on Darwin), or
        None.
    """
    result = cpu_count()
    return result


def getpid() -> int:
    """
        The process id (0 under `loup run`).
    """
    ids = _os.ids()
    result = ids[0]
    return result


def strerror(code: int) -> str:
    """
        Message for an errno value.
    """
    import posix
    result = posix.strerror(code)
    return result


supports_bytes_environ = True


def _child_environ() -> list:
    """
        The environment a program this one starts gets when none is given:
        os.environ as the program sees it, with what posix.putenv() and
        posix.unsetenv() changed.

        :returns: The b"NAME=value" entries.
    """
    import posix
    entries = {}
    for key, value in environ.items():
        entries[key.encode("utf-8")] = value.encode("utf-8")
    for key in posix._unset:
        entries.pop(key, None)
    entries.update(posix._set)
    result = [key + b"=" + value for key, value in entries.items()]
    return result


# The posix functions the exec*, spawn* and popen code below calls by name
# (a module's __getattr__ does not serve its own global names).
def execv(path: object, argv: object, /) -> None:
    import posix
    posix.execv(path, argv)
    return


def execve(path: object, argv: object, env: object) -> None:
    import posix
    posix.execve(path, argv, env)
    return


def fork() -> int:
    import posix
    result = posix.fork()
    return result


def waitpid(pid: int, options: int, /) -> tuple:
    import posix
    result = posix.waitpid(pid, options)
    return result


def WIFSTOPPED(status: int) -> bool:
    import posix
    result = posix.WIFSTOPPED(status)
    return result


def waitstatus_to_exitcode(status: int) -> int:
    import posix
    result = posix.waitstatus_to_exitcode(status)
    return result


def _exit(status: int) -> None:
    import posix
    posix._exit(status)
    return


def _get_exports_list(module: object) -> list:
    try:
        return list(module.__all__)
    except AttributeError:
        return [n for n in dir(module) if n[0] != '_']


# fsencode() and fsdecode(), from CPython's os.py. loup-python's file system
# encoding is UTF-8 with the strict error handler (there is no
# surrogateescape).
def fsencode(filename: object) -> bytes:
    """Encode filename (an os.PathLike, bytes, or str) to the filesystem
    encoding with 'surrogateescape' error handler, return bytes unchanged.
    On Windows, use 'strict' error handler if the file system encoding is
    'mbcs' (which is the default encoding).
    """
    filename = fspath(filename)
    if isinstance(filename, str):
        return filename.encode(sys.getfilesystemencoding(), "strict")
    else:
        return filename


def fsdecode(filename: object) -> str:
    """Decode filename (an os.PathLike, bytes, or str) from the filesystem
    encoding with 'surrogateescape' error handler, return str unchanged. On
    Windows, use 'strict' error handler if the file system encoding is
    'mbcs' (which is the default encoding).
    """
    filename = fspath(filename)
    if isinstance(filename, bytes):
        return filename.decode(sys.getfilesystemencoding(), "strict")
    else:
        return filename


# The exec*, spawn*, popen and fdopen functions below are CPython's
# (Lib/os.py), over posix's execv, execve, fork and waitpid.

def execl(file, *args):
    """execl(file, *args)

    Execute the executable file with argument list args, replacing the
    current process. """
    execv(file, args)

def execle(file, *args):
    """execle(file, *args, env)

    Execute the executable file with argument list args and
    environment env, replacing the current process. """
    env = args[-1]
    execve(file, args[:-1], env)

def execlp(file, *args):
    """execlp(file, *args)

    Execute the executable file (which is searched for along $PATH)
    with argument list args, replacing the current process. """
    execvp(file, args)

def execlpe(file, *args):
    """execlpe(file, *args, env)

    Execute the executable file (which is searched for along $PATH)
    with argument list args and environment env, replacing the current
    process. """
    env = args[-1]
    execvpe(file, args[:-1], env)

def execvp(file, args):
    """execvp(file, args)

    Execute the executable file (which is searched for along $PATH)
    with argument list args, replacing the current process.
    args may be a list or tuple of strings. """
    _execvpe(file, args)

def execvpe(file, args, env):
    """execvpe(file, args, env)

    Execute the executable file (which is searched for along $PATH)
    with argument list args and environment env, replacing the
    current process.
    args may be a list or tuple of strings. """
    _execvpe(file, args, env)

__all__.extend(["execl","execle","execlp","execlpe","execvp","execvpe"])

def _execvpe(file, args, env=None):
    if env is not None:
        exec_func = execve
        argrest = (args, env)
    else:
        exec_func = execv
        argrest = (args,)
        env = environ

    if path.dirname(file):
        exec_func(file, *argrest)
        return
    saved_exc = None
    path_list = get_exec_path(env)
    if name != 'nt':
        file = fsencode(file)
        path_list = map(fsencode, path_list)
    for dir in path_list:
        fullname = path.join(dir, file)
        try:
            exec_func(fullname, *argrest)
        except (FileNotFoundError, NotADirectoryError) as e:
            last_exc = e
        except OSError as e:
            last_exc = e
            if saved_exc is None:
                saved_exc = e
    if saved_exc is not None:
        raise saved_exc
    raise last_exc


def get_exec_path(env=None):
    """Returns the sequence of directories that will be searched for the
    named executable (similar to a shell) when launching a process.

    *env* must be an environment variable dict or None.  If *env* is None,
    os.environ will be used.
    """
    if env is None:
        env = environ

    try:
        path_list = env.get('PATH')
    except TypeError:
        path_list = None

    if supports_bytes_environ:
        try:
            path_listb = env[b'PATH']
        except (KeyError, TypeError):
            pass
        else:
            if path_list is not None:
                raise ValueError(
                    "env cannot contain 'PATH' and b'PATH' keys")
            path_list = path_listb

        if path_list is not None and isinstance(path_list, bytes):
            path_list = fsdecode(path_list)

    if path_list is None:
        path_list = defpath
    return path_list.split(pathsep)


P_WAIT = 0
P_NOWAIT = P_NOWAITO = 1

__all__.extend(["P_WAIT", "P_NOWAIT", "P_NOWAITO"])

def _spawnvef(mode, file, args, env, func):
    # Internal helper; func is the exec*() function to use
    if not isinstance(args, (tuple, list)):
        raise TypeError('argv must be a tuple or a list')
    if not args or not args[0]:
        raise ValueError('argv first element cannot be empty')
    pid = fork()
    if not pid:
        # Child
        try:
            if env is None:
                func(file, args)
            else:
                func(file, args, env)
        except:
            _exit(127)
    else:
        # Parent
        if mode == P_NOWAIT:
            return pid # Caller is responsible for waiting!
        while 1:
            wpid, sts = waitpid(pid, 0)
            if WIFSTOPPED(sts):
                continue

            return waitstatus_to_exitcode(sts)

def spawnv(mode, file, args):
    """spawnv(mode, file, args) -> integer

Execute file with arguments from args in a subprocess.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    return _spawnvef(mode, file, args, None, execv)

def spawnve(mode, file, args, env):
    """spawnve(mode, file, args, env) -> integer

Execute file with arguments from args in a subprocess with the
specified environment.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    return _spawnvef(mode, file, args, env, execve)

def spawnvp(mode, file, args):
    """spawnvp(mode, file, args) -> integer

Execute file (which is looked for along $PATH) with arguments from
args in a subprocess.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    return _spawnvef(mode, file, args, None, execvp)

def spawnvpe(mode, file, args, env):
    """spawnvpe(mode, file, args, env) -> integer

Execute file (which is looked for along $PATH) with arguments from
args in a subprocess with the supplied environment.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    return _spawnvef(mode, file, args, env, execvpe)

def spawnl(mode, file, *args):
    """spawnl(mode, file, *args) -> integer

Execute file with arguments from args in a subprocess.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    return spawnv(mode, file, args)

def spawnle(mode, file, *args):
    """spawnle(mode, file, *args, env) -> integer

Execute file with arguments from args in a subprocess with the
supplied environment.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    env = args[-1]
    return spawnve(mode, file, args[:-1], env)

def spawnlp(mode, file, *args):
    """spawnlp(mode, file, *args) -> integer

Execute file (which is looked for along $PATH) with arguments from
args in a subprocess with the supplied environment.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    return spawnvp(mode, file, args)

def spawnlpe(mode, file, *args):
    """spawnlpe(mode, file, *args, env) -> integer

Execute file (which is looked for along $PATH) with arguments from
args in a subprocess with the supplied environment.
If mode == P_NOWAIT return the pid of the process.
If mode == P_WAIT return the process's exit code if it exits normally;
otherwise return -SIG, where SIG is the signal that killed it. """
    env = args[-1]
    return spawnvpe(mode, file, args[:-1], env)

__all__.extend(["spawnv", "spawnve", "spawnvp", "spawnvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe"])


def popen(cmd, mode="r", buffering=-1):
    if not isinstance(cmd, str):
        raise TypeError("invalid cmd type (%s, expected string)" % type(cmd))
    if mode not in ("r", "w"):
        raise ValueError("invalid mode %r" % mode)
    if buffering == 0 or buffering is None:
        raise ValueError("popen() does not support unbuffered streams")
    import subprocess
    if mode == "r":
        proc = subprocess.Popen(cmd,
                                shell=True, text=True,
                                stdout=subprocess.PIPE,
                                bufsize=buffering)
        return _wrap_close(proc.stdout, proc)
    else:
        proc = subprocess.Popen(cmd,
                                shell=True, text=True,
                                stdin=subprocess.PIPE,
                                bufsize=buffering)
        return _wrap_close(proc.stdin, proc)

# Helper for popen() -- a proxy for a file whose close waits for the process
class _wrap_close:
    def __init__(self, stream, proc):
        self._stream = stream
        self._proc = proc
    def close(self):
        self._stream.close()
        returncode = self._proc.wait()
        if returncode == 0:
            return None
        if name == 'nt':
            return returncode
        else:
            return returncode << 8  # Shift left to match old behavior
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.close()
    def __getattr__(self, name):
        return getattr(self._stream, name)
    def __iter__(self):
        return iter(self._stream)

__all__.append("popen")

# Supply os.fdopen()
def fdopen(fd, mode="r", buffering=-1, encoding=None, *args, **kwargs):
    if not isinstance(fd, int):
        raise TypeError("invalid fd type (%s, expected integer)" % type(fd))
    import io
    if "b" not in mode:
        encoding = io.text_encoding(encoding)
    return io.open(fd, mode, buffering, encoding, *args, **kwargs)


__all__.extend(["fsencode", "fsdecode", "get_exec_path", "fdopen"])


# The capability sets of CPython's os.py, built from posix._have_functions
# by the same rules: (set name, [(HAVE_* name, function name), ...]).
_SUPPORTS = {
    "supports_dir_fd": [("HAVE_FACCESSAT", "access"), ("HAVE_FCHMODAT", "chmod"), ("HAVE_FCHOWNAT", "chown"),
                        ("HAVE_FSTATAT", "stat"), ("HAVE_FUTIMESAT", "utime"), ("HAVE_LINKAT", "link"),
                        ("HAVE_MKDIRAT", "mkdir"), ("HAVE_MKFIFOAT", "mkfifo"), ("HAVE_MKNODAT", "mknod"),
                        ("HAVE_OPENAT", "open"), ("HAVE_READLINKAT", "readlink"), ("HAVE_RENAMEAT", "rename"),
                        ("HAVE_SYMLINKAT", "symlink"), ("HAVE_UNLINKAT", "unlink"), ("HAVE_UNLINKAT", "rmdir"),
                        ("HAVE_UTIMENSAT", "utime")],
    "supports_effective_ids": [("HAVE_FACCESSAT", "access")],
    "supports_fd": [("HAVE_FCHDIR", "chdir"), ("HAVE_FCHMOD", "chmod"), ("HAVE_FCHOWN", "chown"),
                    ("HAVE_FDOPENDIR", "listdir"), ("HAVE_FDOPENDIR", "scandir"), ("HAVE_FEXECVE", "execve"),
                    ("HAVE_FTRUNCATE", "truncate"), ("HAVE_FUTIMENS", "utime"), ("HAVE_FUTIMES", "utime"),
                    ("HAVE_FPATHCONF", "pathconf"), ("HAVE_FSTATVFS", "statvfs")],
    "supports_follow_symlinks": [("HAVE_FACCESSAT", "access"), ("HAVE_FCHOWNAT", "chown"),
                                 ("HAVE_FSTATAT", "stat"), ("HAVE_LCHFLAGS", "chflags"),
                                 ("HAVE_LCHMOD", "chmod"), ("HAVE_LCHOWN", "chown"),
                                 ("HAVE_LINKAT", "link"), ("HAVE_LUTIMES", "utime"),
                                 ("HAVE_LSTAT", "stat"), ("HAVE_UTIMENSAT", "utime")],
}


def _make_supports(name: str) -> set:
    """
        One of os.supports_dir_fd, supports_fd, supports_follow_symlinks and
        supports_effective_ids: the os functions that take that option.

        :param name: The set's name.

        :returns: The set.
    """
    import posix
    have = set(posix._have_functions)
    module = sys.modules[__name__]
    result = set()
    for flag, function_name in _SUPPORTS[name]:
        if flag in have and hasattr(module, function_name):
            result.add(getattr(module, function_name))
    if name == "supports_fd":
        # fstat always works.
        result.add(module.stat)
    return result


def __getattr__(name: str) -> object:
    """
        A public name of posix that os does not define itself, loaded on
        first use (see the module's notes).

        :param name: The attribute.

        :returns: Its value.
        :raises: AttributeError
    """
    msg = f"module 'os' has no attribute '{name}'"
    if name == "PathLike":
        value = _make_path_like()
        globals()[name] = value
        return value
    if name in _SUPPORTS:
        value = _make_supports(name=name)
        globals()[name] = value
        return value
    if name.startswith("_"):
        raise AttributeError(msg)
    import posix
    try:
        value = getattr(posix, name)
    except AttributeError:
        raise AttributeError(msg) from None
    globals()[name] = value
    return value
