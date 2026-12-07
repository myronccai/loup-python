# csv: the _csv module (the Dialect type and its checks, the registry,
# field_size_limit, reader and writer objects and their errors) and the csv
# module over it.
import _csv, io, sys

def show(label, fn):
    try:
        r = fn()
        print(label, "->", repr(r))
    except BaseException as e:
        print(label, "!!", type(e).__module__ + "." + type(e).__name__, e)

D = _csv.Dialect
def attrs(d):
    return (d.delimiter, d.doublequote, d.escapechar, d.lineterminator, d.quotechar, d.quoting, d.skipinitialspace, d.strict)

show("default", lambda: attrs(D()))
vals = [None, "", "a", "ab", ",", " ", "\n", "\r", "\t", '"', b"x", 1, 0, 1.5, True, [], "\0", "é", "\U0001f600"]
for name in ("delimiter", "escapechar", "quotechar", "lineterminator", "quoting", "doublequote", "skipinitialspace", "strict"):
    for v in vals + [-1, 6, 7, 2**70, "x" * 3]:
        show(f"{name}={v!r}", lambda: attrs(D(**{name: v})))
for kw in ({"quotechar": None}, {"quotechar": None, "quoting": 0}, {"quotechar": None, "quoting": 3}, {"quotechar": "", "quoting": 3},
           {"delimiter": "x", "escapechar": "x"}, {"delimiter": "x", "quotechar": "x"}, {"escapechar": "x", "quotechar": "x"},
           {"delimiter": "x", "lineterminator": "axb"}, {"escapechar": "x", "lineterminator": "axb"}, {"quotechar": "x", "lineterminator": "x"},
           {"delimiter": " ", "skipinitialspace": True}, {"escapechar": " ", "skipinitialspace": True}, {"quotechar": " ", "skipinitialspace": True},
           {"escapechar": " "}, {"quotechar": " "}, {"quotechar": "\n"}, {"escapechar": "\r"},
           {"bogus": 1}, {"lineterminator": ""}, {"quoting": 3, "quotechar": None, "delimiter": ";"},
           {"quotechar": '"', "escapechar": '"', "delimiter": '"'}, {"delimiter": "\n", "quoting": 9}, {"delimiter": 5, "quoting": "x"},
           {"quoting": None}, {"doublequote": None}, {"strict": "yes"}, {"skipinitialspace": []}):
    show(f"kw {kw!r}", lambda: attrs(D(**kw)))
class Src:
    delimiter = ";"
    quotechar = "'"
    lineterminator = "\n"
class Bad:
    @property
    def delimiter(self): raise ValueError("boom")
class Partial:
    quoting = 1
