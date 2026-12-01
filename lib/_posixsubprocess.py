"""A POSIX helper for the subprocess module."""

# loup-python's version of CPython's C module _posixsubprocess
# (Modules/_posixsubprocess.c). fork_exec() checks its arguments as
# CPython does and starts the program natively (_os.fork_exec in
# src/builtins.loup, PosixNative.childSetup and childExec in
# src/posixnative.loup): the child closes and duplicates descriptors,
# changes directory, sets the umask, session, process group and ids, calls
# preexec_fn, closes the parent's other descriptors and tries each
# executable. Unlike CPython's child, it reports a failure to fork_exec,
# which waits for the exec, and fork_exec writes CPython's report
# ("OSError:<errno in hex>:noexec", ...) to errpipe_write for subprocess
# to read. The descriptors close_fds closes are those open in the parent
# when fork_exec is called (from /dev/fd).
#
# `loup run` cannot start processes: there fork_exec raises OSError
# (ENOSYS).

import _os

_NATIVE = _os.native()
_ENOENT = 2
_ENOTDIR = 20
_ENOSYS = 78
# NGROUPS_MAX on Darwin.
_MAX_GROUPS = 16


def _fs_bytes(value: object) -> bytes:
    """
        A path or argument as PyUnicode_FSConverter makes it.

        :param value: A str, bytes or path-like object.

        :returns: The bytes.
        :raises: TypeError, ValueError
    """
    import os
    value = os.fspath(value)
    data = value.encode("utf-8") if isinstance(value, str) else bytes(value)
    if b"\0" in data:
        raise ValueError("embedded null byte")
    return data


def _bytes_list(values: object) -> list:
    """
        A sequence of bytes, as _PySequence_BytesToCharpArray takes it.

        :param values: The sequence.

        :returns: The list.
        :raises: TypeError
    """
    result = []
    for item in values:
        if not isinstance(item, bytes):
            msg = f"expected bytes, {type(item).__name__} found"
            raise TypeError(msg)
        result.append(item)
    return result


def _id(value: object, what: str) -> int:
    """
        A uid or gid, as _Py_Uid_Converter and _Py_Gid_Converter take it.

        :param value: The id.
        :param what: "uid" or "gid".

        :returns: The id.
        :raises: TypeError, OverflowError
    """
    if not isinstance(value, int):
        index = getattr(type(value), "__index__", None)
        if index is None:
            msg = f"{what} should be integer, not {type(value).__name__}"
            raise TypeError(msg)
        value = index(value)
    if value < -1 or value > 0xFFFFFFFF:
        msg = f"{what} is greater than maximum" if value > 0 else f"{what} is less than minimum"
        raise OverflowError(msg)
    result = -1 if value in (-1, 0xFFFFFFFF) else value
    return result


def _int(value: object) -> int:
    """
        An int argument ("i").

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    index = getattr(type(value), "__index__", None)
    if index is None:
        msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(msg)
    result = index(value)
    return result


def _open_fds() -> list:
    """
        The descriptors open in this process.

        :returns: Their numbers.
    """
    import os
    result = []
    for name in os.listdir("/dev/fd"):
        if name.isdigit():
            result.append(int(name))
    return result


def _report(records: list) -> bytes:
    """
        The error report CPython's child writes, from the child's records.

        :param records: (stage, errno) pairs: stage 1 a step before chdir,
            2 chdir, 3 an exec, 4 preexec_fn, 5 every exec failed.

        :returns: The report.
    """
    stage, code = records[-1]
    if stage == 4:
        result = b"SubprocessError:0:Exception occurred in preexec_fn."
        return result
    if stage == 5:
        # The first exec error that is not ENOENT or ENOTDIR, else the last.
        execs = [one for kind, one in records if kind == 3]
        chosen = 0
        for one in execs:
            if one != _ENOENT and one != _ENOTDIR:
                chosen = one
                break
        if chosen == 0 and len(execs) > 0:
            chosen = execs[-1]
        result = b"OSError:" + format(chosen, "x").encode() + b":"
        return result
    suffix = b"noexec:chdir" if stage == 2 else b"noexec"
    result = b"OSError:" + format(code, "x").encode() + b":" + suffix
    return result


def fork_exec(*arguments: object) -> int:
    """Spawn a fresh new child process.

