"""Implementation module for socket operations.

See the socket module for documentation."""

# loup-python's version of CPython's C module _socket
# (Modules/socketmodule.c), which CPython's socket module is built on. The
# system calls are the C library's (src/posixnative.loup, through the
# native _os module); this module builds and parses the socket addresses
# (Darwin's layouts, with their sa_len byte) and C structures, and does
# CPython's argument checks and timeouts: a socket with a timeout is
# non-blocking, and each call waits with poll() for at most what is left
# of it. The constants are Darwin's. inet_aton, inet_pton and inet_ntop
# are written in Python after the BSD C library's. Not provided: sendmsg,
# recvmsg, sethostname and CAPI. `loup run` cannot call the C library:
# there the constants and the conversion functions work, and making a
# socket or a name lookup raises OSError (ENOSYS).

import _os

_NATIVE = _os.native()

_CONSTANTS = {
    "AF_APPLETALK": 16, "AF_DECnet": 12, "AF_INET": 2, "AF_INET6": 30, "AF_IPX": 23, "AF_LINK": 18,
    "AF_ROUTE": 17, "AF_SNA": 11, "AF_SYSTEM": 32, "AF_UNIX": 1, "AF_UNSPEC": 0, "AI_ADDRCONFIG": 1024,
    "AI_ALL": 256, "AI_CANONNAME": 2, "AI_DEFAULT": 1536, "AI_MASK": 5127, "AI_NUMERICHOST": 4,
    "AI_NUMERICSERV": 4096, "AI_PASSIVE": 1, "AI_V4MAPPED": 2048, "AI_V4MAPPED_CFG": 512, "EAI_ADDRFAMILY": 1,
    "EAI_AGAIN": 2, "EAI_BADFLAGS": 3, "EAI_BADHINTS": 12, "EAI_FAIL": 4, "EAI_FAMILY": 5, "EAI_MAX": 15,
    "EAI_MEMORY": 6, "EAI_NODATA": 7, "EAI_NONAME": 8, "EAI_OVERFLOW": 14, "EAI_PROTOCOL": 13,
    "EAI_SERVICE": 9, "EAI_SOCKTYPE": 10, "EAI_SYSTEM": 11, "ETHERTYPE_ARP": 2054, "ETHERTYPE_IP": 2048,
    "ETHERTYPE_IPV6": 34525, "ETHERTYPE_VLAN": 33024, "INADDR_ALLHOSTS_GROUP": 3758096385, "INADDR_ANY": 0,
    "INADDR_BROADCAST": 4294967295, "INADDR_LOOPBACK": 2130706433, "INADDR_MAX_LOCAL_GROUP": 3758096639,
    "INADDR_NONE": 4294967295, "INADDR_UNSPEC_GROUP": 3758096384, "IPPORT_RESERVED": 1024,
    "IPPORT_USERRESERVED": 5000, "IPPROTO_AH": 51, "IPPROTO_DSTOPTS": 60, "IPPROTO_EGP": 8, "IPPROTO_EON": 80,
    "IPPROTO_ESP": 50, "IPPROTO_FRAGMENT": 44, "IPPROTO_GGP": 3, "IPPROTO_GRE": 47, "IPPROTO_HELLO": 63,
    "IPPROTO_HOPOPTS": 0, "IPPROTO_ICMP": 1, "IPPROTO_ICMPV6": 58, "IPPROTO_IDP": 22, "IPPROTO_IGMP": 2,
    "IPPROTO_IP": 0, "IPPROTO_IPCOMP": 108, "IPPROTO_IPIP": 4, "IPPROTO_IPV4": 4, "IPPROTO_IPV6": 41,
    "IPPROTO_MAX": 256, "IPPROTO_ND": 77, "IPPROTO_NONE": 59, "IPPROTO_PIM": 103, "IPPROTO_PUP": 12,
    "IPPROTO_RAW": 255, "IPPROTO_ROUTING": 43, "IPPROTO_RSVP": 46, "IPPROTO_SCTP": 132, "IPPROTO_TCP": 6,
    "IPPROTO_TP": 29, "IPPROTO_UDP": 17, "IPPROTO_XTP": 36, "IPV6_CHECKSUM": 26, "IPV6_DONTFRAG": 62,
    "IPV6_DSTOPTS": 50, "IPV6_HOPLIMIT": 47, "IPV6_HOPOPTS": 49, "IPV6_JOIN_GROUP": 12, "IPV6_LEAVE_GROUP": 13,
    "IPV6_MULTICAST_HOPS": 10, "IPV6_MULTICAST_IF": 9, "IPV6_MULTICAST_LOOP": 11, "IPV6_NEXTHOP": 48,
    "IPV6_PATHMTU": 44, "IPV6_PKTINFO": 46, "IPV6_RECVDSTOPTS": 40, "IPV6_RECVHOPLIMIT": 37,
    "IPV6_RECVHOPOPTS": 39, "IPV6_RECVPATHMTU": 43, "IPV6_RECVPKTINFO": 61, "IPV6_RECVRTHDR": 38,
    "IPV6_RECVTCLASS": 35, "IPV6_RTHDR": 51, "IPV6_RTHDRDSTOPTS": 57, "IPV6_RTHDR_TYPE_0": 0,
    "IPV6_TCLASS": 36, "IPV6_UNICAST_HOPS": 4, "IPV6_USE_MIN_MTU": 42, "IPV6_V6ONLY": 27,
    "IP_ADD_MEMBERSHIP": 12, "IP_ADD_SOURCE_MEMBERSHIP": 70, "IP_BLOCK_SOURCE": 72,
    "IP_DEFAULT_MULTICAST_LOOP": 1, "IP_DEFAULT_MULTICAST_TTL": 1, "IP_DROP_MEMBERSHIP": 13,
    "IP_DROP_SOURCE_MEMBERSHIP": 71, "IP_HDRINCL": 2, "IP_MAX_MEMBERSHIPS": 4095, "IP_MULTICAST_IF": 9,
    "IP_MULTICAST_LOOP": 11, "IP_MULTICAST_TTL": 10, "IP_OPTIONS": 1, "IP_PKTINFO": 26, "IP_RECVDSTADDR": 7,
    "IP_RECVOPTS": 5, "IP_RECVRETOPTS": 6, "IP_RECVTOS": 27, "IP_RECVTTL": 24, "IP_RETOPTS": 8, "IP_TOS": 3,
    "IP_TTL": 4, "IP_UNBLOCK_SOURCE": 73, "LOCAL_PEERCRED": 1, "MSG_CTRUNC": 32, "MSG_DONTROUTE": 4,
    "MSG_DONTWAIT": 128, "MSG_EOF": 256, "MSG_EOR": 8, "MSG_NOSIGNAL": 524288, "MSG_OOB": 1, "MSG_PEEK": 2,
    "MSG_TRUNC": 16, "MSG_WAITALL": 64, "NI_DGRAM": 16, "NI_MAXHOST": 1025, "NI_MAXSERV": 32, "NI_NAMEREQD": 4,
    "NI_NOFQDN": 1, "NI_NUMERICHOST": 2, "NI_NUMERICSERV": 8, "PF_SYSTEM": 32, "SCM_CREDS": 3, "SCM_RIGHTS": 1,
    "SHUT_RD": 0, "SHUT_RDWR": 2, "SHUT_WR": 1, "SOCK_DGRAM": 2, "SOCK_RAW": 3, "SOCK_RDM": 4,
    "SOCK_SEQPACKET": 5, "SOCK_STREAM": 1, "SOL_IP": 0, "SOL_SOCKET": 65535, "SOL_TCP": 6, "SOL_UDP": 17,
    "SOMAXCONN": 128, "SO_ACCEPTCONN": 2, "SO_BINDTODEVICE": 4404, "SO_BROADCAST": 32, "SO_DEBUG": 1,
    "SO_DONTROUTE": 16, "SO_ERROR": 4103, "SO_KEEPALIVE": 8, "SO_LINGER": 128, "SO_OOBINLINE": 256,
    "SO_RCVBUF": 4098, "SO_RCVLOWAT": 4100, "SO_RCVTIMEO": 4102, "SO_REUSEADDR": 4, "SO_REUSEPORT": 512,
    "SO_SNDBUF": 4097, "SO_SNDLOWAT": 4099, "SO_SNDTIMEO": 4101, "SO_TYPE": 4104, "SO_USELOOPBACK": 64,
    "SYSPROTO_CONTROL": 2, "TCP_CONNECTION_INFO": 262, "TCP_FASTOPEN": 261, "TCP_KEEPALIVE": 16,
    "TCP_KEEPCNT": 258, "TCP_KEEPINTVL": 257, "TCP_MAXSEG": 2, "TCP_NODELAY": 1, "TCP_NOTSENT_LOWAT": 513,
}