show("from Src", lambda: attrs(D(Src)))
show("from Src()", lambda: attrs(D(Src())))
show("Src + kw", lambda: attrs(D(Src, delimiter="|", strict=1)))
show("from Bad", lambda: attrs(D(Bad())))
show("from Partial", lambda: attrs(D(Partial)))
show("from int", lambda: attrs(D(5)))
show("from None", lambda: attrs(D(None)))
show("from str unknown", lambda: attrs(D("nope")))
d0 = D()
show("reuse", lambda: D(d0) is d0)
show("reuse kw", lambda: D(d0, strict=False) is d0)
class Sub(D): pass
show("sub", lambda: (type(Sub()).__name__, type(Sub(d0)).__name__, Sub(d0) is d0, type(D(Sub())).__name__))
show("setattr", lambda: setattr(d0, "delimiter", ";"))
show("setattr new", lambda: setattr(d0, "zzz", 1))
show("delattr", lambda: delattr(d0, "quoting"))
show("repr type", lambda: (D.__name__, D.__qualname__, D.__module__, D.__doc__ is None or D.__doc__[:40]))
import pickle, copy
show("pickle", lambda: pickle.dumps(d0))
show("copy", lambda: copy.copy(d0))
show("reduce_ex", lambda: d0.__reduce_ex__(2))
show("hash", lambda: isinstance(hash(d0), int))
# registry
show("list", lambda: _csv.list_dialects())
show("register", lambda: _csv.register_dialect("a", delimiter=";"))
show("register2", lambda: _csv.register_dialect("b", Src, strict=True))
show("register bad name", lambda: _csv.register_dialect(5))
show("register no args", lambda: _csv.register_dialect())
show("register 3 args", lambda: _csv.register_dialect("x", Src, 3))
show("register bad kw", lambda: _csv.register_dialect("x", zzz=3))
show("register bad dialect", lambda: _csv.register_dialect("x", delimiter="ab"))
show("register unhashable-ish", lambda: _csv.register_dialect("c" * 2, None))
show("list", lambda: sorted(_csv.list_dialects()))
show("get", lambda: attrs(_csv.get_dialect("b")))
show("get same", lambda: _csv.get_dialect("b") is _csv.get_dialect("b"))
show("get unknown", lambda: _csv.get_dialect("zz"))
show("get bad", lambda: _csv.get_dialect(5))
show("get unhashable", lambda: _csv.get_dialect([]))
show("unregister", lambda: _csv.unregister_dialect("a"))
show("unregister again", lambda: _csv.unregister_dialect("a"))
show("unregister unhashable", lambda: _csv.unregister_dialect([]))
show("unregister kw", lambda: _csv.unregister_dialect(name="b"))
show("list", lambda: sorted(_csv.list_dialects()))
show("_dialects", lambda: sorted(_csv._dialects))
show("D by name", lambda: attrs(D("cc")))
show("reader by name kw", lambda: attrs(_csv.reader([], "cc", delimiter="!").dialect))
# field_size_limit
show("fsl", lambda: _csv.field_size_limit())
show("fsl set", lambda: _csv.field_size_limit(10))
show("fsl get", lambda: _csv.field_size_limit())
show("fsl str", lambda: _csv.field_size_limit("1"))
show("fsl float", lambda: _csv.field_size_limit(1.0))
show("fsl bool", lambda: _csv.field_size_limit(True))
show("fsl big", lambda: _csv.field_size_limit(2**70))
show("fsl neg", lambda: _csv.field_size_limit(-5))
show("fsl get", lambda: _csv.field_size_limit())
show("fsl kw", lambda: _csv.field_size_limit(new_limit=3))
show("fsl get", lambda: _csv.field_size_limit())
show("limit0", lambda: list(_csv.reader(["a,b"])))
_csv.field_size_limit(0)
show("limit0 empty", lambda: list(_csv.reader([",", ""])))
_csv.field_size_limit(3)
show("limit3", lambda: list(_csv.reader(["abc,de", "abcd"])))
_csv.field_size_limit(131072)
# reader / writer objects
show("reader()", lambda: _csv.reader())
show("reader(5)", lambda: _csv.reader(5))
show("reader 3 pos", lambda: _csv.reader([], "excel", 3))
show("reader kw csvfile", lambda: _csv.reader(csvfile=[]))
show("reader dialect kw", lambda: attrs(_csv.reader([], dialect=Src).dialect))
show("reader bad kw", lambda: _csv.reader([], zzz=1))
show("reader bad dialect", lambda: _csv.reader([], "nope"))
show("reader none dialect", lambda: attrs(_csv.reader([], None).dialect))
r = _csv.reader(["a,b\r\n", "c"])
show("reader attrs", lambda: (type(r).__name__, type(r).__module__, type(r).__qualname__, r.line_num, iter(r) is r, next(r), r.line_num, next(r), r.line_num))
show("reader next end", lambda: next(r))
show("reader set", lambda: setattr(r, "line_num", 3))
show("reader set dialect", lambda: setattr(r, "dialect", 3))
show("reader set new", lambda: setattr(r, "zz", 3))
show("Reader()", lambda: _csv.Reader())
show("Writer()", lambda: _csv.Writer())
show("type(r)([])", lambda: type(r)([]))
show("Reader is", lambda: (_csv.Reader is type(r), _csv.Reader.__name__, _csv.Writer.__name__))
show("pickle reader", lambda: pickle.dumps(r))
show("bytes line", lambda: list(_csv.reader([b"a,b"])))
show("int line", lambda: list(_csv.reader([1])))
show("None line", lambda: list(_csv.reader([None])))
class StrSub(str): pass
show("strsub line", lambda: list(_csv.reader([StrSub("a,b")])))
def gen():
    yield "a,b"
    raise KeyError("in iter")
show("iter raises", lambda: list(_csv.reader(gen())))
show("writer()", lambda: _csv.writer())
show("writer(5)", lambda: _csv.writer(5))
show("writer kw", lambda: _csv.writer(fileobj=io.StringIO()))
class W:
    def __init__(self): self.rows = []
    def write(self, s):
        self.rows.append(s)
        return ("ret", len(s))
