"""
    Python part of the warnings subsystem.

    loup-python's own version, following CPython 3.15's _py_warnings: the
    same filters, actions, registries, output format and catch_warnings.
    It finds the caller's file and line with sys._loup_frame_info, because
    loup-python has no frame objects yet (specs/stdlib-plan.md, milestone
    1); CPython's own module replaces this file once it does. Each module's
    registry is kept here, keyed by module name, instead of in the module's
    __warningregistry__.
"""

import sys

__all__ = ["warn", "warn_explicit", "showwarning", "formatwarning", "filterwarnings",
           "simplefilter", "resetwarnings", "catch_warnings", "deprecated"]

filters = []
defaultaction = "default"
onceregistry = {}
_filters_version = 1
_registries = {}
_ACTIONS = {"error", "ignore", "always", "all", "default", "module", "once"}


class _Log:
    """
        Where catch_warnings(record=True) collects warnings (None: print them).
    """

    def __init__(self):
        self.log = None


_context = _Log()


def showwarning(message, category, filename, lineno, file=None, line=None):
    """Hook to write a warning to a file; replace if you like."""
    msg = WarningMessage(message, category, filename, lineno, file, line)
    _showwarnmsg_impl(msg)
    return


def formatwarning(message, category, filename, lineno, line=None):
    """Function to format a warning the standard way."""
    msg = WarningMessage(message, category, filename, lineno, None, line)
    result = _formatwarnmsg_impl(msg)
    return result


def _source_line(filename: str, lineno: int) -> str:
    """
        The source line a warning points at ("" when it cannot be read).

        :param filename: The file.
        :param lineno: The 1-based line number.

        :returns: The line, with its newline.
    """
    if filename.startswith("<"):
        return ""
    try:
        with open(filename) as fh:
            lines = fh.read().split("\n")
    except Exception:
        return ""
    if lineno < 1 or lineno > len(lines):
        return ""
    line = lines[lineno - 1] + "\n"
    return line


def _showwarnmsg_impl(msg):
    if _context.log is not None:
        _context.log.append(msg)
        return
    file = msg.file
    if file is None:
        file = sys.stderr
        if file is None:
            return
    text = _formatwarnmsg(msg)
    try:
        file.write(text)
    except OSError:
        pass
    return


def _formatwarnmsg_impl(msg):
    category = msg.category.__name__
    s = f"{msg.filename}:{msg.lineno}: {category}: {msg.message}\n"
    if msg.line is None:
        line = _source_line(filename=msg.filename, lineno=msg.lineno)
    else:
        line = msg.line
    if line:
        line = line.strip()
        s += "  %s\n" % line
    return s


_showwarning_orig = showwarning
_formatwarning_orig = formatwarning


def _showwarnmsg(msg):
    """Hook to write a warning to a file; replace if you like."""
    sw = globals().get("showwarning")
    if sw is not None and sw is not _showwarning_orig:
        if not callable(sw):
            raise TypeError("warnings.showwarning() must be set to a function or method")
        sw(msg.message, msg.category, msg.filename, msg.lineno, msg.file, msg.line)
        return
    _showwarnmsg_impl(msg)
    return


def _formatwarnmsg(msg):
    """Function to format a warning the standard way."""
    fw = globals().get("formatwarning")
    if fw is not None and fw is not _formatwarning_orig:
        result = fw(msg.message, msg.category, msg.filename, msg.lineno, msg.line)
        return result
    result = _formatwarnmsg_impl(msg)
    return result


def filterwarnings(action, message="", category=Warning, module="", lineno=0, append=False):
    """Insert an entry into the list of warnings filters (at the front)."""
    if action not in _ACTIONS:
        raise ValueError(f"invalid action: {action!r}")
    if not isinstance(message, str):
        raise TypeError("message must be a string")
    if not isinstance(category, type) or not issubclass(category, Warning):
        raise TypeError("category must be a Warning subclass")
    if not isinstance(module, str):
        raise TypeError("module must be a string")
    if not isinstance(lineno, int):
        raise TypeError("lineno must be an int")
    if lineno < 0:
        raise ValueError("lineno must be an int >= 0")
    if message or module:
        import re
    if message:
        message = re.compile(message, re.I)
    else:
        message = None
    if module:
        module = re.compile(module)
    else:
        module = None
    _add_filter(action, message, category, module, lineno, append=append)
    return


