"""
    The _suggestions module of CPython 3.15 (Modules/_suggestions.c over
    Python/suggestions.c): _generate_suggestions(candidates, item), the
    closest name the traceback module offers in "Did you mean" hints.

    It differs from traceback.py's own fallback as the C code does: the
    distance is counted over UTF-8 bytes, and the first candidate may be as
    far as a third of the characters involved, without the bound of the
    wrong name's length.
"""

_MAX_CANDIDATE_ITEMS = 750
_MAX_STRING_SIZE = 40
_MOVE_COST = 2
_CASE_COST = 1
_SSIZE_MAX = 9223372036854775807


def _substitution_cost(a: int, b: int) -> int:
    """
        The cost of replacing one byte by another (suggestions.c's
        substitution_cost).

        :param a: A byte of the first string.
        :param b: A byte of the second string.

        :returns: 0 for the same byte, _CASE_COST for an ASCII case flip,
            _MOVE_COST otherwise.
    """
    if (a & 31) != (b & 31):
        return _MOVE_COST
    if a == b:
        return 0
    if 65 <= a <= 90:
        a = a + 32
    if 65 <= b <= 90:
        b = b + 32
    if a == b:
        return _CASE_COST
    return _MOVE_COST


def _levenshtein_distance(a: bytes, b: bytes, max_cost: int) -> int:
    """
        The weighted Levenshtein distance between two UTF-8 strings, or
        more than max_cost once it is certain to exceed it
        (suggestions.c's levenshtein_distance).

        :param a: The first string's bytes.
        :param b: The second string's bytes.
        :param max_cost: The largest distance of interest.

        :returns: The distance.
    """
    start = 0
    a_end = len(a)
    b_end = len(b)
    while start < a_end and start < b_end and a[start] == b[start]:
        start = start + 1
    while a_end > start and b_end > start and a[a_end - 1] == b[b_end - 1]:
        a_end = a_end - 1
        b_end = b_end - 1
    a = a[start:a_end]
    b = b[start:b_end]
    if len(a) == 0 or len(b) == 0:
        result = (len(a) + len(b)) * _MOVE_COST
        return result
    if len(a) > _MAX_STRING_SIZE or len(b) > _MAX_STRING_SIZE:
        result = max_cost + 1
        return result
    if len(b) < len(a):
        a, b = b, a
    if (len(b) - len(a)) * _MOVE_COST > max_cost:
        result = max_cost + 1
        return result
    buffer = [(i + 1) * _MOVE_COST for i in range(len(a))]
    result = 0
    for b_index in range(len(b)):
        code = b[b_index]
        distance = b_index * _MOVE_COST
        result = distance
        minimum = _SSIZE_MAX
        for index in range(len(a)):
            substitute = distance + _substitution_cost(code, a[index])
            distance = buffer[index]
            insert_delete = min(result, distance) + _MOVE_COST
            result = min(insert_delete, substitute)
            buffer[index] = result
            if result < minimum:
                minimum = result
        if minimum > max_cost:
            result = max_cost + 1
            return result
    return result


def _generate_suggestions(candidates: list, item: str) -> str | None:
    """
        The candidate closest to item, as CPython's C helper finds it.

        :param candidates: The names to choose from.
        :param item: The name that was not found.

        :returns: The closest name, or None when none is close enough.
        :raises: TypeError
    """
    if not isinstance(candidates, list):
        raise TypeError("candidates must be a list")
    for element in candidates:
        if not isinstance(element, str):
            raise TypeError("all elements in 'candidates' must be strings")
    if len(candidates) >= _MAX_CANDIDATE_ITEMS:
        return None
    name = item.encode("utf-8", "surrogatepass")
    suggestion = None
    suggestion_distance = _SSIZE_MAX
    for candidate in candidates:
        if candidate == item:
            continue
        encoded = candidate.encode("utf-8", "surrogatepass")
        max_distance = (len(name) + len(encoded) + 3) * _MOVE_COST // 6
        max_distance = min(max_distance, suggestion_distance - 1)
        distance = _levenshtein_distance(name, encoded, max_distance)
        if distance > max_distance:
            continue
        if suggestion is None or distance < suggestion_distance:
            suggestion = candidate
            suggestion_distance = distance
    return suggestion
