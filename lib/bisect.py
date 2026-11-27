"""
    Bisection algorithms for sorted lists, following CPython 3.12's bisect.
"""


def bisect_right(a: object, x: object, lo: int = 0, hi: object = None, *, key: object = None) -> int:
    """
        Index where x would be inserted after any equal items.

        :raises: ValueError
    """
    if lo < 0:
        raise ValueError("lo must be non-negative")
    if hi is None:
        hi = len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        probe = a[mid] if key is None else key(a[mid])
        if x < probe:
            hi = mid
        else:
            lo = mid + 1
    return lo


def bisect_left(a: object, x: object, lo: int = 0, hi: object = None, *, key: object = None) -> int:
    """
        Index where x would be inserted before any equal items.

        :raises: ValueError
    """
    if lo < 0:
        raise ValueError("lo must be non-negative")
    if hi is None:
        hi = len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        probe = a[mid] if key is None else key(a[mid])
        if probe < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def insort_right(a: list, x: object, lo: int = 0, hi: object = None, *, key: object = None) -> None:
    """
        Inserts x into a, keeping it sorted (after any equal items).
    """
    k = x if key is None else key(x)
    index = bisect_right(a, k, lo, hi, key=key)
    a.insert(index, x)
    return


def insort_left(a: list, x: object, lo: int = 0, hi: object = None, *, key: object = None) -> None:
    """
        Inserts x into a, keeping it sorted (before any equal items).
    """
    k = x if key is None else key(x)
    index = bisect_left(a, k, lo, hi, key=key)
    a.insert(index, x)
    return


bisect = bisect_right
insort = insort_right
