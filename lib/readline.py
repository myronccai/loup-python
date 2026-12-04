"""Importing this module enables command line editing using libedit readline."""

# loup-python's version of CPython's C module readline (Modules/readline.c)
# as built on macOS over libedit, without libedit: loup-python cannot give
# the C library a Python function to call back (a completer, a hook), so
# there is no line editing and input() reads a plain line. What is kept is
# the history (add_history, the history file in libedit's format, ...) and
# the settings (completer, delimiters, hooks), which programs such as
# rlcompleter and the interactive console set and read back.

backend = "editline"
_READLINE_VERSION = 0x0402
_READLINE_RUNTIME_VERSION = 0x0402
_READLINE_LIBRARY_VERSION = "EditLine wrapper"

# libedit's history file starts with this line; each entry follows on a
# line, with spaces, tabs, newlines and backslashes as octal escapes.
_HEADER = "_HiStOrY_V2_"

_history = []
_history_length = -1
_completer = None
_completer_delims = " \t\n`~!@#$%^&*()-=+[{]}\\|;:'\",<>/?"
_startup_hook = None
_pre_input_hook = None
_display_hook = None
_auto_history = True


def _encode(line: str) -> str:
    """
        A history entry as libedit writes it (strvis with VIS_WHITE).

        :param line: The entry.

        :returns: The encoded line.
    """
    parts = []
    for ch in line:
        if ch in " \t\n\\":
            parts.append("\\%03o" % ord(ch))
        else:
            parts.append(ch)
    result = "".join(parts)
    return result


def _decode(line: str) -> str:
    """
        A history line as libedit reads it back (octal escapes).

        :param line: The line.

        :returns: The entry.
    """
    parts = []
    i = 0
    while i < len(line):
        ch = line[i]
        digits = line[i + 1:i + 4]
        if ch == "\\" and len(digits) == 3 and all(d in "01234567" for d in digits):
            parts.append(chr(int(digits, 8)))
            i += 4
            continue
        parts.append(ch)
        i += 1
    result = "".join(parts)
    return result


def _filename(filename: object) -> str:
    """
        A history file name; the default is ~/.history.

        :param filename: The argument, or None.

        :returns: The path.
    """
    import os
    if filename is None:
        result = os.path.expanduser("~/.history")
        return result
    result = os.fsdecode(os.fspath(filename))
    return result


def _open_error(exc: OSError) -> OSError:
    """
        The error CPython reports for a history file (errno only).

        :param exc: The error opening the file.

        :returns: The exception.
    """
    result = OSError(exc.errno, exc.strerror)
    return result


def _check_text(value: object) -> str:
    """
        A str argument, as CPython's readline checks it.

        :param value: The argument.

        :returns: The text.
        :raises: TypeError
    """
    if not isinstance(value, str):
        raise TypeError("bad argument type for built-in operation")
    return value


def _index(value: object) -> int:
    """
        An int argument.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    if not hasattr(type(value), "__index__"):
        raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
    result = int(type(value).__index__(value))
    return result


def parse_and_bind(string, /):
    """Execute the init line provided in the string argument."""
    _check_text(value=string)
    return None


def read_init_file(filename=None, /):
    """Execute a readline initialization file.

The default filename is the last filename used."""
    if filename is None:
        return None
    path = _filename(filename=filename)
    try:
        with open(path, "rb"):
            pass
    except OSError:
        raise OSError(-1, "Unknown error: -1") from None
    return None


def read_history_file(filename=None, /):
    """Load a readline history file.

The default filename is ~/.history."""
    path = _filename(filename=filename)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError as exc:
        raise _open_error(exc=exc) from None
    if len(lines) > 0 and lines[0] == _HEADER:
        lines = lines[1:]
    for line in lines:
        _history.append(_decode(line=line))
    return None


def write_history_file(filename=None, /):
    """Save a readline history file.

