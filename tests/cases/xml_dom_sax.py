# The rest of the XML stack over pyexpat: xml.dom.minidom, xml.dom.pulldom,
# xml.sax (expatreader, handlers, namespaces, errors, saxutils) and plistlib.
import io
import plistlib
import datetime
import xml.sax
import xml.sax.handler
import xml.sax.saxutils
from xml.dom import minidom, pulldom
from xml.dom.minidom import parseString

print("== minidom")
DOC = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE doc [<!ENTITY e "entity text"><!ATTLIST item kind CDATA "plain">]>
<doc xmlns:x="urn:x">
  <!-- a comment -->
  <item id="1">first &e;</item>
  <item id="2" kind="special"><![CDATA[<cdata> & more]]></item>
  <x:extra x:attr="v"/>
  <?proc instr?>
</doc>"""
dom = parseString(DOC)
root = dom.documentElement
print(root.tagName, dom.doctype.name, [n.nodeType for n in root.childNodes])
for item in root.getElementsByTagName("item"):
    print(item.getAttribute("id"), item.getAttribute("kind"), repr(item.firstChild.data),
          [c.nodeName for c in item.childNodes])
extra = root.getElementsByTagNameNS("urn:x", "extra")[0]
print(extra.namespaceURI, extra.prefix, extra.localName, extra.getAttributeNS("urn:x", "attr"))
print(dom.toxml()[:200])
print(root.toprettyxml(indent=" ")[:300])
print(dom.toxml(encoding="latin-1")[:60])
small = parseString(b"<a><b>t</b><c/></a>")
print(small.toxml())
print(small.documentElement.toprettyxml(indent="  "))
print(minidom.parse(io.BytesIO(b"<r>\xc3\xa9</r>")).documentElement.firstChild.data)
dom2 = minidom.getDOMImplementation().createDocument(None, "built", None)
el = dom2.createElement("child")
el.setAttribute("a", "<&>\"")
el.appendChild(dom2.createTextNode("x < y"))
dom2.documentElement.appendChild(el)
print(dom2.toxml())
print(parseString(dom2.toxml()).documentElement.firstChild.getAttribute("a"))
for bad in ("<a>", "<a></b>", "<a>&bad;</a>"):
    try:
        parseString(bad)
    except Exception as e:
        print(type(e).__name__, e)

print("== pulldom")
events = pulldom.parseString("<r><a x='1'>t</a><b><c/></b><!--k--></r>")
for event, node in events:
    print(event, node.nodeName, getattr(node, "data", ""))
    if event == pulldom.START_ELEMENT and node.tagName == "b":
        events.expandNode(node)
        print("  expanded", node.toxml())
stream = pulldom.parse(io.BytesIO(b"<r><i>1</i><i>2</i></r>"))
print([n.toxml() for e, n in stream if e == pulldom.START_ELEMENT and n.tagName == "i" and not stream.expandNode(n)])

print("== sax")


class Handler(xml.sax.handler.ContentHandler):
    def __init__(self):
        super().__init__()
        self.log = []
        self.locator = None

    def setDocumentLocator(self, locator):
        self.locator = locator

    def startDocument(self):
        self.log.append("startDocument")

    def endDocument(self):
        self.log.append("endDocument")

    def startElement(self, name, attrs):
        where = None
        if self.locator is not None:
            where = (self.locator.getLineNumber(), self.locator.getColumnNumber())
        self.log.append(("start", name, sorted(attrs.items()), where))

    def endElement(self, name):
        self.log.append(("end", name))

    def startElementNS(self, name, qname, attrs):
        self.log.append(("startNS", name, qname, sorted(attrs.items(), key=repr), sorted(attrs.getQNames(), key=repr)))

    def endElementNS(self, name, qname):
        self.log.append(("endNS", name, qname))

    def startPrefixMapping(self, prefix, uri):
        self.log.append(("prefix", prefix, uri))

    def endPrefixMapping(self, prefix):
        self.log.append(("endprefix", prefix))

    def characters(self, content):
        if len(self.log) > 0 and self.log[-1][0] == "chars":
            content = self.log.pop()[1] + content
        self.log.append(("chars", content))

    def ignorableWhitespace(self, content):
        self.log.append(("ws", content))

    def processingInstruction(self, target, data):
        self.log.append(("pi", target, data))

    def skippedEntity(self, name):
        self.log.append(("skipped", name))


SAXDOC = b"<?xml version='1.0'?>\n<r a='1'>\n  <s>text &amp; more</s>\n  <?p d?>\n</r>"
h = Handler()
xml.sax.parseString(SAXDOC, h)
for entry in h.log:
    print(entry)
h = Handler()
parser = xml.sax.make_parser()
parser.setFeature(xml.sax.handler.feature_namespaces, True)
parser.setContentHandler(h)
parser.parse(io.BytesIO(b"<r xmlns='urn:d' xmlns:p='urn:p' p:a='1' b='2'><p:s/></r>"))
for entry in h.log:
    print(entry)
h = Handler()
parser = xml.sax.make_parser()
parser.setFeature(xml.sax.handler.feature_namespaces, True)
try:
    parser.setFeature(xml.sax.handler.feature_namespace_prefixes, True)
except xml.sax.SAXNotSupportedException as e:
    print("SAXNotSupportedException", e)
parser.setContentHandler(h)
parser.parse(io.BytesIO(b"<p:r xmlns:p='urn:p'><p:s p:x='1'/></p:r>"))
for entry in h.log:
    print(entry)
print(parser.getFeature(xml.sax.handler.feature_namespaces))
try:
    parser.getProperty(xml.sax.handler.property_xml_string)
except xml.sax.SAXNotSupportedException as e:
    print("SAXNotSupportedException", e)

print("-- incremental")
h = Handler()
inc = xml.sax.make_parser()
inc.setContentHandler(h)
for piece in (b"<r><a>he", b"llo</a>", b"<b/></r>"):
    inc.feed(piece)
inc.close()
print(h.log)

print("-- errors")


class Errors(xml.sax.handler.ErrorHandler):
    def fatalError(self, exception):
        print("fatalError", exception.getMessage(), exception.getLineNumber(), exception.getColumnNumber())
        raise exception


for bad in (b"<a>", b"<a></b>", b"<a>\n<b>&nope;</b></a>", b""):
    try:
        xml.sax.parseString(bad, xml.sax.handler.ContentHandler(), Errors())
    except xml.sax.SAXParseException as e:
        print("SAXParseException", e)

print("-- entities and DTD handlers")


class DTD(xml.sax.handler.DTDHandler):
    def notationDecl(self, name, publicId, systemId):
        print("notationDecl", name, publicId, systemId)

    def unparsedEntityDecl(self, name, publicId, systemId, ndata):
        print("unparsedEntityDecl", name, publicId, systemId, ndata)


class Resolver(xml.sax.handler.EntityResolver):
    def resolveEntity(self, publicId, systemId):
        print("resolveEntity", publicId, systemId)
        return io.BytesIO(b"external text")


parser = xml.sax.make_parser()
h = Handler()
parser.setContentHandler(h)
parser.setDTDHandler(DTD())
parser.setEntityResolver(Resolver())
parser.setFeature(xml.sax.handler.feature_external_ges, True)
parser.parse(io.BytesIO(b"<!DOCTYPE r [<!NOTATION n SYSTEM 'n.exe'><!ENTITY u SYSTEM 'u.bin' NDATA n>"
                        b"<!ENTITY ext SYSTEM 'ext.txt'>]><r>&ext;</r>"))
print([e for e in h.log if e[0] in ("chars", "skipped")])
h = Handler()
xml.sax.parseString(b"<!DOCTYPE r [<!ENTITY ext SYSTEM 'ext.txt'>]><r>&ext;</r>", h)
print([e for e in h.log if e[0] in ("chars", "skipped")])

print("-- saxutils")
out = io.StringIO()
gen = xml.sax.saxutils.XMLGenerator(out, encoding="utf-8", short_empty_elements=True)
xml.sax.parseString(b"<r a='&lt;1&gt;'><e/>t&amp;u<!--c--><?p d?></r>", gen)
print(out.getvalue())
print(xml.sax.saxutils.escape("<a & b>", {'"': "&quot;"}), xml.sax.saxutils.unescape("&lt;&amp;&gt;"),
      xml.sax.saxutils.quoteattr("it's \"q\""))
filt = xml.sax.saxutils.XMLFilterBase(xml.sax.make_parser())
h = Handler()
filt.setContentHandler(h)
filt.parse(io.BytesIO(b"<f><g/></f>"))
print([e for e in h.log if isinstance(e, tuple) and e[0] in ("start", "end")])

print("== plistlib")
value = {
    "name": "loup", "count": 3, "ratio": 0.5, "flag": True, "none": False,
    "items": [1, "two", {"three": 3.0}], "blob": b"\x00\x01binary",
    "when": datetime.datetime(2026, 12, 7, 12, 30, 0), "nested": {"empty": [], "e": {}},
    "text": "<&> é",
}
data = plistlib.dumps(value)
print(data.decode()[:400])
back = plistlib.loads(data)
print(back == value, sorted(back))
print(plistlib.loads(plistlib.dumps(value, sort_keys=False)) == value)
print(plistlib.loads(b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>a</key><integer>-5</integer><key>b</key><real>1e3</real>
<key>c</key><data>AAEC</data><key>d</key><date>2020-01-02T03:04:05Z</date><key>u</key><string></string>
</dict></plist>"""))
for bad in (b"<plist><dict><key>a</key></dict></plist>", b"<plist><integer>x</integer></plist>", b"<plist>"):
    try:
        plistlib.loads(bad, fmt=plistlib.FMT_XML)
    except Exception as e:
        print(type(e).__name__, e)
