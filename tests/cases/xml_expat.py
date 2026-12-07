# pyexpat over data.xmlparser: handlers, positions, errors, incremental
# feeding, namespaces, buffer_text, interning, the DTD events, external
# entities, handler exceptions and results, attributes and the module.
import io
import sys
import pyexpat
from xml.parsers import expat


def show(label, func, *args, **kwargs):
    try:
        result = func(*args, **kwargs)
    except Exception as e:
        print(label, "->", type(e).__name__, e, getattr(e, "code", ""), getattr(e, "__notes__", ""))
        return None
    print(label, "->", repr(result))
    return result


def logging_parser(out, p=None, **kwargs):
    if p is None:
        p = pyexpat.ParserCreate(**kwargs)

    def at():
        return " @%d:%d:%d" % (p.CurrentLineNumber, p.CurrentColumnNumber, p.CurrentByteIndex)

    p.StartElementHandler = lambda name, attrs: out.append("start %s %r%s" % (name, attrs, at()))
    p.EndElementHandler = lambda name: out.append("end %s%s" % (name, at()))
    p.CharacterDataHandler = lambda data: out.append("chars %r%s" % (data, at()))
    p.ProcessingInstructionHandler = lambda target, data: out.append("pi %s %r%s" % (target, data, at()))
    p.CommentHandler = lambda data: out.append("comment %r%s" % (data, at()))
    p.StartCdataSectionHandler = lambda: out.append("startcdata" + at())
    p.EndCdataSectionHandler = lambda: out.append("endcdata" + at())
    p.StartNamespaceDeclHandler = lambda prefix, uri: out.append("startns %r %r%s" % (prefix, uri, at()))
    p.EndNamespaceDeclHandler = lambda prefix: out.append("endns %r%s" % (prefix, at()))
    p.XmlDeclHandler = lambda v, e, s: out.append("xmldecl %r %r %r%s" % (v, e, s, at()))
    p.StartDoctypeDeclHandler = lambda n, s, pub, i: out.append("startdoctype %r %r %r %r%s" % (n, s, pub, i, at()))
    p.EndDoctypeDeclHandler = lambda: out.append("enddoctype" + at())
    p.EntityDeclHandler = lambda *a: out.append("entitydecl %r%s" % (a, at()))
    p.UnparsedEntityDeclHandler = lambda *a: out.append("unparsed %r%s" % (a, at()))
    p.NotationDeclHandler = lambda *a: out.append("notation %r%s" % (a, at()))
    p.ElementDeclHandler = lambda name, model: out.append("elementdecl %r %r%s" % (name, model, at()))
    p.AttlistDeclHandler = lambda *a: out.append("attlist %r%s" % (a, at()))
    p.SkippedEntityHandler = lambda name, is_pe: out.append("skipped %r %r%s" % (name, is_pe, at()))
    return p


def parse_log(data, chunks=None, **kwargs):
    out = []
    p = logging_parser(out, **kwargs)
    try:
        if chunks is None:
            p.Parse(data, True)
        else:
            for i in range(0, len(data), chunks):
                p.Parse(data[i:i + chunks], False)
            p.Parse(b"" if isinstance(data, bytes) else "", True)
    except expat.ExpatError as e:
        out.append("error %s code=%d line=%d offset=%d byte=%d" % (e, e.code, e.lineno, e.offset, p.ErrorByteIndex))
    except Exception as e:
        out.append("raised %s %s code=%d byte=%d" % (type(e).__name__, e, p.ErrorCode, p.ErrorByteIndex))
    for line in out:
        print("  " + line)
    return p


print("== module")
print(pyexpat.EXPAT_VERSION, pyexpat.version_info, pyexpat.native_encoding)
print(pyexpat.features)
print(sorted(k for k in vars(pyexpat) if not k.startswith("_") and k != "expat_CAPI"))
print(expat.ParserCreate is pyexpat.ParserCreate, expat.error is expat.ExpatError)
print(expat.ExpatError.__module__, expat.ExpatError.__name__, expat.ExpatError.__mro__[1:])
print(pyexpat.XMLParserType.__name__, pyexpat.XMLParserType.__module__, pyexpat.XMLParserType.__doc__)
print(pyexpat.errors.__name__, pyexpat.errors.__doc__, pyexpat.model.__name__, pyexpat.model.__doc__)
print(sys.modules["pyexpat.errors"] is pyexpat.errors, sys.modules["xml.parsers.expat.model"] is pyexpat.model)
print(pyexpat.errors.XML_ERROR_SYNTAX, pyexpat.errors.XML_ERROR_NOT_STARTED, len(pyexpat.errors.codes))
print(pyexpat.errors.codes["mismatched tag"], pyexpat.errors.messages[43])
print(sorted((k, v) for k, v in vars(pyexpat.model).items() if k.startswith("XML_")))
print(pyexpat.XML_PARAM_ENTITY_PARSING_NEVER, pyexpat.XML_PARAM_ENTITY_PARSING_UNLESS_STANDALONE,
      pyexpat.XML_PARAM_ENTITY_PARSING_ALWAYS)
