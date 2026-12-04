"""This module provides access to the Unix password database.
It is available on all Unix versions.

Password database entries are reported as 7-tuples containing the following
items from the password database (see `<pwd.h>'), in order:
pw_name, pw_passwd, pw_uid, pw_gid, pw_gecos, pw_dir, pw_shell.
The uid and gid items are integers, all others are strings. An
exception is raised if the entry asked for cannot be found."""

# loup-python's version of CPython's C module pwd (Modules/pwdmodule.c),
# over the C library's getpwnam(), getpwuid() and getpwent()
# (src/posixextra.loup, through _os.ccall). Under `loup run`, which cannot
# call the C library, no entry is found.

import _os
from posix import _structseq

struct_passwd = _structseq(name="struct_passwd", module="pwd",
                           fields=("pw_name", "pw_passwd", "pw_uid", "pw_gid", "pw_gecos", "pw_dir", "pw_shell"),
                           doc="""pwd.struct_passwd: Results from getpw*() routines.

This object may be accessed either as a tuple of
  (pw_name,pw_passwd,pw_uid,pw_gid,pw_gecos,pw_dir,pw_shell)
or via the object attributes as named in the above tuple.""")


def _id_value(number: int) -> int:
    """
        A uid or gid as CPython reports it: (uid_t)-1 is -1.

        :param number: The C value.

        :returns: The int.
    """
    if number == 0xFFFFFFFF:
        return -1
    return number


def _text(data: bytes) -> str:
    """
        A field's text (UTF-8; loup-python has no surrogateescape, so an
        undecodable byte becomes U+FFFD).

        :param data: The bytes.

        :returns: The text.
    """
    result = data.decode("utf-8", "replace")
    return result


def _entries(ints: tuple, blobs: tuple) -> list:
    """
        The struct_passwd entries of what _os.ccall gave back: per entry,
        the uid and gid, and five strings.

        :param ints: The numbers.
        :param blobs: The strings.

        :returns: The entries.
    """
    result = []
    for index in range(len(ints) // 2):
        uid = ints[2 * index]
        gid = ints[2 * index + 1]
        name, passwd, gecos, home, shell = blobs[5 * index:5 * index + 5]
        entry = struct_passwd((_text(data=name), _text(data=passwd), _id_value(number=uid),
                               _id_value(number=gid), _text(data=gecos), _text(data=home), _text(data=shell)))
        result.append(entry)
    return result


def getpwuid(uid, /):
    """Return the password database entry for the given numeric user ID.

See `help(pwd)` for more on password database entries."""
    import posix
    try:
        number = posix._id(value=uid, what="uid")
    except OverflowError:
        raise KeyError("getpwuid(): uid not found") from None
    code, ints, blobs = _os.ccall("pwgetuid", number)
    if code != 0:
        raise KeyError(f"getpwuid(): uid not found: {uid}")
    result = _entries(ints=ints, blobs=blobs)[0]
    return result


def getpwnam(name, /):
    """Return the password database entry for the given user name.

See `help(pwd)` for more on password database entries."""
    if not isinstance(name, str):
        raise TypeError(f"getpwnam() argument must be str, not {type(name).__name__}")
    if "\0" in name:
        raise ValueError("embedded null byte")
    code, ints, blobs = _os.ccall("pwgetnam", name.encode("utf-8"))
    if code != 0:
        raise KeyError(f"getpwnam(): name not found: {name!r}")
    result = _entries(ints=ints, blobs=blobs)[0]
    return result


def getpwall():
    """Return a list of all available password database entries, in arbitrary order.

See help(pwd) for more on password database entries."""
    code, ints, blobs = _os.ccall("pwall")
    if code != 0:
        return []
    result = _entries(ints=ints, blobs=blobs)
    return result
