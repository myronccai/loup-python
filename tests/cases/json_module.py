# CPython's json package over _json: encoding, decoding, hooks, errors.
import _json
import collections
import decimal
import enum
import io
import json
import json.decoder
import json.encoder
import json.scanner
import sys


def show(label, fn):
    try:
        print(label, repr(fn()))
    except Exception as e:
        print(label, type(e).__name__, e)


print("== the C accelerations are in use")
print(json.scanner.make_scanner is _json.make_scanner, json.scanner.c_make_scanner)
print(json.encoder.c_make_encoder, json.decoder.c_scanstring, json.encoder.c_encode_basestring_ascii)
print(json.encoder.encode_basestring is _json.encode_basestring)
print(_json.make_scanner.__name__, _json.make_scanner.__module__, _json.make_encoder.__name__)
print(sorted(n for n in dir(_json) if not n.startswith("__")))
print(_json.scanstring, _json.encode_basestring_ascii)

print("== dumps")
data = {"name": "Alice", "age": 30, "scores": [1, 2.5, -3e-7, 1e100], "ok": True, "none": None,
        "nested": {"a": [], "b": {}, "c": [{}]}, "text": "tab\there \"q\" \\ /é中\U0001f600\x01"}
print(json.dumps(data))
print(json.dumps(data, ensure_ascii=False))
print(json.dumps(data, indent=2, sort_keys=True))
print(json.dumps(data, indent="\t", separators=(",", ":")))
print(json.dumps(data, separators=(",", ":"), sort_keys=True))
print(json.dumps([1, [2, [3]]], indent=0))
print(json.dumps({}, indent=2), json.dumps([], indent=2), json.dumps([[]], indent=2))
print(json.dumps({1: "int", 2.5: "float", True: "t", False: "f", None: "n"}))
print(json.dumps({"b": 1, "a": 2, "c": {"z": 1, "y": 2}}, sort_keys=True))
print(json.dumps((1, 2, (3,))), json.dumps("plain"), json.dumps(12345678901234567890123))
print(json.dumps([0.1, 1.0, -0.0, 1e16, 1.5e-10, 123456789.125, 2 ** 0.5]))
print(json.dumps([float("inf"), float("-inf"), float("nan")]))
show("allow_nan=False", lambda: json.dumps([1.0, float("nan")], allow_nan=False))
show("allow_nan=False inf", lambda: json.dumps({"x": float("inf")}, allow_nan=False))
show("bad key", lambda: json.dumps({(1, 2): 3}))
show("bad key sorted", lambda: json.dumps({(1, 2): 3}, sort_keys=True))
print(json.dumps({(1, 2): 3, "ok": 4}, skipkeys=True))
show("unsortable", lambda: json.dumps({"a": 1, 2: 3}, sort_keys=True))
show("not serializable", lambda: json.dumps({"k": [1, {2, 3}]}))
show("not serializable set", lambda: json.dumps(object))
show("bytes", lambda: json.dumps(b"x"))
print(json.dumps({"s": {1, 2, 3}}, default=sorted))
print(json.dumps(decimal.Decimal("1.5"), default=str))

print("== subclasses and enums")


class MyInt(int):
    def __repr__(self):
        return "MyInt!"


class MyFloat(float):
    def __repr__(self):
        return "MyFloat!"


class MyStr(str):
    pass


class MyList(list):
    pass


class MyDict(dict):
    pass


class Color(enum.IntEnum):
    RED = 1


class Ratio(float, enum.Enum):
    HALF = 0.5


print(json.dumps([MyInt(5), MyFloat(2.5), MyStr("s"), MyList([1]), MyDict(a=1), True, Color.RED, Ratio.HALF]))
print(json.dumps({MyInt(5): 1, MyFloat(2.5): 2, Color.RED: 3, MyStr("k"): 4}))
print(json.dumps(collections.OrderedDict([("z", 1), ("a", 2)])))


class ItemsDict(dict):
    def items(self):
        return [("x", 1)]


print(json.dumps(ItemsDict(y=2)), json.dumps(ItemsDict(y=2), indent=1))

print("== circular references")
loop = []
loop.append(loop)
show("list", lambda: json.dumps(loop))
loopd = {}
loopd["self"] = loopd
show("dict", lambda: json.dumps(loopd))
show("default", lambda: json.dumps(object(), default=lambda o: [o]))
shared = [1]
print(json.dumps([shared, shared, {"a": shared}]))
print(json.dumps(loop, check_circular=False) if False else "skipped")