for code in (0, 1, 4, 35, 44, 45, -1, 2 ** 32 + 2):
    show("ErrorString(%r)" % code, pyexpat.ErrorString, code)
show("ErrorString('x')", pyexpat.ErrorString, "x")
show("ErrorString(2**70)", pyexpat.ErrorString, 2 ** 70)

print("== ParserCreate")
show("encoding=1", pyexpat.ParserCreate, encoding=1)
show("namespace_separator=42", pyexpat.ParserCreate, namespace_separator=42)
show("namespace_separator='ab'", pyexpat.ParserCreate, namespace_separator="ab")
show("namespace_separator='\\xe9'", pyexpat.ParserCreate, namespace_separator="\xe9")
show("intern=1", pyexpat.ParserCreate, intern=1)
show("xmlparser()", pyexpat.XMLParserType)
print("dir", [n for n in dir(pyexpat.ParserCreate()) if not n.startswith("__")])
try:
    class Sub(pyexpat.XMLParserType):
        pass
except TypeError as e:
    print("subclass ->", e)
p = pyexpat.ParserCreate()
print([getattr(p, n) for n in ("buffer_size", "buffer_text", "buffer_used", "namespace_prefixes",
                               "ordered_attributes", "specified_attributes", "intern")])
print([getattr(p, n) for n in ("ErrorCode", "ErrorLineNumber", "ErrorColumnNumber", "ErrorByteIndex",
                               "CurrentLineNumber", "CurrentColumnNumber", "CurrentByteIndex")])
print(p.StartElementHandler, p.DefaultHandlerExpand, p.GetBase(), p.GetInputContext(), p.GetReparseDeferralEnabled())
print(pyexpat.ParserCreate(intern=None).intern)

print("== attributes")
for name in ("StartElementHandler", "buffer_text", "buffer_size", "CurrentLineNumber", "ErrorCode", "intern",
             "buffer_used", "foo"):
    try:
        delattr(p, name)
    except Exception as e:
        print("del", name, "->", type(e).__name__, e)
for name in ("buffer_used", "ErrorCode", "intern", "foo"):
    try:
        setattr(p, name, 1)
    except Exception as e:
        print("set", name, "->", type(e).__name__, e)
try:
    p.foo
except AttributeError as e:
    print("get foo ->", e)
for value in (-1, 0, 2 ** 31, 512.0, "x", 2 ** 70, True):
    q = pyexpat.ParserCreate()
    try:
        q.buffer_size = value
        print("buffer_size", repr(value), "->", q.buffer_size, q.buffer_text)
    except Exception as e:
        print("buffer_size", repr(value), "->", type(e).__name__, e)
q = pyexpat.ParserCreate()
q.buffer_size = 8192
print("same size", q.buffer_text)
q.ordered_attributes = 5
q.specified_attributes = []
q.namespace_prefixes = "yes"
print(q.ordered_attributes, q.specified_attributes, q.namespace_prefixes)

print("== basic")
DOC = b"""<?xml version="1.0" encoding="utf-8" standalone="no"?>
<!DOCTYPE doc [
  <!ELEMENT doc (a|b)*>
  <!ELEMENT a (#PCDATA|b)*>
  <!ELEMENT b EMPTY>
  <!ATTLIST a x CDATA "dflt" y (p|q) #REQUIRED z ID #IMPLIED>
  <!ENTITY e "ent &amp; ity">
  <!ENTITY ext SYSTEM "ext.xml">
  <!ENTITY unp SYSTEM "pic.gif" NDATA gif>
  <!NOTATION gif PUBLIC "-//gif//EN">
  <?pi in dtd?>
]>
<doc>
  <!-- comment -->
  <a y="p">text &e; &#65;&#x42;<![CDATA[<raw> & stuff]]><b/></a>
  <?target data here?>
  &ext;&undef;
</doc>
"""
parse_log(DOC)
print("-- in pieces")
parse_log(DOC, chunks=7)
print("-- str input")
parse_log("<r a='é'>€\U0001f600</r>")

print("== ordered and specified attributes")
out = []
p = logging_parser(out)
p.ordered_attributes = True
p.specified_attributes = True
p.Parse(b"<!DOCTYPE r [<!ATTLIST r d CDATA 'D' e CDATA 'E'>]><r e='1' b='2' a='3'/>", True)
p2 = logging_parser(out)
p2.ordered_attributes = True
p2.Parse(b"<!DOCTYPE r [<!ATTLIST r d CDATA 'D' e CDATA 'E'>]><r e='1' b='2' a='3'/>", True)
p3 = logging_parser(out)
p3.Parse(b"<!DOCTYPE r [<!ATTLIST r d CDATA 'D' e CDATA 'E'>]><r e='1' b='2' a='3'/>", True)
print("\n".join(out))

