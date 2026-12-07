"""
    Differential testing of loup-python's pyexpat (data.xmlparser under
    lib/pyexpat.py) against CPython 3.15's, which binds expat 2.11.0.

    The tool builds a corpus of XML documents, runs it through pyexpat in
    two workers (this interpreter, which must be CPython 3.15, and the
    loup-python executable given with --bin), and compares their logs. A
    worker logs every handler call with the position the parser reports,
    parsing each document whole and fed in pieces of a few bytes, so a
    difference in events, in how character data is split, in positions or
    in errors shows up.

    The corpus sets:
    - docs: hand-written documents covering content, declarations,
      namespaces, the DTD and encodings, plus UTF-16 forms of some of them;
    - cuts: every prefix of the shorter documents;
    - mutations: seeded mutations of the documents (truncations, deleted,
      swapped and duplicated bytes, inserted markup);
    - ext: documents with external entities and DTDs, which the handler
      reads with child parsers fed in the same pieces.

    Usage:
        python3.15 tools/xml_fuzz.py --bin build/loup-python
        python3.15 tools/xml_fuzz.py --bin build/loup-python --sets mutations --seed 7 --mutations 50
        python3.15 tools/xml_fuzz.py --bin build/loup-python --sets docs --modes default --show 20

    It exits with 1 when the logs differ, and prints the first differences
    (--show) with the document each comes from. See specs/loup-xml.md.
"""

import argparse
import difflib
import os
import subprocess
import sys

# The handler sets a document is parsed with: every handler, only the
# default handler, DefaultHandlerExpand with a start element handler, and
# a mix (expat then reports what the missing handlers would get as Default).
MODES = ("all", "default", "defexp", "mixed")

SETS = ("docs", "cuts", "mutations", "ext")

# Bytes per Parse call (0: the whole document in one call) of each set.
# A negative size feeds pieces of that many bytes, each followed by a flush
# as ElementTree's XMLPullParser.flush() does it.
CHUNKS = {"docs": (0, 1, 2, 3, 7, -3), "cuts": (0, 1, 3), "mutations": (0, 1, 3, -2), "ext": (0, 1, 3, 7)}

HANDLERS = ("StartElementHandler", "EndElementHandler", "CharacterDataHandler", "ProcessingInstructionHandler",
            "CommentHandler", "StartCdataSectionHandler", "EndCdataSectionHandler", "StartNamespaceDeclHandler",
            "EndNamespaceDeclHandler", "XmlDeclHandler", "StartDoctypeDeclHandler", "EndDoctypeDeclHandler",
            "EntityDeclHandler", "ElementDeclHandler", "AttlistDeclHandler", "SkippedEntityHandler",
            "NotationDeclHandler", "UnparsedEntityDeclHandler")

