import re

print(re.search(r"(\d+)-(\d+)", "tel 555-1234 ok"), re.match(r"a+", "aaab").group(), re.fullmatch(r"a+b", "aaab") is not None)
m = re.search(r"(?P<user>[\w.]+)@(?P<host>\w+\.\w+)", "mail john.doe@example.com now")
print(m.group(0), m.group("user"), m["host"], m.groups(), m.groupdict(), m.span(2), m.start(), m.end("user"), m.lastindex, m.lastgroup)
print(re.findall(r"\b\w{4}\b", "this is some text with four char words"), re.findall(r"(\w)=(\d)", "a=1, b=2"), re.findall(r"x*", "axxb"))
print([m.span() for m in re.finditer(r"\d+", "a1bb22ccc333")], re.split(r"[,;]\s*", "a, b;c,  d"), re.split(r"(-)", "1-2-3", maxsplit=1))
print(re.split(r"x*", "axbc"), re.split(r"\b", "hi there"), re.sub(r"x*", "-", "abxd"), re.subn(r"o", "0", "foo boo"))
print(re.sub(r"(\w+) (\w+)", r"\2 \1", "hello world"), re.sub(r"(?P<a>\d)", r"<\g<a>\g<0>>", "x1y2"), re.sub(r"\d", lambda m: str(int(m.group()) * 2), "a1b9"))
print(re.sub("a", "\\n", "bab") == "b\nb", re.sub(r"(a)|b", r"[\1]", "ab"), re.escape("a.b*c (d)"), re.sub(r"\s+", " ", "  many   spaces\there "))
print(re.findall(r"(?i)hello", "Hello HELLO hello"), re.findall(r"^\w+", "one\ntwo\nthree", re.M), re.findall(r"a.c", "a\nc abc", re.S))
print(re.search(r"""
    (\d{3})   # area
    [-\s]?
    (\d{4})   # number
""", "call 555 1234", re.VERBOSE).groups(), re.findall(r"\w+", "naïve café", re.ASCII), re.findall(r"\w+", "naïve café"))
print(re.findall(r"\d+(?=px)", "10px 20em 30px"), re.findall(r"(?<!\$)\b\d+", "$10 20 $30 40"), re.findall(r"(?<=@)\w+", "a@b c@d"))
print(re.search(r"(a)(?(1)b|c)", "ab").group(), re.search(r"(a)?(?(1)b|c)", "c").group(), re.findall(r"(\w)\1", "aabbcd eef"))
print(re.match(r"(?>a+)b", "aaab").group(), re.match(r"(?>a*)a", "aaa"), re.match(r"a++b", "aab").group(), re.match(r"a*+a", "aa"))
print(re.findall(r"<.*?>", "<a><b></b>"), re.findall(r"<.*>", "<a><b>"), re.search(r"a{2,3}", "caaaaat").group(), re.search(r"a{,2}b", "aaab").group())
print(re.match(r"[^a-c\d]+", "xyz1").group(), re.findall(r"[\w-]+", "foo-bar baz_1"), re.findall(r"[]a]", "]a["), re.findall(r"[a\-z]", "a-z b"))
print(re.search(r"\Afoo\Z", "foo") is not None, re.search(r"foo$", "foo\n") is not None, re.search(r"foo\Z", "foo\n"), re.findall(r"\bcat\b", "cat concat cat."))
print(re.compile(r"ab", re.I | re.M), re.compile("x"), re.I | re.S, re.compile(r"(a)(b)").groups, re.compile(r"(?P<n>x)").groupindex)
p = re.compile(r"\d")
print(p.search("ab3", 0, 2), p.match("a1", 1), p.findall("1a2b3", 1, 4), re.findall("", "ab"), re.sub("", "-", "ab"))
print(re.match(r"(\d+)\.(\d+)", "3.14").expand(r"\2.\1"), repr(re.match("a", "a")), re.findall(r"(?:ab)+", "ababx ab"))
print(re.search(r"(?i)straße", "STRASSE"), re.search("Δ", "αδΔ").span(), re.findall(r"\s", "a b c"), re.findall(r"\d", "١2٣"))
for bad in [r"(", r"a)", r"*a", r"a**", r"[a", r"\q", r"(?P<1>x)", r"(?P=nope)", r"\2(a)", r"(?<=a+)b", r"[z-a]", "a(?i)b"]:
    try:
        re.compile(bad)
        print("compiled", bad)
    except re.error as e:
        print(repr(bad), "->", e)
try:
    re.sub("a", r"\9", "a")
except re.error as e:
    print("error:", e)