w = W()
wr = _csv.writer(w)
show("writer attrs", lambda: (type(wr).__name__, type(wr).__module__, attrs(wr.dialect)))
show("writerow ret", lambda: wr.writerow(["a", 1, None, 1.5, True, "x,y", 'q"q', "", b"b", 2+3j, 10**30]))
show("writerows ret", lambda: wr.writerows([[1], (2, 3), "ab", {4: 5}, iter([6])]))
show("rows", lambda: w.rows)
show("writerow int", lambda: wr.writerow(5))
show("writerow none", lambda: wr.writerow(None))
show("writerows int", lambda: wr.writerows(5))
show("writerows inner int", lambda: wr.writerows([[1], 5]))
show("writerow empty", lambda: (wr.writerow([]), w.rows[-1]))
show("writerow [None]", lambda: (wr.writerow([None]), w.rows[-1]))
show("writerow ['']", lambda: (wr.writerow([""]), w.rows[-1]))
show("writerow str", lambda: (wr.writerow("abc"), w.rows[-1]))
class BadStr:
    def __str__(self): raise OSError("str failed")
show("writerow badstr", lambda: wr.writerow([1, BadStr()]))
def badgen():
    yield 1
    raise KeyError("gen")
show("writerow badgen", lambda: wr.writerow(badgen()))
show("writer set dialect", lambda: setattr(wr, "dialect", 3))
class NoCall:
    write = 5
show("writer noncallable write", lambda: _csv.writer(NoCall()))
show("writer noncallable write row", lambda: _csv.writer(NoCall()).writerow([1]))
class RaiseW:
    def write(self, s): raise OSError("disk")
show("write raises", lambda: _csv.writer(RaiseW()).writerow([1]))
for q in range(6):
    for row in ([None], [""], [None, None], ["", ""], [1, "a", None, "", 1.5], [" a", "a "], ["\n"], ["\r"], ['"'], [","]):
        def run(q=q, row=row):
            w = W()
            _csv.writer(w, quoting=q).writerow(row)
            return w.rows
        show(f"q{q} {row!r}", run)
show("QUOTE", lambda: (_csv.QUOTE_MINIMAL, _csv.QUOTE_ALL, _csv.QUOTE_NONNUMERIC, _csv.QUOTE_NONE, _csv.QUOTE_STRINGS, _csv.QUOTE_NOTNULL))
show("Error", lambda: (_csv.Error.__name__, _csv.Error.__module__, _csv.Error.__mro__, _csv.Error.__doc__))
show("__version__", lambda: _csv.__version__)
for fn in (_csv.reader, _csv.writer, _csv.register_dialect, _csv.unregister_dialect, _csv.get_dialect, _csv.list_dialects, _csv.field_size_limit):
    show("doc " + fn.__name__, lambda: fn.__doc__)
show("doc D", lambda: D.__doc__)
show("doc R", lambda: (_csv.Reader.__doc__, _csv.Writer.__doc__, _csv.Writer.writerow.__doc__, _csv.Writer.writerows.__doc__))

show("two positional", lambda: attrs(D(Src, "|")))
show("get kw", lambda: attrs(_csv.get_dialect(name="cc")))
show("subclass", lambda: type("X", (_csv.Reader,), {}).__name__)

print("== reading")
import csv


def read(text, **kw):
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), **kw))
        print(repr(text), kw, "->", rows)
    except Exception as e:
        print(repr(text), kw, "!!", type(e).__name__, e)


for text in ("a,b,c\r\n1,2,3\r\n", "a,b\n\n c , d \n", '"a,1","b""q",c\n', '"multi\nline",x\r\n"un', "a\rb\nc\r\n",
             'a,"b"c,d\n', '"a" ,b\n', "a\\,b,c\\\nd\n", "1,2.5,x,,\"\"\n", "", "\n", ",\n", "a,b\r\r\nc", "a\rb"):
    read(text)
    read(text, strict=True)
    read(text, escapechar="\\", doublequote=False)
    read(text, quoting=csv.QUOTE_NONE)
    read(text, skipinitialspace=True, delimiter=" ")
for quoting in (csv.QUOTE_NONNUMERIC, csv.QUOTE_STRINGS, csv.QUOTE_NOTNULL):
    read('1,"2",,"",3.5e1\n', quoting=quoting)
    read('1,abc\n', quoting=quoting)