DOCS = [
    # content
    b"<a>\r\n x\r y\n</a>",
    b"<a x='a\r\nb\tc\rd'/>",
    b"<a>&#x41;&#65;&#x10000;&#xe9;</a>",
    b"<a>&#0;</a>", b"<a>&#xD800;</a>", b"<a>&#x110000;</a>", b"<a>&#xFFFE;</a>", b"<a>&#65</a>",
    b"<a x='&lt;&gt;&amp;&apos;&quot;&#32;&#x20;'/>",
    b"<a x='<'/>", b"<a x='&'/>", b"<a x='&#;'/>",
    "<a\u00e9 b\u00e7='\u4e2d'>\u00e9\u20ac\U0001F600</a\u00e9>".encode(),
    b"<a>\xff</a>", b"<a>\xc0\x80</a>", b"<a>\xe2\x82</a>", b"<a>\xed\xa0\x80</a>", b"<a>\xf4\x90\x80\x80</a>",
    "<\U00010000/>".encode(), "<a\U00010000/>".encode(),
    b"<a>]]></a>", b"<a>]]</a>", b"<a>]</a>",
    b"<a><!-- a -- b --></a>", b"<a><!---></a>", b"<a><!----></a>", b"<a><!-- x ---></a>",
    b"<a><?xml-stylesheet href='x'?></a>", b"<a><?xml ?></a>", b"<a><?XmL x?></a>", b"<a><? x?></a>",
    b"<a><?p?></a>", b"<a><?p \r\n x\r?></a>",
    b"", b"   ", b"\xef\xbb\xbf<a/>", b"\xef\xbb<a/>", b"\xef<a/>",
    b"<a/>  <!--c--> <?p?>\n", b"<a/>x", b"<a/><!--c", b"<a/><?p", b"<a/>&e;", b"<a/>]]>",
    b"<a><b><c></c></b></a>", b"<a><b></a></b>",
    b"<a", b"<a b", b"<a b=", b"<a b='", b"<a b='1'", b"<a b='1'/", b"<a>x", b"<a><![CDATA[x", b"<a>&am",
    b"<a b>", b"<a b='1'c='2'/>", b"<a/ >", b"<a b = '1' />", b"<a b='1' >x</a >", b"</a>", b"<a></a >",
    b"<a></ a>", b"<p:a q:b='1'/>", b"<:a/>", b"<a:/>", b"<a::b/>",
    b"<a><![CDATA[<>&\r\n]]]]></a>", b"<a><![CDATA[]]></a>", b"<a><![cdata[x]]></a>",
    b"<a>\x01</a>", b"<a x='\x01'/>", b"<a>\x00</a>", b"\x00<a/>",
    b"<a>x\r", b"<a>x]", b"<a>x]]",
    # declarations
    b"<?xml version='1.0'?><a/>", b"<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?><a/>",
    b"<?xml version='1.0' standalone='no'?><a/>", b"<?xml version='1.0' standalone='maybe'?><a/>",
    b"<?xml encoding='UTF-8'?><a/>", b"<?xml version='1.0' encoding='UTF-8' ?><a/>",
    b"<?xml version='1.0'encoding='UTF-8'?><a/>", b"<?xml version = '1.0' ?><a/>",
    b"<?xml version='1.0' foo='x'?><a/>", b"<?xml version='1.0' encoding='9x'?><a/>",
    b"<?xml version='1.0' encoding='latin1'?><a/>", b"<?xml version='2.0'?><a/>",
    b"<?xml version='1.0' standalone='yes' encoding='UTF-8'?><a/>",
    b" <?xml version='1.0'?><a/>", b"<!--c--><?xml version='1.0'?><a/>", b"<?xml?><a/>", b"<?xml version='1.0'?>",
    b"<?xml version='1.0' encoding='ISO-8859-1'?><a b='\xe9'>\xe9\xff\xa0</a>",
    b"<?xml version='1.0' encoding='ISO-8859-1'?><\xe9\xb7/>",
    b"<?xml version='1.0' encoding='ISO-8859-1'?><a>\r\n\x85</a>",
    b"<?xml version='1.0' encoding='US-ASCII'?><a>x</a>", b"<?xml version='1.0' encoding='US-ASCII'?><a>\xe9</a>",
    b"<?xml version='1.0' encoding='utf-8'?><a/>", b"<?xml version='1.0' encoding='UTF-16'?><a/>",
    b"<?xml version='1.0' encoding='cp1252'?><a>\x80\xe9</a>", b"<?xml version='1.0' encoding='koi8-r'?><a>\xc1</a>",
    # namespaces
    b"<a xmlns='u'><b xmlns=''><c/></b></a>", b"<a xmlns:p='u'><b xmlns:p=''/></a>", b"<p:a/>", b"<a p:b='1'/>",
    b"<a xmlns:xml='http://www.w3.org/XML/1998/namespace'/>", b"<a xmlns:xml='u'/>", b"<a xmlns:xmlns='u'/>",
    b"<a xmlns:p='http://www.w3.org/XML/1998/namespace'/>", b"<a xmlns:p='http://www.w3.org/2000/xmlns/'/>",
    b"<a xmlns:p='u' xmlns:q='u' p:x='1' q:x='2'/>", b"<a xml:lang='en' xmlns='u'/>",
    b"<a xmlns:p='u'><p:b/><p:c></p:c></a>", b"<a xmlns:p='u'><b xmlns:p='v'><p:c/></b><p:d/></a>",
    b"<a xmlns='u v'/>", b"<a xmlns:p='u' p:='1'/>",
    # the DTD
    b"<!DOCTYPE a><a/>", b"<!DOCTYPE a SYSTEM 'a.dtd'><a/>", b"<!DOCTYPE a PUBLIC '-//X//Y' 'a.dtd'><a/>",
    b"<!DOCTYPE a PUBLIC '  -//X\r\n  //Y  ' 'a.dtd'><a/>", b"<!DOCTYPE a PUBLIC '{' 'a.dtd'><a/>",
    b"<!DOCTYPE a PUBLIC 'x'><a/>", b"<!DOCTYPE a []><a/>", b"<!DOCTYPE a [ ] ><a/>", b"<a/><!DOCTYPE a>",
    b"<!DOCTYPE a><!DOCTYPE a><a/>",
    b"<!DOCTYPE a [<!ELEMENT a EMPTY><!ELEMENT b ANY><!ELEMENT c (#PCDATA)><!ELEMENT d (#PCDATA)*>"
    b"<!ELEMENT e (x,y?,(z|w)*)+>]><a/>",
    b"<!DOCTYPE a [<!ELEMENT a (#PCDATA|b|c)*><!ELEMENT f ((a|b),c*)?>]><a/>",
    b"<!DOCTYPE a [<!ELEMENT a (b,c|d)>]><a/>",
    b"<!DOCTYPE a [<!ELEMENT a (#PCDATA|b)>]><a/>", b"<!DOCTYPE a [<!ELEMENT a ( b , c )>]><a/>",
    b"<!DOCTYPE a [<!ATTLIST a b CDATA #IMPLIED c ID #REQUIRED d IDREF #FIXED 'x' e NMTOKENS 'a  b' "
    b"f (x|y) 'x' g NOTATION (n) #IMPLIED h ENTITY #IMPLIED>]><a c='1'/>",
    b"<!DOCTYPE a [<!ATTLIST a b NMTOKENS ' x  y '>]><a/><!-- -->",
    b"<!DOCTYPE a [<!ATTLIST a b NMTOKENS #IMPLIED>]><a b='  x \r\n y  '/>",
    b"<!DOCTYPE a [<!ATTLIST a b CDATA 'd1' c CDATA 'd2'><!ATTLIST a b CDATA 'd3'>]><a c='x'/>",
    b"<!DOCTYPE a [<!ATTLIST a b CDATA '<'>]><a/>", b"<!DOCTYPE a [<!ATTLIST a b CDATA '&e;'>]><a/>",
    b"<!DOCTYPE a [<!ENTITY e 'x'><!ATTLIST a b CDATA '&e;'>]><a/>",
    b"<!DOCTYPE a [<!ENTITY e 'v'>]><a>&e;&e;</a>", b"<!DOCTYPE a [<!ENTITY e '<b>x</b>'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e '<b>'>]><a>&e;</b></a>", b"<!DOCTYPE a [<!ENTITY e 'x&e;'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e '&f;'><!ENTITY f '&e;'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e '&f;'><!ENTITY f 'y'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e.xml'>]><a>&e;</a>", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e.xml'>]><a b='&e;'/>",
    b"<!DOCTYPE a [<!NOTATION n SYSTEM 'n'><!ENTITY e SYSTEM 'e.gif' NDATA n>]><a>&e;</a>",
    b"<!DOCTYPE a [<!NOTATION n PUBLIC 'p'><!NOTATION m PUBLIC 'p' 's'><!NOTATION o SYSTEM 's'>]><a/>",
    b"<!DOCTYPE a [<!ENTITY % p 'x'><!ENTITY e '%p;'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY % p '<!ENTITY e \"v\">'>%p;]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY % p SYSTEM 'p.dtd'>%p;]><a>&e;</a>", b"<!DOCTYPE a SYSTEM 'a.dtd'><a>&e;</a>",
    b"<?xml version='1.0' standalone='yes'?><!DOCTYPE a SYSTEM 'a.dtd'><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e 'x'>]><a b='&e;&e;'>&e;</a>", b"<!DOCTYPE a [<!ENTITY e '&#60;b/>'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e '&#38;#60;'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e 'a&#38;amp;b'>]><a x='&e;'>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e 'x\r\ny'>]><a x='&e;'>&e;</a>", b"<!DOCTYPE a [<!ENTITY e '<![CDATA[x]]>'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e '<![CDATA[x'>]><a>&e;</a>", b"<!DOCTYPE a [<!ENTITY e '<!--c--><?p d?>'>]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e '<'>]><a>&e;</a>", b"<!DOCTYPE a [<!ENTITY e '<'>]><a x='&e;'/>",
    b"<!DOCTYPE a [<!ENTITY e 'x'><!ENTITY e 'y'>]><a>&e;</a>", b"<!DOCTYPE a [<!ENTITY lt '<'>]><a>&lt;</a>",
    b"<!DOCTYPE a [<!ENTITY e \"it's\">]><a>&e;</a>", b"<!DOCTYPE a [<!ENTITY e 'x' >]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e 'x'", b"<!DOCTYPE a [<!ENTITY", b"<!DOCTYPE a [", b"<!DOCTYPE a [<!ELEMENT a (b|",
    b"<!DOCTYPE", b"<!DOCTYPE a [<!-- c --><?p d?>]><a/>", b"<!DOCTYPE a [<![INCLUDE[<!ELEMENT a ANY>]]>]><a/>",
    b"<!DOCTYPE a [<!ENTITY % p 'x'> %p; ]><a/>", b"<!DOCTYPE a [%p;]><a/>",
    b"<!DOCTYPE a [<!ENTITY e PUBLIC 'p' 's'>]><a/>",
    b"<!DOCTYPE a [<!ELEMENT a ANY>]><a/>", b"<!DOCTYPE a [<!ELEMENT a ANY]><a/>",
    b"<!DOCTYPE a [<!ATTLIST a b CDATA>]><a/>",
    b"<!DOCTYPE a [<!ENTITY e 'x'>]><a>&e</a>", b"<!DOCTYPE a [<!ENTITY e 'x'>]><a x='&e'/>",
    b"<!DOCTYPE a [<!ENTITY % p '<!ELEMENT a ANY>'><!ENTITY e 'v'>%p;]><a>&e;&f;</a>",
    b"<!DOCTYPE a [<!ENTITY % p \"<!ENTITY e 'v'>\"> %p; <!ATTLIST a b CDATA 'x'>]><a/>",
    b"<!DOCTYPE a [<!ENTITY % q '<!ENTITY e \"v%nope;z\">'>%q;]><a>&e;</a>",
    b"<!DOCTYPE a [<!ENTITY e 'x'>]>\n<a>\n&e;\n</a>\n",
]

