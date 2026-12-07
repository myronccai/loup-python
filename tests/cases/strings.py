s = "  Hello, World!  "
print(repr(s.strip()), repr(s.lstrip()), repr(s.rstrip()), s.strip().lower(), s.upper())
t = "the quick brown fox jumps over the lazy dog"
print(t.split(), t.split(" ", 2), t.rsplit(" ", 2), t.title(), t.capitalize())
print(t.count("the"), t.find("fox"), t.rfind("the"), t.index("quick"), t.find("cat"))
print(t.replace("the", "a"), t.replace("o", "0", 2), t.startswith("the"), t.endswith(("dog", "cat")))
print(t.partition(" "), t.rpartition(" "), "a,b,,c".split(","), "a b  c".split())
print("-".join(["x", "y", "z"]), ", ".join(str(i) for i in range(4)))
print("abc".center(9, "*"), "abc".ljust(6, "."), "abc".rjust(6), "42".zfill(5), "-42".zfill(5))
print("Hello".swapcase(), "hello world".islower(), "ABC".isupper(), "123".isdigit(), "abc1".isalnum())
print("  ".isspace(), "Title Case".istitle(), "abc".isalpha(), "".isalpha(), "x_1".isidentifier())
print("a\tb".expandtabs(4), "line1\nline2\r\nline3".splitlines(), "line1\nline2\n".splitlines(True))
print("hello"[1:4], "hello"[::-1], "hello"[-3:], "hello"[10:], "hello"[::2])
print("%-10s|%10s|" % ("left", "right"), "{:<10}|{:>10}|{:^10}|".format("l", "r", "c"))
print("{:+d} {: d} {:x} {:X} {:o} {:b} {:#b} {:e} {:.3e} {:g}".format(5, 5, 255, 255, 8, 5, 5, 1234.5, 1234.5, 0.00001234))
print("{:,} {:_} {:.2%} {:08.3f} {:>+8.2f}".format(1234567, 1234567, 0.1234, 3.14159, 2.5))
print("café", "\N{GREEK SMALL LETTER ALPHA}" if False else "alpha", len("é"), "é".encode() if False else "enc")
print(str.maketrans("abc", "xyz"), "aabbcc".translate(str.maketrans("abc", "xyz")))
print("hello world".translate(str.maketrans("", "", "lo")))
print(ord("€"), chr(8364), "€".isprintable(), "\x07".isprintable())
print("a" in "abc", "abc" not in "xabcx", "abc" < "abd", "Z" < "a", sorted(["b", "A", "a", "B"]))
print("Mississippi".removeprefix("Miss"), "file.txt".removesuffix(".txt"), "aaa".lstrip("a"))
words = "apple banana cherry".split()
print([w.upper() for w in words], {w: len(w) for w in words}, max(words, key=len))
print("abc".encode("utf-8") if False else "", repr(r"raw\nstring"), "multi\
line")
print("""triple
quoted""", 'single \'escaped\'', "unicode ☃")
print(f"{'a' * 3}{len(words):>4}{words[0]!s:^10}|{3.14159:.2f}|{42:05d}|{'x'!r}")
width = 8
print(f"{'dyn':>{width}}|{3.14159:.{2}f}|{255:#0{6}x}")
print("%(name)s is %(age)d" % {"name": "Al", "age": 30}, "%c%c" % (72, "i"))
print("a-b-c".split("-", maxsplit=1), "  x  y  ".split(None, 1), "abc".split("abc"))
print("ß".casefold(), "Straße".lower(), "ﬁ".upper(), "İ".lower() == "i̇")
print(str(123), str([1, "a"]), str({"k": (1,)}), repr({"a": [None, True]}))
print("abc" * 2 + "d", "x".join("abc"), "".join(reversed("hello")))
print("%.3s|%5.2s|" % ("abcdef", "xyz"), "%+.1e" % 12345.0, "%g %g %g" % (1e-5, 123456789.0, 0.1))

print("== searches in a window of a long string")
long_text = ("row,alpha,beta\r\n" * 4000) + "end"
long_at = 0
long_lines = 0
while True:
    long_hit = long_text.find("\n", long_at, len(long_text))
    if long_hit < 0:
        break
    long_lines += 1
    long_at = long_hit + 1
print(long_lines, long_at, long_text.find("end"), long_text.find("end", 5, 300), long_text.find("end", 63990),
      long_text.index("beta", 1000, 5000), long_text.rfind("row", 0, 40), long_text.count("alpha", 16, 64))
print(("a" * 300 + "b").find("ab"), ("a" * 255 + "ab" + "a" * 3000).find("ab"), ("a" * 2500 + "xy").find("xy", 3),
      ("a" * 2500).find("xy", 3), ("é" * 600 + "z").find("z", 100, 601), ("é" * 600 + "z").find("z", 100, 600))
for window_text in ("abc", ""):
    for window in ((2, 1), (3, 3), (4, 4), (0, 0), (1, 0), (-1, -2), (3, 2)):
        print(repr(window_text), window, window_text.startswith("", *window), window_text.endswith("", *window),
              window_text.find("", *window), window_text.count("", *window),
              window_text.encode().startswith(b"", *window), window_text.encode().endswith(b"", *window))
print(long_text.startswith("row"), long_text.startswith(("x", "row,")), long_text.endswith("end"), long_text.startswith("alpha", 4))
