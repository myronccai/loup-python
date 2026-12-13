# str.split() with no separator: the VM's own call and the method found by
# name, every ASCII whitespace character and the control characters that
# are not whitespace, one-character words, non-ASCII text and whitespace,
# subclasses, and the other splits beside it: each against CPython.


class S(str):
    pass


class SplitOwn(str):
    def split(self, sep=None, maxsplit=-1):
        return ["own", sep, maxsplit]


def ws_table():
    out = []
    for c in range(128):
        ch = chr(c)
        text = "a" + ch + "b"
        out.append((c, text.split()))
    return out


def cases():
    texts = [
        "", " ", "     ", "a", " a", "a ", "  a  ", "a b", "a  b", "the quick brown fox jumps over the lazy dog",
        "line one\n", "line\ttwo\tthree\n", "\r\n", "a\r\nb\r\n", "x\x0by\x0cz", "\x1c\x1d\x1e\x1fq\x1f",
        "\x00 \x07 \x1b \x7f", "\x00\x01\x02", "a\x08b", "I a I", "x y z", "  x  ", "1 2 3 4 5 6 7 8 9 10",
        "word" * 50 + " " + "end", " ".join(str(i) for i in range(300)),
        "café au lait", "naïve  text\n", " a b ", "a　b", "a\x85b", "a b c",
        "é", "é é", "x​y", "\U0001f600 \U0001f601", "mixed\ttabs and nbsp\n",
    ]
    out = []
    for t in texts:
        r1 = t.split()
        r2 = str.split(t)
        r3 = t.split(None)
        r4 = t.split(sep=None, maxsplit=-1)
        m = t.split
        r5 = m()
        r6 = t.rsplit()
        r7 = t.split(maxsplit=1)
        r8 = t.rsplit(None, 1)
        same = r1 == r2 == r3 == r4 == r5
        out.append((t[:30], r1[:12], len(r1), same, r6 == r1, r7[:3], r8[-3:]))
    return out


def results():
    out = []
    t = "a bb a bb"
    w1 = t.split()
    w2 = t.split()
    w1.append("new")
    out.append((w1, w2, w1 is w2))
    out.append([type(x).__name__ for x in w2])
    out.append(w2[0] == w2[2], )
    out.append(S("p q  r").split())
    out.append([type(x).__name__ for x in S("p q").split()])
    out.append(SplitOwn("p q").split())
    out.append(SplitOwn("p q").split(maxsplit=2))
    words = {}
    for line in ["the cat\n", "the dog\n", "a cat a dog\n"]:
        for w in line.split():
            words[w] = words.get(w, 0) + 1
    out.append(sorted(words.items()))
    out.append(sum(len(line.split()) for line in ["a b c", "", "  ", "\tx\n"]))
    try:
        "a b".split("")
    except ValueError as e:
        out.append(("ValueError", str(e)))
    for call in [lambda: "a b".split(1), lambda: "a b".rsplit(1), lambda: "a".split(sep=b"x"),
                 lambda: "a".partition(1), lambda: "a".rpartition(None), lambda: "a".partition(""),
                 lambda: "a".split(S("")), lambda: "a b".split(maxsplit="x")]:
        try:
            out.append(call())
        except (TypeError, ValueError) as e:
            out.append((type(e).__name__, str(e)))
    out.append(["a-b".partition(S("-")), "a b c".split(S(" ")), "a b".split(None, 0)])
    out.append("a,b,,c".split(","))
    out.append("a b".split(" "))
    out.append("  a  b  ".split(" "))
    out.append(b"a b\tc\n".split())
    out.append(bytearray(b" x y ").split())
    out.append("one two".split()[1][0])
    out.append([w.upper() for w in "x yy z".split()])
    return out


def loops():
    text = "alpha beta gamma delta"
    total = 0
    for _ in range(50):
        total += len(text.split())
    lines = ["%d %s\n" % (i, "w" * (i % 4)) for i in range(20)]
    counts = [len(l.split()) for l in lines]
    return [total, counts]


print("ws", ws_table())
print("cases", cases())
print("results", results())
print("loops", loops())