U16 = [
    "<a>x\r\ny</a>", "<a b='\u00e9'>\u4e2d\U0001F600</a>", "<?xml version='1.0' encoding='UTF-16'?><a/>",
    "<?xml version='1.0' encoding='UTF-8'?><a/>", "<?xml version='1.0' encoding='ISO-8859-1'?><a/>",
    "<\u00e9\U00010000 x='1'/>", "<a>" + "\u00e9" * 600 + "</a>", "<a>" + "\U0001F600" * 300 + "</a>",
    "<!DOCTYPE a [<!ENTITY e 'v\u00e9'>]><a>&e;<![CDATA[x]]></a>", "<a></b>", "<a>&#x41;</a><!--c-->",
]

U16_BROKEN = [
    "<?xml version='1.0' encoding='UTF-16LE'?><a/>".encode("utf-16-be"),
    "<?xml version='1.0' encoding='UTF-16BE'?><a/>".encode("utf-16-be"),
    "<?xml version='1.0' encoding='UTF-16LE'?><a/>".encode("utf-16-le"),
    b"\x00<\x00a\x00>\xd8\x00\x00x\x00<\x00/\x00a\x00>", b"\x00<\x00a\x00>\xdc\x00\x00<\x00/\x00a\x00>",
    b"\x00<\x00a\x00>\xff\xfe\x00<\x00/\x00a\x00>", b"\x00<\x00a\x00>\x00x\x00", b"\x00<\x00a\x00/\x00>\x00",
    b"\x00<\x00a\x00>\xd8\x00", b"\x00<\x00a\x00>\xd8\x00\xdc", b"\x00<\x00a\x00>\x00\x00\x00<\x00/\x00a\x00>",
    b"\x00<\x00a", b"\x00a\x00<", b"<\x00a\x00/\x00>\x00\x00", b"\xfe\xff", b"\xfe",
]