globals().update(_CONSTANTS)
del _CONSTANTS

has_ipv6 = True

error = OSError
timeout = TimeoutError


class herror(OSError):
    pass


class gaierror(OSError):
    pass


herror.__module__ = "socket"
gaierror.__module__ = "socket"

_ENOSYS = 78
_EBADF = 9
_EINTR = 4
_EAGAIN = 35
_EINPROGRESS = 36
_ECONNRESET = 54
_ENXIO = 6
_POLLIN = 1
_POLLOUT = 4

# The default timeout for new sockets (None: blocking).
_default_timeout = None


def _need_native() -> None:
    """
        Raises OSError (ENOSYS) under `loup run`, which has no sockets.

        :raises: OSError
    """
    if not _NATIVE:
        raise OSError(_ENOSYS, "Function not implemented")
    return


def _index(value: object) -> int:
    """
        An integer argument, through __index__.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError
    """
    if isinstance(value, int):
        result = int(value)
        return result
    method = getattr(type(value), "__index__", None)
    if method is None:
        msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(msg)
    result = method(value)
    return result


def _c_int(value: object) -> int:
    """
        A C int argument.

        :param value: The argument.

        :returns: The int.
        :raises: TypeError, OverflowError
    """
    result = _index(value=value)
    if result > 0x7FFFFFFF:
        raise OverflowError("signed integer is greater than maximum")
    if result < -0x80000000:
        raise OverflowError("signed integer is less than minimum")
    return result


def _bytes_like(data: object) -> bytes:
    """
        A bytes-like argument as bytes.

        :param data: The argument.

        :returns: The bytes.
        :raises: TypeError
    """
    if isinstance(data, bytes):
        return data
    if isinstance(data, (bytearray, memoryview)):
        result = bytes(data)
        return result
    msg = f"a bytes-like object is required, not '{type(data).__name__}'"
    raise TypeError(msg)


