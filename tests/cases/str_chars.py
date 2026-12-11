# One-character strs: iteration over a str (read in place for ASCII), its
# iterator's protocol and pickling, indexing, and chr(), for ASCII,
# Latin-1, wide and surrogate characters.
import pickle
import sys


def errors(*fns):
    for fn in fns:
        try:
            print("   ", repr(fn()))
        except Exception as e:
            print("   ", type(e).__name__ + ":", e)


texts = ["", "a", "hello, world", "\x00\x7f\t\n", "héllo", "ÿ\x80", "日本語", "a\U0001f600b", "x\ud800y", "\udcff"]
for s in texts:
    chars = [c for c in s]
    it = iter(s)
    print(repr(s), chars, len(chars), type(it).__name__, it.__length_hint__(), [ord(c) for c in s][:4])
    print("   ", [s[i] for i in range(len(s))] == chars, [s[-i] for i in range(1, len(s) + 1)] == chars[::-1], "".join(chars) == s)

print("--- iterator protocol")
it = iter("abcdef")
print(next(it), next(it), it.__length_hint__(), it.__reduce__(), list(it), it.__length_hint__(), it.__reduce__(), next(it, "end"))
it = iter("abcdef")
next(it)
p = pickle.loads(pickle.dumps(it))
print(type(p).__name__, next(p), list(it), list(p))
for state in (0, 2, 6, 9, -3, True):
    it = iter("xyz")
    next(it)
    it.__setstate__(state)
    print(state, list(it))
it = iter("héllo")
next(it)
print(it.__reduce__(), it.__length_hint__(), list(it))
it = iter("abc")
print(list(it), list(it), it.__length_hint__(), it.__reduce__())
it = iter("abc")
print(next(it), it.__length_hint__(), next(it), list(it))
errors(lambda: iter("abc").__setstate__("x"), lambda: iter("abc").__setstate__(2 ** 70))
s = "ab"
for ch in s:
    s += "c"
print(s)
it = iter("abcd")
print(list(zip(it, it)), list(enumerate("ab", 5)), list(map(str.upper, "ab")), list(reversed("abc")), sorted("cab"), "b" in iter("abc"))
print(set("aabbc") == {"a", "b", "c"}, tuple("ab"), dict.fromkeys("ab"), max("hello"), min("hello"), "-".join("abc"))
counts = {}
for ch in "mississippi":
    counts[ch] = counts.get(ch, 0) + 1
print(counts)

print("--- indexing")
s = "abcdef"
print(s[0], s[5], s[-1], s[-6], s[True], s[False])
w = "日本語"
print(w[0], w[-1], w[1], "ÿ\x80"[1] == "\x80", "a\U0001f600b"[1] == "\U0001f600", "a\U0001f600b"[2])


class Ix:
    def __index__(self):
        return 2


class IntSub(int):
    pass


class StrSub(str):
    def __getitem__(self, i):
        return "StrSub[" + repr(i) + "]"


print(s[Ix()], s[IntSub(3)], StrSub("abc")[0], str.__getitem__(StrSub("abc"), 1))
errors(lambda: s[6], lambda: s[-7], lambda: ""[0], lambda: s[2 ** 70], lambda: s["a"], lambda: s[1.0], lambda: s[None],
       lambda: w[3], lambda: w[-4])

print("--- chr")
print([chr(n) for n in (0, 9, 65, 97, 127, 128, 160, 255)], repr(chr(256)), repr(chr(0x10ffff)), chr(True), chr(IntSub(66)), chr(Ix()))
# (U+DD800 to U+DDFFF hold lone surrogates here: they are left out.)
print(all(chr(n) == "%c" % n for n in range(300)), all(ord(chr(n)) == n for n in range(0, 0x110000, 977) if not 0xDD800 <= n <= 0xDDFFF),
      repr(chr(0xd800)))
errors(lambda: chr(-1), lambda: chr(0x110000), lambda: chr(2 ** 70), lambda: chr(-2 ** 70), lambda: chr("a"), lambda: chr(1.5),
       lambda: chr(), lambda: chr(1, 2), lambda: chr(None))
built = "".join(chr(ord("a") + (i % 26)) for i in range(30))
print(built, built.upper()[:5], len(built))
sys.settrace(lambda *a: None)
print([c for c in "traced"], "traced"[2], chr(116))
sys.settrace(None)