# What the mutations insert.
SNIPPETS = [b"<", b">", b"&", b"&amp;", b"]]>", b"<!--", b"-->", b"<![CDATA[", b"'", b"\"", b"<b>", b"</b>",
            b"<?p?>", b"&#65;", b"&e;", b"\r", b"\n", b"\xc3", b"\xe9", b"\x00", b"%p;", b"<!ENTITY e 'x'>",
            b" xmlns:p='u'", b" ", b"=", b"<!DOCTYPE a [", b"]>"]

# The external entities of the ext set, by system id.
ENTITIES = {
    "e1": b"<b>hi</b>",
    "e2": b"<?xml encoding='utf-8'?><b>x</b>text",
    "e3": b"<?xml version='1.0' encoding='utf-8' ?>\n<b a='1'>\r\n&amp;</b>",
    "bad1": b"</a>",
    "bad2": b"<b>",
    "bad3": b"<b></c>",
    "td": b"<?xml version='1.0'?>x",
    "td2": b"<?xml encoding='utf-8' standalone='yes'?>x",
    "rec": b"&e;",
    "undef": b"&f;",
    "int": b"[&i;]",
    "ns": b"<p:x xmlns:q='w'><q:y/><z/></p:x>",
    "u16": b"\xff\xfe" + "<b>\u00e9</b>".encode("utf-16-le"),
    "u16be": b"\xfe\xff" + "<b>x</b>tail".encode("utf-16-be"),
    "lat": b"<?xml encoding='latin1'?>\xe9<b>\xe8</b>",
    "bom": b"\xef\xbb\xbf<b/>",
    "empty": b"",
    "text": b"just text\n",
    "nested": b"<b>&n2;</b>",
    "n2": b"<c/>",
    "dtd": b"<!ENTITY i 'internal'><!ELEMENT a ANY><!ATTLIST a x CDATA 'd'>",
    "dtd2": b"<?xml version='1.0' encoding='utf-8'?>\n<!ENTITY % p 'pv'><!ENTITY j '%p;'><!-- c --><?pi x?>",
    "dtd3": b"\xef\xbb\xbf<!ENTITY m 'em'>",
    "cond": b"<![INCLUDE[<!ENTITY k 'kay'>]]><![IGNORE[<!ENTITY k 'no'> <![ x ]]> ]]><!ENTITY l 'el'>",
    "cond2": b"<![IGNORE[ <![IGNORE[ ]]> ]]><![ INCLUDE [<![INCLUDE[<!ENTITY k 'kay'>]]>]]>",
    "condbad": b"<![IGNORE[ never closed",
    "badpe": b"<!ENTITY",
    "badpe2": b"<!ENTITY x 'y'> junk",
    "peref": b"<!ENTITY % q SYSTEM 'pe1'>%q;<!ENTITY after 'a'>",
    "pe1": b"<!ENTITY fromq 'q'>",
    "u16dtd": b"\xff\xfe" + "<!ENTITY u 'U'>".encode("utf-16-le"),
    "vdtd": b"<!ENTITY % x SYSTEM 'pe1'><!ENTITY % y SYSTEM 'empty'><!ENTITY v 'a%x;b%y;c'><!ENTITY w 'later'>",
    "vundef": b"<!ENTITY % x SYSTEM 'empty'><!ENTITY v 'a%x;b%nope;c'><!ENTITY w 'later'>",
    "vrefuse": b"<!ENTITY % x SYSTEM 'refuse'><!ENTITY v 'a%x;b'>",
    # parameter entities read into an entity value (a parser made from the
    # one reading the value stores the entity's text into it)
    "vdtd2": b"<!ENTITY % ip 'IP'><!ENTITY % t SYSTEM 'vtext'><!ENTITY v '[%t;]'><!ENTITY w 'later'>",
    "vdtd3": b"<!ENTITY % t SYSTEM 'vdecl'><!ENTITY v '[%t;]'>",
    "vdtd4": b"<!ENTITY % t SYSTEM 'vtag'><!ENTITY v '[%t;]'>",
    "vdtd5": b"<!ENTITY % x2 SYSTEM 'vleaf'><!ENTITY % t SYSTEM 'vnest'><!ENTITY v '[%t;]'><!ENTITY w 'later'>",
    "vdtd6": b"<!ENTITY % a SYSTEM 'vu16'><!ENTITY % c SYSTEM 'vbom'><!ENTITY v '[%a;|%c;]'>",
    "vdtd7": b"<!ENTITY % b SYSTEM 'vbad'><!ENTITY v '[%b;]'>",
    "vtext": b"<?xml version='1.0' encoding='utf-8'?>T&#66;%ip;&amp;",
    "vdecl": b"<?xml encoding='utf-8'?>T",
    "vtag": b"x<b>y</b>",
    "vnest": b"N%x2;M",
    "vleaf": b"leaf",
    "vu16": b"\xff\xfe" + "U\u00e9".encode("utf-16-le"),
    "vbad": b"a\x01b",
    "vbom": b"\xef\xbb\xbfB",
    "vdtd8": b"<!ENTITY % pe 'PE'><!ENTITY % t SYSTEM 'vrefs'><!ENTITY v '[%t;]'><!ENTITY w 'later'>",
    "vrefs": b"a%pe;b%nope;c",
    "refuse": b"",
}