def _timeout_value(value: object) -> object:
    """
        A timeout in seconds, as CPython's socket_parse_timeout takes it.

        :param value: None or a real number.

        :returns: None or a float that is not negative.
        :raises: TypeError, ValueError
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        seconds = float(value)
    else:
        method = getattr(type(value), "__float__", None)
        if method is None:
            method = getattr(type(value), "__index__", None)
        if method is None:
            msg = f"must be real number, not {type(value).__name__}"
            raise TypeError(msg)
        seconds = float(method(value))
    if seconds != seconds:
        raise ValueError("Invalid value NaN (not a number)")
    if seconds < 0:
        raise ValueError("Timeout value out of range")
    return seconds


# ------------------------------------------------------------ conversions

def htons(x: int, /) -> int:
    """Convert a 16-bit unsigned integer from host to network byte order."""
    value = _index(value=x)
    if value < 0:
        raise ValueError("Cannot convert negative int")
    if value > 0xFFFF:
        raise OverflowError("Python int too large for C uint16_t")
    result = ((value & 0xFF) << 8) | (value >> 8)
    return result


def ntohs(x: int, /) -> int:
    """Convert a 16-bit unsigned integer from network to host byte order."""
    value = _index(value=x)
    if value < 0:
        raise ValueError("Cannot convert negative int")
    if value > 0xFFFF:
        raise OverflowError("Python int too large for C uint16_t")
    result = ((value & 0xFF) << 8) | (value >> 8)
    return result


def htonl(x: int, /) -> int:
    """Convert a 32-bit unsigned integer from host to network byte order."""
    value = _index(value=x)
    if value < 0:
        raise ValueError("Cannot convert negative int")
    if value > 0xFFFFFFFF:
        raise OverflowError("Python int too large for C uint32_t")
    result = int.from_bytes(value.to_bytes(4, "little"), "big")
    return result


def ntohl(x: int, /) -> int:
    """Convert a 32-bit unsigned integer from network to host byte order."""
    value = _index(value=x)
    if value < 0:
        raise ValueError("Cannot convert negative int")
    if value > 0xFFFFFFFF:
        raise OverflowError("Python int too large for C uint32_t")
    result = int.from_bytes(value.to_bytes(4, "little"), "big")
    return result


def _aton(text: str) -> object:
    """
        The BSD C library's inet_aton(): dotted parts in decimal, octal
        (leading 0) or hex (leading 0x), the last part filling the rest of
        the address.

        :param text: The string.

        :returns: The 4 bytes, or None when it is not an address.
    """
    end = len(text)
    while end > 0 and text[end - 1] in " \t\n\r\f\v":
        end -= 1
    body = text[:end]
    if len(body) == 0 or any(ch in " \t\n\r\f\v" for ch in body):
        return None
    parts = body.split(".")
    if len(parts) > 4:
        return None
    values = []
    for part in parts:
        if len(part) == 0:
            return None
        base = 10
        digits = part
        if part[:2] in ("0x", "0X"):
            base = 16
            digits = part[2:]
        elif part[0] == "0" and len(part) > 1:
            base = 8
            digits = part[1:]
        allowed = "0123456789abcdefABCDEF"[:22] if base == 16 else "01234567" if base == 8 else "0123456789"
        if any(ch not in allowed for ch in digits):
            return None
        value = int(digits, base) if len(digits) > 0 else 0
        values.append(value)
    limits = {1: (0xFFFFFFFF,), 2: (0xFF, 0xFFFFFF), 3: (0xFF, 0xFF, 0xFFFF), 4: (0xFF, 0xFF, 0xFF, 0xFF)}
    for value, limit in zip(values, limits[len(values)]):
        if value > limit:
            return None
    total = 0
    if len(values) == 1:
        total = values[0]
    elif len(values) == 2:
        total = (values[0] << 24) | values[1]
    elif len(values) == 3:
        total = (values[0] << 24) | (values[1] << 16) | values[2]
    else:
        total = (values[0] << 24) | (values[1] << 16) | (values[2] << 8) | values[3]
    result = total.to_bytes(4, "big")
    return result


def inet_aton(string: str, /) -> bytes:
    """Convert an IP address in string format (123.45.67.89) to the 32-bit packed binary format used in low-level network functions."""
    if not isinstance(string, str):
        msg = f"inet_aton() argument 1 must be str, not {type(string).__name__}"
        raise TypeError(msg)
    result = _aton(text=string)
    if result is None:
        raise OSError("illegal IP address string passed to inet_aton")
    return result


def inet_ntoa(packed_ip: object, /) -> str:
    """Convert an IP address from 32-bit packed binary format to string format."""
    data = _bytes_like(data=packed_ip)
    if len(data) != 4:
        raise OSError("packed IP wrong length for inet_ntoa")
    result = ".".join(str(b) for b in data)
    return result


def _pton4(text: str) -> object:
    """
        inet_pton() for AF_INET: four decimal parts.

        :param text: The string.

        :returns: The 4 bytes, or None.
    """
    parts = text.split(".")
    if len(parts) != 4:
        return None
    out = []
    for part in parts:
        if len(part) == 0 or any(ch not in "0123456789" for ch in part):
            return None
        value = int(part)
        if value > 255:
            return None
        out.append(value)
    result = bytes(out)
    return result


def _pton6(text: str) -> object:
    """
        inet_pton() for AF_INET6, as the BIND code in the C library parses
        it: up to 8 hex groups, one "::", and a dotted IPv4 address last.

        :param text: The string.

        :returns: The 16 bytes, or None.
    """
    if text.startswith(":") and not text.startswith("::"):
        return None
    if text.endswith(":") and not text.endswith("::"):
        return None
    halves = text.split("::")
    if len(halves) > 2:
        return None
    groups = []
    for half in halves:
        words = []
        if len(half) > 0:
            pieces = half.split(":")
            for index, piece in enumerate(pieces):
                if "." in piece:
                    if index != len(pieces) - 1 or half is not halves[-1]:
                        return None
                    four = _pton4(text=piece)
                    if four is None:
                        return None
                    words.append((four[0] << 8) | four[1])
                    words.append((four[2] << 8) | four[3])
                    continue
                if len(piece) == 0 or len(piece) > 4:
                    return None
                if any(ch not in "0123456789abcdefABCDEF" for ch in piece):
                    return None
                words.append(int(piece, 16))
        groups.append(words)
    if len(groups) == 1:
        if len(groups[0]) != 8:
            return None
        words = groups[0]
    else:
        missing = 8 - len(groups[0]) - len(groups[1])
        if missing < 1:
            return None
        words = groups[0] + [0] * missing + groups[1]
    result = b"".join(word.to_bytes(2, "big") for word in words)
    return result


def inet_pton(address_family: int, ip_string: str, /) -> bytes:
    """Convert an IP address from string format to a packed string suitable for use with low-level network functions."""
    family = _c_int(value=address_family)
    if not isinstance(ip_string, str):
        msg = f"inet_pton() argument 2 must be str, not {type(ip_string).__name__}"
        raise TypeError(msg)
    if family == AF_INET:
        result = _pton4(text=ip_string)
    elif family == AF_INET6:
        result = _pton6(text=ip_string)
    else:
        raise OSError(47, "Address family not supported by protocol family")
    if result is None:
        raise OSError("illegal IP address string passed to inet_pton")
    return result


def _ntop6(data: bytes) -> str:
    """
        inet_ntop() for AF_INET6, as the BIND code in the C library writes
        it: the longest run of two or more zero groups becomes "::", and an
        IPv4-compatible or IPv4-mapped address ends in dotted form.

        :param data: The 16 bytes.

        :returns: The text.
    """
    words = [(data[i] << 8) | data[i + 1] for i in range(0, 16, 2)]
    best_base, best_len = -1, 0
    cur_base, cur_len = -1, 0
    for i in range(8):
        if words[i] == 0:
            if cur_base == -1:
                cur_base, cur_len = i, 1
            else:
                cur_len += 1
        elif cur_base != -1:
            if best_base == -1 or cur_len > best_len:
                best_base, best_len = cur_base, cur_len
            cur_base = -1
    if cur_base != -1 and (best_base == -1 or cur_len > best_len):
        best_base, best_len = cur_base, cur_len
    if best_base != -1 and best_len < 2:
        best_base = -1
    out = []
    for i in range(8):
        if best_base != -1 and best_base <= i < best_base + best_len:
            if i == best_base:
                out.append(":")
            continue
        if i != 0:
            out.append(":")
        if i == 6 and best_base == 0 and (best_len == 6 or (best_len == 5 and words[5] == 0xFFFF)):
            out.append(".".join(str(b) for b in data[12:16]))
            break
        out.append(format(words[i], "x"))
    if best_base != -1 and best_base + best_len == 8:
        out.append(":")
    result = "".join(out)
    return result


def inet_ntop(address_family: int, packed_ip: object, /) -> str:
    """Convert a packed IP address of the given family to string format."""
    family = _c_int(value=address_family)
    data = _bytes_like(data=packed_ip)
    if family == AF_INET:
        if len(data) != 4:
            raise ValueError("invalid length of packed IP address string")
        result = ".".join(str(b) for b in data)
        return result
    if family == AF_INET6:
        if len(data) != 16:
            raise ValueError("invalid length of packed IP address string")
        result = _ntop6(data=data)
        return result
    msg = f"unknown address family {family}"
    raise ValueError(msg)


def CMSG_LEN(length: int, /) -> int:
    """Return the total length, without trailing padding, of an ancillary data item with associated data of the given length."""
    value = _index(value=length)
    if value < 0 or value > 0x7FFFFFFF - 12:
        raise OverflowError("CMSG_LEN() argument out of range")
    result = 12 + value
    return result


def CMSG_SPACE(length: int, /) -> int:
    """Return the buffer size needed for recvmsg() to receive an ancillary data item with associated data of the given length, along with any trailing padding."""
    value = _index(value=length)
    if value < 0 or value > 0x7FFFFFFF - 16:
        raise OverflowError("CMSG_SPACE() argument out of range")
    result = 12 + ((value + 3) & ~3)
    return result


# ------------------------------------------------------------ addresses

def _host_bytes(host: object) -> bytes:
    """
        A host name argument (idna_converter).

        :param host: A str, bytes or bytearray.

        :returns: The name's bytes.
        :raises: TypeError
    """
    if isinstance(host, (bytes, bytearray)):
        data = bytes(host)
    elif isinstance(host, str):
        if host.isascii():
            data = host.encode("ascii")
        else:
            try:
                data = host.encode("idna")
            except (UnicodeError, LookupError):
                raise TypeError("encoding of hostname failed") from None
    else:
        msg = f"str, bytes or bytearray expected, not {type(host).__name__}"
        raise TypeError(msg)
    if b"\0" in data:
        raise TypeError("host name must not contain null character")
    return data


def _gai_error(code: int) -> OSError:
    """
        The exception for a getaddrinfo() or getnameinfo() failure.

        :param code: The EAI_* code, or -errno for EAI_SYSTEM.

        :returns: gaierror, or OSError.
    """
    if code < 0:
        import posix
        result = OSError(-code, posix.strerror(-code))
        return result
    result = gaierror(code, _os.sock_gai_text(code))
    return result


def _addrinfo(host: object, port: object, family: int, kind: int, proto: int, flags: int) -> list:
    """
        The C library's getaddrinfo().

        :returns: (family, type, proto, canonname, address bytes) entries.
        :raises: gaierror
    """
    _need_native()
    data = _os.sock_getaddrinfo(host, port, family, kind, proto, flags)
    if isinstance(data, int):
        raise _gai_error(code=data)
    entries = []
    at = 0
    while at < len(data):
        fam = int.from_bytes(data[at:at + 4], "little", signed=True)
        typ = int.from_bytes(data[at + 4:at + 8], "little", signed=True)
        pro = int.from_bytes(data[at + 8:at + 12], "little", signed=True)
        at += 12
        n = int.from_bytes(data[at:at + 4], "little")
        canon = data[at + 4:at + 4 + n].decode("utf-8", "replace")
        at += 4 + n
        n = int.from_bytes(data[at:at + 4], "little")
        addr = data[at + 4:at + 4 + n]
        at += 4 + n
        entries.append((fam, typ, pro, canon, addr))
    return entries


def _setipaddr(name: bytes, family: int) -> tuple:
    """
        A host name or address as CPython's setipaddr() resolves it.

        :param name: The name's bytes.
        :param family: AF_INET, AF_INET6 or AF_UNSPEC.

        :returns: (family, packed address).
        :raises: OSError, gaierror
    """
    text = name.decode("latin-1")
    if len(name) == 0:
        entries = _addrinfo(host=None, port=b"0", family=family, kind=SOCK_DGRAM, proto=0, flags=AI_PASSIVE)
        if len(entries) > 1:
            raise OSError("wildcard resolved to multiple address")
        result = _unpack_ip(addr=entries[0][4])
        return result
    if text in ("255.255.255.255", "<broadcast>"):
        if family != AF_INET and family != AF_UNSPEC:
            raise OSError("address family mismatched")
        result = (AF_INET, b"\xff\xff\xff\xff")
        return result
    if family in (AF_UNSPEC, AF_INET):
        packed = _pton4(text=text)
        if packed is not None:
            result = (AF_INET, packed)
            return result
    if family in (AF_UNSPEC, AF_INET6) and "%" not in text:
        packed = _pton6(text=text)
        if packed is not None:
            result = (AF_INET6, packed)
            return result
    if family in (AF_UNSPEC, AF_INET):
        packed = _aton(text=text)
        if packed is not None and packed != b"\xff\xff\xff\xff":
            result = (AF_INET, packed)
            return result
    try:
        entries = _addrinfo(host=name, port=None, family=family, kind=0, proto=0, flags=0)
    except gaierror as exc:
        if exc.errno != EAI_NONAME or family != AF_UNSPEC:
            raise
        entries = _addrinfo(host=name, port=None, family=AF_INET, kind=0, proto=0, flags=0)
    result = _unpack_ip(addr=entries[0][4])
    return result


def _unpack_ip(addr: bytes) -> tuple:
    """
        The family and packed address of an AF_INET or AF_INET6 socket
        address.

        :param addr: The socket address.

        :returns: (family, packed address).
        :raises: OSError
    """
    family = addr[1]
    if family == AF_INET:
        result = (AF_INET, addr[4:8])
        return result
    if family == AF_INET6:
        result = (AF_INET6, addr[8:24])
        return result
    raise OSError("unknown address family")


def _pack_inet(packed: bytes, port: int) -> bytes:
    """
        A struct sockaddr_in.
    """
    data = bytes([16, AF_INET]) + port.to_bytes(2, "big") + packed + bytes(8)
    return data


def _pack_inet6(packed: bytes, port: int, flowinfo: int, scope_id: int) -> bytes:
    """
        A struct sockaddr_in6 (flowinfo in network order, scope_id in host
        order).
    """
    data = (bytes([28, AF_INET6]) + port.to_bytes(2, "big") + flowinfo.to_bytes(4, "big") + packed
            + scope_id.to_bytes(4, "little"))
    return data


def _address_arg(family: int, address: object, caller: str) -> bytes:
    """
        A socket address argument as the socket's family takes it
        (getsockaddrarg).

        :param family: The socket's family.
        :param address: The address.
        :param caller: The method, for messages.

        :returns: The struct sockaddr bytes.
        :raises: TypeError, OverflowError, OSError
    """
    if family == AF_UNIX:
        if isinstance(address, str):
            path = address.encode("utf-8")
        else:
            path = _bytes_like(data=address)
        if len(path) == 0 or path[0] == 0:
            if len(path) > 104:
                raise OSError("AF_UNIX path too long")
            data = bytes([2 + len(path), AF_UNIX]) + path
            return data
        if len(path) >= 104:
            raise OSError("AF_UNIX path too long")
        data = bytes([2 + len(path), AF_UNIX]) + path + b"\0"
        return data
    if family == AF_INET:
        if not isinstance(address, tuple):
            msg = f"{caller}(): AF_INET address must be tuple, not {type(address).__name__}"
            raise TypeError(msg)
        if len(address) != 2:
            raise TypeError("AF_INET address must be a pair (host, port)")
        host = _host_bytes(host=address[0])
        try:
            port = _c_int(value=address[1])
        except OverflowError:
            msg = f"{caller}(): port must be 0-65535."
            raise OverflowError(msg) from None
        fam, packed = _setipaddr(name=host, family=AF_INET)
        if port < 0 or port > 0xFFFF:
            msg = f"{caller}(): port must be 0-65535."
            raise OverflowError(msg)
        data = _pack_inet(packed=packed, port=port)
        return data
    if family == AF_INET6:
        if not isinstance(address, tuple):
            msg = f"{caller}(): AF_INET6 address must be tuple, not {type(address).__name__}"
            raise TypeError(msg)
        if len(address) < 2 or len(address) > 4:
            raise TypeError("AF_INET6 address must be a tuple (host, port[, flowinfo[, scopeid]])")
        host = _host_bytes(host=address[0])
        try:
            port = _c_int(value=address[1])
        except OverflowError:
            msg = f"{caller}(): port must be 0-65535."
            raise OverflowError(msg) from None
        flowinfo = _index(value=address[2]) & 0xFFFFFFFF if len(address) > 2 else 0
        scope_id = _index(value=address[3]) & 0xFFFFFFFF if len(address) > 3 else 0
        fam, packed = _setipaddr(name=host, family=AF_INET6)
        if port < 0 or port > 0xFFFF:
            msg = f"{caller}(): port must be 0-65535."
            raise OverflowError(msg)
        if flowinfo > 0xFFFFF:
            msg = f"{caller}(): flowinfo must be 0-1048575."
            raise OverflowError(msg)
        data = _pack_inet6(packed=packed, port=port, flowinfo=flowinfo, scope_id=scope_id)
        return data
    msg = f"{caller}(): bad family"
    raise OSError(msg)


def _address_value(addr: bytes) -> object:
    """
        A socket address as CPython's makesockaddr() returns it.

        :param addr: The struct sockaddr bytes.

        :returns: The address: a tuple for AF_INET and AF_INET6, a str for
            AF_UNIX, None when there is none.
    """
    if len(addr) < 2:
        return None
    family = addr[1]
    if family == AF_INET:
        result = (inet_ntop(AF_INET, addr[4:8]), int.from_bytes(addr[2:4], "big"))
        return result
    if family == AF_INET6:
        result = (_ntop6(data=addr[8:24]), int.from_bytes(addr[2:4], "big"), int.from_bytes(addr[4:8], "big"),
                  int.from_bytes(addr[24:28], "little"))
        return result
    if family == AF_UNIX:
        path = addr[2:]
        end = path.find(b"\0")
        if end >= 0:
            path = path[:end]
        result = path.decode("utf-8", "replace")
        return result
    result = (family, addr[2:])
    return result


# ------------------------------------------------------------ the socket type

class socket:
    """socket(family=AF_INET, type=SOCK_STREAM, proto=0) -> socket object
