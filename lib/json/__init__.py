"""
    JSON encoder and decoder, following CPython 3.12's json package.
"""

from json.decoder import JSONDecoder, JSONDecodeError
from json.encoder import JSONEncoder

__all__ = ["dump", "dumps", "load", "loads", "JSONDecoder", "JSONDecodeError", "JSONEncoder"]

_default_encoder = JSONEncoder()
_default_decoder = JSONDecoder()


def dumps(obj: object, *, skipkeys: bool = False, ensure_ascii: bool = True,
          check_circular: bool = True, allow_nan: bool = True, cls: object = None,
          indent: object = None, separators: object = None, default: object = None,
          sort_keys: bool = False, **kw: object) -> str:
    """
        Serializes obj to a JSON formatted str.

        :param obj: The value.
        :param indent: Indent per level (int or str); None for one line.
        :param separators: (item_separator, key_separator).
        :param default: Called for objects that cannot otherwise be serialized.
        :param sort_keys: Output dict keys sorted.

        :returns: The JSON text.
        :raises: TypeError, ValueError
    """
    if cls is None:
        cls = JSONEncoder
    encoder = cls(skipkeys=skipkeys, ensure_ascii=ensure_ascii, check_circular=check_circular,
                  allow_nan=allow_nan, indent=indent, separators=separators, default=default,
                  sort_keys=sort_keys, **kw)
    result = encoder.encode(obj)
    return result


def dump(obj: object, fp: object, **kwargs: object) -> None:
    """
        Serializes obj as JSON to a writable file object.
    """
    text = dumps(obj, **kwargs)
    fp.write(text)
    return


def loads(s: str, *, cls: object = None, object_hook: object = None, parse_float: object = None,
          parse_int: object = None, parse_constant: object = None,
          object_pairs_hook: object = None, **kw: object) -> object:
    """
        Deserializes a JSON document.

        :param s: The JSON text.

        :returns: The value.
        :raises: JSONDecodeError
    """
    if isinstance(s, (bytes, bytearray)):
        encoding = detect_encoding(b=s)
        s = s.decode(encoding, "surrogatepass")
    if not isinstance(s, str):
        err_msg = f"the JSON object must be str, bytes or bytearray, not {type(s).__name__}"
        raise TypeError(err_msg)
    if cls is None:
        cls = JSONDecoder
    decoder = cls(object_hook=object_hook, parse_float=parse_float, parse_int=parse_int,
                  parse_constant=parse_constant, object_pairs_hook=object_pairs_hook, **kw)
    result = decoder.decode(s)
    return result


def detect_encoding(b: bytes) -> str:
    """
        The encoding of a JSON document given as bytes, from its BOM or the
        zero bytes of its first characters (RFC 8259 and 4627).

        :param b: The document.

        :returns: The codec name.
    """
    if b.startswith((b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00")):
        return "utf-32"
    if b.startswith((b"\xfe\xff", b"\xff\xfe")):
        return "utf-16"
    if b.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if len(b) >= 4:
        if b[0] == 0:
            result = "utf-16-be" if b[1] != 0 else "utf-32-be"
            return result
        if b[1] == 0:
            result = "utf-16-le" if b[2] != 0 or b[3] != 0 else "utf-32-le"
            return result
    elif len(b) == 2:
        if b[0] == 0:
            return "utf-16-be"
        if b[1] == 0:
            return "utf-16-le"
    return "utf-8"


def load(fp: object, **kwargs: object) -> object:
    """
        Deserializes JSON read from a file object.
    """
    text = fp.read()
    result = loads(text, **kwargs)
    return result
