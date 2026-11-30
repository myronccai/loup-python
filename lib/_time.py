"""
    The calendar side of loup-python's time module (CPython's
    Modules/timemodule.c): struct_time, gmtime, localtime, mktime, asctime,
    ctime, strftime, strptime, the timezone (timezone, altzone, daylight,
    tzname, tzset), thread_time and get_clock_info. The native time module
    loads this module on the first use of one of these names (its module
    __getattr__), so programs that only call time.time() do not.

    localtime, mktime and strftime call the C library natively
    (localtime_r, mktime and strftime, through _os). Under `loup run`, which
    cannot call it, local time is UTC and strftime is written here for the C
    locale.
"""

import _os
import time as _time_module

_MISSING = object()

# The number of fields of struct_time (as _strptime reads it from time).
_STRUCT_TM_ITEMS = 11

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August",
                "September", "October", "November", "December")
_FIELDS = ("tm_year", "tm_mon", "tm_mday", "tm_hour", "tm_min", "tm_sec", "tm_wday", "tm_yday", "tm_isdst")


class struct_time(tuple):
    """The time value as returned by gmtime(), localtime(), and strptime(), and
 accepted by asctime(), mktime() and strftime().  May be considered as a
 sequence of 9 integers.

 Note that several fields' values are not the same as those defined by
 the C language standard for struct tm.  For example, the value of the
 field tm_year is the actual year, not year - 1900.  See individual
 fields' descriptions for details."""

    n_sequence_fields = 9
    n_fields = 11
    n_unnamed_fields = 0
    __match_args__ = _FIELDS

    def __new__(cls, sequence, dict=None):
        values = tuple(sequence)
        if len(values) < 9:
            raise TypeError(f"time.struct_time() takes an at least 9-sequence ({len(values)}-sequence given)")
        if len(values) > 11:
            raise TypeError(f"time.struct_time() takes an at most 11-sequence ({len(values)}-sequence given)")
        self = tuple.__new__(cls, values[:9])
        extra = list(values[9:]) + [None] * (11 - len(values))
        if dict is not None:
            if "tm_zone" in dict:
                extra[0] = dict["tm_zone"]
            if "tm_gmtoff" in dict:
                extra[1] = dict["tm_gmtoff"]
        object.__setattr__(self, "_extra", tuple(extra))
        return self

    def __repr__(self):
        parts = ", ".join(f"{name}={value!r}" for name, value in zip(_FIELDS, self))
        return f"time.struct_time({parts})"

    def __reduce__(self):
        return (struct_time, (tuple(self), {"tm_zone": self.tm_zone, "tm_gmtoff": self.tm_gmtoff}))

    def __setattr__(self, name, value):
        raise AttributeError("readonly attribute")

    @property
    def tm_zone(self):
        """abbreviation of timezone name"""
        return object.__getattribute__(self, "_extra")[0]

    @property
    def tm_gmtoff(self):
        """offset from UTC in seconds"""
        return object.__getattribute__(self, "_extra")[1]


def _make_field(index, doc):
    return property(lambda self: tuple.__getitem__(self, index), doc=doc)


for _index, (_name, _doc) in enumerate(zip(_FIELDS, (
        "year, for example, 1993", "month of year, range [1, 12]", "day of month, range [1, 31]",
        "hours, range [0, 23]", "minutes, range [0, 59]", "seconds, range [0, 61])",
        "day of week, range [0, 6], Monday is 0", "day of year, range [1, 366]",
        "1 if summer time is in effect, 0 if not, and -1 if unknown"))):
    setattr(struct_time, _name, _make_field(_index, _doc))
del _index, _name, _doc
struct_time.__module__ = "time"