socket(family=-1, type=-1, proto=-1, fileno=None) -> socket object

Open a socket of the given type.  The family argument specifies the
address family; it defaults to AF_INET.  The type argument specifies
whether this is a stream (SOCK_STREAM, this is the default)
or datagram (SOCK_DGRAM) socket.  The protocol argument defaults to 0,
specifying the default protocol.  Keyword arguments are accepted.
The socket is created as non-inheritable.

When a fileno is passed in, family, type and proto are auto-detected,
unless they are explicitly set.

A socket object represents one endpoint of a network connection.

Methods of socket objects (keyword arguments not allowed):

_accept() -- accept connection, returning new socket fd and client address
bind(addr) -- bind the socket to a local address
close() -- close the socket
connect(addr) -- connect the socket to a remote address
connect_ex(addr) -- connect, return an error code instead of an exception
dup() -- return a new socket fd duplicated from fileno()
fileno() -- return underlying file descriptor
getpeername() -- return remote address [*]
getsockname() -- return local address
getsockopt(level, optname[, buflen]) -- get socket options
gettimeout() -- return timeout or None
listen([n]) -- start listening for incoming connections
recv(buflen[, flags]) -- receive data
recv_into(buffer[, nbytes[, flags]]) -- receive data (into a buffer)
recvfrom(buflen[, flags]) -- receive data and sender's address
recvfrom_into(buffer[, nbytes, [, flags]])
  -- receive data and sender's address (into a buffer)