# The ext set: the PE parsing mode digit, then "f" for a foreign DTD, and
# the document.
EXT_DOCS = [
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e1'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e2'>]><a>x&e;y</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e3'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'bad1'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'bad2'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'bad3'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'td'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'td2'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'rec'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'undef'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY i 'eye'><!ENTITY e SYSTEM 'int'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'ns'>]><a xmlns='u' xmlns:p='v'><p:b>&e;</p:b></a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'ns'>]><a xmlns:p='v'><b xmlns=''>&e;</b></a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'u16'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'u16be'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'lat'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'bom'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'empty'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'text'>]><a>&e;&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'nested'><!ENTITY n2 SYSTEM 'n2'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'refuse'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e PUBLIC 'pub id' 'e1'>]><a>&e;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e1'><!ENTITY w '&e;'>]><a>&w;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e1'>]><a x='&e;'/>"),
    ("0", b"<!DOCTYPE a SYSTEM 'dtd'><a/>"),
    ("2", b"<!DOCTYPE a SYSTEM 'dtd'><a>&i;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'dtd' [<!ENTITY i 'mine'>]><a>&i;</a>"),
    ("1", b"<!DOCTYPE a SYSTEM 'dtd'><a>&i;</a>"),
    ("1", b"<?xml version='1.0' standalone='yes'?><!DOCTYPE a SYSTEM 'dtd'><a>&i;</a>"),
    ("2", b"<?xml version='1.0' standalone='no'?><!DOCTYPE a SYSTEM 'dtd'><a>&i;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'dtd2'><a>&j;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'dtd3'><a>&m;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'cond'><a>&k;&l;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'cond2'><a>&k;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'condbad'><a/>"),
    ("2", b"<!DOCTYPE a SYSTEM 'badpe'><a/>"),
    ("2", b"<!DOCTYPE a SYSTEM 'badpe2'><a/>"),
    ("2", b"<!DOCTYPE a SYSTEM 'peref'><a>&fromq;&after;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'u16dtd'><a>&u;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'refuse'><a/>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd'><a>&v;&w;&fromq;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vundef'><a>&v;&w;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vrefuse'><a>&v;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd2'><a>&v;&w;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd3'><a>&v;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd4'><a>&v;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd5'><a>&v;&w;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd6'><a>&v;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd7'><a>&v;</a>"),
    ("2", b"<!DOCTYPE a SYSTEM 'vdtd8'><a>&v;&w;</a>"),
    ("2", b"<!DOCTYPE a [<!ENTITY % q SYSTEM 'pe1'>%q;]><a>&fromq;</a>"),
    ("2", b"<!DOCTYPE a [<!ENTITY % q SYSTEM 'pe1'>%q;<!ENTITY z 'zz'>]><a>&z;</a>"),
    ("1", b"<!DOCTYPE a [<!ENTITY % q SYSTEM 'pe1'>%q;]><a>&fromq;</a>"),
    ("0", b"<!DOCTYPE a [<!ENTITY % q SYSTEM 'pe1'>%q;]><a>&fromq;</a>"),
    ("2f", b"<a>&i;</a>"),
    ("2f", b"<!DOCTYPE a><a>&i;</a>"),
    ("2f", b"<!DOCTYPE a SYSTEM 'dtd3'><a>&m;</a>"),
    ("0f", b"<a/>"),
    ("2", b"<!DOCTYPE a SYSTEM 'e1'><a/>"),
    ("2", b"<!DOCTYPE a [<!ENTITY e SYSTEM 'e1'>]><a>&e;</a>"),
]


class Lcg:
    """
        A small seeded generator, the same under any interpreter, which picks
        the mutations.
    """

    def __init__(self, seed: int):
        """
            A generator.

            :param seed: The seed.
        """
        self.state = seed & 0xFFFFFFFFFFFFFFFF
        return

    def below(self, n: int) -> int:
        """
            The next number in range(n).

            :param n: The bound, above 0.

            :returns: The number.
        """
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        value = (self.state >> 33) % n
        return value


def utf16_docs() -> list:
    """
        The UTF-16 documents: each of U16 big- and little-endian, with and
        without a byte order mark, then broken ones.

        :returns: The documents.
    """
    docs = []
    for text in U16:
        docs.append(text.encode("utf-16-be"))
        docs.append(text.encode("utf-16-le"))
        docs.append(b"\xfe\xff" + text.encode("utf-16-be"))
        docs.append(b"\xff\xfe" + text.encode("utf-16-le"))
    docs.extend(U16_BROKEN)
    return docs


