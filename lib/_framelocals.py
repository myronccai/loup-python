"""
    loup-python's FrameLocalsProxy (PEP 667): the mapping a function
    frame's f_locals gives, which reads and writes the frame's variables.

    CPython's is a C type (Objects/frameobject.c); this one follows its
    behavior and messages over _loup's frame_local_* natives, which see the
    frame's variables in place (tree-walker scopes, compiled frames' fast
    locals, free variables through the scope that owns them). It is
    types.FrameLocalsProxyType.
"""

import _loup

# Proxies whose repr is being made (a frame's locals can hold the proxy).
_repr_active = set()


def _no_args(name: str, args: tuple) -> None:
    """
        Raises TypeError when a method that takes no arguments got some.

        :param name: The method's name.
        :param args: The arguments it got.

        :raises: TypeError
    """
    if len(args) > 0:
        msg = "FrameLocalsProxy." + name + "() takes no arguments (" + str(len(args)) + " given)"
        raise TypeError(msg)
    return


def _check_mapping(other: object, what: str) -> None:
    """
        Raises TypeError unless other is a dict or a FrameLocalsProxy.

        :param other: The argument.
        :param what: The start of the message.

        :raises: TypeError
    """
    if not isinstance(other, (dict, FrameLocalsProxy)):
        msg = what + " argument must be dict or another FrameLocalsProxy"
        raise TypeError(msg)
    return


class FrameLocalsProxy:
    """
        A write-through view of a frame's variables.
    """

    __slots__ = ("_frame",)
    __hash__ = None

    def __new__(cls, *args, **kwargs):
        if len(kwargs) > 0 or len(args) != 1:
            msg = "FrameLocalsProxy expected 1 argument, got " + str(len(args))
            raise TypeError(msg)
        frame = args[0]
        _loup.frame_local_check(frame)
        self = object.__new__(cls)
        object.__setattr__(self, "_frame", frame)
        return self

    def __getitem__(self, key):
        result = _loup.frame_local_get(self._frame, key)
        return result

    def __setitem__(self, key, value):
        _loup.frame_local_set(self._frame, key, value)
        return

    def __delitem__(self, key):
        _loup.frame_local_del(self._frame, key)
        return

    def __contains__(self, key):
        result = _loup.frame_local_has(self._frame, key)
        return result

    def __iter__(self):
        result = iter(self.keys())
        return result

    def __reversed__(self):
        # A list, as CPython's gives.
        result = self.keys()
        result.reverse()
        return result

    def __len__(self):
        result = len(_loup.frame_local_items(self._frame))
        return result

    def keys(self, *args):
        _no_args(name="keys", args=args)
        result = [key for key, value in _loup.frame_local_items(self._frame)]
        return result

    def values(self, *args):
        _no_args(name="values", args=args)
        result = [value for key, value in _loup.frame_local_items(self._frame)]
        return result

    def items(self, *args):
        _no_args(name="items", args=args)
        result = _loup.frame_local_items(self._frame)
        return result

    def copy(self, *args):
        _no_args(name="copy", args=args)
        result = dict(_loup.frame_local_items(self._frame))
        return result

    def get(self, key, default=None):
        if _loup.frame_local_has(self._frame, key):
            result = _loup.frame_local_get(self._frame, key)
            return result
        return default

    def setdefault(self, *args):
        if len(args) == 0 or len(args) > 2:
            raise TypeError("setdefault expected 1 or 2 arguments")
        key = args[0]
        if _loup.frame_local_has(self._frame, key):
            result = _loup.frame_local_get(self._frame, key)
            return result
        result = None
        if len(args) == 2:
            result = args[1]
        _loup.frame_local_set(self._frame, key, result)
        return result

    def pop(self, key, *default):
        if len(default) > 1:
            msg = "pop expected at most 2 arguments, got " + str(1 + len(default))
            raise TypeError(msg)
        if not _loup.frame_local_has(self._frame, key):
            if len(default) == 1:
                result = default[0]
                return result
            raise KeyError(key)
        result = _loup.frame_local_get(self._frame, key)
        _loup.frame_local_del(self._frame, key)
        return result

    def update(self, other):
        _check_mapping(other=other, what="update()")
        for key, value in other.items():
            _loup.frame_local_set(self._frame, key, value)
        return

    def __eq__(self, other):
        if isinstance(other, FrameLocalsProxy):
            result = self.copy() == other.copy()
            return result
        if isinstance(other, dict):
            result = self.copy() == other
            return result
        return NotImplemented

    def __or__(self, other):
        if not isinstance(other, (dict, FrameLocalsProxy)):
            return NotImplemented
        result = self.copy()
        result.update(other.items())
        return result

    def __ror__(self, other):
        if not isinstance(other, (dict, FrameLocalsProxy)):
            return NotImplemented
        result = dict(other.items())
        result.update(self.copy())
        return result

    def __ior__(self, other):
        if not isinstance(other, (dict, FrameLocalsProxy)):
            return NotImplemented
        self.update(other)
        return self

    def __repr__(self):
        if id(self._frame) in _repr_active:
            return "{...}"
        _repr_active.add(id(self._frame))
        try:
            parts = []
            for key, value in _loup.frame_local_items(self._frame):
                if value is self or (type(value) is FrameLocalsProxy and value._frame is self._frame):
                    parts.append(repr(key) + ": {...}")
                else:
                    parts.append(repr(key) + ": " + repr(value))
        finally:
            _repr_active.discard(id(self._frame))
        text = "{" + ", ".join(parts) + "}"
        return text


FrameLocalsProxy.__module__ = "builtins"
FrameLocalsProxy.__qualname__ = "FrameLocalsProxy"
