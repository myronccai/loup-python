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


class PathLike:
    """
        Base class for objects with __fspath__.
    """

    def __fspath__(self) -> str:
        raise NotImplementedError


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
        environment; assignments are kept in this process only and the
        variable list cannot be enumerated (only variables set here are
        iterated).
    """

    def __init__(self):
        self._overlay = {}
        self._deleted = set()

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
        if not isinstance(key, str) or not isinstance(value, str):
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

    def keys(self) -> list:
        result = list(self._overlay)
        return result

    def __iter__(self):
        for key in list(self._overlay):
            yield key

    def __len__(self) -> int:
        result = len(self._overlay)
        return result

    def items(self) -> list:
        result = list(self._overlay.items())
        return result

    def copy(self) -> dict:
        result = dict(self._overlay)
        return result

    def __repr__(self) -> str:
        text = f"environ({self._overlay!r})"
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
        Runs a shell command and returns its exit status.
    """
    result = _os.system(command)
    return result


def cpu_count() -> object:
    """
        The number of CPUs, or None if it is not known (under `loup run`).
    """
    count = _os.cpu_count()
    if count <= 0:
        return None
    return count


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


def __getattr__(name: str) -> object:
    """
        A public name of posix that os does not define itself, loaded on
        first use (see the module's notes).

        :param name: The attribute.

        :returns: Its value.
        :raises: AttributeError
    """
    msg = f"module 'os' has no attribute '{name}'"
    if name.startswith("_"):
        raise AttributeError(msg)
    import posix
    try:
        value = getattr(posix, name)
    except AttributeError:
        raise AttributeError(msg) from None
    globals()[name] = value
    return value