def mutate(doc: bytes, rng: Lcg) -> bytes:
    """
        One mutation of a document.

        :param doc: The document.
        :param rng: The generator.

        :returns: The mutated document.
    """
    size = len(doc)
    op = rng.below(n=5)
    at = rng.below(n=size + 1)
    if op == 0:
        mutated = doc[:at]
    elif op == 1 and at < size:
        mutated = doc[:at] + doc[at + 1:]
    elif op == 2 and at + 1 < size:
        mutated = doc[:at] + doc[at + 1:at + 2] + doc[at:at + 1] + doc[at + 2:]
    elif op == 3:
        span = rng.below(n=8) + 1
        mutated = doc[:at + span] + doc[at:]
    else:
        snippet = SNIPPETS[rng.below(n=len(SNIPPETS))]
        mutated = doc[:at] + snippet + doc[at:]
    return mutated


def corpus(name: str, seed: int, count: int) -> list:
    """
        The documents of a set (for ext, (flags, document) pairs).

        :param name: The set.
        :param seed: The mutations' seed.
        :param count: Mutations of each document.

        :returns: The documents.
        :raises: ValueError for an unknown set.
    """
    if name == "docs":
        docs = DOCS + utf16_docs()
        return docs
    if name == "cuts":
        docs = []
        for doc in DOCS + utf16_docs():
            if len(doc) <= 60:
                docs.extend([doc[:i] for i in range(1, len(doc))])
        return docs
    if name == "mutations":
        rng = Lcg(seed=seed)
        docs = []
        for doc in DOCS:
            for _k in range(count):
                docs.append(mutate(doc=doc, rng=rng))
        return docs
    if name == "ext":
        return list(EXT_DOCS)
    err_msg = "unknown set {!r} (sets: {})".format(name, ", ".join(SETS))
    raise ValueError(err_msg)


def opt(value: str | None) -> str:
    """
        A possibly absent string, as the logs print it.

        :param value: The string or None.

        :returns: Its text.
    """
    if value is None:
        return "None"
    text = "'" + value + "'"
    return text


def model(m: tuple) -> str:
    """
        A content model, as the logs print it.

        :param m: pyexpat's (type, quant, name, children) tuple.

        :returns: Its text.
    """
    kind, quant, name, children = m
    parts = [model(m=c) for c in children]
    text = "(" + str(kind) + "," + str(quant) + "," + opt(value=name) + ",[" + ",".join(parts) + "])"
    return text


def pieces(data: bytes, chunk: int) -> list:
    """
        The Parse calls' data: pieces of `chunk` bytes, or the whole.

        :param data: The input.
        :param chunk: The piece size, 0 for one piece.

        :returns: The pieces, at least one.
    """
    if chunk == 0 or len(data) == 0:
        parts = [data]
        return parts
    parts = [data[i:i + chunk] for i in range(0, len(data), chunk)]
    return parts


def feed(parser: object, data: bytes, chunk: int) -> None:
    """
        Parses data in pieces, the last one final.

        :param parser: The pyexpat parser.
        :param data: The input.
        :param chunk: The piece size, 0 for one piece; a negative size
            flushes after each piece: reparse deferral off, an empty Parse
            that is not final, and deferral back on.
    """
    flush = chunk < 0
    size = chunk
    if flush:
        size = -chunk
    parts = pieces(data=data, chunk=size)
    for k, piece in enumerate(parts):
        last = k == len(parts) - 1
        parser.Parse(piece, last)
        if flush and not last:
            parser.SetReparseDeferralEnabled(False)
            parser.Parse(b"", False)
            parser.SetReparseDeferralEnabled(True)
    return


def error_line(parser: object, err: Exception) -> str:
    """
        A parse error, as the logs print it.

        :param parser: The parser that failed.
        :param err: Its ExpatError.

        :returns: The line.
    """
    import pyexpat
    line = ("error " + str(err.code) + " " + str(pyexpat.ErrorString(err.code)) + " @" + str(err.lineno) + ":"
            + str(err.offset) + ":" + str(parser.ErrorByteIndex))
    return line


