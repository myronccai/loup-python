# xml.etree.ElementTree over pyexpat: fromstring, parse, iterparse,
# XMLPullParser, XMLParser targets, namespaces, entities, errors and
# serialization round trips.
import io
import xml.etree.ElementTree as ET


def dump(elem, depth=0):
    attrs = sorted(elem.attrib.items())
    print("  " * depth + "%r %r text=%r tail=%r" % (elem.tag, attrs, elem.text, elem.tail))
    for child in elem:
        dump(child, depth + 1)
    return


print("== fromstring")
DOC = """<?xml version="1.0"?>
<!-- leading comment -->
<catalog xmlns="urn:books" xmlns:x="urn:extra">
  <book id="b1" x:rating="5">
    <title>XML &amp; You</title>
    <price currency="EUR">12.50</price>
    <x:note>first <b>bold</b> after</x:note>
  </book>
  <book id="b2"><title><![CDATA[<raw> text]]></title><price>7</price></book>
  <?sort order="asc"?>
</catalog>
"""
root = ET.fromstring(DOC)
dump(root)
ns = {"b": "urn:books", "x": "urn:extra"}
print([b.get("id") for b in root.findall("b:book", ns)])
print(root.find("b:book/b:title", ns).text, root.findtext("b:book[@id='b2']/b:price", namespaces=ns))
print([e.tag for e in root.iter()][:6])
print("".join(root.find("b:book/x:note", ns).itertext()))

print("== XML and XMLID")
elem, ids = ET.XMLID('<r><a id="one">1</a><b id="two"/></r>')
print(elem.tag, sorted(ids), ids["one"].text)
print(ET.XML("<r a='&#x41;&lt;'/>").attrib)

print("== tostring")
for method in ("xml", "html", "text"):
    print(method, ET.tostring(root.find("b:book", ns), encoding="unicode", method=method)[:120])
print(ET.tostring(ET.fromstring("<a><b/><c>t</c></a>")))
print(ET.tostring(ET.fromstring("<a x='&quot;&apos;&lt;'>é</a>"), encoding="us-ascii"))
print(ET.tostring(ET.fromstring("<a>é</a>"), encoding="iso-8859-1"))
print(ET.tostring(ET.fromstring("<a xmlns:p='urn:p'><p:b/></a>"), encoding="unicode"))
tree = ET.ElementTree(ET.fromstring("<a><b>x</b></a>"))
out = io.BytesIO()
tree.write(out, encoding="utf-8", xml_declaration=True)
print(out.getvalue())
print(ET.tostring(ET.fromstring("<a><b>x</b></a>"), xml_declaration=True, encoding="unicode"))
print(ET.canonicalize("<a b='2' a='1'><!--c--><c/></a>"))
print(ET.canonicalize("<a b='2' a='1'><!--c--><c/></a>", with_comments=True))

print("== indent")
tree = ET.fromstring("<a><b><c>t</c></b><d/></a>")
ET.indent(tree)
print(ET.tostring(tree, encoding="unicode"))

print("== parse")
tree = ET.parse(io.BytesIO(b"<?xml version='1.0' encoding='iso-8859-1'?><r>\xe9t\xe9</r>"))
print(tree.getroot().tag, tree.getroot().text)
tree = ET.parse(io.StringIO("<r><s>€</s></r>"))
print(tree.getroot()[0].text)

print("== entities and the doctype")
doc = """<!DOCTYPE r [
  <!ENTITY greet "hello">
  <!ENTITY nested "&greet;, world">
  <!ATTLIST r dflt CDATA "D">
]>
<r>&nested;!</r>"""
r = ET.fromstring(doc)
print(r.text, r.attrib)
try:
    ET.fromstring("<r>&undefined;</r>")
except ET.ParseError as e:
    print("ParseError", e, e.code, e.position)
parser = ET.XMLParser()
parser.entity["custom"] = "CUSTOM"
parser.feed("<!DOCTYPE r SYSTEM 'x.dtd'><r>&custom;</r>")
print(parser.close().text)

