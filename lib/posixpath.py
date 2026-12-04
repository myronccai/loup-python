"""
    Common operations on POSIX path names, following CPython 3.12's posixpath
    module (imported as os.path).
"""

import _os
import sys

__all__ = ["normcase", "isabs", "join", "splitdrive", "splitroot", "split", "splitext",
           "basename", "dirname", "commonprefix", "getsize", "exists", "lexists",
           "isdir", "isfile", "islink", "ismount", "expanduser", "expandvars",
           "normpath", "abspath", "realpath", "relpath", "commonpath", "samestat", "sep",
           "curdir", "pardir", "extsep", "altsep", "pathsep", "defpath", "devnull",
           "ALL_BUT_LAST", "ALLOW_MISSING", "getatime", "getctime", "getmtime",
           "isdevdrive", "isjunction", "samefile", "sameopenfile",
           "supports_unicode_filenames"]

# True on macOS, as in CPython (its file systems store Unicode names).
supports_unicode_filenames = sys.platform == "darwin"

curdir = "."
pardir = ".."
extsep = "."
sep = "/"
pathsep = ":"
defpath = "/bin:/usr/bin"
altsep = None
devnull = "/dev/null"


def _fspath(path: object) -> object:
    """
        Converts a path-like object to str or bytes.

        :param path: A str, bytes or an object with __fspath__.

        :returns: The path.
        :raises: TypeError
    """
    if isinstance(path, (str, bytes)):
        return path
    method = getattr(type(path), "__fspath__", None)
    if method is None:
        err_msg = f"expected str, bytes or os.PathLike object, not {type(path).__name__}"
        raise TypeError(err_msg)
    result = method(path)
    if not isinstance(result, (str, bytes)):
        err_msg = (f"expected {type(path).__name__}.__fspath__() to return str or bytes, "
                   f"not {type(result).__name__}")
        raise TypeError(err_msg)
    return result


def _like(p: object, text: str) -> object:
    """
        text as the same type as the path p (bytes paths take bytes).

        :param p: A str or bytes path.
        :param text: An ASCII string.

        :returns: text, or its bytes.
    """
    if isinstance(p, bytes):
        result = text.encode("ascii")
        return result
    return text


def _check_mix(function_name: str, paths: list) -> None:
    """
        Raises CPython's TypeError when str and bytes paths are mixed.

        :param function_name: The function, for the message.
        :param paths: The paths.

        :raises: TypeError
    """
    kinds = set(isinstance(one, bytes) for one in paths)
    if len(kinds) > 1:
        raise TypeError("Can't mix strings and bytes in path components") from None
    return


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
    result = path.startswith(_like(path, "/"))
    return result


def join(a: str, *p: str) -> str:
    """
        Joins path components, discarding everything before an absolute one.

        :param a: The first component.
        :param p: More components.

        :returns: The joined path.
    """
    path = _fspath(path=a)
    parts = [_fspath(path=b) for b in p]
    _check_mix(function_name="join", paths=[path] + parts)
    sep = _like(path, "/")
    for b in parts:
        if b.startswith(sep):
            path = b
        elif len(path) == 0 or path.endswith(sep):
            path = path + b
        else:
            path = path + sep + b
    return path


def split(p: str) -> tuple:
    """
        Splits a path into (head, tail) where tail is the last component.
    """
    p = _fspath(path=p)
    sep = _like(p, "/")
    i = p.rfind(sep) + 1
    head = p[:i]
    tail = p[i:]
    if len(head) > 0 and head != sep * len(head):
        head = head.rstrip(sep)
    result = (head, tail)
    return result


def splitext(p: str) -> tuple:
    """
        Splits a path into (root, ext); leading dots of the name do not count.
    """
    p = _fspath(path=p)
    dot = _like(p, ".")
    sep_index = p.rfind(_like(p, "/"))
    dot_index = p.rfind(dot)
    if dot_index > sep_index:
        filename_index = sep_index + 1
        while filename_index < dot_index:
            if p[filename_index:filename_index + 1] != dot:
                result = (p[:dot_index], p[dot_index:])
                return result
            filename_index += 1
    result = (p, p[:0])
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
    sep = _like(p, "/")
    empty = p[:0]
    if not p.startswith(sep):
        result = (empty, empty, p)
        return result
    if not p.startswith(sep * 2) or p.startswith(sep * 3):
        result = (empty, sep, p[1:])
        return result
    result = (empty, p[:2], p[2:])
    return result


