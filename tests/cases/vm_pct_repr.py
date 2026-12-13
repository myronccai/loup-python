# repr of a str of printable ASCII, found by its bytes and put between
# quotes as it is (strutil.strRepr), and the others escaped; and % formats
# kept taken apart by their text (PctParts), with one conversion joined
# to its text around it (PyRuntime.pctSimpleOne).


class S(str):
    def __repr__(self):
        return "S.__repr__"


texts = [
    "", "a", "plain words", "it's", 'say "hi"', "both ' and \"", "back\\slash",
    "tab\there", "new\nline", "cr\r", "bell\x07", "del\x7f", "nul\x00", "~ and space ",
    "é", "naïve", "日本", "emoji \U0001F600", "\u200b zero width", "\x80\x9f", "'", '"', "'\"",
    "\\", "\\'", "a" * 300,
]
for t in texts:
    r = repr(t)
    print(r if len(r) < 60 else r[:20] + "..." + r[-10:], len(r), eval(r) == t)
print(repr(texts[:6]), repr({"k'": "v\""}), repr(("x",)), ascii("naïve 'q'"), f"{'it' + chr(39) + 's'!r}")
print(repr(S("x")), [S("y")], "%r" % S("z"), "%s" % S("w"))

# One conversion: text before, after, both or neither; each kind.
v = "Val"
print("%s" % v, "<%s" % v, "%s>" % v, "<%s>" % v, "%s" % (v,), "<%s>" % (v,))
print("%r" % v, "<%r>" % (v,), "%d" % 42, "[%i]" % -7, "%s" % 42, "%r" % 42, "%s" % 2 ** 80, "%d" % 2 ** 80)
print("%.2f" % 1.239, "x=%.1e" % 12345.0, "%g!" % 0.5, "%s" % 1.5, "%r" % 1.5, "%s" % None, "%r" % None, "%s" % True)
print("%d" % True, "%d" % 3.9, "%.2f" % 3, "%s" % [1, "a"], "%r" % [1, "a"], "%s%%" % 5, "%%%s" % 5)

# The same format with values of other kinds in turn, and many formats.
for x in ("s", 1, 2.5, None, (1,), [2], S("t")):
    try:
        print("%s|" % (x,), "|%r" % (x,), end=" ")
        print("%d" % x)
    except TypeError as e:
        print("TypeError", e)
made = ["%s" + str(k) % () for k in range(300)]
print(len(made), made[0] % "a", made[299] % "b", ("#%d" + "!" * 3) % 9)
for fmt in ("%s %s", "%s-%d", "%r/%r", "%s"):
    for args in (("a", "b"), ("a", 1), ("a",), "a", 3):
        try:
            print(repr(fmt % args), end=" ")
        except TypeError as e:
            print("TypeError:", e, end=" ")
    print()