sendall(data[, flags]) -- send all data
send(data[, flags]) -- send data, may not send all of it
sendto(data[, flags], addr) -- send data to a given address
setblocking(bool) -- set or clear the blocking I/O flag
getblocking() -- return True if socket is blocking, False if non-blocking
setsockopt(level, optname, value[, optlen]) -- set socket options
settimeout(None | float) -- set or clear the timeout
shutdown(how) -- shut down traffic in one or both directions

 [*] not available on all platforms!"""

    __slots__ = ("_fd", "_family", "_type", "_proto", "_timeout")

    def __init__(self, family: int = -1, type: int = -1, proto: int = -1, fileno: object = None):
        family = _c_int(value=family)
        type = _c_int(value=type)
        proto = _c_int(value=proto)
        self._fd = -1
        self._family = family
        self._type = type
        self._proto = proto
        self._timeout = None
        if fileno is not None:
            fd = _index(value=fileno)
            if fd < 0:
                raise ValueError("negative file descriptor")
            _need_native()
            try:
                addr = _os.sock_name(fd, False)
                if family == -1:
                    family = addr[1] if len(addr) > 1 else AF_UNSPEC
            except OSError as exc:
                if family == -1 or exc.errno == 38:
                    raise
            if type == -1:
                type = int.from_bytes(_os.sock_getopt(fd, SOL_SOCKET, SO_TYPE, 4), "little", signed=True)
            if proto == -1:
                proto = 0
        else:
            if family == -1:
                family = AF_INET
            if type == -1:
                type = SOCK_STREAM
            if proto == -1:
                proto = 0
            _need_native()
            fd = _os.sock_open(family, type, proto)
        self._fd = fd
        self._family = family
        self._type = type
        self._proto = proto
        if _default_timeout is not None:
            self._set_timeout(seconds=_default_timeout)
        return

    @property
    def family(self) -> int:
        """the socket family"""
        result = self._family
        return result

    @property
    def type(self) -> int:
        """the socket type"""
        result = self._type
        return result

    @property
    def proto(self) -> int:
        """the socket protocol"""
        result = self._proto
        return result

    @property
    def timeout(self) -> object:
        """the socket timeout"""
        result = self._timeout
        return result

    def __repr__(self) -> str:
        text = f"<socket object, fd={self._fd}, family={self._family}, type={self._type}, proto={self._proto}>"
        return text

    # -------------------------------------------- blocking and timeouts

    def _set_timeout(self, seconds: object) -> None:
        """
            Sets the timeout; the descriptor is non-blocking unless it is None.
        """
        self._timeout = seconds
        if self._fd >= 0:
            _os.set_blocking(self._fd, seconds is None)
        return

    def settimeout(self, value: object, /) -> None:
        """settimeout(timeout)

Set a timeout on socket operations.  'timeout' can be a float,
giving in seconds, or None.  Setting a timeout of None disables
the timeout feature and is equivalent to setblocking(1).
Setting a timeout of zero is the same as setblocking(0)."""
        seconds = _timeout_value(value=value)
        self._set_timeout(seconds=seconds)
        return

    def gettimeout(self) -> object:
        """gettimeout() -> timeout

Returns the timeout in seconds (float) associated with socket
operations. A timeout of None indicates that timeouts on socket
operations are disabled."""
        result = self._timeout
        return result

    def setblocking(self, flag: object, /) -> None:
        """setblocking(flag)

Set the socket to blocking (flag is true) or non-blocking (false).
setblocking(True) is equivalent to settimeout(None);
setblocking(False) is equivalent to settimeout(0.0)."""
        block = bool(flag)
        self._set_timeout(seconds=None if block else 0.0)
        return

    def getblocking(self) -> bool:
        """getblocking()

Returns True if socket is in blocking mode, or False if it
is in non-blocking mode."""
        result = self._timeout != 0.0
        return result

    def _wait(self, writing: bool, seconds: float) -> bool:
        """
            Waits until the socket can be read (or written), for at most
            seconds: whether it can.
        """
        import math
        ms = max(0, math.ceil(seconds * 1000.0))
        events = _POLLOUT if writing else _POLLIN
        while True:
            try:
                revents = _os.poll([self._fd], [events], ms)
                break
            except InterruptedError:
                continue
        result = revents[0] != 0
        return result

    def _call(self, writing: bool, call: object) -> object:
        """
            Runs a system call as CPython's sock_call() does: retried after
            EINTR, and with a timeout, after waiting for the socket to be
            ready, for at most what is left of the timeout.

            :param writing: Whether the call writes.
            :param call: A function of no arguments.

            :returns: Its result.
            :raises: TimeoutError, OSError
        """
        seconds = self._timeout
        if seconds is None or seconds == 0.0:
            while True:
                try:
                    result = call()
                    return result
                except InterruptedError:
                    continue
        import time
        deadline = time.monotonic() + seconds
        while True:
            left = deadline - time.monotonic()
            if left < 0 or not self._wait(writing=writing, seconds=left):
                raise TimeoutError("timed out")
            try:
                result = call()
                return result
            except InterruptedError:
                continue
            except BlockingIOError:
                continue

    # -------------------------------------------- the calls

    def fileno(self) -> int:
        """fileno() -> integer

