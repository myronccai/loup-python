"""
    The _scproxy module of CPython 3.15 (Modules/_scproxy.c), which
    urllib.request imports on macOS: the system's proxy settings, as
    SCDynamicStoreCopyProxies gives them. loup-python reads that dictionary
    from `scutil --proxy`, which prints it, when a function is called.
"""

import _loup

_SCUTIL = "/usr/sbin/scutil"

# The protocols _get_proxies reports, with their keys' prefix in the
# dictionary (kSCPropNetProxiesHTTPEnable, ...HTTPProxy, ...HTTPPort).
_PROTOCOLS = (("http", "HTTP"), ("https", "HTTPS"), ("ftp", "FTP"), ("gopher", "Gopher"))


def _parse_dictionary(text: str) -> dict:
    """
        The top-level entries of a dictionary scutil prints: a scalar's text,
        or the list of an array's items. Nested dictionaries are skipped.

        :param text: scutil's output.

        :returns: key -> str or list of str.
    """
    entries = {}
    depth = 0
    array_key = None
    for raw in text.splitlines():
        line = raw.strip()
        if line == "}":
            if depth == 2 and array_key is not None:
                array_key = None
            depth = depth - 1
            continue
        if line.endswith("{"):
            if depth == 1 and line.endswith("<array> {"):
                key, _sep, _rest = line.partition(" : ")
                array_key = key
                entries[array_key] = []
            depth = depth + 1
            continue
        key, sep, value = line.partition(" : ")
        if sep == "":
            continue
        if depth == 1:
            entries[key] = value
        elif depth == 2 and array_key is not None:
            entries[array_key].append(value)
    return entries


def _proxy_dictionary() -> dict | None:
    """
        The system's proxy settings dictionary.

        :returns: Its entries, or None when scutil cannot give them.
    """
    import subprocess

    try:
        done = subprocess.run([_SCUTIL, "--proxy"], capture_output=True, text=True, check=False)
    except OSError:
        return None
    if done.returncode != 0:
        return None
    entries = _parse_dictionary(text=done.stdout)
    return entries


def _as_int(text: str) -> int:
    """
        A number of the dictionary (cfnum_to_int32), 0 when it is none.

        :param text: The entry's text.

        :returns: The number.
    """
    try:
        number = int(text)
    except ValueError:
        number = 0
    return number


def _get_proxy_settings() -> dict | None:
    """
        Whether simple host names bypass the proxies, and the hosts and
        domains that do ("exclude_simple", "exceptions").

        :returns: The settings, or None when the system has none.
    """
    entries = _proxy_dictionary()
    if entries is None:
        return None
    settings = {}
    exclude = entries.get("ExcludeSimpleHostnames")
    settings["exclude_simple"] = exclude is not None and _as_int(text=exclude) != 0
    exceptions = entries.get("ExceptionsList")
    if isinstance(exceptions, list):
        settings["exceptions"] = tuple(exceptions)
    return settings


def _get_proxies() -> dict:
    """
        The enabled proxies by protocol, as "http://host:port" URLs.

        :returns: protocol -> URL, empty when the system has no settings.
    """
    proxies = {}
    entries = _proxy_dictionary()
    if entries is None:
        return proxies
    for proto, prefix in _PROTOCOLS:
        enabled = entries.get(prefix + "Enable")
        if enabled is None or _as_int(text=enabled) == 0:
            continue
        host = entries.get(prefix + "Proxy")
        if not isinstance(host, str):
            continue
        port = entries.get(prefix + "Port")
        if port is None:
            proxies[proto] = "http://" + host
        else:
            proxies[proto] = "http://" + host + ":" + str(_as_int(text=port))
    return proxies


_get_proxy_settings = _loup.builtin_function(_get_proxy_settings, "_scproxy._get_proxy_settings")
_get_proxies = _loup.builtin_function(_get_proxies, "_scproxy._get_proxies")
