from __future__ import annotations
import json
import os
import os.path
import io
import string
import textwrap
from json import JSONDecodeError

data = {"name": "Zoë", "n": [1, 2.5, -3e-7, True, None], "nested": {"k": []}, "t": (1, 2), "e": {}}
print(json.dumps(data))
print(json.dumps(data, ensure_ascii=False, sort_keys=True))
print(json.dumps(data, indent=2))
print(json.dumps([1, {"a": "b"}], indent="\t", separators=(",", "=")))
print(json.dumps({1: "x", 2.5: "y", True: "z", None: "w"}), json.dumps("é\n\"\x01😀"), json.dumps(float("inf")))
print(json.loads('{"a": [1, 2.0, -3, 1e3, "x\\u00e9\\n", true, false, null], "b": {}}'))
print(json.loads('"\\ud83d\\ude00"'), json.loads("  [ ]  "), json.loads("NaN"), json.loads("-0"), json.loads('{"a":1,"a":2}'))
print(json.loads('{"x": 1.5}', parse_float=str), json.loads('[1]', object_hook=None), json.loads('{"a": 1}', object_pairs_hook=list))
for bad in ['', '[1,]', '{"a" 1}', '{a: 1}', '[1 2]', '"abc', '[1] x', '{"a": 1,}', 'tru', '"\\q"']:
    try:
        json.loads(bad)
    except JSONDecodeError as e:
        print(repr(bad), "->", e, e.pos, e.lineno, e.colno)
try:
    json.dumps({"s": {1, 2}})
except TypeError as e:
    print("TypeError:", e)
print(json.dumps({"s": {1, 2}}, default=sorted))
buf = io.StringIO()
json.dump({"z": 1}, buf)
print(buf.getvalue(), json.load(io.StringIO('[3, 4]')))
circ = []
circ.append(circ)
try:
    json.dumps(circ)
except ValueError as e:
    print("ValueError:", e)

print(os.path.join("a", "b", "/c", "d"), os.path.split("/x/y/z.txt"), os.path.splitext("dir.d/file.tar.gz"), os.path.splitext(".bashrc"))
print(os.path.basename("/a/b/"), os.path.dirname("/a/b/c"), os.path.normpath("a//b/./c/../d"), os.path.normpath("/../x"), os.path.isabs("/q"))
print(os.path.relpath("/a/b/c", "/a/d"), os.path.commonprefix(["/usr/lib", "/usr/local"]), os.path.commonpath(["/usr/lib", "/usr/local"]))
print(os.path.exists("lib_text_os.py"), os.path.isfile("lib_text_os.py"), os.path.isdir("."), os.path.exists("nope.txt"), os.sep, os.name)
print(os.path.expandvars("$NOPE_NOT_SET/x"), os.path.expanduser("x/~"), "lib_text_os.py" in os.listdir("."))
print(os.environ.get("NOPE_NOT_SET", "dflt"), os.getenv("NOPE_NOT_SET") is None, "NOPE_NOT_SET" in os.environ)
os.makedirs("tmp_lp_dir/sub", exist_ok=True)
with open("tmp_lp_dir/sub/f.txt", "w") as fh:
    fh.write("hello")
print(os.path.getsize("tmp_lp_dir/sub/f.txt"), sorted(os.listdir("tmp_lp_dir")), [(d.replace(os.sep, "/"), ds, fs) for d, ds, fs in os.walk("tmp_lp_dir")])
os.rename("tmp_lp_dir/sub/f.txt", "tmp_lp_dir/sub/g.txt")
print(os.listdir("tmp_lp_dir/sub"))
os.remove("tmp_lp_dir/sub/g.txt")
os.rmdir("tmp_lp_dir/sub")
os.rmdir("tmp_lp_dir")
print(os.path.exists("tmp_lp_dir"))
try:
    os.remove("tmp_lp_dir")
except FileNotFoundError as e:
    print("FileNotFoundError:", e)

s = io.StringIO("line1\nline2\n")
print(s.readline(), s.read(), s.getvalue() == "line1\nline2\n")
s2 = io.StringIO()
s2.write("abc")
print(s2.getvalue(), file=s2)
print(repr(s2.getvalue()))

print(string.ascii_letters, string.digits, string.punctuation, repr(string.whitespace))
print(string.capwords("hello   big world"), string.capwords("a-b-c", "-"))
t = string.Template("$who likes ${what}, cost $$5")
print(t.substitute(who="tim", what="kung pao"), t.safe_substitute(who="x"), t.get_identifiers(), t.is_valid())
try:
    string.Template("$who and $x").substitute(who=1)
except KeyError as e:
    print("KeyError:", e)
try:
    string.Template("bad $").substitute()
except ValueError as e:
    print("ValueError:", e)
print(string.Formatter().format("{0}-{name}-{1!r}", 1, "b", name="n"), list(string.Formatter().parse("a{b:>3}c")))

text = ("The quick brown fox jumps over the lazy dog. A well-known example sentence, "
        "used for testing typewriters and computer keyboards -- and fonts.")
print(textwrap.wrap(text, 30))
print(textwrap.fill(text, width=25, initial_indent="* ", subsequent_indent="  "))
print(textwrap.shorten(text, width=40), "|", textwrap.shorten("Hello  world!", width=12))
print(textwrap.wrap("supercalifragilisticexpialidocious and more", 10))
print(textwrap.wrap("a-very-long-hyphenated-word-here", 8), textwrap.wrap("x " * 10, 5, max_lines=2))
print(repr(textwrap.dedent("    def f():\n        return 1\n   \n    x = 2\n")))
print(repr(textwrap.indent("a\n\nb\n", "> ")), repr(textwrap.indent("a\n\nb\n", "+", lambda line: True)))

# platform parses sys.version, which has CPython's form.
import platform
import sys
print("platform", platform.python_version(), platform.python_implementation(), platform.python_version_tuple(),
      sys.version.startswith(platform.python_version() + " ("), isinstance(platform.python_compiler(), str))
