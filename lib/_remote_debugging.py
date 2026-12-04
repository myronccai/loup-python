"""
    loup-python's stand-in for CPython's _remote_debugging C module.

    CPython's module reads another CPython process's memory (its interpreter
    and frame structures) to show its stack (`python -m asyncio ps PID`,
    `python -m profiling.sampling`). loup-python cannot inspect another
    process that way, so this module has the same names and result types,
    and every call that would inspect a process raises RuntimeError
    (specs/python-subset.md, section 6). Importing it works, so modules that
    import it at the top (asyncio.tools, which `python -m asyncio` imports)
    load.
"""

from posix import _structseq

PROCESS_VM_READV_SUPPORTED = 0
THREAD_STATUS_HAS_GIL = 1
THREAD_STATUS_ON_CPU = 2
THREAD_STATUS_UNKNOWN = 4
THREAD_STATUS_GIL_REQUESTED = 8
THREAD_STATUS_HAS_EXCEPTION = 16
THREAD_STATUS_MAIN_THREAD = 32

_MODULE = "_remote_debugging"

AwaitedInfo = _structseq(name="AwaitedInfo", module=_MODULE, fields=("thread_id", "awaited_by"))
CoroInfo = _structseq(name="CoroInfo", module=_MODULE, fields=("call_stack", "task_name"))
FrameInfo = _structseq(name="FrameInfo", module=_MODULE, fields=("filename", "location", "funcname", "opcode"))
InterpreterInfo = _structseq(name="InterpreterInfo", module=_MODULE, fields=("interpreter_id", "threads"))
LocationInfo = _structseq(name="LocationInfo", module=_MODULE,
                          fields=("lineno", "end_lineno", "col_offset", "end_col_offset"))
TaskInfo = _structseq(name="TaskInfo", module=_MODULE,
                      fields=("task_id", "task_name", "coroutine_stack", "awaited_by"))
ThreadInfo = _structseq(name="ThreadInfo", module=_MODULE, fields=("thread_id", "status", "frame_info"))
GCStatsInfo = _structseq(name="GCStatsInfo", module=_MODULE,
                         fields=("gen", "iid", "ts_start", "ts_stop", "collections", "collected",
                                 "uncollectable", "candidates", "heap_size", "duration"))


def _unsupported(what: str) -> None:
    """
        Raises the error for a call that would inspect another process.

        :param what: What was asked for, for the message.

        :raises: RuntimeError
    """
    err_msg = "{}: loup-python cannot inspect another process's interpreter".format(what)
    raise RuntimeError(err_msg)


class RemoteUnwinder:
    """
        RemoteUnwinder(pid): Inspect stack of a remote Python process.
    """

    def __init__(self, pid: int, *args: object, **kwargs: object):
        self.pid = pid
        _unsupported(what="RemoteUnwinder({})".format(pid))


class GCMonitor:
    """
        GCMonitor(pid): Watch a remote Python process's garbage collections.
    """

    def __init__(self, pid: int, *args: object, **kwargs: object):
        self.pid = pid
        _unsupported(what="GCMonitor({})".format(pid))


class BinaryWriter:
    """
        Writes samples of a remote process in the sampling profiler's binary
        format.
    """

    def __init__(self, *args: object, **kwargs: object):
        self.args = args
        _unsupported(what="BinaryWriter")


class BinaryReader:
    """
        Reads the sampling profiler's binary format.
    """

    def __init__(self, *args: object, **kwargs: object):
        self.args = args
        _unsupported(what="BinaryReader")


def get_child_pids(pid: int, *, recursive: bool = True) -> list:
    """
        The child processes of a process.

        :param pid: The process.
        :param recursive: Whether grandchildren are included.

        :raises: RuntimeError
    """
    _unsupported(what="get_child_pids({})".format(pid))
    return []


def get_gc_stats(pid: int, *, all_interpreters: bool = False) -> list:
    """
        A remote Python process's garbage collection statistics.

        :param pid: The process.
        :param all_interpreters: Whether every interpreter is included.

        :raises: RuntimeError
    """
    _unsupported(what="get_gc_stats({})".format(pid))
    return []


def is_python_process(pid: int, /) -> bool:
    """
        Whether a process is a Python process this module can inspect.

        :param pid: The process.

        :returns: False: loup-python can inspect none.
    """
    found = False
    return found


def zstd_available() -> bool:
    """
        Whether the binary format can be zstd-compressed.

        :returns: False (loup-python has no zstd binding).
    """
    available = False
    return available