print("== namespaces")
NSDOC = b"<a xmlns='http://d' xmlns:p='http://p'><p:b p:x='1' y='2'><c xmlns=''/></p:b></a>"
parse_log(NSDOC, namespace_separator="!")
out = []
p = logging_parser(out, namespace_separator=" ")
p.namespace_prefixes = True
p.Parse(NSDOC, True)
print("\n".join(out))
parse_log(NSDOC, namespace_separator="")
parse_log(b"<p:a/>", namespace_separator="!")
parse_log(b"<a xmlns:xml='http://other'/>", namespace_separator="!")

print("== errors")
for doc in (b"", b"<a>", b"<a></b>", b"<a x='1' x='2'/>", b"<a>&nope;</a>", b"<a/><b/>", b"<a>\x01</a>",
            b"<?xml version='2.0'?><a/>", b"<a>\xff</a>", b"<a>\n\n  <b>&#0;</b></a>", "<a>é</b>"):
    parse_log(doc)
p = pyexpat.ParserCreate()
show("first", p.Parse, b"<a></b>", True)
show("again", p.Parse, b"<a/>", True)
print(p.ErrorCode, p.ErrorLineNumber, p.ErrorColumnNumber, p.ErrorByteIndex)
p = pyexpat.ParserCreate()
show("done", p.Parse, b"<a/>", True)
show("after done", p.Parse, b"", True)
show("bad data", pyexpat.ParserCreate().Parse, 1)
show("surrogate", pyexpat.ParserCreate().Parse, "\ud800")
show("bytearray", pyexpat.ParserCreate().Parse, bytearray(b"<a/>"), 1)
show("memoryview", pyexpat.ParserCreate().Parse, memoryview(b"<a/>"), True)

print("== incremental")
p = pyexpat.ParserCreate()
out = []
logging_parser(out, p)
for piece in (b"<ro", b"ot a", b"='1'>hel", b"lo</r", b"oot>"):
    p.Parse(piece)
    out.append("-- fed %r: line %d col %d byte %d" % (piece, p.CurrentLineNumber, p.CurrentColumnNumber,
                                                       p.CurrentByteIndex))
p.Parse(b"", True)
print("\n".join(out))

print("== buffer_text")


def buffered(doc, size=None, chunk=None, toggle=None):
    out = []
    p = pyexpat.ParserCreate()
    p.buffer_text = True
    if size is not None:
        p.buffer_size = size

    def chars(data):
        out.append("chars %r used=%d" % (data, p.buffer_used))
        if toggle == "off":
            p.buffer_text = False
        elif toggle == "none":
            p.CharacterDataHandler = None
    p.CharacterDataHandler = chars
    p.StartElementHandler = lambda n, a: out.append("start %s used=%d" % (n, p.buffer_used))
    p.EndElementHandler = lambda n: out.append("end " + n)
    p.CommentHandler = lambda c: out.append("comment")
    if chunk is None:
        p.Parse(doc, True)
    else:
        for i in range(0, len(doc), chunk):
            p.Parse(doc[i:i + chunk])
        p.Parse(b"", True)
    print(" ", out, p.buffer_text)


buffered(b"<a>one &amp; two<!--c-->three\nfour<b/>five</a>")
buffered(b"<a>one &amp; two<!--c-->three\nfour<b/>five</a>", chunk=5)
buffered(b"<a>abcdefghij&amp;klmnop</a>", size=4)
buffered(b"<a>abc&amp;defgh&lt;ij</a>", size=6)
buffered(b"<a>abc&amp;defgh&lt;ij<b/>x</a>", size=6, toggle="off")
buffered(b"<a>abc&amp;defgh&lt;ij<b/>x</a>", size=6, toggle="none")
buffered("<a>éééé</a>".encode(), size=3)
p = pyexpat.ParserCreate()
p.buffer_text = True
got = []
p.CharacterDataHandler = got.append
p.Parse(b"<a>partial", False)
print(" flushed at end of Parse:", got, p.buffer_used)
p.buffer_text = False
p.CharacterDataHandler = got.append
p.Parse(b" more</a>", True)
print(" ", got)

