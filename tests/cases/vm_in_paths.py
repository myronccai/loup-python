# `in`, `not in`, `is` and comparisons whose bool is kept or tested (the
# VM answers `in` and `not in` itself and jumps on them without making a
# bool; comparisons give the shared True and False): each against CPython.
import sys
import traceback

log = []


class Box:
    def __init__(self, items, answer=None):
        self.items = items
        self.answer = answer

    def __contains__(self, x):
        log.append(("contains", x))
        if self.answer is not None:
            return self.answer
        return x in self.items


class Raises:
    def __contains__(self, x):
        raise KeyError(x)


class IterOnly:
    def __iter__(self):
        return iter([1, 2, 3])


def tested():
    del log[:]
    out = []
    b = Box([1, 2])
    for x in (1, 3):
        if x in b:
            out.append(("in", x))
        else:
            out.append(("not in", x))
        if x not in b:
            out.append(("not in 2", x))
    odd = Box([], answer="yes")
    out.append(1 in odd)
    out.append(1 not in odd)
    if 1 in odd:
        out.append("truthy answer")
    empty = Box([], answer=[])
    out.append(1 in empty)
    if 1 not in empty:
        out.append("falsy answer")
    out.append(list(log))
    return out


def kept():
    s = {1, 2}
    d = {"a": 1}
    out = []
    r = 1 in s
    out.append(r)
    r = 3 not in s
    out.append(r)
    out.append([k in d for k in ("a", "b")])
    out.append([k not in d for k in ("a", "b")])
    out.append((1 < 2) is True)
    out.append((1 > 2) is False)
    out.append(("a" == "a") is True)
    out.append(("a" != "a") is False)
    out.append((1 in s) is True)
    out.append((None is None) is True)
    one = 1
    out.append((one is not None) is True)
    out.append(None is not None)
    n = None
    out.append([n is not None, n is None, s is not None])
    out.append(type(1 in s).__name__)
    out.append(1 in [1] in [[1]])
    out.append(2 in [1] in [[1]])
    out.append(1 in s and 2 in s)
    out.append(1 in s or 9 in s)
    out.append(not (5 in s))
    out.append(sum(1 for i in range(10) if i in s))
    out.append(5 in IterOnly())
    out.append(2 in IterOnly())
    out.append(1 in range(3))
    out.append("b" in "abc")
    out.append(b"b" in b"abc")
    return out


def loops():
    seen = set()
    order = []
    n = 0
    while n not in seen:
        seen.add(n)
        order.append(n)
        n = (n * 3 + 1) % 7
    words = ["a", "b", "a", "c", "b"]
    uniq = []
    for w in words:
        if w not in uniq:
            uniq.append(w)
    return [order, uniq]


def errors():
    out = []
    try:
        if 1 in Raises():
            out.append("no")
    except KeyError as e:
        out.append(("KeyError", e.args))
    try:
        r = 1 not in Raises()
    except KeyError as e:
        out.append(("KeyError", e.args))
    try:
        if 1 in 5:
            out.append("no")
    except TypeError as e:
        out.append(("TypeError", str(e)))
    try:
        if 1 in "abc":
            out.append("no")
    except TypeError as e:
        out.append(("TypeError", str(e)))
    try:
        if [] in {1}:
            out.append("no")
    except TypeError as e:
        out.append(("TypeError", str(e)))
    return out


def line_of_raise():
    try:
        x = 1
        if x in Raises():
            return "no"
    except KeyError:
        tb = sys.exc_info()[2]
        frames = traceback.extract_tb(tb)
        return [(f.name, f.lineno - line_of_raise.__code__.co_firstlineno) if f.name == "line_of_raise" else f.name for f in frames]
    return None


def traced():
    events = []

    def tracer(frame, event, arg):
        if frame.f_code.co_name == "body":
            events.append((event, frame.f_lineno - body.__code__.co_firstlineno))
        return tracer

    def body(s):
        hits = 0
        for i in range(3):
            if i in s:
                hits += 1
        return hits

    sys.settrace(tracer)
    try:
        r = body({1})
    finally:
        sys.settrace(None)
    return [r, events]


print("tested", tested())
print("kept", kept())
print("loops", loops())
print("errors", errors())
print("line of raise", line_of_raise())
print("traced", traced())