print("== errors")
for bad in ("<a>", "<a></b>", "", "<a/><b/>", "<a x='1' x='2'/>", "text", "<a>\x01</a>", "<?xml version='1.0'?>",
            "<a>\n<b>\n</a>"):
    try:
        ET.fromstring(bad)
        print(repr(bad), "ok")
    except ET.ParseError as e:
        print(repr(bad), "ParseError", e, e.code, e.position)
try:
    ET.fromstring(b"<?xml version='1.0' encoding='no-such'?><a/>")
except Exception as e:
    print(type(e).__name__, e)

print("== iterparse")
data = b"<r xmlns:p='urn:p'><p:a k='v'>1</p:a><!--c--><b>2<c/></b><?pi x?></r>"
for event, item in ET.iterparse(io.BytesIO(data), events=("start", "end", "start-ns", "end-ns", "comment", "pi")):
    if isinstance(item, ET.Element):
        tag = item.tag if isinstance(item.tag, str) else item.tag.__name__
        print(event, tag, item.text)
    else:
        print(event, item)
it = ET.iterparse(io.BytesIO(b"<r><a/><b></r>"))
try:
    for event, item in it:
        print(event, item.tag)
except ET.ParseError as e:
    print("ParseError", e)

print("== XMLPullParser")
pp = ET.XMLPullParser(events=("start", "end", "start-ns"))
for piece in ("<root xmlns='urn:d'>", "<item>one</it", "em><item>two", "</item></root>"):
    pp.feed(piece)
    print(repr(piece), [(ev, getattr(el, "tag", el)) for ev, el in pp.read_events()])
pp.close()
pp = ET.XMLPullParser()
pp.feed("<a><b>")
try:
    pp.close()
except ET.ParseError as e:
    print("close ParseError", e)
pp = ET.XMLPullParser()
pp.feed("<a></b>")
try:
    list(pp.read_events())
except ET.ParseError as e:
    print("read_events ParseError", e)
pp = ET.XMLPullParser()
pp.flush()
pp.feed("<a>" + "x" * 5000 + "</a>")
pp.close()
print([(ev, len(el.text)) for ev, el in pp.read_events()])

print("== target")


class Target:
    def __init__(self):
        self.log = []

    def start(self, tag, attrib):
        self.log.append(("start", tag, sorted(attrib.items())))

    def end(self, tag):
        self.log.append(("end", tag))

    def data(self, text):
        # _elementtree passes each piece of text; the Python XMLParser,
        # which loup-python runs, passes them joined (buffer_text)
        if len(self.log) > 0 and self.log[-1][0] == "data":
            text = self.log.pop()[1] + text
        self.log.append(("data", text))

    def comment(self, text):
        self.log.append(("comment", text))

    def pi(self, target, text):
        self.log.append(("pi", target, text))

    def doctype(self, name, pubid, system):
        self.log.append(("doctype", name, pubid, system))

    def start_ns(self, prefix, uri):
        self.log.append(("start_ns", prefix, uri))

    def end_ns(self, prefix):
        self.log.append(("end_ns", prefix))

    def close(self):
        return self.log


p = ET.XMLParser(target=Target())
p.feed('<!DOCTYPE r PUBLIC "-//pub//EN" "sys.dtd"><r xmlns:q="urn:q" a="1"><q:s>t&amp;u</q:s><!--c--><?p d?></r>')
for entry in p.close():
    print(entry)
tb = ET.TreeBuilder(insert_comments=True, insert_pis=True)
p = ET.XMLParser(target=tb)
p.feed("<r><!--c--><?p d?>x</r>")
r = p.close()
print([(type(c.tag).__name__ if not isinstance(c.tag, str) else c.tag, c.text) for c in r])
print(ET.XMLParser().version)

print("== SubElement and building")
top = ET.Element("top", {"a": "1"})
child = ET.SubElement(top, "child", b="2")
child.text = "text <&>"
child.tail = "\n"
ET.SubElement(top, "{urn:ns}q").text = "ns"
ET.register_namespace("n", "urn:ns")
print(ET.tostring(top, encoding="unicode"))
round_trip = ET.fromstring(ET.tostring(top))
dump(round_trip)
print(ET.iselement(top), ET.iselement("x"))
q = ET.QName("urn:ns", "local")
print(q.text, str(q))