print(re.match(r"(a)()", "a").lastindex, re.match(r"((a))", "a").lastindex, re.match(r"(a)|(b)", "b").lastindex, re.match(r"(?P<x>a)(?P<y>b)?", "a").lastgroup, re.match("a", "a").lastindex)
print(re.split(r"(a)|b", "xaybz"), re.split(r",", "a,b,c", maxsplit=-1), re.sub("a", "b", "aaa", count=2), re.subn(r"(\d)", r"<\1>", "1 2 3", count=2))
p2 = re.compile(r"\w+")
print([(m.group(), m.pos, m.endpos) for m in p2.finditer("ab cd ef", 2, 7)], p2.match("  x"), p2.fullmatch("abc", 0, 2), re.match(r"(a)(b)?", "a").regs)
print(re.sub(r"(?m)^", "> ", "a\nb"), re.sub(r"$", "!", "a\nb\n"), re.findall(r"(?s:.)+?b", "a\nb"), re.findall(r"(?i:A)a", "aa Aa AA"))
print(re.search(r"(?<=\d{3})x", "123x").span(), re.findall(r"(?<=ab|cd)e", "abe cde xe"), re.match(r"(a*)*b", "aaab").groups(), re.match(r"(a|ab)(c|bcd)(d*)", "abcd").groups())
print(re.match(r"(?:(a)|b)*", "ab").groups(), re.match(r"(a?)+?b", "ab").group(), re.findall(r"\B\w", "ab cd"), re.match(r"\w+@", "x" * 300 + "@").end())
print(m.expand(r"\g<user> at \g<2>"), re.sub(r"\\", "/", "a\\b"), re.sub(r"(b)", r"\\1", "abc"), re.match(r"[\d-]+", "12-34").group())

# The _sre module under re: CPython's C engine API, over loup-python's engine.
import _sre

print(_sre.MAGIC, _sre.CODESIZE, _sre.MAXREPEAT, _sre.MAXGROUPS, _sre.getcodesize())
print(_sre.ascii_iscased(ord("a")), _sre.unicode_iscased(ord("é")), _sre.unicode_iscased(ord("1")),
      _sre.ascii_tolower(ord("A")), _sre.unicode_tolower(ord("É")))
cp = re.compile("(a+)(b)?", re.I)
print(cp, cp.match("AAb").groups(), type(cp).__module__, type(cp).__qualname__, type(cp.match("a")).__qualname__)
# Single-character repeats, greedy and lazy (the engine's REPEAT_ONE), and
# bounded repeats of a body that can match empty, whose empty iteration
# past the least count ends the repeat (fuzzer seed 13).
for pat, s in [(r"a*?b", "aaab"), (r"a+?", "aaa"), (r"<.*?>", "<a><b>"), (r"a{2,3}?", "aaaa"), (r"a{2,}?b", "aaab"),
               (r"x??y", "xy"), (r"[ab]{1,2}?c", "abc"), (r"\d*?$", "123"), (r"(?i:A+?)", "aAa"), (r".*?x", "ab\nx"),
               (r"(?s).*?x", "ab\nx"), (r"\w+?\b", "ab cd"), (r"a{0}?", "a"), (r"(a*?)(a*)", "aaa"), (r"(?:a+?)+?b", "aab"),
               (r"(?i:[ab]*\s??){,2}", "bbbaaAa b"), (r"(a|)*?b", "aab"), (r"(a?){2,3}b", "ab"), (r"(?:x*)*y", "xxy"),
               (r"(?:x?){3}", "xx"), (r"(?:a|b?){1,3}c", "abc"), (r"\s*\w+\s*", " ab  cd "), (r"[^,]*,?", "a,,b"),
               (r"é+?\d{2,4}", "éé12345"), (r"(?:ab)*?c", "ababc"), (r"a{3,5}", "aaaaaaa"), (r"a{3,5}?", "aaaaaaa")]:
    print(pat, [m.span() for m in re.finditer(pat, s)], re.fullmatch(pat, s) is not None, re.sub(pat, "-", s),
          [m.groups() for m in re.finditer(pat, s)])

# --- Pattern.split: one native call for a str and an int maxsplit, the
# Python code for anything else
class SplitStr(str):
    pass


class SplitIndex:
    def __index__(self):
        return 1


for pat, s in [(r"\s+", "alpha  beta\tgamma \n delta   "), (r"(\s+)", "a b  c"), (r"(\s)|(,)", "a,b c"),
               (r"x*", "axbxxc"), (r"\b", "a b"), (r"", "abc"), (r"(?=b)", "abab"), (r"(a)(b)?", "abacad"),
               (r"z", "abc"), (r"a", ""), (r"", ""), (r"^", "a\nb\nc"), (r"(?m)^", "a\nb\nc"), (r"é|ü", "aébücé"),
               (r"(\W+)", "Words, words, words."), (r"[0-9]", "a1b22c333")]:
    p = re.compile(pat)
    print("split", repr(pat), p.split(s), p.split(s, 1), p.split(s, 2), p.split(s, maxsplit=99))
print("split module", re.split(r"\W+", "Words, words, words.", maxsplit=1), re.split(r"[a-f]+", "0a3B9", flags=re.I))
parts = re.compile(r"-").split(SplitStr("a-b-c"))
print("split subclass", parts, type(parts[0]).__name__)
print("split bytes", re.compile(rb"-").split(b"a-b-c"), re.compile(rb"(-)").split(bytearray(b"a-b")))
print("split maxsplit", re.compile(r"-").split("a-b-c", -1), re.compile(r"-").split("a-b-c", SplitIndex()),
      re.compile(r"-").split("a-b-c", True), re.compile(r"-").split("a-b-c", False))
for bad in (None, 1.5, "2"):
    try:
        re.compile(r"-").split("a-b", bad)
    except TypeError as e:
        print("split TypeError", e)
for bad in (b"a-b", 123):
    try:
        re.compile(r"-").split(bad)
    except TypeError as e:
        print("split TypeError", e)
s = "abc"
print("split whole", re.compile(r"z").split(s)[0] is s, re.compile(r"z").split(s, -1)[0] is s)