def basename(p: str) -> str:
    """
        The final component of a path.
    """
    p = _fspath(path=p)
    i = p.rfind(_like(p, "/")) + 1
    result = p[i:]
    return result


def dirname(p: str) -> str:
    """
        The directory component of a path.
    """
    p = _fspath(path=p)
    sep = _like(p, "/")
    i = p.rfind(sep) + 1
    head = p[:i]
    if len(head) > 0 and head != sep * len(head):
        head = head.rstrip(sep)
    return head


def _text(path: object) -> str:
    """
        A path as str, for the C library calls (bytes are UTF-8).

        :param path: A path-like object.

        :returns: The str.
    """
    path = _fspath(path=path)
    if isinstance(path, bytes):
        result = path.decode("utf-8")
        return result
    return path


def exists(path: str) -> bool:
    """
        True when the path exists.
    """
    result = _os.exists(_text(path=path))
    return result


def lexists(path: str) -> bool:
    """
        True when the path exists, a broken symbolic link included.
    """
    if not _os.native():
        result = exists(path=path)
        return result
    import os
    try:
        os.lstat(path)
    except (OSError, ValueError):
        return False
    return True


def isfile(path: str) -> bool:
    """
        True for existing regular files.
    """
    result = _os.isfile(_text(path=path))
    return result


def isdir(s: str) -> bool:
    """
        True for existing directories.
    """
    result = _os.isdir(_text(path=s))
    return result


def islink(path: str) -> bool:
    """
        True for a symbolic link (always False under loup run, which
        cannot tell).
    """
    if not _os.native():
        return False
    import os
    try:
        st = os.lstat(path)
    except (OSError, ValueError):
        return False
    result = st.st_mode & _S_IFMT == _S_IFLNK
    return result


def ismount(path: str) -> bool:
    """
        True for a mount point: path/.. is on another device, or is path
        itself (CPython's test); only "/" under loup run.
    """
    if not _os.native():
        result = abspath(path=path) in ("/", b"/")
        return result
    import os
    try:
        st = os.lstat(path)
    except (OSError, ValueError):
        return False
    if st.st_mode & _S_IFMT == _S_IFLNK:
        return False
    path = _fspath(path=path)
    parent = join(path, _like(path, ".."))
    try:
        parent_st = os.lstat(parent)
    except OSError:
        parent = realpath(parent)
        try:
            parent_st = os.lstat(parent)
        except OSError:
            return False
    result = st.st_dev != parent_st.st_dev or st.st_ino == parent_st.st_ino
    return result


def getsize(filename: str) -> int:
    """
        Size of a file in bytes, from os.stat (natively a stat call, so a
        file of any size; under loup run the file's bytes are counted).

        :raises: OSError
    """
    if not _os.native():
        result = _os.getsize(_text(path=filename))
        return result
    import os
    result = os.stat(filename).st_size
    return result


def getmtime(filename: str) -> float:
    """
        The last modification time of a file, from os.stat.

        :raises: OSError
    """
    import os
    result = os.stat(filename).st_mtime
    return result


def getatime(filename: str) -> float:
    """
        The last access time of a file, from os.stat.

        :raises: OSError
    """
    import os
    result = os.stat(filename).st_atime
    return result


def getctime(filename: str) -> float:
    """
        The metadata change time of a file, from os.stat.

        :raises: OSError
    """
    import os
    result = os.stat(filename).st_ctime
    return result


def isjunction(path: object) -> bool:
    """
        Always False: junctions are a Windows thing (genericpath's).
    """
    _fspath(path=path)
    return False


def isdevdrive(path: object) -> bool:
    """
        Always False: dev drives are a Windows thing (genericpath's).
    """
    _fspath(path=path)
    return False