print("== intern")
p = pyexpat.ParserCreate()
p.StartElementHandler = lambda n, a: None
p.EndElementHandler = lambda n: None
p.EntityDeclHandler = lambda *a: None
p.Parse(b"<!DOCTYPE r [<!ENTITY e 'v'>]><r b='1' a='2'><r b='3'/></r>", True)
print(p.intern)
table = {"r": "R?"}
p = pyexpat.ParserCreate(intern=table)
names = []
p.StartElementHandler = lambda n, a: names.append((n, a))
p.Parse(b"<r x='1'/>", True)
print(names, table, p.intern is table)
p = pyexpat.ParserCreate(intern=None)
p.StartElementHandler = lambda n, a: None
p.Parse(b"<r/>", True)
print(p.intern)

print("== default handlers")
for which in ("DefaultHandler", "DefaultHandlerExpand"):
    out = []
    p = pyexpat.ParserCreate()
    setattr(p, which, lambda s: out.append(s))
    p.StartElementHandler = lambda n, a: out.append("<start %s>" % n)
    p.Parse(b"<!DOCTYPE r [<!ENTITY e 'E<i/>'>]><r>x&e;&amp;<?p d?><!--c--></r>", True)
    print(which, out)
p = pyexpat.ParserCreate()
out = []
p.DefaultHandler = lambda s: out.append(("d", s))
p.DefaultHandlerExpand = lambda s: out.append(("x", s))
p.Parse(b"<r>a</r>", False)
p.DefaultHandlerExpand = None
p.Parse(b"", True)
print(out, p.DefaultHandler is not None, p.DefaultHandlerExpand)

print("== handler changes inside handlers")
out = []
p = pyexpat.ParserCreate()


def start(name, attrs):
    out.append("start " + name)
    if name == "b":
        p.CharacterDataHandler = None
        p.EndElementHandler = None
        p.DefaultHandler = lambda s: out.append("default %r" % s)


p.StartElementHandler = start
p.CharacterDataHandler = lambda d: out.append("chars %r" % d)
p.EndElementHandler = lambda n: out.append("end " + n)
p.Parse(b"<a>x<b>y</b>z</a>", True)
print(out)

print("== handler exceptions")


def raising_run(doc, handler, n=1, buffer=False, final=True):
    p = pyexpat.ParserCreate()
    p.buffer_text = buffer
    count = [0]

    def h(*args):
        count[0] += 1
        if count[0] == n:
            raise KeyError("boom")
        return 1
    setattr(p, handler, h)
    try:
        p.Parse(doc, final)
        print(" ", handler, n, "no error")
    except KeyError as e:
        print(" ", handler, n, "KeyError", p.ErrorCode, p.ErrorLineNumber, p.ErrorColumnNumber, p.ErrorByteIndex,
              getattr(p, handler), p.ExternalEntityRefHandler)
    try:
        p.Parse(b"", True)
        print("    then ok")
    except Exception as e:
        print("    then", type(e).__name__, e)


raising_run(b"<a><b/><c/></a>", "StartElementHandler", 2)
raising_run(b"<a>hello<b/></a>", "CharacterDataHandler")
raising_run(b"<a>hel&amp;lo<b/></a>", "CharacterDataHandler", 2)
raising_run(b"<a>hel&amp;lo<b/></a>", "CharacterDataHandler", 1, buffer=True)
raising_run(b"<a>hel&amp;lo<b/></a>", "CharacterDataHandler", 1, buffer=True, final=False)
raising_run(b"<!DOCTYPE a [<!ENTITY e '<x/><y/>'>]><a>&e;</a>", "StartElementHandler", 2)
raising_run(b"<!DOCTYPE a [<!ENTITY e '<x/><y/>'>]><a>&e;</a>", "StartElementHandler", 3)
raising_run(b"<!DOCTYPE a [<!ENTITY e 'v'>]><a/>", "EntityDeclHandler")
raising_run(b"<!DOCTYPE a [<!ENTITY e 'v'>]><a/>", "StartDoctypeDeclHandler")
raising_run(b"<!DOCTYPE a [<!ENTITY e 'v'>]><a/>", "EndDoctypeDeclHandler")
raising_run(b"<a/>\n<!--c-->", "CommentHandler")
raising_run(b"<a><![CDATA[xy]]></a>", "StartCdataSectionHandler")
raising_run(b"<a><![CDATA[]]></a>", "StartCdataSectionHandler")
raising_run(b"<a><![CDATA[xy]]></a>", "EndCdataSectionHandler")
raising_run(b"<?xml version='1.0'?><a/>", "XmlDeclHandler")
raising_run(b"<a>x</a>", "DefaultHandler", 3)
raising_run(b"<a>x</a>", "EndElementHandler")
raising_run(b"<?xml version='1.0' standalone='no'?><!DOCTYPE a SYSTEM 'x'><a/>", "NotStandaloneHandler")
raising_run(b"<!DOCTYPE a [<!ENTITY e SYSTEM 'x'>]><a>&e;</a>", "ExternalEntityRefHandler")
p = pyexpat.ParserCreate()


