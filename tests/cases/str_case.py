# str case operations as CPython's Objects/unicodectype.c: titlecase, case folding,
# the Lowercase/Uppercase properties, Lt, and the final-sigma rule.
tests = ["ab中cd", "ǅ", "ǅa", "Ǆa", "ĸ", "ĸA", "ΑΣ", "ΑΣ Β", "ΑΣ.", "Α'Σ", "ª", "Ⓐ", "xʰy", "they're bill's", "ΣΑΣ ΣΑΣΑ", "ǈuǉ ǋ",
         "ﬁx ﬂow ﬃ", "ßa ß", "ᾳ ᾼ ᾀ", "İstanbul", "ǰ", "Hello World", "HELLO", "hello", "", "123", "a1b2", "ᏸ", "ꭰ", "Ǳǲǳ", "ⅰⅱ", "ⓐⓑ"]
for s in tests:
    print(repr(s), repr(s.title()), repr(s.capitalize()), repr(s.swapcase()), repr(s.lower()), repr(s.upper()),
          s.isupper(), s.islower(), s.istitle())
# The Greek, Latin Extended and Cyrillic blocks, character by character.
for cp in list(range(0x100, 0x250)) + list(range(0x370, 0x530)) + list(range(0x1e00, 0x2000)):
    c = chr(cp)
    print(hex(cp), c.title(), c.casefold(), c.swapcase(), c.isupper(), c.islower(), c.istitle(), ("x" + c + "Σ").lower())