Return the integer file descriptor of the socket."""
        result = self._fd
        return result

    def close(self) -> None:
        """close()

Close the socket.  It cannot be used after this call."""
        fd = self._fd
        if fd >= 0:
            self._fd = -1
            try:
                _os.close(fd)
            except OSError as exc:
                if exc.errno != _ECONNRESET:
                    raise
        return

    def detach(self) -> int:
        """detach()

Close the socket object without closing the underlying file descriptor.
The object cannot be used after this call, but the file descriptor
can be reused for other purposes.  The file descriptor is returned."""
        fd = self._fd
        self._fd = -1
        return fd

    def bind(self, address: object, /) -> None:
        """bind(address)

Bind the socket to a local address.  For IP sockets, the address is a
pair (host, port); the host must refer to the local host. For raw packet
sockets the address is a tuple (ifname, proto [,pkttype [,hatype [,addr]]])"""
        data = _address_arg(family=self._family, address=address, caller="bind")
        _os.sock_bind(self._fd, data)
        return

    def listen(self, backlog: int = 128, /) -> None:
        """listen([backlog])

Enable a server to accept connections.  If backlog is specified, it must be
at least 0 (if it is lower, it is set to 0); it specifies the number of
unaccepted connections that the system will allow before refusing new
connections. If not specified, a default reasonable value is chosen."""
        count = _c_int(value=backlog)
        if count < 0:
            count = 0
        _os.sock_listen(self._fd, count)
        return

    def _accept(self) -> tuple:
        """_accept() -> (integer, address info)

Wait for an incoming connection.  Return a new socket file descriptor
representing the connection, and the address of the client.
For IP sockets, the address info is a pair (hostaddr, port)."""
        fd, addr = self._call(writing=False, call=lambda: _os.sock_accept(self._fd))
        result = (fd, _address_value(addr=addr))
        return result

    def _connect(self, address: object, caller: str) -> int:
        """
            connect() as CPython's internal_connect(): 0, or errno.
        """
        data = _address_arg(family=self._family, address=address, caller=caller)
        while True:
            code = _os.sock_connect(self._fd, data)
            if code != _EINTR:
                break
            if self._timeout is None:
                # The connection goes on: wait for it as a non-blocking
                # connect does.
                code = _EINPROGRESS
                break
        if code == 0:
            return 0
        if code == _EINPROGRESS and self._timeout != 0.0:
            seconds = self._timeout
            if seconds is None:
                seconds = 1e9
            if not self._wait(writing=True, seconds=seconds):
                return -1
            code = int.from_bytes(_os.sock_getopt(self._fd, SOL_SOCKET, SO_ERROR, 4), "little", signed=True)
        return code

    def connect(self, address: object, /) -> None:
        """connect(address)

Connect the socket to a remote address.  For IP sockets, the address
is a pair (host, port)."""
        code = self._connect(address=address, caller="connect")
        if code == -1:
            raise TimeoutError("timed out")
        if code != 0:
            import posix
            raise OSError(code, posix.strerror(code))
        return

    def connect_ex(self, address: object, /) -> int:
        """connect_ex(address) -> errno

This is like connect(address), but returns an error code (the errno value)
instead of raising an exception when an error occurs."""
        code = self._connect(address=address, caller="connect_ex")
        result = _EAGAIN if code == -1 else code
        return result

    def getsockname(self) -> object:
        """getsockname() -> address info

Return the address of the local endpoint. The format depends on the
address family. For IPv4 sockets, the address info is a pair
(hostaddr, port). For IPv6 sockets, the address info is a 4-tuple
(hostaddr, port, flowinfo, scope_id)."""
        result = _address_value(addr=_os.sock_name(self._fd, False))
        return result

    def getpeername(self) -> object:
        """getpeername() -> address info

Return the address of the remote endpoint.  For IP sockets, the address
info is a pair (hostaddr, port)."""
        result = _address_value(addr=_os.sock_name(self._fd, True))
        return result

    def recv(self, bufsize: int, flags: int = 0, /) -> bytes:
        """recv(buffersize[, flags]) -> data

Receive up to buffersize bytes from the socket.  For the optional flags
argument, see the Unix manual.  When no data is available, block until
at least one byte is available or until the remote end is closed.  When
the remote end is closed and all data is read, return the empty string."""
        n = _index(value=bufsize)
        how = _c_int(value=flags)
        if n < 0:
            raise ValueError("negative buffersize in recv")
        data, _ = self._call(writing=False, call=lambda: _os.sock_recv(self._fd, n, how, False))
        return data

    def recv_into(self, buffer: object, nbytes: int = 0, flags: int = 0) -> int:
        """recv_into(buffer, [nbytes[, flags]]) -> nbytes_read

A version of recv() that stores its data into a buffer rather than creating
a new string.  Receive up to buffersize bytes from the socket.  If buffersize
is not specified (or 0), receive up to the size available in the given buffer.

See recv() for documentation about the flags."""
        n = _index(value=nbytes)
        how = _c_int(value=flags)
        if n < 0:
            raise ValueError("negative buffersize in recv_into")
        size = len(buffer)
        if n == 0:
            n = size
        elif n > size:
            raise ValueError("buffer too small for requested bytes")
        data, _ = self._call(writing=False, call=lambda: _os.sock_recv(self._fd, n, how, False))
        buffer[:len(data)] = data
        result = len(data)
        return result

    def recvfrom(self, bufsize: int, flags: int = 0, /) -> tuple:
        """recvfrom(buffersize[, flags]) -> (data, address info)