def simplefilter(action, category=Warning, lineno=0, append=False):
    """Insert a simple entry into the list of warnings filters (at the front)."""
    if action not in _ACTIONS:
        raise ValueError(f"invalid action: {action!r}")
    if not isinstance(lineno, int):
        raise TypeError("lineno must be an int")
    if lineno < 0:
        raise ValueError("lineno must be an int >= 0")
    _add_filter(action, None, category, None, lineno, append=append)
    return


def _filters_mutated():
    global _filters_version
    _filters_version += 1
    return


def _add_filter(*item, append):
    if not append:
        if item in filters:
            filters.remove(item)
        filters.insert(0, item)
    else:
        if item not in filters:
            filters.append(item)
    _filters_mutated()
    return


def resetwarnings():
    """Clear the list of warning filters, so that no filters are active."""
    del filters[:]
    _filters_mutated()
    return


def _module_of(filename: str) -> str:
    """
        The module whose code is in filename (CPython reads the frame's
        globals instead).

        :param filename: A frame's file name.

        :returns: The module's __name__, or "<string>".
    """
    main = sys.modules.get("__main__")
    if main is not None and getattr(main, "__file__", None) is not None:
        main_file = main.__file__
        if filename == main_file or main_file.endswith("/" + filename):
            return "__main__"
    for name, mod in list(sys.modules.items()):
        if getattr(mod, "__file__", None) == filename:
            return name
    return "<string>"


def warn(message, category=None, stacklevel=1, source=None, *, skip_file_prefixes=()):
    """Issue a warning, or maybe ignore it or raise an exception."""
    if isinstance(message, Warning):
        category = message.__class__
    if category is None:
        category = UserWarning
    elif not isinstance(category, type):
        raise TypeError(f"category must be a Warning subclass, not '{type(category).__name__}'")
    elif not issubclass(category, Warning):
        raise TypeError(f"category must be a Warning subclass, not class '{category.__name__}'")
    if not isinstance(skip_file_prefixes, tuple):
        raise TypeError("skip_file_prefixes must be a tuple of strs.")
    if skip_file_prefixes:
        stacklevel = max(2, stacklevel)
    depth = max(stacklevel, 1)
    info = sys._loup_frame_info(depth)
    while info is not None and skip_file_prefixes and info[0].startswith(skip_file_prefixes):
        depth += 1
        info = sys._loup_frame_info(depth)
    if info is None:
        filename = "<sys>"
        lineno = 0
        module = "sys"
    else:
        filename = info[0]
        lineno = info[1]
        module = _module_of(filename=filename)
        if module == "__main__":
            filename = sys.modules["__main__"].__file__
    registry = _registries.setdefault(module, {})
    warn_explicit(message, category, filename, lineno, module, registry, None, source=source)
    return


def _match_filename(pattern, filename):
    if not filename:
        return pattern.match("<unknown>") is not None
    if filename[0] == "<" and filename[-1] == ">":
        return pattern.match(filename) is not None
    is_py = filename.endswith(".py")
    if is_py:
        filename = filename[:-3]
    if pattern.match(filename):
        return True
    if is_py and filename.endswith("/__init__"):
        filename = filename[:-9]
    filename = filename.replace("/", ".")
    i = 0
    while True:
        if pattern.match(filename, i):
            return True
        i = filename.find(".", i) + 1
        if not i:
            return False


def warn_explicit(message, category, filename, lineno, module=None, registry=None,
                  module_globals=None, source=None):
    lineno = int(lineno)
    if isinstance(message, Warning):
        text = str(message)
        category = message.__class__
    else:
        text = message
        message = category(message)
    key = (text, category, lineno)
    if registry is None:
        registry = {}
    if registry.get("version", 0) != _filters_version:
        registry.clear()
        registry["version"] = _filters_version
    if registry.get(key):
        return
    action = None
    item = None
    for item in filters:
        f_action, msg, cat, mod, ln = item
        if ((msg is None or msg.match(text)) and issubclass(category, cat)
                and (ln == 0 or lineno == ln)
                and (mod is None or (_match_filename(mod, filename) if module is None else mod.match(module)))):
            action = f_action
            break
    if action is None:
        action = defaultaction
    if action == "ignore":
        return
    if action == "error":
        raise message
    if action == "once":
        registry[key] = 1
        oncekey = (text, category)
        if onceregistry.get(oncekey):
            return
        onceregistry[oncekey] = 1
    elif action in {"always", "all"}:
        pass
    elif action == "module":
        registry[key] = 1
        altkey = (text, category, 0)
        if registry.get(altkey):
            return
        registry[altkey] = 1
    elif action == "default":
        registry[key] = 1
    else:
        raise RuntimeError("Unrecognized action (%r) in warnings.filters:\n %s" % (action, item))
    msg = WarningMessage(message, category, filename, lineno, module=module, source=source)
    _showwarnmsg(msg)
    return