Fork a child process, close parent file descriptors as appropriate in
the child and duplicate the few that are needed before calling exec() in
the child process.

If close_fds is True, close file descriptors 3 and higher, except those
listed in the sorted tuple pass_fds.

The preexec_fn, if supplied, will be called immediately before closing
file descriptors and exec.

WARNING: preexec_fn is NOT SAFE if your application uses threads.
         It may trigger infrequent, difficult to debug deadlocks.

If an error occurs in the child process before the exec, it is
serialized and written to the errpipe_write fd per subprocess.py.

Returns: the child process's PID.

Raises: Only on an error in the parent process."""
    if len(arguments) != 22:
        msg = f"fork_exec expected 22 arguments, got {len(arguments)}"
        raise TypeError(msg)
    (process_args, executable_list, close_fds, pass_fds, cwd, env, p2cread, p2cwrite, c2pread, c2pwrite,
     errread, errwrite, errpipe_read, errpipe_write, restore_signals, call_setsid, pgid_to_set, gid,
     extra_groups, uid, child_umask, preexec_fn) = arguments
    close_fds = bool(close_fds)
    if not isinstance(pass_fds, tuple):
        msg = f"fork_exec() argument 4 must be tuple, not {type(pass_fds).__name__}"
        raise TypeError(msg)
    fds = [_int(value) for value in (p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite, errpipe_read)]
    errpipe_write = _int(errpipe_write)
    restore_signals = bool(restore_signals)
    call_setsid = bool(call_setsid)
    pgid_to_set = _int(pgid_to_set)
    child_umask = _int(child_umask)
    if close_fds and errpipe_write < 3:
        raise ValueError("errpipe_write must be >= 3")
    previous = -1
    for fd in pass_fds:
        if not isinstance(fd, int) or fd < 0 or fd <= previous or fd > 0x7FFFFFFF:
            raise ValueError("bad value(s) in fds_to_keep")
        previous = fd
    paths = _bytes_list(values=executable_list)
    argv = None
    if process_args is not None:
        if not isinstance(process_args, (list, tuple)):
            try:
                process_args = list(process_args)
            except TypeError:
                raise TypeError("argv must be a tuple") from None
        argv = [_fs_bytes(value=arg) for arg in process_args]
    env_list = None
    if env is not None:
        env_list = _bytes_list(values=env)
    cwd_bytes = None
    if cwd is not None:
        cwd_bytes = _fs_bytes(value=cwd)
    group_count = -1
    groups = []
    if extra_groups is not None:
        if not isinstance(extra_groups, list):
            raise TypeError("setgroups argument must be a list")
        if len(extra_groups) > _MAX_GROUPS:
            raise ValueError("too many extra_groups")
        for value in extra_groups:
            if not isinstance(value, int):
                raise TypeError("extra_groups must be integers")
            try:
                groups.append(_id(value=value, what="gid"))
            except OverflowError:
                raise ValueError("invalid group id") from None
        group_count = len(groups)
    gid_value = -1 if gid is None else _id(value=gid, what="gid")
    uid_value = -1 if uid is None else _id(value=uid, what="uid")
    if not _NATIVE:
        raise OSError(_ENOSYS, "Function not implemented")
    if argv is None:
        argv = []
    if env_list is None:
        # The C library's environment is not the one the program sees.
        import os
        env_list = os._child_environ()
    open_fds = _open_fds() if close_fds else []
    pid, records = _os.fork_exec(paths, argv, env_list, cwd_bytes, fds, list(pass_fds), errpipe_write, close_fds,
                                 open_fds, [child_umask, pgid_to_set, gid_value, uid_value, group_count], groups,
                                 restore_signals, call_setsid, preexec_fn)
    # Records of executables that failed before one that ran mean nothing.
    if len(records) > 0 and records[-1][0] != 3:
        _os.write(errpipe_write, _report(records=records))
    return pid


def _spawn(argv: list) -> int:
    """
        Starts a program with this process's descriptors and the
        environment the program sees (posix.system).

        :param argv: The arguments as bytes; argv[0] is the program's path.

        :returns: Its pid.
    """
    import os
    pid, records = _os.fork_exec([argv[0]], argv, os._child_environ(), None, [-1, -1, -1, -1, -1, -1, -1], [],
                                 -1, False, [], [-1, -1, -1, -1, -1], [], True, False, None)
    return pid
