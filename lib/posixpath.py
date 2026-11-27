"""
    Common operations on POSIX path names, following CPython 3.12's posixpath
    module (imported as os.path).
"""

import _os

__all__ = ["normcase", "isabs", "join", "splitdrive", "splitroot", "split", "splitext",
           "basename", "dirname", "commonprefix", "getsize", "exists", "lexists",
           "isdir", "isfile", "islink", "ismount", "expanduser", "expandvars",
           "normpath", "abspath", "realpath", "relpath", "commonpath", "sep",
           "curdir", "pardir", "extsep", "altsep", "pathsep", "defpath", "devnull"]

curdir = "."
pardir = ".."
extsep = "."
sep = "/"
pathsep = ":"
defpath = "/bin:/usr/bin"
altsep = None
devnull = "/dev/null"


def _fspath(path: object) -> str:
    """
        Converts a path-like object to str.

        :param path: A str or an object with __fspath__.

        :returns: The path string.
        :raises: TypeError
    """
    if isinstance(path, str):
        return path
    method = getattr(type(path), "__fspath__", None)
    if method is None:
        err_msg = f"expected str, bytes or os.PathLike object, not {type(path).__name__}"
        raise TypeError(err_msg)
    result = method(path)
    return result


def normcase(s: str) -> str:
    """
        Normalizes case (a no-op on POSIX).
    """
    result = _fspath(path=s)
    return result


def isabs(s: str) -> bool:
    """
        True for absolute paths.
    """
    path = _fspath(path=s)
    result = path.startswith("/")
    return result


def join(a: str, *p: str) -> str:
    """
        Joins path components, discarding everything before an absolute one.

        :param a: The first component.
        :param p: More components.

        :returns: The joined path.
    """
    path = _fspath(path=a)
    for b in p:
        b = _fspath(path=b)
        if b.startswith("/"):
            path = b
        elif path == "" or path.endswith("/"):
            path = path + b
        else:
            path = path + "/" + b
    return path


def split(p: str) -> tuple:
    """
        Splits a path into (head, tail) where tail is the last component.
    """
    p = _fspath(path=p)
    i = p.rfind("/") + 1
    head = p[:i]
    tail = p[i:]
    if head != "" and head != "/" * len(head):
        head = head.rstrip("/")
    result = (head, tail)
    return result


def splitext(p: str) -> tuple:
    """
        Splits a path into (root, ext); leading dots of the name do not count.
    """
    p = _fspath(path=p)
    sep_index = p.rfind("/")
    dot_index = p.rfind(".")
    if dot_index > sep_index:
        filename_index = sep_index + 1
        while filename_index < dot_index:
            if p[filename_index] != ".":
                result = (p[:dot_index], p[dot_index:])
                return result
            filename_index += 1
    result = (p, "")
    return result


def splitdrive(p: str) -> tuple:
    """
        Splits off a drive (always empty on POSIX).
    """
    p = _fspath(path=p)
    result = (p[:0], p)
    return result


def splitroot(p: str) -> tuple:
    """
        Splits a path into (drive, root, tail).
    """
    p = _fspath(path=p)
    if not p.startswith("/"):
        result = ("", "", p)
        return result
    if not p.startswith("//") or p.startswith("///"):
        result = ("", "/", p[1:])
        return result
    result = ("", p[:2], p[2:])
    return result


def basename(p: str) -> str:
    """
        The final component of a path.
    """
    p = _fspath(path=p)
    i = p.rfind("/") + 1
    result = p[i:]
    return result


def dirname(p: str) -> str:
    """
        The directory component of a path.
    """
    p = _fspath(path=p)
    i = p.rfind("/") + 1
    head = p[:i]
    if head != "" and head != "/" * len(head):
        head = head.rstrip("/")
    return head


def exists(path: str) -> bool:
    """
        True when the path exists.
    """
    result = _os.exists(_fspath(path=path))
    return result


lexists = exists


def isfile(path: str) -> bool:
    """
        True for existing regular files.
    """
    result = _os.isfile(_fspath(path=path))
    return result


def isdir(s: str) -> bool:
    """
        True for existing directories.
    """
    result = _os.isdir(_fspath(path=s))
    return result


def islink(path: str) -> bool:
    """
        Symbolic links are not detected; always False.
    """
    return False


def ismount(path: str) -> bool:
    """
        True only for "/".
    """
    result = abspath(path=path) == "/"
    return result


def getsize(filename: str) -> int:
    """
        Size of a file in bytes.

        :raises: FileNotFoundError
    """
    result = _os.getsize(_fspath(path=filename))
    return result