def swallow(name, attrs):
    try:
        p.CharacterDataHandler = None
    except KeyError:
        print("  swallowed")


p.buffer_text = True
p.CharacterDataHandler = lambda d: 1 / 0
p.StartElementHandler = swallow
try:
    p.Parse(b"<a>text<b/>more</a>", True)
except Exception as e:
    print(" ", type(e).__name__, p.ErrorCode)

print("== handler results")
SA = b"<?xml version='1.0' standalone='no'?><!DOCTYPE a SYSTEM 'x'><a/>"
for value in (0, 1, -1, 2 ** 40, None, "x", 1.5, 2 ** 64, True):
    p = pyexpat.ParserCreate()
    p.NotStandaloneHandler = lambda value=value: value
    p.StartElementHandler = lambda *a: print("  start called")
    try:
        p.Parse(SA, True)
        print(" ", repr(value), "ok")
    except Exception as e:
        print(" ", repr(value), type(e).__name__, e, getattr(e, "__notes__", None), p.ErrorCode, p.ErrorByteIndex,
              p.StartElementHandler is not None)
for value in (0, None, 2 ** 40):
    p = pyexpat.ParserCreate()
    p.ExternalEntityRefHandler = lambda *a, value=value: value
    try:
        p.Parse(b"<!DOCTYPE a [<!ENTITY e SYSTEM 'x'><!ENTITY f SYSTEM 'y'>]><a>&e;&f;</a>", True)
        print(" ", repr(value), "ok")
    except Exception as e:
        print(" ", repr(value), type(e).__name__, e, p.ErrorCode, p.ErrorByteIndex)
p = pyexpat.ParserCreate()
p.NotStandaloneHandler = lambda: None
try:
    p.Parse(b"<?xml version='1.0' standalone='no'?><!DOCTYPE a SYSTEM 'x'><a></b>", True)
except Exception as e:
    print("  drained", type(e).__name__, p.ErrorCode, p.ErrorByteIndex)

print("== reentrancy and input context")
p = pyexpat.ParserCreate()
contexts = []


def start_ctx(name, attrs):
    contexts.append(p.GetInputContext())
    try:
        p.Parse(b"<x/>")
    except RuntimeError as e:
        contexts.append(str(e))
    try:
        p.ParseFile(io.BytesIO(b"<x/>"))
    except RuntimeError as e:
        contexts.append(str(e))


p.StartElementHandler = start_ctx
p.Parse(b"<root>\n<a>\n", False)
p.Parse(b"<b/></a>\n</root>", True)
print(contexts, p.GetInputContext())

print("== ParseFile")
p = pyexpat.ParserCreate()
out = []
logging_parser(out, p)
print(p.ParseFile(io.BytesIO(b"<a>" + b"x" * 5000 + b"<b/></a>")), len(out), out[-2:])
show("no read", pyexpat.ParserCreate().ParseFile, 1)


class StrReader:
    def read(self, n):
        return "str"


class BigReader:
    def read(self, n):
        return b"x" * (n + 1)


class CountingReader:
    def __init__(self):
        self.calls = []

    def read(self, n):
        self.calls.append(n)
        return b"<a/>" if len(self.calls) == 1 else b""


show("str read", pyexpat.ParserCreate().ParseFile, StrReader())
show("big read", pyexpat.ParserCreate().ParseFile, BigReader())
reader = CountingReader()
show("counting", pyexpat.ParserCreate().ParseFile, reader)
print(reader.calls)
p = pyexpat.ParserCreate()
show("bad file", p.ParseFile, io.BytesIO(b"<a></b>"))
show("finished", p.ParseFile, io.BytesIO(b"<a/>"))
p = pyexpat.ParserCreate()
p.Parse(b"<a/>", True)
reader = CountingReader()
show("after done", p.ParseFile, reader)
print(reader.calls)

print("== encodings")
parse_log(b"<?xml version='1.0' encoding='iso-8859-1'?><a>\xe9</a>")
parse_log(b"<?xml version='1.0' encoding='cp1252'?><a>\x80\xe9</a>")
parse_log(b"<?xml version='1.0' encoding='koi8-r'?><a x='\xc1'>\xc1</a>")
parse_log(b"<?xml version='1.0' encoding='no-such-codec'?><a/>")
parse_log(b"<?xml version='1.0' encoding='utf-32'?><a/>")
parse_log(b"<a>\xe9</a>", encoding="iso-8859-1")
parse_log(b"<a>\xc1</a>", encoding="koi8-r")
parse_log("<a>é</a>".encode("utf-16"))
parse_log(b"\xff\xfe<\x00a\x00/\x00>\x00")

