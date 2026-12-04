# loup-python's version of CPython's C module syslog
# (Modules/syslogmodule.c), over the C library's openlog(), syslog(),
# closelog() and setlogmask() (src/posixextra.loup, through _os.ccall). The
# constants are Darwin's. Under `loup run`, which cannot call the C library,
# messages are dropped.

import _os
import sys

LOG_ALERT = 1
LOG_AUTH = 32
LOG_AUTHPRIV = 80
LOG_CONS = 2
LOG_CRIT = 2
LOG_CRON = 72
LOG_DAEMON = 24
LOG_DEBUG = 7
LOG_EMERG = 0
LOG_ERR = 3
LOG_FTP = 88
LOG_INFO = 6
LOG_INSTALL = 112
LOG_KERN = 0
LOG_LAUNCHD = 192
LOG_LOCAL0 = 128
LOG_LOCAL1 = 136
LOG_LOCAL2 = 144
LOG_LOCAL3 = 152
LOG_LOCAL4 = 160
LOG_LOCAL5 = 168
LOG_LOCAL6 = 176
LOG_LOCAL7 = 184
LOG_LPR = 48
LOG_MAIL = 16
LOG_NDELAY = 8
LOG_NETINFO = 96
LOG_NEWS = 56
LOG_NOTICE = 5
LOG_NOWAIT = 16
LOG_ODELAY = 4
LOG_PERROR = 32
LOG_PID = 1
LOG_RAS = 120
LOG_REMOTEAUTH = 104
LOG_SYSLOG = 40
LOG_USER = 8
LOG_UUCP = 64
LOG_WARNING = 4

# Whether openlog() was called (syslog() calls it first otherwise).
_log_open = False


def _int(value: object) -> int:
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


def _default_ident() -> object:
    """
        The ident CPython uses when none is given: the base name of
        sys.argv[0].

        :returns: The name, or None.
    """
    argv = getattr(sys, "argv", None)
    if not isinstance(argv, list) or len(argv) == 0 or not isinstance(argv[0], str):
        return None
    name = argv[0]
    if name == "":
        return None
    result = name.rpartition("/")[2]
    return result


def openlog(ident=None, logoption=0, facility=LOG_USER):
    """Set logging options of subsequent syslog() calls."""
    global _log_open
    if ident is not None and not isinstance(ident, str):
        raise TypeError(f"openlog() argument 'ident' must be str, not {type(ident).__name__}")
    option = _int(value=logoption)
    where = _int(value=facility)
    if ident is None:
        ident = _default_ident()
    if ident is None:
        _os.ccall("slopen", option, where, 0)
    else:
        _os.ccall("slopen", option, where, 1, ident.encode("utf-8"))
    _log_open = True
    return None


def syslog(*args):
    """syslog([priority=LOG_INFO,] message)
Send the string message to the system logger."""
    if len(args) == 1:
        priority = LOG_INFO
        message = args[0]
    elif len(args) == 2:
        priority = _int(value=args[0])
        message = args[1]
    else:
        raise TypeError("syslog.syslog requires 1 to 2 arguments")
    if not isinstance(message, str):
        raise TypeError(f"syslog() argument {len(args)} must be str, not {type(message).__name__}")
    if not _log_open:
        openlog()
    _os.ccall("sllog", priority, message.encode("utf-8"))
    return None


def closelog():
    """Reset the syslog module values and call the system library closelog()."""
    global _log_open
    if _log_open:
        _os.ccall("slclose")
        _log_open = False
    return None


def setlogmask(maskpri, /):
    """Set the priority mask to maskpri and return the previous mask value."""
    mask = _int(value=maskpri)
    code, ints, _ = _os.ccall("slmask", mask)
    if code != 0:
        return 0
    result = ints[0]
    return result


def LOG_MASK(pri, /):
    """Calculates the mask for the individual priority pri."""
    result = 1 << _int(value=pri)
    return result


def LOG_UPTO(pri, /):
    """Calculates the mask for all priorities up to and including pri."""
    result = (1 << (_int(value=pri) + 1)) - 1
    return result