print("== JSONEncoder")


class Enc(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, complex):
            return [o.real, o.imag]
        return super().default(o)


print(Enc().encode({"c": 1 + 2j}), json.dumps([2j], cls=Enc))
print(list(Enc(indent=1).iterencode([1, {"a": 2j}])))
print(list(json.JSONEncoder().iterencode({"a": [1, 2]}, _one_shot=True)))
show("Enc default", lambda: Enc().encode(object))
buf = io.StringIO()
json.dump({"k": [1, 2, {"x": None}]}, buf, indent=1)
print(buf.getvalue())

print("== loads")
print(json.loads(' {"a": [1, 2.5, -3, 1e3, 1E-2, true, false, null, "s"]} '))
print(json.loads('"\\u00e9\\ud83d\\ude00\\n\\t\\"\\\\\\/\\b\\f\\r"'))
print(json.loads("[]"), json.loads("{}"), json.loads("0"), json.loads("-0"), json.loads("-0.0"))
print(json.loads("123456789012345678901234567890"), json.loads("1.5e400"), json.loads("-1e400"))
print(json.loads('["Infinity", Infinity, -Infinity]'), json.loads("NaN"))
print(json.loads('{"a": 1, "a": 2}'), json.loads('{"é": "中"}'))
print(json.loads(b'{"b": "bytes"}'), json.loads('{"x": 1}'.encode("utf-16")), json.loads(bytearray(b"[1]")))
print(json.loads('{"x": 1}'.encode("utf-8-sig")), json.loads('[2]'.encode("utf-32")))
print(json.loads("[1, 2]", object_hook=None), json.loads('{"x": 1}', object_hook=lambda d: sorted(d)))
print(json.loads('{"b": 1, "a": {"c": 2}}', object_pairs_hook=list))
print(json.loads('{"b": 1, "a": 2}', object_pairs_hook=collections.OrderedDict, object_hook=dict))
print(json.loads("[1.5, 2]", parse_float=decimal.Decimal, parse_int=float))
print(json.loads("[NaN, -Infinity]", parse_constant=lambda name: "<" + name + ">"))
print(json.loads("[1, [2, [3]]]", array_hook=tuple))
print(json.loads('{"a": [1, {"b": []}]}', array_hook=tuple, object_hook=lambda d: len(d)))
print(json.loads('"\x7f"'), json.loads('"tab\there"', strict=False))
print(json.JSONDecoder().raw_decode('[1] trailing'), json.JSONDecoder().raw_decode('{"a": 1}  ', 0))
show("raw_decode idx", lambda: json.JSONDecoder().raw_decode('xx[1]', 2))
d = json.JSONDecoder()
print(d.scan_once("  [1]", 2), type(d.scan_once).__name__)
show("scan_once stop", lambda: d.scan_once("[1]", 3))
show("scan_once bad", lambda: d.scan_once("x", 0))

print("== decode errors")
bad = ["", " ", "[", "[1", "[1,", "[1,]", "[1 2]", '{"a"', '{"a":', '{"a" 1}', '{"a":1,}', '{"a":1 "b":2}',
       "{1: 2}", '{"a":1,', "tru", "nul", '"abc', '"\\x"', '"\\u12"', '"\\u12x4"', '"tab\there"', "01", "-",
       "1.", "1e", "[1] [2]", "\n\n  [1,\n  ]", '"\\', "[-]", "{,}", '{"a":1}}', "﻿[1]", "[1]\x00"]
for text in bad:
    try:
        json.loads(text)
        print(repr(text), "no error")
    except json.JSONDecodeError as e:
        print(repr(text), "|", e, "|", e.msg, e.pos, e.lineno, e.colno, e.doc == text)
show("not str", lambda: json.loads(12))
show("bytes invalid", lambda: json.loads(b'"\xff"'))
e = json.JSONDecodeError("msg", "ab\ncd", 4)
print(e, e.args, e.__reduce__()[1], isinstance(e, ValueError))