read("a;b|c", delimiter=";", lineterminator="|")
read("a\tb", dialect="excel-tab")
read("a:b", dialect="unix", delimiter=":")
r = csv.reader(["a,b\n", '"x\n', 'y",z\n', "last"])
for row in r:
    print(r.line_num, row)
csv.field_size_limit(4)
read("abcd,ef\n")
read("abcde\n")
read('"abcde"\n')
csv.field_size_limit(131072)

print("== writing")


def write(rows, **kw):
    out = io.StringIO(newline="")
    try:
        csv.writer(out, **kw).writerows(rows)
        print(rows, kw, "->", repr(out.getvalue()))
    except Exception as e:
        print(rows, kw, "!!", type(e).__name__, e, repr(out.getvalue()))


samples = [[["a", "b c", "d,e", 'f"g', "h\ni", "", None, 1, 2.5, True]], [[""]], [[None]], [[]], [["", ""], [" x", "y "]],
           [["a\\b", "c'd", "e\rf"]], [[1e20, -0.0, 10 ** 25, 3 + 4j, b"by", (1, 2)]]]
for rows in samples:
    for quoting in (csv.QUOTE_MINIMAL, csv.QUOTE_ALL, csv.QUOTE_NONNUMERIC, csv.QUOTE_NONE, csv.QUOTE_STRINGS,
                    csv.QUOTE_NOTNULL):
        write(rows, quoting=quoting)
        write(rows, quoting=quoting, escapechar="\\", doublequote=False)
    write(rows, dialect="unix")
    write(rows, delimiter=" ", skipinitialspace=True)
    write(rows, quotechar="'", lineterminator="!")
    write(rows, quotechar=None, escapechar="\\")

print("== the csv module")
print(csv.list_dialects(), csv.excel.delimiter, csv.unix_dialect.quoting, csv.excel_tab.delimiter)
print(issubclass(csv.Error, Exception), csv.Error is _csv.Error, csv.QUOTE_STRINGS, csv.QUOTE_NOTNULL)


class Pipes(csv.Dialect):
    delimiter = "|"
    quotechar = "'"
    doublequote = True
    skipinitialspace = False
    lineterminator = "\n"
    quoting = csv.QUOTE_MINIMAL


csv.register_dialect("pipes", Pipes)
print(sorted(csv.list_dialects()), csv.get_dialect("pipes").delimiter)
write([["a|b", "c'd"]], dialect="pipes")
read("a|'b|c'|d''\n", dialect="pipes")
print(list(csv.reader(["a|'b|c'|d''\n"], dialect=Pipes())))
csv.unregister_dialect("pipes")


class BadDialect(csv.Dialect):
    delimiter = "ab"
    quotechar = '"'
    lineterminator = "\n"
    quoting = csv.QUOTE_MINIMAL


try:
    BadDialect()
except csv.Error as e:
    print("BadDialect", e)
source = io.StringIO("name,age,city\r\nAnn,30,Oslo\r\nBob,25\r\nCy,41,Rome,extra,more\r\n\r\n", newline="")
dr = csv.DictReader(source, restkey="rest", restval="?")
print(dr.fieldnames, [row for row in dr], dr.line_num)
out = io.StringIO(newline="")
dw = csv.DictWriter(out, fieldnames=["a", "b"], restval="-", extrasaction="ignore")
dw.writeheader()
dw.writerow({"a": 1, "b": "x,y", "c": "dropped"})
dw.writerows([{"a": None}, {"b": 2}])
print(repr(out.getvalue()))
try:
    csv.DictWriter(io.StringIO(), fieldnames=["a"]).writerow({"a": 1, "z": 2})
except ValueError as e:
    print("ValueError", e)
sniffer = csv.Sniffer()
sample = "name;age;city\nAnn;30;Oslo\nBob;25;Rome\nCy;41;Bern\n"
sniffed = sniffer.sniff(sample)
print(repr(sniffed.delimiter), repr(sniffed.quotechar), sniffed.doublequote, sniffed.skipinitialspace, sniffer.has_header(sample))
sniffed = sniffer.sniff("'a', 'b c', 'd'\n'e', 'f', 'g'\n")
print(repr(sniffed.delimiter), repr(sniffed.quotechar), sniffed.skipinitialspace)
try:
    sniffer.sniff("abc")
except csv.Error as e:
    print("sniff", e)