def set_handlers(parser: object, out: list, where: object) -> None:
    """
        Sets every handler of HANDLERS on a parser to log its calls.

        :param parser: The parser.
        :param out: The log.
        :param where: Returns " @line:column:byte" of the parser to report.
    """
    p = parser
    p.StartElementHandler = lambda name, attrs: out.append("start " + name + " [" + ",".join(attrs) + "]" + where())
    p.EndElementHandler = lambda name: out.append("end " + name + where())
    p.CharacterDataHandler = lambda text: out.append("chars " + repr(text) + where())
    p.ProcessingInstructionHandler = lambda target, data: out.append("pi " + target + " " + repr(data) + where())
    p.CommentHandler = lambda text: out.append("comment " + repr(text) + where())
    p.StartCdataSectionHandler = lambda: out.append("startcdata" + where())
    p.EndCdataSectionHandler = lambda: out.append("endcdata" + where())
    p.StartNamespaceDeclHandler = lambda prefix, uri: out.append(
        "startns " + opt(value=prefix) + " " + opt(value=uri) + where())
    p.EndNamespaceDeclHandler = lambda prefix: out.append("endns " + opt(value=prefix) + where())
    p.XmlDeclHandler = lambda version, encoding, standalone: out.append(
        "xmldecl " + opt(value=version) + " " + opt(value=encoding) + " " + str(standalone) + where())
    p.StartDoctypeDeclHandler = lambda name, sysid, pubid, internal: out.append(
        "startdoctype " + name + " " + opt(value=sysid) + " " + opt(value=pubid) + " " + str(internal) + where())
    p.EndDoctypeDeclHandler = lambda: out.append("enddoctype" + where())
    p.EntityDeclHandler = lambda name, is_param, value, base, sysid, pubid, notation: out.append(
        "entitydecl " + name + " " + str(is_param) + " " + opt(value=value) + " " + opt(value=base) + " "
        + opt(value=sysid) + " " + opt(value=pubid) + " " + opt(value=notation) + where())
    p.ElementDeclHandler = lambda name, m: out.append("elementdecl " + name + " " + model(m=m) + where())
    p.AttlistDeclHandler = lambda element, attr, kind, default, required: out.append(
        "attlist " + element + " " + attr + " " + kind + " " + opt(value=default) + " " + str(required) + where())
    p.SkippedEntityHandler = lambda name, is_param: out.append("skipped " + name + " " + str(is_param) + where())
    p.NotationDeclHandler = lambda name, base, sysid, pubid: out.append(
        "notation " + name + " " + opt(value=base) + " " + opt(value=sysid) + " " + opt(value=pubid) + where())
    p.UnparsedEntityDeclHandler = lambda name, base, sysid, pubid, notation: out.append(
        "unparsed " + name + " " + opt(value=base) + " " + opt(value=sysid) + " " + notation + where())
    return


def run_doc(doc: bytes, chunk: int, mode: str) -> list:
    """
        The log of one parse of a document of the docs, cuts and mutations
        sets.

        :param doc: The document.
        :param chunk: Bytes per Parse call, 0 for the whole.
        :param mode: The handler set (MODES).

        :returns: One line per handler call, then the error if any.
    """
    import pyexpat
    separator = None
    if b"xmlns" in doc:
        separator = " "
    p = pyexpat.ParserCreate(namespace_separator=separator)
    p.ordered_attributes = True
    out = []

    def where() -> str:
        pos = " @" + str(p.CurrentLineNumber) + ":" + str(p.CurrentColumnNumber) + ":" + str(p.CurrentByteIndex)
        return pos

    set_handlers(parser=p, out=out, where=where)
    if mode != "all":
        keep = ()
        if mode == "defexp":
            keep = ("StartElementHandler",)
        elif mode == "mixed":
            keep = ("CharacterDataHandler", "CommentHandler", "EndElementHandler", "EntityDeclHandler")
        for name in HANDLERS:
            if name not in keep:
                setattr(p, name, None)
        default = lambda text: out.append("default " + repr(text) + where())
        if mode == "defexp":
            p.DefaultHandlerExpand = default
        else:
            p.DefaultHandler = default
    try:
        feed(parser=p, data=doc, chunk=chunk)
    except pyexpat.ExpatError as e:
        out.append(error_line(parser=p, err=e))
    except LookupError as e:
        out.append("LookupError " + str(e))
    return out


def run_ext(flags: str, doc: bytes, chunk: int) -> list:
    """
        The log of one parse of a document of the ext set, whose external
        entities the handler reads from ENTITIES with child parsers fed in
        the same pieces (refusing "refuse" and unknown ones).

        :param flags: The PE parsing mode digit, then "f" for a foreign DTD.
        :param doc: The document.
        :param chunk: Bytes per Parse call, 0 for the whole.

        :returns: One line per handler call, then the error if any.
    """
    import pyexpat
    separator = None
    if b"xmlns" in doc:
        separator = " "
    p = pyexpat.ParserCreate(namespace_separator=separator)
    p.ordered_attributes = True
    p.SetBase("base/")
    p.SetParamEntityParsing(int(flags[0]))
    if "f" in flags:
        p.UseForeignDTD(True)
    out = []
    current = [p]

    def where() -> str:
        q = current[-1]
        pos = " @" + str(q.CurrentLineNumber) + ":" + str(q.CurrentColumnNumber) + ":" + str(q.CurrentByteIndex)
        return pos

    def extref(context: str | None, base: str | None, sysid: str | None, pubid: str | None) -> int:
        shown = None
        if context is not None:
            # the order of a context's prefixes follows expat's salted hashes
            shown = "|".join(sorted(context.split("\x0c")))
        out.append("extref " + opt(value=shown) + " " + opt(value=base) + " " + opt(value=sysid) + " "
                   + opt(value=pubid) + where())
        key = sysid
        if key is None:
            key = "dtd"
        if key == "refuse" or key not in ENTITIES:
            return 0
        child = current[-1].ExternalEntityParserCreate(context)
        current.append(child)
        try:
            feed(parser=child, data=ENTITIES[key], chunk=chunk)
        except pyexpat.ExpatError as e:
            out.append("child " + error_line(parser=child, err=e))
        current.pop()
        out.append("childdone" + where())
        return 1

    set_handlers(parser=p, out=out, where=where)
    p.NotStandaloneHandler = lambda: (out.append("notstandalone" + where()), 1)[1]
    p.ExternalEntityRefHandler = extref
    try:
        feed(parser=p, data=doc, chunk=chunk)
    except pyexpat.ExpatError as e:
        out.append(error_line(parser=p, err=e))
    return out


