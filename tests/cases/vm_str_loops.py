# for loops over a str of ASCII characters, which the VM reads by byte
# where the str is, as it reads a list (GET_ITER and FOR_ITER's forKind
# 3), against strs it iterates the general way; and str.strip() and its
# kin, which find ASCII whitespace at the ends by bytes (stripChars).
import sys


def chars(s):
    out = []
    for c in s:
        out.append(c)
    return out


for s in ("", "a", "hello", "with space\tand\ttabs\n", "\x00\x01\x7f~", "é", "naïve", "日本語", "a😀b", "x" * 300):
    got = chars(s)
    print(len(got), got[:6], got == list(s), "".join(got) == s)


class S(str):
    def __iter__(self):
        return iter(["sub", "class"])


print(chars(S("abc")), [c for c in "comp"], {c: ord(c) for c in "ab"}, set("aab") == {c for c in "aab"})
print("".join(c.upper() for c in "gen"), list(map(ord, "map")), sorted("sorted"), list(reversed("rev")))


def nested(s):
    pairs = []
    for a in s:
        for b in s:
            if a != b:
                pairs.append(a + b)
    return pairs


print(nested("abc"), nested(""))


def control(s):
    out = []
    for c in s:
        if c == "s":
            continue
        if c == "!":
            break
        out.append(c)
    else:
        out.append("<no break>")
    return "".join(out)


print(control("skips!after"), control("all done"))


def rebinding(s):
    seen = []
    for c in s:
        seen.append(c)
        s = "changed"
    return seen, s


print(rebinding("orig"))


def gen(s):
    for c in s:
        yield c * 2
        for d in "xy":
            yield d


g = gen("ab")
print(next(g), next(g), list(g))


def loops_between(s):
    out = []
    for c in s:
        for i in range(2):
            out.append(c + str(i))
        for x in [c, c]:
            out.append(x)
    return out


print(loops_between("pq"))


def recurse(s, depth):
    out = []
    for c in s:
        out.append(c)
        if depth > 0:
            out.append(recurse(s[1:], depth - 1))
    return "".join(out)


print(recurse("abc", 2), recurse("xéy", 1))


def raising(s):
    for c in s:
        if c == "z":
            raise ValueError("found " + c)
    return "none"


try:
    raising("abcz")
except ValueError as e:
    print("ValueError", e, e.__traceback__.tb_next.tb_lineno)
print(raising("abc"))


def tracer(frame, event, arg):
    if event == "line" and frame.f_code.co_name == "traced":
        lines.append(frame.f_lineno - traced.__code__.co_firstlineno)
    return tracer


def traced():
    n = 0
    for c in "abc":
        n += 1
    return n


lines = []
sys.settrace(tracer)
r = traced()
sys.settrace(None)
print(r, lines)
for a, b in ("xy", "zw"):
    print(a, b, end=" ")
for i, c in enumerate("en"):
    print(i, c, end=" ")
print()
it = iter("iter")
print(next(it), list(it), type(iter("a")).__name__, type(iter("é")).__name__)

# strip, lstrip and rstrip: ASCII whitespace (also the separators \x1c
# to \x1f), Unicode whitespace at an end, ASCII ends around wider
# characters, characters given, and subclasses.
samples = ["  padded  ", "\t\n\x0b\x0c\r x \r\n", "\x1c\x1d\x1e\x1fy\x1f", "none", "", "   ", "\u00a0nbsp\u00a0",
           "\u2003em space\u3000", " \u00a0mixed \u2028", "é  ", "  日本  ", "\x85next\x85", "a\u00a0", "\u00a0 ",
           "  a\u65e5b  ", "\tx\u00e9y\n", " \U0001F600 :) "]
for s in samples:
    print(repr(s.strip()), repr(s.lstrip()), repr(s.rstrip()), s.strip() is s if s == s.strip() else "-")
print(repr("xxhixx".strip("x")), repr("  hi  ".strip(" h")), repr("  hi  ".strip(None)), repr(b"  b  ".strip()))


class T(str):
    pass


print(repr(T("  t  ").strip()), type(T("  t  ").strip()).__name__, type(T("t").strip()).__name__)