def expanduser(path: str) -> str:
    """
        Replaces a leading ~ with the home directory ($HOME, else the
        password database's), and ~user with that user's.
    """
    path = _fspath(path=path)
    tilde = _like(path, "~")
    sep = _like(path, "/")
    if not path.startswith(tilde):
        return path
    i = path.find(sep, 1)
    if i < 0:
        i = len(path)
    home = _os.getenv("HOME") if i == 1 else None
    if home is None:
        import pwd
        try:
            if i == 1:
                import posix
                home = pwd.getpwuid(posix.getuid()).pw_dir
            else:
                name = path[1:i]
                if isinstance(name, bytes):
                    name = name.decode("utf-8")
                home = pwd.getpwnam(name).pw_dir
        except KeyError:
            return path
    if isinstance(path, bytes):
        home = home.encode("utf-8")
    home = home.rstrip(sep)
    if len(home) > 0:
        result = home + path[i:]
    elif len(path[i:]) > 0:
        result = sep + path[i:].lstrip(sep)
    else:
        result = sep
    return result


def expandvars(path: str) -> str:
    """
        Replaces $name and ${name} with environment variable values; unknown
        variables are left unchanged.
    """
    path = _fspath(path=path)
    if isinstance(path, bytes):
        # Bytes are expanded as Latin-1 text, the values as their UTF-8 bytes.
        if b"$" not in path:
            return path
        text = _expand_text(path=path.decode("latin-1"), encode=True)
        result = text.encode("latin-1")
        return result
    if "$" not in path:
        return path
    result = _expand_text(path=path, encode=False)
    return result


def _expand_text(path: str, encode: bool) -> str:
    """
        expandvars() on text.

        :param path: The path.
        :param encode: Whether values become their UTF-8 bytes read as
            Latin-1 (for a bytes path).

        :returns: The expanded text.
    """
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
            if value is not None and encode:
                value = value.encode("utf-8").decode("latin-1")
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
        if value is not None and encode:
            value = value.encode("utf-8").decode("latin-1")
        out.append(path[i:j] if value is None else value)
        i = j
    result = "".join(out)
    return result


def normpath(path: str) -> str:
    """
        Collapses redundant separators and up-level references.
    """
    path = _fspath(path=path)
    sep = _like(path, "/")
    dot = _like(path, ".")
    dotdot = _like(path, "..")
    if len(path) == 0:
        return dot
    initial_slashes = 0
    if path.startswith(sep):
        initial_slashes = 1
        if path.startswith(sep * 2) and not path.startswith(sep * 3):
            initial_slashes = 2
    comps = path.split(sep)
    new_comps = []
    for comp in comps:
        if len(comp) == 0 or comp == dot:
            continue
        if comp != dotdot or (initial_slashes == 0 and len(new_comps) == 0) or (len(new_comps) > 0 and new_comps[-1] == dotdot):
            new_comps.append(comp)
        elif len(new_comps) > 0:
            new_comps.pop()
    result = sep * initial_slashes + sep.join(new_comps)
    if len(result) == 0:
        return dot
    return result


def abspath(path: str) -> str:
    """
        Absolute, normalized version of a path.
    """
    path = _fspath(path=path)
    if not isabs(s=path):
        cwd = _os.getcwd()
        if isinstance(path, bytes):
            cwd = cwd.encode("utf-8")
        path = join(cwd, path)
    result = normpath(path=path)
    return result


class _RealpathMode:
    """
        The special values of realpath()'s strict argument (true, as in
        CPython's genericpath).
    """

    def __init__(self, name: str) -> None:
        self._name = name
        return

    def __repr__(self) -> str:
        result = "os.path." + self._name
        return result

    def __reduce__(self) -> str:
        return self._name


ALL_BUT_LAST = _RealpathMode(name="ALL_BUT_LAST")
ALLOW_MISSING = _RealpathMode(name="ALLOW_MISSING")
_S_IFMT = 0o170000
_S_IFLNK = 0o120000
_S_IFDIR = 0o040000
_ENOTDIR = 20
_ELOOP = 62