class WarningMessage(object):

    _WARNING_DETAILS = ("message", "category", "filename", "lineno", "file",
                        "line", "source", "module")

    def __init__(self, message, category, filename, lineno, file=None,
                 line=None, source=None, module=None):
        self.message = message
        self.category = category
        self.filename = filename
        self.lineno = lineno
        self.file = file
        self.line = line
        self.source = source
        self.module = module
        self._category_name = category.__name__ if category else None

    def __str__(self):
        return ("{message : %r, category : %r, module : %r, "
                "filename : %r, lineno : %s, line : %r}" % (
                    self.message, self._category_name, self.module,
                    self.filename, self.lineno, self.line))

    def __repr__(self):
        return f"<{type(self).__qualname__} {self}>"


class catch_warnings(object):
    """A context manager that copies and restores the warnings filter upon
    exiting the context."""

    def __init__(self, *, record=False, module=None, action=None, category=Warning, lineno=0, append=False):
        self._record = record
        self._module = sys.modules["warnings"] if module is None else module
        self._entered = False
        if action is None:
            self._filter = None
        else:
            self._filter = (action, category, lineno, append)

    def __repr__(self):
        args = []
        if self._record:
            args.append("record=True")
        if self._module is not sys.modules["warnings"]:
            args.append("module=%r" % self._module)
        name = type(self).__name__
        return "%s(%s)" % (name, ", ".join(args))

    def __enter__(self):
        if self._entered:
            raise RuntimeError("Cannot enter %r twice" % self)
        self._entered = True
        self._filters = self._module.filters[:]
        self._showwarning = self._module.showwarning
        self._saved_log = _context.log
        self._module._filters_mutated()
        if self._record:
            log = []
            _context.log = log
            self._module.showwarning = self._module._showwarning_orig
        else:
            log = None
        if self._filter is not None:
            self._module.simplefilter(*self._filter)
        return log

    def __exit__(self, *exc_info):
        if not self._entered:
            raise RuntimeError("Cannot exit %r without entering first" % self)
        self._module.filters[:] = self._filters
        self._module.showwarning = self._showwarning
        _context.log = self._saved_log
        self._module._filters_mutated()
        return None


class deprecated:
    """Indicate that a class, function or overload is deprecated (PEP 702)."""

    def __init__(self, message, /, *, category=DeprecationWarning, stacklevel=1):
        if not isinstance(message, str):
            raise TypeError(f"Expected an object of type str for 'message', not {type(message).__name__!r}")
        self.message = message
        self.category = category
        self.stacklevel = stacklevel

    def __call__(self, arg, /):
        msg = self.message
        category = self.category
        stacklevel = self.stacklevel
        if category is None:
            arg.__deprecated__ = msg
            return arg
        if isinstance(arg, type):
            original_init = arg.__init__

            def __init__(self, *args, **kwargs):
                warn(msg, category=category, stacklevel=stacklevel + 1)
                original_init(self, *args, **kwargs)
                return

            arg.__init__ = __init__
            arg.__deprecated__ = msg
            return arg
        if callable(arg):
            def wrapper(*args, **kwargs):
                warn(msg, category=category, stacklevel=stacklevel + 1)
                result = arg(*args, **kwargs)
                return result

            wrapper.__name__ = getattr(arg, "__name__", "wrapper")
            wrapper.__qualname__ = getattr(arg, "__qualname__", wrapper.__name__)
            wrapper.__doc__ = getattr(arg, "__doc__", None)
            wrapper.__deprecated__ = msg
            arg.__deprecated__ = msg
            return wrapper
        raise TypeError(f"@deprecated decorator with non-None category must be applied to a class or callable, not {arg!r}")


def _setup_defaults():
    filterwarnings("default", category=DeprecationWarning, module="__main__", append=1)
    simplefilter("ignore", category=DeprecationWarning, append=1)
    simplefilter("ignore", category=PendingDeprecationWarning, append=1)
    simplefilter("ignore", category=ImportWarning, append=1)
    simplefilter("ignore", category=ResourceWarning, append=1)
    return


_setup_defaults()
