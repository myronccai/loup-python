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