print("== _json functions")
print(_json.scanstring('"abc"', 1), _json.scanstring('x"\\u0041\\n"', 2), _json.scanstring('"\\ud83d\\ude00x"', 1))
print(_json.scanstring('"a\tb"', 1, False))
show("scanstring unterminated", lambda: _json.scanstring('"abc', 1))
show("scanstring control", lambda: _json.scanstring('"a\nb"', 1))
show("scanstring end", lambda: _json.scanstring("abc", 10))
show("scanstring negative", lambda: _json.scanstring("abc", -1))
show("scanstring type", lambda: _json.scanstring(b"abc", 1))
show("scanstring args", lambda: _json.scanstring("abc"))
show("scanstring big", lambda: _json.scanstring("abc", sys.maxsize + 1))
print(_json.encode_basestring_ascii("aé\U0001f600\"\\\n\x00"), _json.encode_basestring("aé\"\x1f"))
show("encode_basestring_ascii type", lambda: _json.encode_basestring_ascii(5))
show("encode_basestring type", lambda: _json.encode_basestring(b"x"))
print(_json.encode_basestring_ascii(MyStr("q")))
enc = _json.make_encoder(None, lambda o: "DEF", _json.encode_basestring_ascii, None, ":", ",", True, True, False)
print(enc({"b": [1, object()], "a": 1.5}, 0))
enc3 = _json.make_encoder(None, lambda o: "DEF", _json.encode_basestring_ascii, None, ":", ",", False, True, False)
print(enc3({"b": [1, object()], (1,): 2, 3: None}, 0))
enc2 = _json.make_encoder({}, str, json.encoder.py_encode_basestring, "  ", ": ", ",", False, False, True)
print(enc2([1, {"x": [2]}], 1))
show("encoder bad markers", lambda: _json.make_encoder([], str, str, None, ":", ",", 0, 0, 0))
show("encoder bad separator", lambda: _json.make_encoder(None, str, str, None, 1, ",", 0, 0, 0))
show("encoder args", lambda: _json.make_encoder(None, str))
show("encoder level", lambda: enc([], "x"))
show("encoder float repr", lambda: _json.make_encoder(None, str, str, None, ":", ",", 0, 0, 1)(MyFloat(1.0), 0))
show("encoder bad encoder", lambda: _json.make_encoder(None, str, lambda s: 5, None, ":", ",", 0, 0, 1)(["x"], 0))
print(type(enc).__name__, type(enc).__module__, enc.indent, enc.key_separator, enc.item_separator)
print(enc.sort_keys, enc.skipkeys, enc.markers, enc2.markers, enc.default("x"), enc.encoder("é"))
ctx = json.JSONDecoder(object_hook=dict, parse_float=decimal.Decimal, strict=False)
sc = _json.make_scanner(ctx)
print(type(sc).__name__, sc.strict, sc.object_hook, sc.parse_float, sc.parse_int, sc.parse_constant("-Infinity"))
print(sc('{"a": 1.25, "b": "x\ty"}', 0), sc("  [true]", 2))
show("scanner index", lambda: sc("[1]", -1))
show("scanner type", lambda: sc(b"[1]", 0))
show("make_scanner context", lambda: _json.make_scanner(object()))
show("make_scanner kwargs", lambda: type(_json.make_scanner(context=ctx)))


class Ctx:
    strict = 0
    object_hook = None
    object_pairs_hook = None
    array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = str
    memo = None


print(_json.make_scanner(Ctx())('[1, 2.5, "\tx", NaN]', 0))

print("== what the pure-Python json and json.dump rely on")
import math
import os
import re
import tempfile


class Weird(float, enum.Enum):
    inf = float("inf")
    nan = float("nan")


class Floaty:
    def __float__(self):
        return 2.25


class BadFloat:
    def __float__(self):
        return 1


print(math.isnan(Weird.nan), math.isinf(Weird.inf), math.sqrt(MyFloat(6.25)), math.floor(Floaty()))
show("__float__ returns int", lambda: math.sqrt(BadFloat()))
ws = re.compile(r"[ \t\n\r]*")
print(ws.match("ab", 5).span(), ws.match("ab", 5).pos, ws.search("ab", 9).span(), ws.findall("ab", 5))
show("pos too big", lambda: ws.match("ab", sys.maxsize + 1))
print(json.decoder.py_scanstring('"abc"', 1), json.loads("[1, 2]   "))
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "data.json")
    with open(path, "w+") as f:
        json.dump({"k": list(range(3000))}, f, indent=1)
        print(f.tell())
        f.seek(0)
        print(len(f.read()), len(json.loads(open(path).read())["k"]))
    with open(path, "w") as f:
        for n in range(3):
            f.write("line %d\n" % n)
        f.flush()
        print(repr(open(path).read()))
