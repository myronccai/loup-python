# The Loup XML parser and pyexpat

Status: done (2026-12-07). The parser matches CPython 3.15's pyexpat on
every document and chunking the differential fuzzer produces (section
5.3); CPython's XML library runs over it.

## 1. Purpose

CPython's XML support rests on one C module, `pyexpat`, a binding to the
expat library. `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax`,
`xml.dom.pulldom`, `plistlib`, `xmlrpc` and `platform.mac_ver()` all parse
through it. loup-python does not bind expat. It has its own XML parser,
written in Loup, and implements `pyexpat` on top of it.

The parser is a Loup module that knows nothing about Python, so that it can
move to Loup's standard library:

| Layer | File | Knows Python | Destination |
|---|---|---|---|
| `data.xmlparser`: a streaming, non-validating XML 1.0 and Namespaces parser | `src/data/xmlparser.loup` | no | Loup's stdlib, as `source/stdloup/data_xmlparser.loup` |
| `_loupxml`: a thin extension module that exposes the parser to Python | `src/ext/loupxml.loup` | yes | stays in loup-python |
| `pyexpat`: CPython's API, in Python, over `_loupxml` | `lib/pyexpat.py` | yes | stays in loup-python |

`pyexpat` is Python rather than a Loup extension because most of it is
glue: calling handlers, converting their results, buffering text,
interning names, and CPython's exact messages for bad arguments and
attributes. That glue is shorter and easier to follow in Python, and only
the parsing needs Loup's speed.