The default filename is ~/.history."""
    path = _filename(filename=filename)
    entries = _history if _history_length < 0 else _history[max(0, len(_history) - _history_length):]
    text = _HEADER + "\n" + "".join(_encode(line=line) + "\n" for line in entries)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError as exc:
        raise _open_error(exc=exc) from None
    return None


def set_history_length(length, /):
    """Set the maximal number of lines which will be written to the history file.

A negative length is used to inhibit history truncation."""
    global _history_length
    _history_length = _index(value=length)
    return None


def get_history_length():
    """Return the maximum number of lines that will be written to the history file."""
    return _history_length


def set_completion_display_matches_hook(function=None, /):
    """Set or remove the completion display function.

The function is called as
  function(substitution, [matches], longest_match_length)
once each time matches need to be displayed."""
    global _display_hook
    if function is not None and not callable(function):
        raise TypeError("set_completion_display_matches_hook(func): argument not callable")
    _display_hook = function
    return None


def set_startup_hook(function=None, /):
    """Set or remove the function invoked by the rl_startup_hook callback.

The function is called with no arguments just
before readline prints the first prompt."""
    global _startup_hook
    if function is not None and not callable(function):
        raise TypeError("set_startup_hook(func): argument not callable")
    _startup_hook = function
    return None


def set_pre_input_hook(function=None, /):
    """Set or remove the function invoked by the rl_pre_input_hook callback.

The function is called with no arguments after the first prompt
has been printed and just before readline starts reading input
characters."""
    global _pre_input_hook
    if function is not None and not callable(function):
        raise TypeError("set_pre_input_hook(func): argument not callable")
    _pre_input_hook = function
    return None


def get_pre_input_hook():
    """Get the current pre-input hook function."""
    return _pre_input_hook


def set_completer(function=None, /):
    """Set or remove the completer function.

The function is called as function(text, state),
for state in 0, 1, 2, ..., until it returns a non-string.
It should return the next possible completion starting with 'text'."""
    global _completer
    if function is not None and not callable(function):
        raise TypeError("set_completer(func): argument not callable")
    _completer = function
    return None


def get_completer():
    """Get the current completer function."""
    return _completer


def get_completion_type():
    """Get the type of completion being attempted."""
    return 0


def get_begidx():
    """Get the beginning index of the completion scope."""
    return 0


def get_endidx():
    """Get the ending index of the completion scope."""
    return 0


def set_completer_delims(string, /):
    """Set the word delimiters for completion."""
    global _completer_delims
    _completer_delims = _check_text(value=string)
    return None


def get_completer_delims():
    """Get the word delimiters for completion."""
    return _completer_delims


def remove_history_item(pos, /):
    """Remove history item given by its zero-based position."""
    index = _index(value=pos)
    if index < 0 or index >= len(_history):
        raise ValueError(f"No history item at position {index}")
    del _history[index]
    return None


def replace_history_item(pos, line, /):
    """Replaces history item given by its position with contents of line.

pos is zero-based."""
    index = _index(value=pos)
    text = _check_text(value=line)
    if index < 0 or index >= len(_history):
        raise ValueError(f"No history item at position {index}")
    _history[index] = text
    return None


def add_history(string, /):
    """Add an item to the history buffer."""
    _history.append(_check_text(value=string))
    return None


def set_auto_history(enabled, /):
    """Enables or disables automatic history."""
    global _auto_history
    _auto_history = bool(enabled)
    return None


def get_current_history_length():
    """Return the current (not the maximum) length of history."""
    return len(_history)


def get_history_item(index, /):
    """Return the current contents of history item at one-based index."""
    position = _index(value=index)
    if position < 1 or position > len(_history):
        return None
    return _history[position - 1]


def get_line_buffer():
    """Return the current contents of the line buffer."""
    return ""


def insert_text(string, /):
    """Insert text into the line buffer at the cursor position."""
    _check_text(value=string)
    return None


def redisplay():
    """Change what's displayed on the screen to reflect contents of the line buffer."""
    return None


def clear_history():
    """Clear the current readline history."""
    _history.clear()
    return None