def expanduser(path: str) -> str:
    """
        Replaces a leading ~ with the home directory.
    """
    path = _fspath(path=path)
    if not path.startswith("~"):
        return path
    i = path.find("/", 1)
    if i < 0:
        i = len(path)
    if i != 1:
        return path
    home = _os.getenv("HOME")
    if home is None:
        return path
    home = home.rstrip("/")
    result = (home + path[i:]) if home != "" else ("/" + path[i:].lstrip("/") if path[i:] != "" else "/")
    return result


def expandvars(path: str) -> str:
    """
        Replaces $name and ${name} with environment variable values; unknown
        variables are left unchanged.
    """
    path = _fspath(path=path)
    if "$" not in path:
        return path
    out = []
    i = 0
    n = len(path)
    while i < n:
        ch = path[i]
        if ch != "$":
            out.append(ch)
            i += 1
            continue
        if i + 1 < n and path[i + 1] == "{":
            end = path.find("}", i + 2)
            if end < 0:
                out.append(path[i:])
                break
            name = path[i + 2:end]
            value = _os.getenv(name)
            out.append(path[i:end + 1] if value is None else value)
            i = end + 1
            continue
        j = i + 1
        while j < n and (path[j].isalnum() or path[j] == "_") and path[j].isascii():
            j += 1
        name = path[i + 1:j]
        if name == "":
            out.append("$")
            i += 1
            continue
        value = _os.getenv(name)
        out.append(path[i:j] if value is None else value)
        i = j
    result = "".join(out)
    return result


def normpath(path: str) -> str:
    """
        Collapses redundant separators and up-level references.
    """
    path = _fspath(path=path)
    if path == "":
        return "."
    initial_slashes = 0
    if path.startswith("/"):
        initial_slashes = 1
        if path.startswith("//") and not path.startswith("///"):
            initial_slashes = 2
    comps = path.split("/")
    new_comps = []
    for comp in comps:
        if comp in ("", "."):
            continue
        if comp != ".." or (initial_slashes == 0 and len(new_comps) == 0) or (len(new_comps) > 0 and new_comps[-1] == ".."):
            new_comps.append(comp)
        elif len(new_comps) > 0:
            new_comps.pop()
    result = "/" * initial_slashes + "/".join(new_comps)
    if result == "":
        return "."
    return result


def abspath(path: str) -> str:
    """
        Absolute, normalized version of a path.
    """
    path = _fspath(path=path)
    if not isabs(s=path):
        path = join(_os.getcwd(), path)
    result = normpath(path=path)
    return result


def realpath(filename: str, *, strict: bool = False) -> str:
    """
        Canonical path (symbolic links are not resolved).
    """
    result = abspath(path=filename)
    return result


def relpath(path: str, start: object = None) -> str:
    """
        Relative path from start (default: the current directory) to path.

        :raises: ValueError
    """
    path = _fspath(path=path)
    if path == "":
        raise ValueError("no path specified")
    if start is None:
        start = curdir
    start = _fspath(path=start)
    start_list = [x for x in abspath(path=start).split("/") if x != ""]
    path_list = [x for x in abspath(path=path).split("/") if x != ""]
    common = len(_commonprefix([start_list, path_list]))
    rel_list = [pardir] * (len(start_list) - common) + path_list[common:]
    if len(rel_list) == 0:
        return curdir
    result = join(*rel_list)
    return result


def commonprefix(m: list, /) -> object:
    """
        Longest common leading component (character-wise for strings).
        Deprecated since Python 3.15, as in CPython.
    """
    import warnings
    warnings.warn("os.path.commonprefix() is deprecated. Use "
                  "os.path.commonpath() for longest path prefix.",
                  category=DeprecationWarning,
                  stacklevel=2)
    result = _commonprefix(m)
    return result


def _commonprefix(m: list, /) -> object:
    """
        commonprefix() without its deprecation warning.
    """
    if len(m) == 0:
        return ""
    s1 = min(m)
    s2 = max(m)
    for i, c in enumerate(s1):
        if c != s2[i]:
            result = s1[:i]
            return result
    return s1


def commonpath(paths: object) -> str:
    """
        Longest common sub-path of the given paths.

        :raises: ValueError
    """
    paths = [_fspath(path=p) for p in paths]
    if len(paths) == 0:
        raise ValueError("commonpath() arg is an empty sequence")
    absolute = set(p.startswith("/") for p in paths)
    if len(absolute) > 1:
        raise ValueError("Can't mix absolute and relative paths")
    split_paths = [[c for c in p.split("/") if c != "" and c != "."] for p in paths]
    s1 = min(split_paths)
    s2 = max(split_paths)
    common = s1
    for i, c in enumerate(s1):
        if c != s2[i]:
            common = s1[:i]
            break
    prefix = "/" if paths[0].startswith("/") else ""
    result = prefix + "/".join(common)
    return result


def samefile(f1: str, f2: str) -> bool:
    """
        True when both paths name the same file (compared by absolute path).
    """
    result = abspath(path=f1) == abspath(path=f2)
    return result