print("== external entities")
out = []
p = logging_parser(out)
p.SetBase("base/")
entities = {"e1": b"<b>one</b>", "e2": b"<?xml encoding='utf-8'?>two<c/>", "bad": b"<b>",
            "dtd": b"<!ENTITY fromdtd 'from the dtd'><!ATTLIST a x CDATA 'xd'>"}


def extref(context, base, sysid, pubid):
    out.append("extref %r %r %r %r @%d:%d" % (context, base, sysid, pubid, p.CurrentLineNumber,
                                               p.CurrentColumnNumber))
    child = p.ExternalEntityParserCreate(context)
    out.append("child %r %r %r" % (child.GetBase(), child.buffer_text, child.StartElementHandler is not None))
    try:
        child.Parse(entities[sysid], True)
    except expat.ExpatError as e:
        out.append("child error %s" % e)
    return 1


p.ExternalEntityRefHandler = extref
p.SetParamEntityParsing(pyexpat.XML_PARAM_ENTITY_PARSING_ALWAYS)
p.Parse(b"<!DOCTYPE a SYSTEM 'dtd' [<!ENTITY e1 SYSTEM 'e1'><!ENTITY e2 SYSTEM 'e2'><!ENTITY bad SYSTEM 'bad'>]>"
        b"<a>&e1;&e2;&bad;&fromdtd;</a>", True)
print("\n".join(out))
out = []
p = logging_parser(out, namespace_separator="|")


def ns_extref(context, base, sysid, pubid):
    parts = sorted(context.split("\x0c"))
    out.append("context " + repr(parts))
    child = p.ExternalEntityParserCreate(context)
    child.Parse(b"<x:y xmlns:x='urn:x'><z/></x:y>", True)
    return 1