Why not bind expat:
- A binding would only work natively: `loup run` cannot call C
  (usersguide/loup-notes.md #23).
- Loup gains an XML parser that every Loup program can use. Its stdlib has
  only `data.xml`, a small tree reader. That reader skips the DOCTYPE,
  leaves entities other than the five predefined ones unresolved, and has
  no CDATA, namespaces, positions or streaming.

## 2. `data.xmlparser`

### 2.1 Rules for the module

- It imports nothing from loup-python, and nothing from Loup's stdlib that
  a stdlib module could not import.
- Its import path is already the one it will have in the stdlib: the local
  `src/data/` directory resolves next to the stdlib's `data.*` modules on
  both toolchains (checked 2026-12-07). Moving it means:
  1. copy the file to `source/stdloup/data_xmlparser.loup`;
  2. append `data.xmlparser data_xmlparser.loup` to
     `stdlib_modules.txt`;
  3. move its Loup tests (section 5.1) to `source/stdloup/tests/`.
- It follows Loup's stdlib style:
  - `##` documentation on everything public;
  - no Python names or messages;
  - enum payload fields end in `_` (loup-notes #1).

### 2.2 Model

It is a pull parser:
1. The caller feeds it bytes.
2. The caller asks for the next event until the parser says it needs more
   input, is done, or has failed.

Pulling suits both kinds of user:
- A Loup program loops over events. It needs no callback types.
- The `pyexpat` binding calls a Python handler for each event as it is
  pulled. A handler can then do what CPython lets it do:
  - change handlers;
  - read the current position;
  - stop the parse by raising.

  The parser has not looked past the event, so a change applies from the
  next one.

```loup
from data.xmlparser import (XmlParser, XmlEvent);

let p = XmlParser("");                  # "" detects the encoding
p.feedText("<a x='1'>hi<b/></a>", true);
while (true) {
    let ev = p.next();
    match ev {
        XmlEvent.StartElement(name_, attrs_, specified_) => { ... },
        XmlEvent.Characters(text_) => { ... },
        XmlEvent.NeedInput => { break; },   # feed more, then pull again
        XmlEvent.Done => { break; },
        XmlEvent.Failed => {
            print(p.errorMessage(), p.errorLine(), p.errorColumn());
            break;
        },
        _ => {},
    }
}
```

### 2.3 API

`XmlParser`:

| Call | Does |
|---|---|
| `XmlParser(encoding)` | A parser. `encoding` names the input's encoding and overrides what the document declares; `""` detects it. |
| `enableNamespaces(separator)` | Namespace processing, as expat's `XML_ParserCreateNS`. Element and attribute names become `uri + separator + local`. Call it before the first feed. |
| `setInterest(kind, on)` | Whether the caller handles events of `kind` (the `EV_` constants). See below. |
| `setDefaultReporting(on, expand)` | Report markup that nothing handles as `Default` events (`XML_SetDefaultHandler`, or `...Expand` when `expand`). |
| `setReturnTriplets(on)` | Names in a namespace also carry their prefix (`XML_SetReturnNSTriplet`). |
| `setEncoding(name)` | The input's encoding, before the first feed (`XML_SetEncoding`). |
| `feedBytes(data, final)` | Append bytes (a list of 0..255). `final` marks the end of the input. |
| `feedBuffer(data, request, final)` | Append bytes read into a buffer of `request` bytes (`XML_GetBuffer` and `XML_ParseBuffer`); the size bears on reparse deferral. |
| `feedText(text, final)` | Append text, as UTF-8 bytes would arrive. Positions are counted in those bytes, as pyexpat counts them for a `str`. |
| `next()` | The next `XmlEvent`. |
| `line()`, `column()`, `byteIndex()`, `byteCount()` | Where the current event's markup starts and how many bytes it covers. Between events, these give the end of the input parsed so far. |
| `inputContext()` | The input from the current event on (`XML_GetInputContext`). |
| `errorCode()`, `errorMessage()`, `errorLine()`, `errorColumn()`, `errorByte()` | After `Failed`. `xmlErrorString(code)` gives any code's message. |
| `hasStarted()`, `isFinished()` | Whether the parser has been fed; whether the input ended or the parse was stopped. |
| `abort(code)` | A handler failed while an event was delivered: the parse ends with `code` (`XML_ERROR_ABORTED` when the handler raised, `XML_ERROR_EXTERNAL_ENTITY_HANDLING` or `XML_ERROR_NOT_STANDALONE` when its result refused). |
| `fail(code)`, `stop()` | End the parse with `code` at the current event; stop it between feeds (`XML_StopParser`). |
| `setEncodingMap(map)` | Answers an `UnknownEncoding` event with a single-byte map (byte → code point, -1 for none). |
| `setBase(base)`, `base()` | The base URI that entity events carry. |
| `setParamEntityParsing(mode)`, `useForeignDtd(on)` | External DTD and parameter entity handling (`PE_PARSING_` constants), as in expat. |
| `externalEntityParser(context, encoding)`, `isRoot()` | A parser for an external entity, sharing this parser's DTD; whether a parser is a document's. |
| `setReparseDeferral(on)`, `reparseDeferral()` | Expat 2.6's deferral of a large token until enough input arrives. |
| `setAmplificationThreshold(n)`, `setAmplificationFactor(f)` | Expat's billion-laughs protection. |
| `setMemoryThreshold(n)`, `setMemoryFactor(f)` | Expat 2.7's allocation tracker. |

`setInterest` and `setDefaultReporting` mean the parser decides what
becomes a `Default` event, as expat decides when a handler is missing. The
caller doesn't have to sort events out afterwards.

`XmlEvent`:
- `NeedInput`, `Done` and `Failed` report the parser's state.
- `XmlDecl`, `StartDoctype`, `EndDoctype`, `ElementDecl` (with an
  `XmlContentModel` tree), `AttlistDecl`, `EntityDecl`, `NotationDecl` and
  `NotStandalone` come from the prolog and the DTD.
- `StartElement`, `EndElement`, `Characters`, `ProcessingInstruction`,
  `Comment`, `StartCdata` and `EndCdata` come from the document.
- `StartNamespace` and `EndNamespace` come with namespace processing.
- `ExternalEntityRef` and `SkippedEntity` come from entity references.
- `UnknownEncoding` asks for a map (`setEncodingMap`) for an encoding the
  parser does not know.
- `Default` carries markup that nothing handles.

An absent string, which expat passes as `NULL`, is `None`.

### 2.4 Conformance

The target is expat 2.11.0, the version CPython 3.15 bundles. For the same
input, fed in the same pieces, with the same handlers set, the parser
gives the same events. That covers:
- the same splitting of character data:
  - a line end is its own event;
  - a character or entity reference is its own event;
  - a chunk boundary splits text;
- the same entity expansion;
- the same attribute normalization and defaulting;
- the same well-formedness errors (expat's 44 error codes), at the same
  line, column and byte;
- the same incremental behavior, reparse deferral included.

The conformance standard itself is XML 1.0 (Fifth Edition) and Namespaces
in XML 1.0, non-validating, as expat implements them.

Supported encodings:
- UTF-8, UTF-16 (LE and BE, with or without a BOM), ISO-8859-1 and
  US-ASCII, as in expat;
- any single-byte encoding, given a 256-entry map. pyexpat builds the map
  with Python's codecs, as its unknown-encoding handler does.

### 2.5 How it works

- Events go to a queue. `next()` hands out queued events and, when the
  queue is empty, runs one more step of the parse.
- A step reads one token of the document or of the innermost open
  internal entity, as expat's processors do (prolog, content, CDATA,
  epilog, an external entity's start, IGNORE sections).
- Where expat calls a handler and then carries on in the same C call, the
  parser queues the event and records a continuation (`cont`): what is
  left of that token is done in the next step, after the caller has seen
  the event. This keeps handler changes, positions and aborts exactly
  where expat has them.
- An entity value that refers to external parameter entities is the
  deepest case. expat calls the ExternalEntityRef handler in the middle
  of storing the value, and goes on with the value afterwards. The parser
  saves the value's state (`valuePending`), queues one event per
  reference, and finishes the declaration after the last one.

expat keeps entity values in one pool of the DTD, which the parsers of
external parameter entities share. Two behaviors follow, and the parser
reproduces both through `XmlDtd.pool`:
- A parser made from one that is *not* in an entity value declares
  entities normally, but the first value it stores begins with the
  waiting value's start, and the waiting value loses it.
- A parser made from one that *is* in an entity value (it inherits
  expat's `inEntityValue`) reads the entity's whole text, after a byte
  order mark or text declaration, into the waiting value, and declares
  nothing ("value mode").

## 3. `pyexpat`

`src/ext/loupxml.loup` is a Loup extension module (specs/loup-extensions.md)
named `_loupxml`. It wraps an `XmlParser` in a Python object, turns events
into tuples and strings, and exposes the calls of section 2.3.

`lib/pyexpat.py` builds CPython 3.15's API on it. CPython's
`xml.parsers.expat` re-exports it.

The module has:
- `ParserCreate`, `ErrorString`, `ExpatError` and its alias `error`;
- the `XMLParserType` type;
- the `errors` and `model` submodules;
- `version_info`, `EXPAT_VERSION`, `native_encoding` and `features`;
- the `XML_PARAM_ENTITY_PARSING_*` constants.

The parser object has:
- every handler attribute;
- `Parse` and `ParseFile`;
- `SetBase`, `GetBase` and `GetInputContext`;
- `ExternalEntityParserCreate`;
- `SetParamEntityParsing` and `UseForeignDTD`;
- `SetReparseDeferralEnabled` and `GetReparseDeferralEnabled`;
- the billion-laughs and allocation-tracker limit setters;
- the position and error attributes;
- `buffer_text`, `buffer_size`, `buffer_used`, `ordered_attributes`,
  `specified_attributes`, `namespace_prefixes` and `intern`.

`version_info` and `EXPAT_VERSION` report expat 2.11.0, the behavior the
parser reproduces, so that version checks in the library and its tests
take CPython 3.15's path. `expat_CAPI`, the capsule that `_elementtree`
uses, is absent. ElementTree runs its Python implementation.

## 4. Order of work (done)

1. Core, content: decoding, the content tokenizer, elements, attributes,
   character data, CDATA, comments, PIs, character references, the
   predefined entities, namespaces, well-formedness errors and positions.
2. The `pyexpat` binding over it. ElementTree, minidom, SAX and plistlib
   documents without a DTD work from here on.
3. Prolog and DTD:
   - the XML and text declarations;
   - DOCTYPE and the internal subset;
   - ENTITY, ATTLIST, ELEMENT and NOTATION declarations;
   - parameter entities;
   - entity expansion in content and attribute values;
   - default attributes;
   - amplification limits.
4. External entities, parameter entity parsing, the foreign DTD, UTF-16
   and single-byte encodings, reparse deferral, and the exact markup of
   `Default` events.

## 5. Tests

### 5.1 Loup tests

`tests/loup/xmlparser_test.loup` drives `data.xmlparser` from Loup with no
Python involved. It prints each document's events, fed whole and in
pieces of 1, 2 and 3 bytes, and `tests/loup/run.sh` compares that with
`tests/loup/xmlparser_test.out` (checked against CPython's pyexpat). Loup
resolves `data.*` only for a package's own sources, so the runner makes a
scratch package holding a copy of `src/data/`. The test moves to Loup's
repository with the module.

### 5.2 Golden tests

| Case | Covers |
|---|---|
| `xml_expat` | pyexpat directly: handlers, positions, errors, incremental feeding, namespaces, buffer_text, the DTD events |
| `xml_etree` | ElementTree: `fromstring`, `iterparse`, `XMLPullParser`, namespaces, serialization round trips |
| `xml_dom_sax` | minidom, pulldom, SAX handlers and plistlib |

### 5.3 Differential fuzzing

`tools/xml_fuzz.py` runs a corpus of documents through CPython 3.15's
pyexpat and loup-python's, logging every handler call with its position,
and prints a unified diff for each document whose logs differ. The sets:
- `docs`: hand-written documents (DTDs, entities, encodings, errors);
- `cuts`: every truncation of the short ones (unfinished input);
- `mutations`: seeded mutations of them (truncations, deleted, swapped
  and duplicated bytes, inserted markup);
- `ext`: documents with external entities and parameter entities, read
  by child parsers.

Each document is fed whole and in pieces of 1, 2, 3 or 7 bytes (`CHUNKS`),
also with a flush after each piece (deferral off and an empty `Parse`, as
ElementTree's `flush()`), with every handler set, with only a default handler, with
`DefaultHandlerExpand`, and with a mix. The last run (2026-12-07):
about 100,000 parses, no differences.

### 5.4 CPython's tests

These are added to the module comparison:
- `test_pyexpat`;
- `test_xml_etree`;
- `test_minidom`;
- `test_sax`;
- `test_pulldom`;
- `test_plistlib`;
- `test_xml_dom_minicompat`;
- `test_xml_dom_xmlbuilder`;
- `test_xmlrpc`.

What they still report follows from recorded deviations, not from the
parser:
- the CJK encodings (`test_pyexpat`, `test_xml_etree`'s `test_encoding`):
  `encodings` has no such codecs (deviation 24);
- `test_xml_etree`'s `test_weakref`, `test_cyclic_gc` and the three
  `test_resource_warnings_*`: no object is freed, so weak references
  never expire, `gc.collect()` finds nothing and `__del__` never runs
  (deviations 2, 18 and 34);
- `test_plistlib`'s two date messages: `_datetime` is `_pydatetime`, whose
  wording differs (section 5's `_datetime` row).

## 6. Deviations

Recorded in specs/python-subset.md section 6 as they are found.