def worker(sets: list, modes: list, seed: int, count: int) -> int:
    """
        Prints the logs of the corpus: a "#set:index chunk=c mode=m" line
        before each parse's lines.

        :param sets: The sets.
        :param modes: The handler sets (not used for ext).
        :param seed: The mutations' seed.
        :param count: Mutations of each document.

        :returns: The exit status.
    """
    lines = []
    for name in sets:
        docs = corpus(name=name, seed=seed, count=count)
        for index, doc in enumerate(docs):
            for chunk in CHUNKS[name]:
                if name == "ext":
                    flags, data = doc
                    lines.append("#" + name + ":" + str(index) + " chunk=" + str(chunk) + " mode=ext")
                    lines.extend(run_ext(flags=flags, doc=data, chunk=chunk))
                    continue
                for mode in modes:
                    lines.append("#" + name + ":" + str(index) + " chunk=" + str(chunk) + " mode=" + mode)
                    lines.extend(run_doc(doc=doc, chunk=chunk, mode=mode))
    text = "\n".join(lines) + "\n"
    sys.stdout.buffer.write(text.encode("utf-8", "backslashreplace"))
    return 0


def blocks(log: str) -> dict:
    """
        A worker's log split into its parses.

        :param log: The log.

        :returns: Header line -> the parse's lines.
    """
    result = {}
    current = None
    for line in log.split("\n"):
        if line.startswith("#"):
            current = line
            result[current] = []
        elif current is not None:
            result[current].append(line)
    return result


def run_worker(command: list, args: argparse.Namespace) -> str:
    """
        Runs this file as a worker.

        :param command: The interpreter's command.
        :param args: The options.

        :returns: Its log.
        :raises: RuntimeError when the worker fails.
    """
    argv = command + [os.path.abspath(__file__), "--worker", "--sets", args.sets, "--modes", args.modes,
                      "--seed", str(args.seed), "--mutations", str(args.mutations)]
    done = subprocess.run(argv, capture_output=True)
    if done.returncode != 0:
        err_msg_lines = ["The worker failed: " + " ".join(argv)]
        err_msg_lines.append("STATUS: " + str(done.returncode))
        err_msg_lines.append("STDERR:")
        err_msg_lines.append(done.stderr.decode("utf-8", "replace")[-3000:])
        err_msg = os.linesep.join(err_msg_lines)
        raise RuntimeError(err_msg)
    log = done.stdout.decode("utf-8")
    return log


def describe(header: str, args: argparse.Namespace) -> str:
    """
        The document a parse's header names.

        :param header: "#set:index chunk=c mode=m".
        :param args: The options.

        :returns: The document's repr.
    """
    name, _sep, rest = header[1:].partition(":")
    index_text, _sep, _rest = rest.partition(" ")
    docs = corpus(name=name, seed=args.seed, count=args.mutations)
    doc = docs[int(index_text)]
    text = repr(doc)
    return text


def compare(args: argparse.Namespace) -> int:
    """
        Runs both workers and prints the parses whose logs differ.

        :param args: The options.

        :returns: 0 when the logs agree, else 1.
    """
    if sys.version_info[:2] != (3, 15) or sys.implementation.name != "cpython":
        print("xml_fuzz: run the comparison with CPython 3.15, the reference", file=sys.stderr)
        return 2
    reference = blocks(log=run_worker(command=[sys.executable], args=args))
    tested = blocks(log=run_worker(command=[args.bin], args=args))
    differ = []
    for header, lines in reference.items():
        if tested.get(header) != lines:
            differ.append(header)
    for header in differ[:args.show]:
        print("== " + header + " " + describe(header=header, args=args))
        theirs = tested.get(header)
        if theirs is None:
            print("   missing from loup-python's log")
            continue
        for line in difflib.unified_diff(reference[header], theirs, "cpython", "loup-python", lineterm="", n=2):
            print("   " + line)
    print("parses: " + str(len(reference)) + ", differing: " + str(len(differ)))
    status = 0
    if len(differ) > 0:
        status = 1
    return status


def main() -> int:
    """
        Parses the options and runs the comparison, or a worker.

        :returns: The exit status.
    """
    parser = argparse.ArgumentParser(description="Compare loup-python's pyexpat with CPython 3.15's.")
    parser.add_argument("--bin", default="build/loup-python", help="the loup-python executable")
    parser.add_argument("--sets", default=",".join(SETS), help="comma-separated sets: " + ", ".join(SETS))
    parser.add_argument("--modes", default=",".join(MODES), help="comma-separated handler sets: " + ", ".join(MODES))
    parser.add_argument("--seed", type=int, default=1, help="the mutations' seed")
    parser.add_argument("--mutations", type=int, default=10, help="mutations of each document")
    parser.add_argument("--show", type=int, default=5, help="differing parses to print")
    parser.add_argument("--worker", action="store_true", help="print this interpreter's log (internal)")
    args = parser.parse_args()
    if args.worker:
        status = worker(sets=args.sets.split(","), modes=args.modes.split(","), seed=args.seed,
                        count=args.mutations)
        return status
    status = compare(args=args)
    return status


if __name__ == "__main__":
    sys.exit(main())