p.ExternalEntityRefHandler = ns_extref
p.Parse(b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e'>]><a xmlns='urn:d' xmlns:p='urn:p'><p:b>&e;</p:b></a>", True)
print("\n".join(out))
p = pyexpat.ParserCreate()
show("eepc 1", p.ExternalEntityParserCreate, 1)
show("eepc enc", p.ExternalEntityParserCreate, "c", 1)
show("eepc none enc", p.ExternalEntityParserCreate, "c", None)
sub = p.ExternalEntityParserCreate(None)
show("sub threshold", sub.SetBillionLaughsAttackProtectionActivationThreshold, 1000)
show("sub factor", sub.SetBillionLaughsAttackProtectionMaximumAmplification, 2.0)
show("sub low factor", sub.SetBillionLaughsAttackProtectionMaximumAmplification, 0.5)
show("sub alloc", sub.SetAllocTrackerActivationThreshold, 1000)

print("== foreign DTD and parameter entities")
for flag in (0, 1, 2, -1, 1.5, 2 ** 63):
    show("SetParamEntityParsing(%r)" % flag, pyexpat.ParserCreate().SetParamEntityParsing, flag)
out = []
p = logging_parser(out)
p.UseForeignDTD()
p.SetParamEntityParsing(pyexpat.XML_PARAM_ENTITY_PARSING_ALWAYS)


def foreign(context, base, sysid, pubid):
    out.append("extref %r %r %r %r" % (context, base, sysid, pubid))
    child = p.ExternalEntityParserCreate(context)
    child.Parse(b"<!ENTITY greeting 'hello'>", True)
    return 1


p.ExternalEntityRefHandler = foreign
p.Parse(b"<a>&greeting;</a>", True)
print("\n".join(out))
show("UseForeignDTD late", p.UseForeignDTD, True)
p = pyexpat.ParserCreate()
p.Parse(b"<a>", False)
show("UseForeignDTD parsing", p.UseForeignDTD, False)
show("SetParamEntityParsing parsing", p.SetParamEntityParsing, 1)
p.SetReparseDeferralEnabled(False)
print(p.GetReparseDeferralEnabled())

print("== limits")
p = pyexpat.ParserCreate()
for value in (None, "x", 1.0, -1, 2 ** 64, 0, 10 ** 6):
    show("threshold %r" % value, p.SetBillionLaughsAttackProtectionActivationThreshold, value)
for value in (None, "x", float("nan"), 0.5, 1, 1e4, float("inf")):
    show("factor %r" % value, p.SetBillionLaughsAttackProtectionMaximumAmplification, value)
for value in (None, -1, 2 ** 64, 0):
    show("alloc threshold %r" % value, p.SetAllocTrackerActivationThreshold, value)
for value in ("x", 0.99, 100.0):
    show("alloc factor %r" % value, p.SetAllocTrackerMaximumAmplification, value)

LAUGHS = b"""<?xml version="1.0"?>
<!DOCTYPE doc [
    <!ENTITY row0 ".">
    <!ELEMENT doc (#PCDATA)>
    <!ENTITY row1 "&row0;&row0;&row0;&row0;&row0;&row0;&row0;&row0;&row0;&row0;">
    <!ENTITY row2 "&row1;&row1;&row1;&row1;&row1;&row1;&row1;&row1;&row1;&row1;">
    <!ENTITY row3 "&row2;&row2;&row2;&row2;&row2;&row2;&row2;&row2;&row2;&row2;">
]>
<doc>&row3;</doc>"""
for threshold, factor in ((3, 1.0), (10 ** 5, 1.0), (0, 1e4)):
    p = pyexpat.ParserCreate()
    p.SetBillionLaughsAttackProtectionActivationThreshold(threshold)
    p.SetBillionLaughsAttackProtectionMaximumAmplification(factor)
    try:
        p.Parse(LAUGHS, True)
        print("laughs", threshold, factor, "ok")
    except expat.ExpatError as e:
        print("laughs", threshold, factor, e.code, str(e).split(":")[0])
for threshold, factor in ((3, 1.0), (10 ** 5, 1.0), (0, 1e4)):
    p = pyexpat.ParserCreate()
    p.SetAllocTrackerActivationThreshold(threshold)
    p.SetAllocTrackerMaximumAmplification(factor)
    try:
        p.Parse(LAUGHS, True)
        print("alloc", threshold, factor, "ok")
    except expat.ExpatError as e:
        print("alloc", threshold, factor, e.code, str(e).split(":")[0])

print("== external parameter entities in entity values")
DTDS = {
    "one": b"<!ENTITY % ext SYSTEM 'val.ent'><!ENTITY e 'before %ext; after'><!ENTITY f 'later'>",
    "two": b"<!ENTITY % x1 SYSTEM 'a.ent'><!ENTITY % x2 SYSTEM 'b.ent'><!ENTITY e '1%x1;2%x2;3'><!ENTITY f 'later'>",
    "nested": b"<!ENTITY % ext SYSTEM 'val.ent'><!ENTITY % in 'i%ext;j'><!ENTITY e 'a%in;b'><!ENTITY f 'later'>",
    "self": b"<!ENTITY % ext SYSTEM 'self.ent'><!ENTITY e 'v%ext;w'>",
    "undef": b"<!ENTITY % ext SYSTEM 'val.ent'><!ENTITY e 'v%ext;w%nope;z'><!ENTITY f 'later'>",
    "error": b"<!ENTITY % ext SYSTEM 'val.ent'><!ENTITY e 'v%ext;w&#0;'>",
}
FILES = {"val.ent": b"", "a.ent": b"<!ENTITY g 'G'>", "b.ent": b"", "self.ent": b"<!ENTITY e2 'x%ext;y'>"}


def value_run(dtd, mode, default=False):
    p = pyexpat.ParserCreate()
    p.SetParamEntityParsing(pyexpat.XML_PARAM_ENTITY_PARSING_ALWAYS)
    log = []

    def ext(context, base, sysid, pubid):
        log.append("extref %r %r" % (context, sysid))
        if sysid == "doc.dtd":
            p.ExternalEntityParserCreate(context).Parse(DTDS[dtd], True)
            return 1
        if mode == "refuse":
            return 0
        if mode == "read":
            try:
                p.ExternalEntityParserCreate(context).Parse(FILES[sysid], True)
            except expat.ExpatError as e:
                log.append("child error %s" % e)
        return 1
    p.ExternalEntityRefHandler = ext
    if default:
        p.DefaultHandler = lambda s: log.append("default %r" % s) if s.startswith("'") else None
    else:
        p.EntityDeclHandler = lambda *a: log.append("entitydecl %s %r" % (a[0], a[2]))
    p.CharacterDataHandler = lambda t: log.append("chars %r" % t)
    p.SkippedEntityHandler = lambda n, ip: log.append("skipped %s" % n)
    p.NotStandaloneHandler = lambda: 1
    try:
        p.Parse(b"<!DOCTYPE r SYSTEM 'doc.dtd'><r>&e;&f;&g;</r>", True)
    except expat.ExpatError as e:
        log.append("error %s %d" % (e, p.ErrorByteIndex))
    print(" ", dtd, mode, default, log)


for dtd in DTDS:
    for mode in ("read", "ignore", "refuse"):
        value_run(dtd, mode)
value_run("two", "read", default=True)
value_run("one", "ignore", default=True)
for doc in (b"<!ENTITY e 'v%nope;z'><!ENTITY f 'later'>", b"<!ENTITY % i 'i%nope;j'><!ENTITY e 'v%i;z'>"):
    DTDS["undef2"] = doc
    value_run("undef2", "read")

print("== parameter entities read into an entity value")
# A parser made from the one that is reading an entity value (inside its
# ExternalEntityRef handler) inherits expat's "in an entity value" state:
# it stores the entity's whole text, after a byte order mark or text
# declaration, into that value, and declares nothing.
VALUE_DTD = (b"<!ENTITY % pe 'PE'><!ENTITY % t SYSTEM 't'><!ENTITY v '[%t;]'><!ENTITY w 'later'>")
VALUE_TEXTS = {
    "decls": b"<!ENTITY fromq 'q'>",
    "refs": b"<?xml version='1.0' encoding='utf-8'?>T&#66;%pe;&amp;",
    "bom": b"\xef\xbb\xbfB",
    "utf16": b"\xff\xfe" + "Ué".encode("utf-16-le"),
    "tag": b"ab<x>cd",
    "bad": b"a\x01b",
    "undef": b"a%nope;b",
}


def value_mode_run(name, chunk):
    p = pyexpat.ParserCreate()
    p.SetParamEntityParsing(pyexpat.XML_PARAM_ENTITY_PARSING_ALWAYS)
    current = [p]
    log = []

    def ext(context, base, sysid, pubid):
        parent = current[-1]
        log.append("extref %s @%d" % (sysid, parent.CurrentByteIndex))
        child = parent.ExternalEntityParserCreate(context)
        current.append(child)
        text = VALUE_DTD
        if sysid == "t":
            text = VALUE_TEXTS[name]
        try:
            if chunk == 0 or sysid != "t":
                child.Parse(text, True)
            else:
                for i in range(0, len(text), chunk):
                    child.Parse(text[i:i + chunk], False)
                child.Parse(b"", True)
        except expat.ExpatError as e:
            log.append("child error %s" % e)
        current.pop()
        return 1
    p.ExternalEntityRefHandler = ext
    p.EntityDeclHandler = lambda *a: log.append("entitydecl %s %r" % (a[0], a[2])) if a[2] is not None else None
    p.XmlDeclHandler = lambda *a: log.append("xmldecl %r" % (a,))
    p.CharacterDataHandler = lambda t: log.append("chars %r" % t)
    try:
        p.Parse(b"<!DOCTYPE r SYSTEM 'd'><r>&v;&w;</r>", True)
    except expat.ExpatError as e:
        log.append("error %s" % e)
    print(" ", name, chunk, log)


for name in VALUE_TEXTS:
    value_mode_run(name, 0)
value_mode_run("refs", 1)
value_mode_run("utf16", 1)

print("== handlers changed while buffered text is flushed")
# The character data handler runs when the buffer is flushed before another
# event's handler; pyexpat reads that handler again after the flush.
FLUSH_DOC = (b"<!DOCTYPE r [<!ENTITY ext SYSTEM 'x'>]><r a='1'>t<?p d?>t<!--c-->t<![CDATA[z]]>t"
             b"<s/>t<x:y xmlns:x='u'/>t&ext;t</r>")
for name in ("StartElementHandler", "EndElementHandler", "ProcessingInstructionHandler", "CommentHandler",
             "StartCdataSectionHandler", "EndCdataSectionHandler", "StartNamespaceDeclHandler",
             "EndNamespaceDeclHandler", "ExternalEntityRefHandler"):
    for action in ("clear", "replace"):
        p = pyexpat.ParserCreate(namespace_separator=" " if "Namespace" in name else None)
        p.buffer_text = True
        log = []

        def flushed(text, name=name, action=action, p=p, log=log):
            log.append("chars %r" % text)
            if action == "clear":
                setattr(p, name, None)
            else:
                setattr(p, name, lambda *a: log.append("new %r" % (a,)) or 1)
        p.CharacterDataHandler = flushed
        setattr(p, name, lambda *a, log=log: log.append("old %r" % (a,)) or 1)
        try:
            p.Parse(FLUSH_DOC, True)
        except expat.ExpatError as e:
            log.append("error %s" % e)
        print(" ", name, action, log)

print("== an empty Parse that is not final")
# It parses again, as XML_ParseBuffer does: with reparse deferral off (how
# ElementTree's flush() works), a token an earlier feed put off is read.
for chunks, toggle in (((b"<doc", b">"), True), ((b"<doc", b">"), False), ((b"<a>text", b" more"), True),
                       ((b"<a", b" x='1'", b"/>"), True)):
    p = pyexpat.ParserCreate()
    log = []
    p.StartElementHandler = lambda n, a, log=log: log.append(("start", n))
    p.EndElementHandler = lambda n, log=log: log.append(("end", n))
    p.CharacterDataHandler = lambda t, log=log: log.append(("chars", t))
    for c in chunks:
        p.Parse(c, False)
    log.append("fed")
    if toggle:
        p.SetReparseDeferralEnabled(False)
    p.Parse(b"", False)
    log.append("empty")
    p.SetReparseDeferralEnabled(True)
    p.Parse(b"", False)
    print(" ", chunks, toggle, log, p.CurrentByteIndex)