def realpath(filename: object, /, *, strict: object = False) -> object:
    """Return the canonical path of the specified filename, eliminating any
symbolic links encountered in the path."""
    # CPython 3.15's posixpath.realpath (Lib/posixpath.py); without the C
    # library (loup run) symbolic links are not resolved.
    filename = _fspath(path=filename)
    if not _os.native():
        result = abspath(path=filename)
        return result
    import os
    sep = _like(filename, "/")
    curdir_ = _like(filename, ".")
    pardir_ = _like(filename, "..")
    if strict is ALLOW_MISSING or strict is ALL_BUT_LAST:
        ignored_error = FileNotFoundError
    elif strict:
        ignored_error = ()
    else:
        ignored_error = OSError
    # The unresolved parts, last first; None marks a resolved symbolic link
    # whose path is the next item.
    rest = filename.rstrip(sep).split(sep)[::-1]
    part_count = len(rest)
    if filename.startswith(sep):
        path = sep
    elif isinstance(filename, bytes):
        path = os.getcwdb()
    else:
        path = os.getcwd()
    trailing_sep = filename.endswith(sep)
    # Symbolic links met so far and their resolved targets (None while
    # unresolved, which detects loops).
    seen = {}
    while part_count > 0:
        name = rest.pop()
        if name is None:
            seen[rest.pop()] = path
            continue
        part_count -= 1
        if len(name) == 0 or name == curdir_:
            continue
        if name == pardir_:
            path = path[:path.rindex(sep)]
            if len(path) == 0:
                path = sep
            continue
        if path == sep:
            newpath = path + name
        else:
            newpath = path + sep + name
        try:
            st_mode = os.lstat(newpath).st_mode
            if st_mode & _S_IFMT != _S_IFLNK:
                is_dir = st_mode & _S_IFMT == _S_IFDIR
                if strict and (part_count > 0 or trailing_sep) and not is_dir:
                    raise OSError(_ENOTDIR, os.strerror(_ENOTDIR), newpath)
                path = newpath
                continue
            if newpath in seen:
                path = seen[newpath]
                if path is not None:
                    continue
                if strict:
                    raise OSError(_ELOOP, os.strerror(_ELOOP), newpath)
                path = newpath
                continue
            target = os.readlink(newpath)
        except ignored_error:
            if strict is ALL_BUT_LAST and part_count > 0:
                raise
        else:
            if target.startswith(sep):
                path = sep
            seen[newpath] = None
            rest.append(newpath)
            rest.append(None)
            target_parts = target.split(sep)[::-1]
            rest.extend(target_parts)
            part_count += len(target_parts)
            continue
        path = newpath
    return path


def relpath(path: str, start: object = None) -> str:
    """
        Relative path from start (default: the current directory) to path.

        :raises: ValueError
    """
    path = _fspath(path=path)
    if len(path) == 0:
        raise ValueError("no path specified")
    if start is None:
        start = _like(path, curdir)
    start = _fspath(path=start)
    _check_mix(function_name="relpath", paths=[path, start])
    sep = _like(path, "/")
    start_list = [x for x in abspath(path=start).split(sep) if len(x) > 0]
    path_list = [x for x in abspath(path=path).split(sep) if len(x) > 0]
    common = len(_commonprefix([start_list, path_list]))
    rel_list = [_like(path, pardir)] * (len(start_list) - common) + path_list[common:]
    if len(rel_list) == 0:
        result = _like(path, curdir)
        return result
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
    _check_mix(function_name="commonpath", paths=paths)
    sep = _like(paths[0], "/")
    dot = _like(paths[0], ".")
    absolute = set(p.startswith(sep) for p in paths)
    if len(absolute) > 1:
        raise ValueError("Can't mix absolute and relative paths")
    split_paths = [[c for c in p.split(sep) if len(c) > 0 and c != dot] for p in paths]
    s1 = min(split_paths)
    s2 = max(split_paths)
    common = s1
    for i, c in enumerate(s1):
        if c != s2[i]:
            common = s1[:i]
            break
    prefix = sep if paths[0].startswith(sep) else sep[:0]
    result = prefix + sep.join(common)
    return result


def samestat(s1: object, s2: object) -> bool:
    """
        True when two stat results describe the same file.
    """
    result = s1.st_ino == s2.st_ino and s1.st_dev == s2.st_dev
    return result


def samefile(f1: str, f2: str) -> bool:
    """
        True when both paths name the same file: the same device and inode
        natively; under loup run, which has no inodes, the same absolute
        path.

        :raises: OSError
    """
    if not _os.native():
        result = abspath(path=f1) == abspath(path=f2)
        return result
    import os
    s1 = os.stat(f1)
    s2 = os.stat(f2)
    result = samestat(s1=s1, s2=s2)
    return result


def sameopenfile(fp1: int, fp2: int) -> bool:
    """
        True when two file descriptors refer to the same file.

        :raises: OSError
    """
    import os
    s1 = os.fstat(fp1)
    s2 = os.fstat(fp2)
    result = samestat(s1=s1, s2=s2)
    return result