Like recv(buffersize, flags) but also return the sender's address info."""
        n = _index(value=bufsize)
        how = _c_int(value=flags)
        if n < 0:
            raise ValueError("negative buffersize in recvfrom")
        data, addr = self._call(writing=False, call=lambda: _os.sock_recv(self._fd, n, how, True))
        result = (data, _address_value(addr=addr))
        return result

    def recvfrom_into(self, buffer: object, nbytes: int = 0, flags: int = 0) -> tuple:
        """recvfrom_into(buffer[, nbytes[, flags]]) -> (nbytes, address info)

Like recv_into(buffer[, nbytes[, flags]]) but also return the sender's address info."""
        n = _index(value=nbytes)
        how = _c_int(value=flags)
        if n < 0:
            raise ValueError("negative buffersize in recvfrom_into")
        size = len(buffer)
        if n == 0:
            n = size
        elif n > size:
            raise ValueError("nbytes is greater than the length of the buffer")
        data, addr = self._call(writing=False, call=lambda: _os.sock_recv(self._fd, n, how, True))
        buffer[:len(data)] = data
        result = (len(data), _address_value(addr=addr))
        return result

    def send(self, data: object, flags: int = 0, /) -> int:
        """send(data[, flags]) -> count

Send a data string to the socket.  For the optional flags
argument, see the Unix manual.  Return the number of bytes
sent; this may be less than len(data) if the network is busy."""
        payload = _bytes_like(data=data)
        how = _c_int(value=flags)
        result = self._call(writing=True, call=lambda: _os.sock_send(self._fd, payload, how, b""))
        return result

    def sendall(self, data: object, flags: int = 0, /) -> None:
        """sendall(data[, flags])

Send a data string to the socket.  For the optional flags
argument, see the Unix manual.  This calls send() repeatedly
until all data is sent.  If an error occurs, it's impossible
to tell how much data has been sent."""
        payload = _bytes_like(data=data)
        how = _c_int(value=flags)
        import time
        deadline = None if self._timeout is None or self._timeout == 0.0 else time.monotonic() + self._timeout
        sent = 0
        while sent < len(payload):
            chunk = payload[sent:]
            if deadline is None:
                n = self._call(writing=True, call=lambda: _os.sock_send(self._fd, chunk, how, b""))
            else:
                left = deadline - time.monotonic()
                if left < 0 or not self._wait(writing=True, seconds=left):
                    raise TimeoutError("timed out")
                try:
                    n = _os.sock_send(self._fd, chunk, how, b"")
                except (InterruptedError, BlockingIOError):
                    continue
            sent += n
        return

    def sendto(self, *args: object) -> int:
        """sendto(data[, flags], address) -> count

Like send(data, flags) but allows specifying the destination address.
For IP sockets, the address is a pair (hostaddr, port)."""
        if len(args) == 2:
            data, address = args
            flags = 0
        elif len(args) == 3:
            data, flags, address = args
        else:
            msg = f"sendto() takes 2 or 3 arguments ({len(args)} given)"
            raise TypeError(msg)
        payload = _bytes_like(data=data)
        how = _c_int(value=flags)
        target = _address_arg(family=self._family, address=address, caller="sendto")
        result = self._call(writing=True, call=lambda: _os.sock_send(self._fd, payload, how, target))
        return result

    def shutdown(self, how: int, /) -> None:
        """shutdown(flag)

Shut down the reading side of the socket (flag == SHUT_RD), the writing side
of the socket (flag == SHUT_WR), or both ends (flag == SHUT_RDWR)."""
        value = _c_int(value=how)
        _os.sock_shutdown(self._fd, value)
        return

    def setsockopt(self, level: int, optname: int, value: object, optlen: object = None, /) -> None:
        """setsockopt(level, option, value: int)
setsockopt(level, option, value: buffer)
setsockopt(level, option, None, optlen: int)

Set a socket option.  See the Unix manual for level and option.
The value argument can either be an integer, a string buffer, or
None, optlen."""
        lvl = _c_int(value=level)
        name = _c_int(value=optname)
        if value is None:
            if optlen is None:
                raise TypeError("setsockopt() takes exactly 4 arguments (3 given)")
            data = bytes(_index(value=optlen))
        elif isinstance(value, int) or hasattr(type(value), "__index__"):
            data = _c_int(value=value).to_bytes(4, "little", signed=True)
        else:
            data = _bytes_like(data=value)
        _os.sock_setopt(self._fd, lvl, name, data)
        return

    def getsockopt(self, level: int, optname: int, buflen: int = 0, /) -> object:
        """getsockopt(level, option[, buffersize]) -> value

Get a socket option.  See the Unix manual for level and option.
If a nonzero buffersize argument is given, the return value is a
string of that length; otherwise it is an integer."""
        lvl = _c_int(value=level)
        name = _c_int(value=optname)
        size = _c_int(value=buflen)
        if size == 0:
            data = _os.sock_getopt(self._fd, lvl, name, 4)
            result = int.from_bytes(data[:4], "little", signed=True)
            return result
        if size < 0 or size > 1024:
            raise OSError("getsockopt buflen out of range")
        result = _os.sock_getopt(self._fd, lvl, name, size)
        return result


socket.__module__ = "_socket"
SocketType = socket


# ------------------------------------------------------------ module functions

def getdefaulttimeout() -> object:
    """getdefaulttimeout() -> timeout

Returns the default timeout in seconds (float) for new socket objects.
A value of None indicates that new socket objects have no timeout.
When the socket module is first imported, the default is None."""
    return _default_timeout


def setdefaulttimeout(timeout: object, /) -> None:
    """setdefaulttimeout(timeout)

Set the default timeout in seconds (float) for new socket objects.
A value of None indicates that new socket objects have no timeout.
When the socket module is first imported, the default is None."""
    global _default_timeout
    _default_timeout = _timeout_value(value=timeout)
    return


def dup(fd: int, /) -> int:
    """dup(integer) -> integer

Duplicate an integer socket file descriptor.  This is like os.dup(), but for
sockets; on some platforms os.dup() won't work for socket file descriptors."""
    number = _index(value=fd)
    _need_native()
    result = _os.dup(number, -1, False)
    return result


def close(fd: int, /) -> None:
    """close(integer) -> None

Close an integer socket file descriptor.  This is like os.close(), but for
sockets; on some platforms os.close() won't work for socket file descriptors."""
    number = _index(value=fd)
    _need_native()
    try:
        _os.close(number)
    except OSError as exc:
        if exc.errno != _ECONNRESET:
            raise
    return


def socketpair(family: int = AF_UNIX, type: int = SOCK_STREAM, proto: int = 0, /) -> tuple:
    """socketpair([family[, type [, proto]]]) -> (socket object, socket object)

Create a pair of socket objects from the sockets returned by the platform
socketpair() function.
The arguments are the same as for socket() except the default family is
AF_UNIX if defined on the platform; otherwise, the default is AF_INET."""
    fam = _c_int(value=family)
    typ = _c_int(value=type)
    pro = _c_int(value=proto)
    _need_native()
    first, second = _os.sock_pair(fam, typ, pro)
    result = (socket(fam, typ, pro, first), socket(fam, typ, pro, second))
    return result


def gethostname() -> str:
    """gethostname() -> string

Return the current host name."""
    _need_native()
    result = _os.sock_hostname()
    return result


def getaddrinfo(host: object, port: object, family: int = 0, type: int = 0, proto: int = 0, flags: int = 0) -> list:
    """getaddrinfo(host, port [, family, type, proto, flags])
    -> list of (family, type, proto, canonname, sockaddr)

Resolve host and port into addrinfo struct."""
    if host is None:
        name = None
    elif isinstance(host, str):
        name = host.encode("ascii") if host.isascii() else host.encode("idna")
    elif isinstance(host, bytes):
        name = host
    else:
        raise TypeError("getaddrinfo() argument 1 must be string or None")
    if isinstance(port, int):
        service = str(port).encode("ascii")
    elif isinstance(port, str):
        service = port.encode("utf-8")
    elif isinstance(port, bytes):
        service = port
    elif port is None:
        service = None
    else:
        raise OSError("Int or String expected")
    entries = _addrinfo(host=name, port=service, family=_c_int(value=family), kind=_c_int(value=type),
                        proto=_c_int(value=proto), flags=_c_int(value=flags))
    result = [(fam, typ, pro, canon, _address_value(addr=addr)) for fam, typ, pro, canon, addr in entries]
    return result