def _seconds(secs):
    """
        The whole seconds of a timestamp argument (None for now), rounded
        down as CPython's _PyTime_ObjectToTime_t does.

        :param secs: The argument.

        :returns: The seconds.
        :raises: TypeError, ValueError, OverflowError
    """
    if secs is None:
        secs = _time_module.time()
    if isinstance(secs, float):
        if secs != secs:
            raise ValueError("Invalid value NaN (not a number)")
        if secs in (float("inf"), float("-inf")) or abs(secs) > 9.2e18:
            raise OverflowError("timestamp out of range for platform time_t")
        whole = int(secs // 1)
        return whole
    if not hasattr(secs, "__index__"):
        if hasattr(secs, "__float__"):
            return _seconds(float(secs))
        raise TypeError(f"must be real number, not {type(secs).__name__}")
    whole = secs.__index__()
    if abs(whole) > 9223372036854775807:
        raise OverflowError("timestamp out of range for platform time_t")
    return whole


def _civil_from_days(days):
    """
        The (year, month, day) of a day number (days since 1970-01-01).
    """
    z = days + 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    year = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + 3 if mp < 10 else mp - 9
    if month <= 2:
        year += 1
    return (year, month, day)


def _days_from_civil(year, month, day):
    """
        The day number (days since 1970-01-01) of a date; month may be out
        of range, as mktime() normalizes it.
    """
    year += (month - 1) // 12
    month = (month - 1) % 12 + 1
    y = year - 1 if month <= 2 else year
    era = y // 400
    yoe = y - era * 400
    mp = month - 3 if month > 2 else month + 9
    doy = (153 * mp + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _utc_fields(secs):
    """
        gmtime()'s fields of whole seconds.
    """
    days, rest = divmod(secs, 86400)
    year, month, day = _civil_from_days(days)
    yday = days - _days_from_civil(year, 1, 1) + 1
    hour, rest = divmod(rest, 3600)
    minute, second = divmod(rest, 60)
    return [year, month, day, hour, minute, second, (days + 3) % 7, yday, 0]


def gmtime(seconds=None, /):
    """Convert seconds since the Epoch to a time tuple expressing UTC (a.k.a.
GMT).  When 'seconds' is not passed in, convert the current time instead.

If the platform supports the tm_gmtoff and tm_zone, they are available as
attributes only."""
    fields = _utc_fields(_seconds(seconds))
    return struct_time(fields + ["UTC", 0])


def localtime(seconds=None, /):
    """Convert seconds since the Epoch to a time tuple expressing local time.
When 'seconds' is not passed in, convert the current time instead."""
    secs = _seconds(seconds)
    native = _os.localtime(secs)
    if native is None:
        return struct_time(_utc_fields(secs) + ["UTC", 0])
    fields = native[:9]
    return struct_time(fields + [native[10], native[9]])


def _tuple_fields(value, what):
    """
        The nine fields of a time tuple argument, checked as gettmarg()
        checks them, and its zone and offset.

        :returns: (fields, zone, gmtoff).
        :raises: TypeError
    """
    if not isinstance(value, tuple) or len(value) != 9:
        if isinstance(value, tuple) or isinstance(value, struct_time):
            raise TypeError(f"{what}(): illegal time tuple argument")
        raise TypeError("Tuple or struct_time argument required")
    fields = []
    for item in value:
        if not hasattr(item, "__index__"):
            raise TypeError(f"'{type(item).__name__}' object cannot be interpreted as an integer")
        fields.append(item.__index__())
    zone = value.tm_zone if isinstance(value, struct_time) else None
    gmtoff = value.tm_gmtoff if isinstance(value, struct_time) else None
    return (fields, zone, gmtoff)


def _check(fields):
    """
        CPython's checktm() for strftime() and asctime(), in time tuple
        terms: zero months, days and year days become the first, and fields
        out of range raise ValueError. The fields are changed in place.
    """
    year, month, mday, hour, minute, second, wday, yday, isdst = fields
    if month == 0:
        fields[1] = 1
    elif month < 1 or month > 12:
        raise ValueError("month out of range")
    if mday == 0:
        fields[2] = 1
    elif mday < 0 or mday > 31:
        raise ValueError("day of month out of range")
    if hour < 0 or hour > 23:
        raise ValueError("hour out of range")
    if minute < 0 or minute > 59:
        raise ValueError("minute out of range")
    if second < 0 or second > 61:
        raise ValueError("seconds out of range")
    if wday < -1:
        raise ValueError("day of week out of range")
    # gettmarg() takes (wday + 1) % 7 for C's Sunday-first weekday: -1 is
    # Sunday, and any other value counts modulo 7.
    fields[6] = wday % 7 if wday >= 0 else 6
    if yday == 0:
        fields[7] = 1
    elif yday < 0 or yday > 366:
        raise ValueError("day of year out of range")
    if isdst < -1:
        fields[8] = -1
    elif isdst > 1:
        fields[8] = 1
    return


def mktime(t, /):
    """Convert a time tuple in local time to seconds since the Epoch.
Note that mktime(gmtime(0)) will not generally return zero for most
time zones; instead the returned value will either be equal to that
of the timezone or altzone attributes on the time module."""
    if not isinstance(t, tuple) or len(t) != 9:
        raise TypeError("mktime(): illegal time tuple argument")
    fields, zone, gmtoff = _tuple_fields(t, "mktime")
    native = _os.mktime(fields + [0])
    if native is None:
        year, month, mday, hour, minute, second = fields[:6]
        days = _days_from_civil(year, month, 1) + mday - 1
        native = days * 86400 + hour * 3600 + minute * 60 + second
    return float(native)


def asctime(t=_MISSING, /):
    """Convert a time tuple to a string, e.g. 'Sat Jun 06 16:26:11 1998'.
When the time tuple is not present, current time as returned by localtime()
is used."""
    if t is _MISSING:
        t = localtime()
    if not isinstance(t, tuple):
        raise TypeError("Tuple or struct_time argument required")
    if len(t) != 9:
        raise TypeError("asctime(): illegal time tuple argument")
    fields, zone, gmtoff = _tuple_fields(t, "asctime")
    _check(fields)
    year, month, mday, hour, minute, second, wday = fields[:7]
    return f"{_DAYS[wday]} {_MONTHS[month - 1]}{mday:3d} {hour:02d}:{minute:02d}:{second:02d} {year}"


def ctime(seconds=None, /):
    """Convert a time in seconds since the Epoch to a string in local time.
This is equivalent to asctime(localtime(seconds)). When the time tuple is
not present, current time as returned by localtime() is used."""
    return asctime(localtime(seconds))


def strftime(format, t=_MISSING, /):
    """Convert a time tuple to a string according to a format specification.
See the library reference manual for formatting codes. When the time tuple
is not present, current time as returned by localtime() is used."""
    if not isinstance(format, str):
        raise TypeError(f"strftime() argument 1 must be str, not {type(format).__name__}")
    if t is _MISSING:
        t = localtime()
    if not isinstance(t, tuple):
        raise TypeError("Tuple or struct_time argument required")
    if len(t) != 9:
        raise TypeError("strftime(): illegal time tuple argument")
    fields, zone, gmtoff = _tuple_fields(t, "strftime")
    _check(fields)
    if zone is None:
        zone = tzname[1 if fields[8] > 0 else 0]
    if gmtoff is None:
        gmtoff = -(altzone if fields[8] > 0 else timezone)
    native = _os.strftime(format, fields + [gmtoff], zone)
    if native is not None:
        return native
    return _format_c_locale(format, fields, zone, gmtoff)


def _format_c_locale(format, fields, zone, gmtoff):
    """
        strftime() in the C locale, for `loup run` (no C library).
    """
    year, month, mday, hour, minute, second, wday, yday, isdst = fields
    sunday_first = (wday + 1) % 7
    week_sun = (yday + 6 - sunday_first) // 7
    week_mon = (yday + 6 - wday) // 7
    hour12 = hour % 12 or 12
    sign = "-" if gmtoff < 0 else "+"
    offset = abs(gmtoff)
    codes = {
        "a": _DAYS[wday], "A": _DAY_NAMES[wday], "b": _MONTHS[month - 1], "h": _MONTHS[month - 1],
        "B": _MONTH_NAMES[month - 1], "d": f"{mday:02d}", "e": f"{mday:2d}", "H": f"{hour:02d}",
        "I": f"{hour12:02d}", "j": f"{yday:03d}", "m": f"{month:02d}", "M": f"{minute:02d}",
        "p": "AM" if hour < 12 else "PM", "S": f"{second:02d}", "U": f"{week_sun:02d}",
        "w": str(sunday_first), "W": f"{week_mon:02d}", "y": f"{year % 100:02d}", "Y": str(year),
        "C": f"{year // 100:02d}", "Z": zone, "z": f"{sign}{offset // 3600:02d}{offset % 3600 // 60:02d}",
        "u": str(wday + 1), "k": f"{hour:2d}", "l": f"{hour12:2d}", "n": "\n", "t": "\t", "%": "%",
    }
    codes["D"] = f"{codes['m']}/{codes['d']}/{codes['y']}"
    codes["x"] = codes["D"]
    codes["T"] = f"{codes['H']}:{codes['M']}:{codes['S']}"
    codes["X"] = codes["T"]
    codes["R"] = f"{codes['H']}:{codes['M']}"
    codes["F"] = f"{year}-{codes['m']}-{codes['d']}"
    codes["r"] = f"{codes['I']}:{codes['M']}:{codes['S']} {codes['p']}"
    codes["c"] = f"{codes['a']} {codes['b']} {codes['e']} {codes['T']} {year}"
    out = []
    index = 0
    while index < len(format):
        char = format[index]
        if char == "%" and index + 1 < len(format):
            code = format[index + 1]
            out.append(codes.get(code, "%" + code))
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def strptime(string, format="%a %b %d %H:%M:%S %Y", /):
    """Parse a string to a time tuple according to a format specification.
See the library reference manual for formatting codes (same as
strftime())."""
    import _strptime
    return _strptime._strptime_time(string, format)


def _zone_values():
    """
        timezone, altzone, daylight and tzname, from the local times of
        January and July this year, as CPython's init_timezone() finds them.
    """
    year_seconds = (365 * 24 + 6) * 3600
    start = (int(_time_module.time()) // year_seconds) * year_seconds
    january = _os.localtime(start)
    july = _os.localtime(start + year_seconds // 2)
    if january is None or july is None:
        return (0, 0, 0, ("UTC", "UTC"))
    jan_zone, jan_name = -january[9], january[10]
    july_zone, july_name = -july[9], july[10]
    if jan_zone < july_zone:
        # DST is reversed in the southern hemisphere.
        return (july_zone, jan_zone, int(jan_zone != july_zone), (july_name, jan_name))
    return (jan_zone, july_zone, int(jan_zone != july_zone), (jan_name, july_name))


timezone, altzone, daylight, tzname = _zone_values()


def tzset():
    """Initialize, or reinitialize, the local timezone to the value stored in
os.environ['TZ']. The TZ environment variable should be specified in
standard Unix timezone format as documented in the tzset man page
(eg. 'US/Eastern', 'Europe/Amsterdam'). Unknown timezones will silently
fall back to UTC. If the TZ environment variable is not set, the local
timezone is set to the systems best guess of wallclock time.
Changing the TZ environment variable without calling tzset *may* change
the local timezone used by methods such as localtime, but this behaviour
should not be relied on."""
    global timezone, altzone, daylight, tzname
    _os.tzset()
    timezone, altzone, daylight, tzname = _zone_values()
    for name, value in (("timezone", timezone), ("altzone", altzone), ("daylight", daylight), ("tzname", tzname)):
        setattr(_time_module, name, value)
    return None


def thread_time():
    """Thread time for profiling: sum of the kernel and user-space CPU time.
(loup-python has one thread, so this is the process time.)"""
    return _time_module.process_time()


def thread_time_ns():
    """Thread time for profiling as nanoseconds:
sum of the kernel and user-space CPU time."""
    return _time_module.process_time_ns()


_CLOCKS = {
    "time": ("clock_gettime(CLOCK_REALTIME)", False, True, 1.0000000000000002e-06),
    "monotonic": ("mach_absolute_time()", True, False, 4.166666666666666e-08),
    "perf_counter": ("mach_absolute_time()", True, False, 4.166666666666666e-08),
    "process_time": ("clock_gettime(CLOCK_PROCESS_CPUTIME_ID)", True, False, 1.0000000000000002e-06),
    "thread_time": ("clock_gettime(CLOCK_THREAD_CPUTIME_ID)", True, False, 4.2000000000000006e-08),
}


def get_clock_info(name, /):
    """Get information of the specified clock."""
    if name not in _CLOCKS:
        raise ValueError("unknown clock")
    from types import SimpleNamespace
    implementation, monotonic, adjustable, resolution = _CLOCKS[name]
    return SimpleNamespace(implementation=implementation, monotonic=monotonic,
                           adjustable=adjustable, resolution=resolution)
