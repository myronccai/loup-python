"""Access to the Unix group database.

Group entries are reported as 4-tuples containing the following fields
from the group database, in order:

  gr_name   - name of the group
  gr_passwd - group password (encrypted); often empty
  gr_gid    - numeric ID of the group
  gr_mem    - list of members

The gid is an integer, name and password are strings.  (Note that most
users are not explicitly listed as members of the groups they are in
according to the password database.  Check both databases to get
complete membership information.)"""

# loup-python's version of CPython's C module grp (Modules/grpmodule.c),
# over the C library's getgrnam(), getgrgid() and getgrent()
# (src/posixextra.loup, through _os.ccall). Under `loup run`, which cannot
# call the C library, no entry is found.

import _os
from posix import _structseq

struct_group = _structseq(name="struct_group", module="grp",
                          fields=("gr_name", "gr_passwd", "gr_gid", "gr_mem"),
                          doc="""grp.struct_group: Results from getgr*() routines.

This object may be accessed either as a tuple of
  (gr_name,gr_passwd,gr_gid,gr_mem)
or via the object attributes as named in the above tuple.
""")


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
        The struct_group entries of what _os.ccall gave back: per entry,
        the gid and the number of members, then the name, the password and
        each member.

        :param ints: The numbers.
        :param blobs: The strings.

        :returns: The entries.
    """
    result = []
    at = 0
    for index in range(len(ints) // 2):
        gid = ints[2 * index]
        count = ints[2 * index + 1]
        name = _text(data=blobs[at])
        passwd = _text(data=blobs[at + 1])
        members = [_text(data=member) for member in blobs[at + 2:at + 2 + count]]
        at += 2 + count
        if gid == 0xFFFFFFFF:
            gid = -1
        result.append(struct_group((name, passwd, gid, members)))
    return result


def getgrgid(id):
    """Return the group database entry for the given numeric group ID.

If id is not valid, raise KeyError."""
    import posix
    number = posix._id(value=id, what="gid")
    code, ints, blobs = _os.ccall("grgetgid", number)
    if code != 0:
        raise KeyError(f"getgrgid(): gid not found: {id}")
    result = _entries(ints=ints, blobs=blobs)[0]
    return result


def getgrnam(name):
    """Return the group database entry for the given group name.

If name is not valid, raise KeyError."""
    if not isinstance(name, str):
        raise TypeError(f"getgrnam() argument 'name' must be str, not {type(name).__name__}")
    if "\0" in name:
        raise ValueError("embedded null byte")
    code, ints, blobs = _os.ccall("grgetnam", name.encode("utf-8"))
    if code != 0:
        raise KeyError(f"getgrnam(): name not found: {name!r}")
    result = _entries(ints=ints, blobs=blobs)[0]
    return result


def getgrall():
    """Return a list of all available group entries, in arbitrary order.

An entry whose name starts with '+' or '-' represents an instruction
to use YP/NIS and may not be accessible via getgrnam or getgrgid."""
    code, ints, blobs = _os.ccall("grall")
    if code != 0:
        return []
    result = _entries(ints=ints, blobs=blobs)
    return result