def getnameinfo(sockaddr: object, flags: int, /) -> tuple:
    """getnameinfo(sockaddr, flags) --> (host, port)

Get host and port for a sockaddr."""
    if not isinstance(sockaddr, tuple):
        raise TypeError("getnameinfo() argument 1 must be a tuple")
    how = _c_int(value=flags)
    if len(sockaddr) < 2 or len(sockaddr) > 4 or not isinstance(sockaddr[0], str):
        raise TypeError("getnameinfo(): illegal sockaddr argument")
    host = sockaddr[0]
    port = _c_int(value=sockaddr[1])
    flowinfo = _index(value=sockaddr[2]) if len(sockaddr) > 2 else 0
    scope_id = _index(value=sockaddr[3]) if len(sockaddr) > 3 else 0
    if flowinfo > 0xFFFFF:
        raise OverflowError("getnameinfo(): flowinfo must be 0-1048575.")
    entries = _addrinfo(host=host.encode("utf-8"), port=str(port).encode("ascii"), family=AF_UNSPEC,
                        kind=SOCK_DGRAM, proto=0, flags=AI_NUMERICHOST)
    if len(entries) > 1:
        raise OSError("sockaddr resolved to multiple addresses")
    fam, typ, pro, canon, addr = entries[0]
    if fam == AF_INET:
        if len(sockaddr) != 2:
            raise OSError("IPv4 sockaddr must be 2 tuple")
    elif fam == AF_INET6:
        addr = _pack_inet6(packed=addr[8:24], port=port, flowinfo=flowinfo, scope_id=scope_id)
    result = _os.sock_getnameinfo(addr, how)
    if isinstance(result, int):
        raise _gai_error(code=result)
    return result


def _host_entry(data: object) -> tuple:
    """
        gethostbyname_ex() and gethostbyaddr()'s result from a packed
        struct hostent (gethost_common).

        :param data: The packed hostent, or h_errno as an int.

        :returns: (name, aliases, addresses).
        :raises: herror
    """
    if isinstance(data, int):
        raise herror(data, _os.sock_herror_text(data))
    at = 0

    def field() -> bytes:
        nonlocal at
        n = int.from_bytes(data[at:at + 4], "little")
        value = data[at + 4:at + 4 + n]
        at += 4 + n
        return value

    def number() -> int:
        nonlocal at
        value = int.from_bytes(data[at:at + 4], "little", signed=True)
        at += 4
        return value

    name = field().decode("utf-8", "replace")
    aliases = [field().decode("utf-8", "replace") for _ in range(number())]
    kind = number()
    addresses = []
    for _ in range(number()):
        packed = field()
        addresses.append(inet_ntop(AF_INET6 if kind == AF_INET6 else AF_INET, packed))
    result = (name, aliases, addresses)
    return result


def gethostbyname(hostname: str, /) -> str:
    """gethostbyname(host) -> address

Return the IP address (a string of the form '255.255.255.255') for a host."""
    name = _host_bytes(host=hostname) if not isinstance(hostname, str) else hostname.encode("utf-8")
    family, packed = _setipaddr(name=name, family=AF_INET)
    result = inet_ntop(AF_INET, packed)
    return result


def gethostbyname_ex(hostname: str, /) -> tuple:
    """gethostbyname_ex(host) -> (name, aliaslist, addresslist)

Return the true host name, a list of aliases, and a list of IP addresses,
for a host.  The host argument is a string giving a host name or IP number."""
    name = _host_bytes(host=hostname) if not isinstance(hostname, str) else hostname.encode("utf-8")
    _setipaddr(name=name, family=AF_INET)
    result = _host_entry(data=_os.sock_hostent(name.decode("utf-8"), b"", AF_INET))
    return result


def gethostbyaddr(ip_address: str, /) -> tuple:
    """gethostbyaddr(host) -> (name, aliaslist, addresslist)

Return the true host name, a list of aliases, and a list of IP addresses,
for a host.  The host argument is a string giving a host name or IP number."""
    name = _host_bytes(host=ip_address) if not isinstance(ip_address, str) else ip_address.encode("utf-8")
    family, packed = _setipaddr(name=name, family=AF_UNSPEC)
    result = _host_entry(data=_os.sock_hostent("", packed, family))
    return result


def _servent(data: bytes) -> tuple:
    """
        (name, port in network order, protocol) from a packed servent.
    """
    n = int.from_bytes(data[0:4], "little")
    name = data[4:4 + n].decode("utf-8", "replace")
    port = int.from_bytes(data[4 + n:8 + n], "little", signed=True)
    result = (name, port)
    return result


def getservbyname(servicename: str, protocolname: object = None, /) -> int:
    """getservbyname(servicename[, protocolname]) -> integer

Return a port number from a service name and protocol name.
The optional protocol name, if given, should be 'tcp' or 'udp',
otherwise any protocol will match."""
    if not isinstance(servicename, str):
        msg = f"getservbyname() argument 1 must be str, not {type(servicename).__name__}"
        raise TypeError(msg)
    proto = b"" if protocolname is None else protocolname.encode("utf-8")
    _need_native()
    data = _os.sock_servent(servicename, 0, proto) if len(servicename) > 0 else None
    if data is None:
        raise OSError("service/proto not found")
    name, port = _servent(data=data)
    result = ntohs(port & 0xFFFF)
    return result


def getservbyport(port: int, protocolname: object = None, /) -> str:
    """getservbyport(port[, protocolname]) -> string

Return the service name from a port number and protocol name.
The optional protocol name, if given, should be 'tcp' or 'udp',
otherwise any protocol will match."""
    number = _c_int(value=port)
    if number < 0 or number > 0xFFFF:
        raise OverflowError("getservbyport: port must be 0-65535.")
    proto = b"" if protocolname is None else protocolname.encode("utf-8")
    _need_native()
    data = _os.sock_servent("", htons(number), proto)
    if data is None:
        raise OSError("port/proto not found")
    name, _ = _servent(data=data)
    return name


def getprotobyname(protocolname: str, /) -> int:
    """getprotobyname(name) -> integer

Return the protocol number for the named protocol.  (Rarely used.)"""
    if not isinstance(protocolname, str):
        msg = f"getprotobyname() argument 1 must be str, not {type(protocolname).__name__}"
        raise TypeError(msg)
    _need_native()
    result = _os.sock_proto(protocolname)
    if result < 0:
        raise OSError("protocol not found")
    return result


def if_nametoindex(oname: object, /) -> int:
    """Returns the interface index corresponding to the interface name if_name."""
    name = oname.decode("utf-8") if isinstance(oname, bytes) else oname
    if not isinstance(name, str):
        msg = f"expected str, bytes or os.PathLike object, not {type(oname).__name__}"
        raise TypeError(msg)
    _need_native()
    result = _os.sock_if_index(name)
    if result == 0:
        raise OSError(_ENXIO, "Device not configured")
    return result


def if_indextoname(if_index: int, /) -> str:
    """Returns the interface name corresponding to the interface index if_index."""
    if not isinstance(if_index, int):
        raise TypeError("an integer is required")
    _need_native()
    result = _os.sock_if_name(if_index)
    return result


def if_nameindex() -> list:
    """if_nameindex()

Returns a list of network interface information (index, name) tuples."""
    _need_native()
    data = _os.sock_if_list()
    result = []
    at = 0
    while at < len(data):
        index = int.from_bytes(data[at:at + 4], "little")
        n = int.from_bytes(data[at + 4:at + 8], "little")
        result.append((index, data[at + 8:at + 8 + n].decode("utf-8", "replace")))
        at += 8 + n
    return result
