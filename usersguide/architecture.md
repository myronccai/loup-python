# Architecture

loup-python tokenizes a script, parses it into an AST, and runs it on two
engines that work together:

- a **bytecode VM**, after CPython's design. Module bodies and functions
  compile to code objects (`src/compiler.loup`), and Python-to-Python calls
  run in one interpreter loop on a shared value stack. Generators and
  coroutines are paused bytecode frames.
- a **tree walker** that evaluates the AST directly. It runs programs with
  `LOUP_PYTHON_VM=0`, and the code `exec()` and `eval()` are given as
  source (whose functions are compiled when first called).

loup-python is built as a native executable with the self-hosted Loup
toolchain (`tools/build_native.sh`), and also runs under `loup run`. This
guide explains how the pieces fit and how to extend them.

## From command line to output

1. `src/main.loup` parses the command line and the environment with
   `src/startup.loup` (`StartConfig`, after CPython's getopt.c and
   initconfig.c: options, usage errors with status 2, help texts,
   `sys.flags`, `sys.warnoptions`, `sys._xoptions`, `sys.orig_argv`). It
   creates an `Interp`, finds a virtual environment's `pyvenv.cfg`, adds
   the site directories (importing CPython's `site` only when a `.pth`
   file or a `sitecustomize`/`usercustomize` needs it: `runSite`), then
   puts the program's directory at `sys.path[0]` (absolute, against the
   current directory from the C library, `$PWD` under `loup run`; none
   with `-P`/`-I`). The program is a script (`runFile`, which calls
   `runMain`), `-c`'s command or stdin (`runMainSource`), a module, a
   directory or a zip file (`runModule`, which calls `runpy`'s
   `_run_module_as_main`), or the interactive loop of `src/repl.loup`
   (also after the program with `-i`).
2. `parseProgram` (`src/parser.loup`) calls `tokenize` (`src/lexer.loup`),
   then parses the tokens with recursive descent into the AST types of
   `src/ast.loup`. These are `Expr`, `Stmt`, `Pattern` and friends, all Loup
   enums. An `Analyzer` pass then records, for each function body:
   - the names it binds (its locals);
   - its `global`/`nonlocal` declarations;
   - whether it contains `yield`.
3. `Interp.runMain` compiles the module body (`compileModule`) and runs it
   with `vmExec`. With `LOUP_PYTHON_VM=0` it runs the body with the tree
   walker's `execBlock` instead. An uncaught Python exception is printed by
   CPython's own `traceback` module (`traceback._print_exception_bltin`,
   through `sys.excepthook`) and exits with status 1. `SystemExit` sets
   the exit status.

## Source files

| File | Lines | Contents |
|---|---|---|
| `main.loup` | 470 | Command-line entry point: startup, `site`'s directories, running the program |
| `startup.loup` | 810 | The command line and environment variables (`StartConfig`), help texts, `sys.flags` |
| `repl.loup` | 400 | The interactive loop (CPython's basic REPL) |
| `lexer.loup` | 1,120 | Tokens, INDENT/DEDENT, string literal decoding, the f-string and t-string body scanner |
| `parser.loup` | 4,690 | Parser and scope analysis, and the PEP 695 and t-string rewrites |
| `symcheck.loup` | 1,150 | CPython's symbol table errors (Python/symtable.c) and the compiler's errors that come after them (starred targets, `yield` outside a function, `except:` not last, pattern errors), in the compiler's order |
| `synwarn.loup` | 480 | The compiler's SyntaxWarnings (`is` with a literal, a literal called or subscripted, an assert of a tuple, PEP 765) |
| `unparse.loup` | 540 | An expression's text as CPython writes it for a postponed annotation (PEP 563), after Python/ast_unparse.c |
| `ast.loup` | 350 | AST enums and constants (`OP_*`, `CMP_*`, …) |
| `compiler.loup` | 3,720 | Bytecode compiler: opcodes, `compileModule` (with every function and class body inside it), `compileFunction`, the compile report |
| `codecache.loup` | 666 | The module cache's code objects: `encodeModuleCode`, `decodeModuleCode`, `decodeModuleReader`, `readCodeAt` |
| `astparse.loup` | 5,830 | The parser behind `ast.parse`: CPython's grammar over the lexer's tokens, building `_ast` nodes with UTF-8 positions, and CPython's SyntaxErrors (also for the errors `compile()` reports) |
| `astcompile.loup` | 290 | `compile()` with `PyCF_ONLY_AST`, the code objects of syntax trees, and decoding source bytes |
| `values.loup` | 2,570 | `Value`, the object classes (`PyList`, `PyDict`, `PyClass`, `PyInstance`, `PyGen`, …) and `CodeObj` |
| `runtime.loup` | 14,810 | `PyRuntime`: object model, attribute lookup, hashing, equality, ordering, arithmetic, repr/str |
| `typemethods.loup` | 5,000 | `TypeMethods`: methods of `str`, `list`, `dict`, `set`, `int`, `float`, … and `str.format` |
| `builtins.loup` | 11,810 | `Builtins`: builtin functions and type constructors, files, the native modules, loading and calling Loup extension modules |
| `extapi.loup` | 920 | The Loup extension interface: `ExtModule`, `ExtType`, `ExtFunc`, `ExtParams`, `ExtCall` (argument binding, as a Python function or as Argument Clinic binds, and conversions) |
| `suggest.loup` | 150 | The "Did you mean" suggestions of error messages (Python/suggestions.c): the closest name by CPython's weighted Levenshtein distance |
| `ext/registry.loup` | generated | The extension modules built in, from `ext/extensions.txt` by `tools/gen_extensions.py` |
| `ext/*.loup` | | Extension modules: `loupext_demo` (low-level), `loupext_api` (plain Loup) and its generated glue `glue_loupext_api`, `unicodedata` (low-level), `json` (`_json`, low-level, after Modules/_json.c), and `binascii`, `cmath`, `randommod` (`_random`), `sha2` (`_sha2`), `statisticsmod` (`_statistics`), `bisectmod` (`_bisect`) and `heapqmod` (`_heapq`), after CPython's C modules, and `loupxml` (`_loupxml`, `data.xmlparser` for `lib/pyexpat.py`) |
| `data/xmlparser.loup` | 7,580 | `data.xmlparser`: a pull XML 1.0 and Namespaces parser in pure Loup that reproduces expat 2.11.0 (events, positions, errors, entities, external entities, encodings, limits). It imports nothing from loup-python and is meant for Loup's standard library ([loup-xml.md](../specs/loup-xml.md)) |
| `interp.loup` | 18,340 | `Interp`: statements, expressions, calls, classes, imports, tracebacks, the VM loop `vmExec` |
| `monitor.loup` | 300 | `sys.monitoring`'s event numbers and per-tool tables, and which instructions of a code object fire LINE, INSTRUCTION, JUMP and BRANCH events (the hooks are in `interp.loup`, see [Monitoring](#monitoring)) |
| `tracing.loup` | 220 | Setting a frame's `f_lineno`: CPython's `frame_setlineno` checks (line starts, stack compatibility, the error messages) over a function's code compiled again with its stack's kinds (`compiler.functionStacks`) |
| `libm.loup` | 460 | The math functions CPython takes from the C library (bound natively) or computes itself, for `math` and `cmath` |
| `bigint.loup` | 1,180 | Arbitrary-precision integers, float/int conversion, CPython's numeric hashes, `float.hex` |
| `strutil.loup` | 1,980 | `repr` of strings, format specs, float formatting, Unicode tables |
| `unicodedb.loup` | 1,320 | The Unicode character database: properties, names, normalization, grapheme clusters (behind `unicodedata`, `\N{...}`, `re` and `str`'s predicates) |
| `unidata.loup` | generated | Its tables, as base-95 strings, from CPython 3.15's `unicodedata` (and the case data of `str`: titlecase, case folding, Lowercase/Uppercase, Case_Ignorable) by `tools/gen_unicodedata.py` |
| `regex.loup` | 1,980 | The regular expression engine behind `re` |
| `mtrand.loup` | 120 | Mersenne Twister for `random` |
| `posixnative.loup` | 2,380 | The C library calls behind `_os` and `posix` (stat, getcwd, chdir, environ, ids, uname, file descriptors, processes, `select`/`poll`/`kqueue`, `fcntl`/`ioctl`, resource limits, sockets and name lookups), and the scratch-file reads and writes of the memory they use (loup-notes.md #26, #30). Under `loup run`, `lib/_emulatedfds.py` emulates the descriptors |
| `posixextra.loup` | 1,250 | The C library calls behind `pwd`, `grp`, `termios`, `mmap`, `syslog` and the rest of `posix`, reached through `_os.ccall` |
| `gil.loup` | 430 | The global interpreter lock (a libdispatch semaphore), the OS threads behind Python threads (`pthread_create`) and the semaphores threads wait on, and how much of a thread's native stack is left (`gilStackLeft`, for `PyRuntime.checkNativeStack`'s "Stack overflow" RecursionError) |
| `pythread.loup` | 120 | The records of threads (`PyThreadState`: a thread's saved interpreter fields), locks (`PyLock`) and thread-local data (`PyLocalData`) |
| `threads.loup` | 880 | The native module `_loupthread` behind `lib/_thread.py`: starting and ending threads, switching the interpreter's per-thread fields, locks, thread-local data, imports from several threads, `fork()`'s child |
| `pylib.loup` | generated | The sources of `lib/`, embedded by `tools/embed_pylib.py` |

## Values

`Value` (in `values.loup`) is a Loup enum.

- `None`, `bool`, `int`, `float` and `str` are held inline. Strings are
  immutable in both languages, so sharing them is safe.
- Every mutable or identity-bearing object is a Loup class instance held
  through the enum. Examples are `VList(PyList)`, `VDict(PyDict)`,
  `VInst(PyInstance)` and `VGen(PyGen)`.
- Loup classes are shared references (ARC), so aliasing behaves as it does
  in Python.
- Large integers are `VBig(BigInt)`. Results that fit in 64 bits are
  normalized back to `VInt`. A left shift of an int stays one when the
  result shifts back to it (any count below 64: `1 << 62` used to be made
  as a big int, 2.7 µs); a bigger one multiplies the base-10^9 limbs by
  2^30 at a time (`bigShl`), not by `bigPow(2, n)`, up to 600 bits.
- A `frozendict` is a `VDict` whose `PyDict` has `DF_FROZEN` set: its type is
  `frozendict`, item assignment and deletion refuse it, and it hashes as
  the set of its items. `range` keeps its bounds as Python ints
  (`PyRange.isLong`) when one is past 64 bits. A `memoryview` is a
  `PyInstance` of the `memoryview` class whose attributes hold the source,
  start, length and step; `bytesLike` reads through it.
- `bytes` values are `VBytes(string)`, held inline: each character of the
  string is one byte (U+0000 to U+00FF), so slicing, searching and most
  methods reuse the str code (`TypeMethods.bytesViaStr` converts the
  arguments and results). A `bytearray` is `VByteArray(PyByteArray)`, a
  list of ints. `bytesutil.loup` holds bytes repr, hex and the native
  codecs. For an encoding or error handler those do not know,
  `TypeMethods.decodeWith` and `encodeWith` call `lib/_codecs.py`
  (`codecFallback`): `_decode_text`/`_encode_text` go through the codec
  registry, `_decode_builtin`/`_encode_builtin` apply a registered error
  handler to a native codec. `_codecs`' own functions are wrapped by
  `_loup.builtin_function` (a `PyBuiltin` of kind `OK_PYWRAP` holding the
  Python function), so they do not bind as methods when `encodings` stores
  them on its codec classes.
- A union (`int | str`, `typing.Union[...]`) is an instance of the Python
  class `Union` in `lib/_types.py`: `PyRuntime.binop` hands `|` of two
  classes (or a class and None) to `_types._union_of`, other operands
  define `__or__` and `__ror__`, and `isinstance`/`issubclass` read a
  union's `__args__` (`unionArgs`). A `sentinel` is a `PyInstance` of the
  builtin `sentinel` class (`BK_SENTINEL`), whose methods are
  `sentinelMethod`.
- Complex numbers are `VComplex(re, im)`, held inline. Their arithmetic is
  `PyRuntime.complexBinop` (CPython 3.14's mixed-mode rules), over the ports
  of CPython's division, powers, repr and hash in `complexmath.loup`.

Each object class carries an `id`, which `id()` and `is` use.

A `PyDict` keeps its keys and values in insertion-ordered slot lists,
with each slot's kind (`DK_*` in values.loup) and four indexes:

- **str keys** are indexed by their text and **int keys** by their value,
  so the common lookups build no key. `PyRuntime.canonKey` maps keys that
  compare equal onto these (a bool, an integral float, a complex with no
  imaginary part, a `BigInt` that fits, a str or int subclass instance
  without its own `__hash__` or `__eq__`), so `1`, `1.0`, `1+0j` and `True`
  collide as they do in CPython.
- A namespace's dict (`globals()`, a module's `__dict__`, an `exec()`
  namespace, a class body's `locals()`: `PyRuntime.nsDict`) is made once
  and kept in step with its scope both ways: the dict's `linked` scope gets
  its str-key stores and deletes (`linkedStore`, `linkedRemove`), and the
  scope's `dict` gets the scope's own (`Scope.setVar` and `delVar` mirror
  them). Name lookups still read `Scope.vars`, so they cost nothing more.
- **Other keys** (None, tuples, frozensets, non-integral floats, objects)
  are indexed by a *hash key* string from `hashKeySlow`, which encodes
  equality exactly. A tuple keeps its key once made (`PyTuple.keyCache`),
  and the key of a tuple of up to three items is concatenated, with no
  list of the parts to join. (An interpolated string compiles to a
  concatenation per piece, more than `+` makes: measure before choosing
  one.) An item's key comes from `itemKey`, which takes a small int's
  (0 to 1023) from a table made at startup (`PyRuntime.intKeys`); a
  class's key is kept on the class (`PyClass.keyStr`). `grid[(i, j)]`
  went from 731 ns to 449 ns. A
  tuple's `hash()` is kept too (`PyTuple.hashCache`) and is accumulated
  item by item (`pyHashTupleStart`, `Step`, `End`), with no list of the
  items' hashes. The `hash()` of an instance or a class with no
  `__hash__` of its own is `id() >> 4` (`objHash`), as CPython's
  `_Py_HashPointer`, with no key string made: `hash(K)` went from
  641 ns to 187 ns.
- **Objects keyed by identity** (instances of a class with no `__hash__`
  or `__eq__` of its own or a base's, and no builtin base) have the key
  `"o<id>;"`. `hashKeySlow` makes that text once and keeps it on the
  instance (`PyInstance.instKey`), with the `classVer()` at which its class
  was found to key them so (`PyClass.idHashVer`), so a later lookup
  neither searches the class's MRO nor builds the text. `x in s` went
  from 365 ns to 117 ns.
- **User `__hash__` keys** keep a chain of slots per hash, and Python
  equality decides among them. A `__hash__` that is a function is called
  with the instance and no argument list (`callFuncN`), for every lookup
  as in CPython; the key text of its result (`"h<n>;"`) is kept for the
  last hash of each of 256 buckets (`userHashKey`). `d[k]` went from
  549 ns to 351 ns.
- The indexes of these last two kinds are in a `PyDictRare`, made with the
  first such key (`PyDict.rare`): each empty collection a `PyDict` starts
  with is an allocation of about 20 ns, and most dicts and sets have no
  such keys.
- The str and int indexes are in a `PyDictIdx`, made when the slots
  pass `DICT_SMALL` (4) (`PyDict.idx`, `buildIdx`, and again by a
  compaction that leaves more): a smaller dict finds those keys by going
  over its slots (`findStr`, `findInt`), so a new dict allocates its five
  slot lists and no index, and its first keys fill none. `{}` went from
  263 ns to 226 ns, `{'a': 1, 'b': 2, 'c': 3}` from 623 ns to 539 ns, and
  lookups in a dict of eight cost what they did. With eight slots, lookups
  near the end of a full one were slower; and Loup's `dict.get` with `??`
  is slower than `contains_key` and an index, as it makes an Option.
- Unhashable values raise `TypeError` in `hashKeySlow`.

Sets use a `PyDict` internally, which is why they iterate in insertion
order.

Scopes (`Scope`) are Loup dicts from name to `Value`, linked to their parent
scope. Name resolution follows Python's LEGB rule using the Analyzer's
results.

## The class chain

The interpreter is one object, built as four classes in a chain:

```text
PyRuntime  (runtime.loup)      object model, operators, attribute lookup
  └─ TypeMethods  (typemethods.loup)  builtin type methods
       └─ Builtins  (builtins.loup)    builtin functions and native modules
            └─ Interp  (interp.loup)   evaluator, calls, imports, generators
```

A lower layer that needs a higher one declares a stub, and the higher layer
overrides it. For example, `PyRuntime.callValue` must run Python functions,
which only `Interp` can do. `Interp` also overrides the hot entry points
(`getAttrOpt`, `callMethod`, `binop`, `intOp`, `truthy`, `getItem`,
`iterNext`, `hashKey`, …) with small fast paths.

A fast path handles the common cases in a few lines and falls back to a
`*Slow` method (`getAttrOptSlow`, `execStmtSlow`, `evalExprSlow`, …) for
everything else. This matters because in Loup a call costs time in
proportion to the size of the callee's whole body (see
[loup-notes.md](loup-notes.md)). `execStmt` and `evalExpr` follow the same
pattern.

## Dispatch chunks

Builtins and type methods are dispatched by name. A single `if (name == ...)`
chain with hundreds of branches would make every call pay for the whole
chain. So long chains are split into numbered chunk methods, and a
dictionary maps each name to its chunk:

```loup
pub var dspCallGlobal: dict[string, int] = {"print": 1, "len": 1, "min": 2, ...};

pub safe modifier func callGlobal(name: string, args: list[Value], kwargs: dict[string, Value]): Value {
    let chunk = this.dspCallGlobal.get(name) ?? 1;
    if (chunk == 2) {
        return this.callGlobalC2(name, args, kwargs);
    }
    ...
}
```

The tables include:

- `dspCallGlobal`: builtin functions.
- `dspStrMethod`, `dspListMethod`, `dspDictMethod`, `dspSetMethod`,
  `dspIntMethod`: type methods.
- `dspMathFunc`: the `math` module.
- `dspCallSpecial`: `object.*` and `BaseException.*` slots.
- `dspCallBuiltinType`: type constructors.
- `dspFileMethod`: file objects.

Keep each chunk at roughly 10 to 25 branches. Put a frequently used name in
an early, small chunk.

## Attribute lookup and classes

`getAttrOpt` returns `Option[Value]`, so a missing attribute is not an
exception until someone needs it to be. For instances it applies Python's
order:

1. data descriptors on the type;
2. the instance's attributes;
3. other class attributes (functions become bound `PyMethod`s);
4. `__getattr__`.

A class that defines `__getattribute__` sets `PyClass.customGA`, and lookups
then go through it.

`newClassWithMeta` (builtins.loup) builds a class from its namespace. It:

- computes the C3 MRO;
- records the metaclass (`PyClass.meta`; None means `type`) and whether
  the class is itself a metaclass (`isMeta`), and adds the class to each
  base's `subclassList`;
- inherits the `customGA` flag;
- makes `__new__` a static method, and `__init_subclass__` and
  `__class_getitem__` class methods;
- sets `__hash__ = None` when the class defines `__eq__` without
  `__hash__`;
- calls `__set_name__` and `__init_subclass__`.

**Metaclasses.**
- **Class statements.** `execClassDef` picks the metaclass:
  `metaclass=`, else the most derived of the bases' (`winnerMeta`, with
  CPython's conflict error). For `type` it keeps the direct path through
  `newClass`. Otherwise it calls `__prepare__` and runs the body with
  `Scope.nsMap` set, so `store`, `lookupMiss` and `deleteName` go through
  the namespace's `__setitem__`, `__getitem__` and `__delitem__`. It then
  calls the metaclass with (name, bases, namespace).
- **`type()` of a class.** `typeOf` of a class returns its metaclass. So
  `super()` inside a metaclass method walks the metaclass's MRO and
  reaches `type`'s builtin methods (`type.__new__` is `typeNew`,
  `type.__call__` is `callClassInstance`, and `__init__`, `__setattr__`,
  `__delattr__`, `__repr__`, `__dir__`, `__prepare__` in `TypeMethods`).
- **Calls.** `callClass` sends a call of a metaclass to `metaCall`
  (`__new__`, then `__init__`), and a call of a class whose metaclass
  defines `__call__` to that method.
- **Attribute lookup.** `getAttrOpt` on a class consults the metaclass
  (`metaLookup`): its data descriptors win over the class's attributes,
  and its other attributes come after them, bound to the class.
  `setAttr`/`delAttr` call the metaclass's `__setattr__`/`__delattr__`.
- **Operations.** Operations on a class (`repr`, `len`, `iter`, `in`,
  `[]`, `bool`, `reversed`, `dir`, `isinstance`, `issubclass`) look up the
  metaclass's special method with `metaDunder`. Classes without a
  metaclass skip all of this with one `Option` check.
- **Builtin classes.** `classAttrLookup` resolves an attribute of a class
  in MRO order, giving a builtin class the methods CPython's defines
  itself (`int.__repr__` is int's, `int.__str__` is object's). A builtin
  class's `__dict__` lists its methods.

**Private names** are mangled by the parser, as CPython's compiler does:
`Parser.mangleClasses` holds the classes whose bodies are being parsed, and
each identifier read inside one (names, attributes, parameters, `global`
and `nonlocal` names, import, `except` and `match` targets, f-string
fields) goes through `mangleName`, so `__x` in class `C` is `_C__x`
everywhere after parsing. A def or class keeps its written name as
`__name__` and binds the mangled one (`FuncDef.bindName`,
`ClassDef.bindName`). Call keyword names are not mangled.

**Class statements run again.** A single base's MRO is the class and the
base's MRO (`computeMro`). A class body's code object is kept by its
statement (`ClassDef.codeIdx`, an index into `Interp.classCodes`), so a
class statement run twice has one code object, as CPython's. It is not
found by name, line and file: exec'd sources can be alike in all three,
and a traceback takes its positions from the code object
(`codePosBase`), so sharing one gives the wrong lines. What a class
statement's tree gives every run (its `global` names, annotations and
`__annotate__` function) is computed once (`ClassDef.setParts`). A class
of four methods went from 10.2 µs to 8.8 µs, an `Enum` class of three
members from 231 µs to 203 µs.

## Formatting

`format()`, f-string fields with a spec and `str.format` fields all end in
`PyRuntime.formatValue`, which reads the spec with `parseSpec`
(`strutil.loup`). A spec is most often a constant read again and again, so
`parseSpec` keeps what it read by the spec's text (`SPEC_CACHE`, up to
256). With no spec, a builtin type's `__format__` is `str()`, a
subclass's `__str__` included.

`fmt % args` (`percentFormat`) and `str.format` (`formatString`) keep the
pieces of the formats they meet most, by the format's text, up to 256 of
each: `pctSimpleParts` those whose conversions are all a bare `%s`, `%r`,
`%d` or `%i` or a float conversion with at most a two-digit precision,
`fmtSimpleParts` those whose fields are all numbered automatically with a
plain spec (`{}`, `{!r}`, `{:>4}`, not `{0}`, `{x}`, `{[0]}` or a field
in a spec). A format kept so, given as many arguments as it takes (and
`%d` an int, a float conversion a float), is formatted piece by piece
(`pctSimple`, the start of `formatString`) as the general code would,
which reads every other format and makes every error
(`percentFormatFull`, `formatWith`). The checks come before any
conversion runs, so no `__str__` or `__format__` is called twice.
`fmtSimpleParts` keeps each format's pieces in an object (`FmtParts`),
which the cache hands out as it is (a `list[string]` read from the dict
would be copied), and `formatSimple` puts a format of one or two fields
together with `+`, a longer one with a list and a join. The VM calls
`str.format` with up to two arguments and no keywords itself
(`vmStrFast`, `formatStringArgs`, which needs no dict of keywords), and
`formatValue` gives a str or an int with an empty spec its text without
going through `pyStr`. `"{}-{}".format(i, i)` went from 731 ns to
398 ns, `"<{}>".format(s)` from 448 ns to 250 ns.

`pctSimpleParts` keeps its pieces in an object too (`PctParts`), and a
format of one conversion joins its text around the converted value
(`pctSimpleOne`): `'_%s__' % name` went from 474 ns to 204 ns. `repr` of
a str of printable ASCII, found by its bytes, is the text between quotes
(`strRepr`): a 176-character str's went from 5.9 µs to 0.57 µs. `strHash`
reads ASCII by bytes too, with the same values: `hash(s)` went from
701 ns to 106 ns.

Floats are turned into text with ints where they can be, as the general
code's results (correctly rounded from the exact binary value) can be had
that way:

- `repr` and `str` of a float whose shortest digits are at most 18 and
  whose repr is fixed-point (exponent −4 to 15) are made by
  `shortFixedRepr`: it finds the digits as `shortDigitsSmall` does below,
  then writes the integer and fraction parts from the int found, with no
  digit string cut up. `repr(3.14159)` went from 557 ns to 318 ns.
- `floatDigits`, the shortest digits that read back as the float (`repr`,
  `str`, and `format` with no type), asks the Loup runtime only when
  `shortDigitsSmall` cannot answer. That tries k = 0, 1, ... decimals:
  with n near a × 10^k, n / 10^k is the float the decimal n × 10^-k reads
  back as (both exact floats, one correctly rounded division), and n − 1,
  n and n + 1 cover the decimals that could. It answers when the digits
  fit below 2^53 and there are at most 22 decimals, and leaves ties and
  17-digit values (`0.1 + 0.2`) to the runtime, which tries `%.*e` at each
  precision up to 17 and reads each back with `strtod`.
- `fixedAbs`, a fixed-point float (`.2f`, `%.3f`, a `g` without an
  exponent), works
  in ints through `fixedAbsSmall` for at most three decimals below 10^15:
  a = m × 2^e exactly (`floatParts`, read from the float's bits with
  `reinterpret`; zero, infinities and NaN go the old way,
  `floatPartsSlow`), so a × 10^p is m × 10^p shifted
  right by −e bits, rounded half-even from the bits shifted out, and the
  text is the quotient and remainder by 10^p, zero-padded. Others
  go through the exact decimal expansion in big ints (`exactDigits`).
- `round(a, n)` of a float, for 0 ≤ n ≤ 4 and 2^-10 ≤ |a| < 2^39, works
  the same way (`roundFloatSmall`): m × 5^n shifted right by −(e + n)
  bits, rounded half-even from the bits shifted out, is a × 10^n rounded
  to an int (below 2^53, and the product fits in 64 bits), and one
  division by 10^n, correctly rounded, gives the float CPython's `round`
  gives. Others go the general way. `round(f, 2)` went from 6.8 µs to
  368 ns.
- `float(text)` of a plain ASCII number (`plainFloatText`: a sign, digits
  with a point, an exponent) is read by `to_float` (`strtod`), as the
  parser reads float literals, without first quoting the text for the
  error message: the runtime's `parseFloat` trims, lower-cases and checks
  the text again first. `float('1.25')` went from 695 ns to 125 ns.
- `intDigits` gives base 10 from the runtime's int text.

## Indexes, slices and sorting

An index is converted by `toIndex`, or `itemIndex` for a list, tuple or
str key, which return an int as it is and word the error for its type
only for anything else; they used to word it on every call. A slice of
ints or None with no step (`l[1:3]`, `s[:-1]`) is cut as
`PySlice_AdjustIndices` does (`simpleSlice`) without the slice copy
`sliceUnpack` makes for bounds with `__index__`. Slice bounds and the
start and end arguments of `find`, `index` and `count` go through
`sliceBound`, which gives CPython's "slice indices must be integers or
have an __index__ method"; `chr()` keeps `clampIndex`'s message.

A slice with no step in an expression (`s[a:b]`, `l[1:]`) compiles to
the object, both bounds (None for one left out) and `BINARY_SLICE`, as
CPython 3.12+ compiles it, with no slice object. `vmExec` cuts a str,
list or tuple with int or None bounds itself, clamping them as
`simpleSlice` does (`sliceClampBound`), and a tuple cut whole is the
tuple itself; any other object or bound gets the `PySlice` that
`BUILD_SLICE` and `BINARY_SUBSCR` gave it, through `getItem`. `s[3:5]` of
a str went from 324 ns to 140 ns and `l[2:5]` from 393 ns to 203 ns.
Stores and deletes of a slice still make the slice object.

A slice with a step, or with `__index__` bounds, is walked by
`sliceItems`, a free function: a list field passed to a method that may
run Python code is copied for the call (loup-notes.md 28), so the method
(`sliceWalk`) only computes the bounds.

Lists are copied where they are read, not item by item: `list(l)` and
`tuple(l)` hand the field to `mkList`, whose constructor copies it in one
piece (`slice(0)` pushes the items one by one), and `toList` of a list
binds the field. A new list built in a local and then given to `mkList`
is copied into the object and dropped, so `l + l`, `BUILD_LIST`
(`vmPopList`), a slice without a step, `sorted` (`sortedList`) and
`str.split` (`strValues`, and `splitSpaceValues` for a str of ASCII
characters, which cuts the words itself as it reads the str byte by byte,
with all of Python's ASCII whitespace between them, so a line that ends
in `"\n"` is read so too; a one-character word is `charVals`'s) push into the new
`PyList`'s own field instead; so do `t + t`, a tuple slice without a
step, `BUILD_TUPLE` (`vmPopTuple`), `zip`'s tuples and `mkPair` (the
pairs of `dict.items()` and `enumerate`) into a new `PyTuple`'s, whose
`items` is a `var` for this only: a tuple's items never change once it
is seen. `PyList(id)` and `PyTuple(id)` start with an empty `items` of
their own, which these fill: a constructor given a list copies it, even
`[]` (an empty `[]` went from 130 ns to 95 ns). `mkList` and `mkTuple`
push up to eight items into it and bind a longer list, and a tuple of
two made in Loup is a `mkPair` (`divmod`, `dict.items()`, the spans of a
match). A tuple is still four allocations (the object, its list, the
list's growth and the `Value`), against CPython's one. Moving the
local in with `takes` would be cheaper but is not safe in native builds
(loup-notes.md 44 and 46). A `for` over a list field whose body calls
something that may write copies the list before the loop (loup-notes.md
28): `map`, `zip`, `x in t`, `except (A, B)`, a tuple's hash and repr
index the field in place instead.

`sortValues` (`sorted`, `list.sort`) sorts positions stably. Keys that
are all ints or all strs (`sortKeyKind`) are compared as such by a merge
sort (`sortOrderInts`, `sortOrderStrs`: insertion-sorted runs of 8, then
merges between two lists in turn); keys already in order,
non-increasing for a reverse sort, give the items as they are. Others go
through `lessThan` in CPython's timsort without galloping
(`sortOrderValues`): a run already in order, or strictly descending and
then reversed, is found where it is; a shorter one is extended to
minrun (n's top six bits) by a binary insertion sort; runs are merged
under `merge_collapse`'s rules; and a merge leaves in place the left
run's start before the right run's first key and the right run's end
after the left run's last, found by binary searches. An input in order
or reversed costs n - 1 comparisons, as in CPython: sorting 100 objects
with a Python `__lt__` in reverse order went from 1125 ns to 239 ns an
item, and `sorted` of 50 tuples, with the tuple comparison above, from
25.5 µs to 12.8 µs. The runtime's own list sort cannot be
used: a sort without a comparator does not type-check, and one with a
closure is an insertion sort. `l.sort()` with no arguments, called by the
VM (`vmListFast`), sorts a list of ints or of strs where it is, since no
Python code runs while those compare, and leaves one in order untouched;
any other list it empties while it sorts, as CPython does and as
`list.sort` itself does, so a comparison that adds to the list makes the
sort raise `ValueError`. `l.sort()` of three ints went from 854 ns to
148 ns.

## Exceptions and control flow

- A Python exception travels as the Loup exception `PyExc`. It holds the
  exception instance (`pyval`; read it with `excValue(e)`).
- An exception's `__traceback__` is a chain of `PyTb` entries
  (values.loup), one per frame the exception passed through.
  `Interp.tbHere` adds the entry of the frame the exception has reached:
  `vmExec`'s catch and its unwind loop call it (through `tbHereVm`) for
  bytecode frames, the tree walker's `try`, `with` and call sites for its
  own. It adds none when the head entry is already that frame's for this
  pass: a bare `raise` and the re-raise after `__exit__` mark the head
  (`tbReraise`), and `raise e` and `generator.throw()` clear the mark
  (`tbExplicit`). An entry records the line, the PEP 657 position, the code
  object and instruction (`tb_lasti`) and the frame's variables. Its
  `tb_frame` (`Interp.tbFrame`, on first read) is the frame's own frame
  object while the frame still runs (the entry's `markDepth` names it in
  the frame stack), else a finished `PyFrame` made from what the entry
  recorded. Class bodies and `exec()`/`eval()` code run in frames of
  their own (`pushScopeFrame`), each with its entry. A compiled frame's
  entry copies the frame's fast locals into its own list
  (`PyTb.setCompiled`); their names are the code object's `varnames`.
- What a raise costs. `PyExc` holds only the exception: the traceback
  lines it, the handling stack (`handlingTb`), `VmStack.tbs` and
  `SavedHandling` used to carry were always empty once tracebacks became
  `PyTb` chains, and copying them was about a sixth of a raise. The handler's
  instructions (`CHECK_EXC_MATCH`, which jumps on the
  `POP_JUMP_IF_FALSE` after it without pushing a bool,
  `JUMP_IF_INTERNAL_EXC`, `PUSH_EXC_INFO`, `POP_EXCEPT`, `END_EXCEPT`)
  are arms of `vmExec`, not calls of `vmMisc`, and `vmPendExc` keeps its
  list (`vmSetPend`). An exception class's constructor is plain
  (`PyRuntime.excFamily`, bit `EXF_PLAIN`, kept on the class in
  `PyClass.excFam` and forgotten with `ctorPlain`) when its metaclass is
  type, its `__new__` is BaseException's and no base is a builtin type,
  a module or abstract: `callClassInstance` then makes the instance and,
  with BaseException's `__init__`, sets `args` once. The other bits say
  which exceptions with constructors of their own (OSError, SyntaxError,
  the Unicode errors, ImportError, AttributeError, NameError) the class
  derives from, so `initExcArgs` and `initExcKwargs` test no classes.
  `raise C` makes such an instance directly (`makeExceptionValue`).
  `CALL` of such a class whose `__init__` is BaseException's and whose
  family sets no attributes of its own (`excInitPlain`, with `__init__`
  from the class's cache, `vmClassInit`) is made by the VM
  (`vmExcNew`): the arguments are read where they are on the stack into
  the `args` tuple, where the general call popped them into a list that
  `mkTuple` copied and looked `__init__` up through the MRO.
  `ValueError("x")` went from 328 ns to 218 ns, `raise ValueError("x")`
  caught in the same function from 857 ns to 740 ns.
  `BaseException.__init__` rejects keyword arguments outside the
  families that take them, as CPython does (`rejectExcKeywords`).
  `raise ValueError` caught in the same function went from 2.05 µs to
  0.80 µs, `ValueError()` from 740 ns to 330 ns and a missing attribute's
  AttributeError from 2.3 µs to 1.3 µs. A `PyTb` is 672 bytes (a class
  that implements an interface is laid out with room for its table), too
  big for the runtime's small-object lists (128 bytes), so each entry is
  a `calloc`.
- Positions: the parser packs a PEP 657 position (line, column, end line,
  end column; ast.loup's `mkPos`) into the `line_` field of the
  expressions and statements that can fail, the compiler records one per
  instruction (`CodeObj.poss`, and the attribute's position of a method
  call in `altPoss`), and the tree walker keeps the current one in
  `curPos` beside `curLine`; both are per thread and saved around calls.
  `co_positions()` lists `CodeObj.poss`.
- Uncaught exceptions, `sys.excepthook`, `sys.unraisablehook`, the
  threads' excepthook and the REPL print through CPython's traceback.py
  (`traceback._print_exception_bltin`), imported when first needed, so
  chains, groups, notes, suggestions, carets and colors are CPython's.
- `raiseErr("TypeError", msg)` builds and throws one.
- `break`, `continue` and `return` are not exceptions: `execStmt` returns a
  `Flow` value (`Normal`, `Brk`, `Cont`, `Ret(v)`) that each enclosing
  construct inspects.
- `except*` clauses are ordinary `Handler`s whose type the parser wraps in
  `Expr.Starred` (`isStarHandlers` tells them apart), so the AST and its
  cache codec did not change. `Interp.handleExcStar` runs them with
  lib/_exceptiongroup.py's `_StarState`, which splits the group per clause
  and combines what is raised afterwards as CPython's
  `_PyExc_PrepReraiseStar` does. The compiler emits the same steps as
  bytecode (`STAR_INIT`, `STAR_MATCH`, `STAR_RAISED`, `STAR_RESULT`), so a
  `yield` or `await` works anywhere in such a `try` statement.
- A dict or set lookup that calls a key's `__eq__` checks `PyDict.version`
  afterwards and starts again when the comparison changed the table, as
  CPython does; slot numbers taken before user code runs must not be used
  after it.
- Tracebacks come from a frame stack: `frameFns` (what runs in each frame:
  the function, generator or module, from which `frameNameAt` and
  `frameFileAt` take the name and file) and `frameLines`, plus `curLine`,
  the innermost line. `pushFrame` saves `curLine` into the top entry and
  `popFrame` restores it. Frame objects are made from the same stack on
  first use (`sys._getframe()`, `Interp.frameObjectAt`) and kept in
  `frameObjs` while the frame runs; `popFrame` (`frameExit`) detaches one
  that outlives its frame (the VM calls `vmFrameLeave` when an inline
  frame returns or unwinds while frame objects exist), keeping its locals
  and last line. A frame's variables are found where it keeps them
  (`PyFrame`): a tree-walker scope (`twScopes`), or the slots of a VM run's
  value stack (`Interp.vmFrameAt`). A run is registered in `vmRuns`
  (`vmCall`, `vmRunBody`) or, for a generator, found from its frame stack
  entry; a frame's base and scope are the registers its callee saved in
  `VmStack.frames`, or for the innermost frame `VmStack.topBase` and its
  function's closure (`topFs` when the code has cells). Nothing else is
  recorded per call, so frames nobody looks at cost one store. `f_locals`
  (a `FrameLocalsProxy`) reads and writes the variables live. Code
  objects (`Interp.codeClass`) compute `co_names`,
  `co_consts`, `co_stacksize` and a synthetic `co_code` from the syntax
  tree on first read (`src/codeinfo.loup`).

Hashing, `repr` and comparing nested containers recurse in Loup without a
Python frame, so they count their depth themselves
(`PyRuntime.enterNative`) and raise `RecursionError` past
`NATIVE_DEPTH_LIMIT` instead of overflowing the native stack
(loup-notes.md #29). From a depth of `NATIVE_STACK_CHECK_DEPTH` (256)
`enterNative` also measures the stack (`checkNativeStackIn`) and raises
CPython's "Stack overflow (used N kB) while hashing a frozendict" with
less than `STACK_MARGIN` left: the depth limit holds only while the
frames between two levels stay small, and once a tuple key's frame grew,
a frozendict nested 14,000 deep overflowed before reaching it.

## The bytecode VM

`compiler.loup` turns a function or module body into a `CodeObj`. It holds
(opcode, argument) pairs, constants, names, fast-local slot names, a line
table and an exception table. `Interp.vmExec` executes it. A call from
bytecode to a compiled Python function pushes a frame inside the same loop,
as CPython 3.11+ does, so it doesn't pay Loup's per-call cost.

The compiler covers the whole language. `compileModule` compiles a module
with the code of every function, class body, lambda and generator
expression inside it (`CodeObj.subcodes`); a function the tree walker made
is compiled on its first call. One made at module level or in a class
body there (`Interp.moduleLevelClosure`: a plain module scope, not one
whose globals are another mapping) is compiled as `compileModule` would
compile it (`compileModuleFunction`), its free names read with
`LOAD_GLOBAL` and its builtins cached; it used to be a `LOAD_FREE`
through the scope chain for every free name. That is the case of a
function `exec()` makes: a builtin read in one went from 69 ns to 12 ns.
Two fallbacks remain and are reported by
`tools/vm_report.py` (`_loup.compile_report`), which finds none in CPython's
library: `compileFunction` returns `None` for a body it cannot compile, and
the function then runs on the tree walker (`FuncDef.vmIdx` is -1), and
`compileModule` hands a statement it cannot compile to the tree walker
through `EXEC_STMT`.

A tuple display whose items are all literals (numbers, strs, bytes,
`None`, `True`, `False`, and such displays) is one constant, as CPython
folds it (`constTupleOf`): made once, not by `BUILD_TUPLE` each time, so a
dict key made of it is made once too (`d[(1, 2)]` 695 ns to 120 ns). Its
id comes from `constTupleId`, a range of its own below every other
identity, which the code cache's tuples take too: `is` is True between
two runs of one display, as in CPython, but not between equal displays in
different functions, which CPython merges. The tree walker does not fold.

A binary operation on int or str literals is folded the same way
(`foldConst`, `foldBinOp`): ints for `+ - * ** << >> & | ^` and the unary
`- + ~`, strs for `+`, nested (`'a' + 'b' + 'c'`, `-(1 << 10)`). It folds
only a result that is an int within 64 bits or a str of at most 4096
characters: a big int, a float and an error (`1 << -1`, `'a' + 1`) are
left to run, with their messages. `1 << 10` and `60 * 60` went from 48 ns
and 36 ns to 4 ns, and `'a' + 'b'` from 68 ns to 4 ns.

An assignment of two or three values to as many targets, none starred
(`a, b = b, a`, `x, y, z = 0, 1, 2`), evaluates the values in order and
SWAPs the first to the top, so the targets are stored in order from the
stack with no tuple built and unpacked (`Compiler.cSwapAssign`, as
CPython's compiler does). The tuple of keyword names a keyword call
carries takes a `constTupleId` too (`tupleOfConsts`): the VM keys its
memo of the call's parameter order on it (`KwMemo`, under "The bytecode
VM").

The test of an `if`, a `while` and a conditional expression (and so of
a comprehension's `if`) compiles to jumps, as CPython's
`compiler_jump_if` does (`Compiler.cTestFalse`): each operand of an
`and` jumps to the false branch, with no value left on the stack, and a
chained comparison (`0 <= i < n`) is `SWAP`, `COPY`, `COMPARE_OP` and
`POP_JUMP_IF_FALSE` for each link but the last, the middle operand
popped on a path of its own (`cCompareTestFalse`). A chain whose value
is kept still uses `JUMP_IF_FALSE_OR_POP`. An `if` of an `and` went
from 33 ns to 22 ns.

`in` of a list or tuple (`PyRuntime.contains`) compares an int with the
ints and a str with the strs itself, by value, and skips an int or str
item of the other kind, which cannot be equal to it (`plainItemKind`,
`plainItemEq`); every other item still goes through `identical` and
`pyEq` in order, so an item's `__eq__` runs as in CPython. `50 in l` of
a list of 100 ints went from 1166 ns to 440 ns. `COMPARE_OP`'s arm runs
`in` and `not in` itself and, with a `POP_JUMP_IF_FALSE` after it, jumps
without making the bool, as it does for two ints; a comparison whose
bool is kept (`fastCompare` of ints and of strs, `compareOp`'s `in`,
`not in`, `is` and `is not`) gives the runtime's own `True` and `False`
(`PyRuntime.vTrue`, `vFalse`), not a new bool. `if i in s` of a set went
from 92 ns to 64 ns, `x = a is None` from 55 ns to 39 ns.

The other comparisons that made a new bool give `vTrue` and `vFalse` too:
`==` and `!=` of anything but two ints or two strs (`eqNeCompare`), str
and bytes ordering, set, list, tuple and slice comparisons, `!=` through
`__eq__`, `&`, `|` and `^` of two bools, and `CHECK_EXC_MATCH`'s kept
bool. `fastCompare` compares two floats itself (IEEE: a NaN is unordered
and unequal to all, as in CPython's `float_richcompare`) and sends two
tuples straight to `seqEq` and `seqCompare`; a `VTuple` is always a tuple
itself, never a subclass's instance, so no class's `__eq__` comes first.
Those, and `isinstance` and `issubclass` with a tuple of types
(`isInstanceTuple`, `isSubclassTuple`), take the `PyTuple` and read its
items where they are: given as a `list[Value]`, the field was copied for
every call, each item held and released ([loup-notes.md](loup-notes.md)
#28). `t1 == t2` of two pairs went from 380 ns to 92 ns, `t1 < t2` from
393 ns to 119 ns, `sorted` of 100 pairs from 210 µs to 59 µs, and
`if a < b` of floats from 109 ns to 81 ns.
A tuple comparison orders items that are two ints or two strs itself
(`seqCompareInner`), and the rest by `pyEq` and `richCompare`.

The compiler marks the instruction sequences the VM can run as one
(`Compiler.fuse`, the `OPC_FUSED_*` opcodes): a local with a local or an
int constant and then `BINARY_OP` or `COMPARE_OP`, with a `STORE_FAST` or
`POP_JUMP_IF_FALSE` after them, a load followed by a `STORE_FAST`, and a
load of a local or an int constant before a `COMPARE_OP` whose other
operand is already on the stack (`FUSED_COMPARE_LOCAL`,
`FUSED_COMPARE_CONST`: `0 < g`, `len(s) > 0`, a chain's last link;
`if 0 < g` went from 45 ns to 18 ns). `SWAP`'s arm runs a whole link of
a chain (`SWAP 2`, `COPY 2`, `COMPARE_OP` and the jump after it) when
both operands are ints: `if 0 <= g <= 3` went from 131 ns to 64 ns. The
fused opcode replaces only the first load; the other instructions stay
where they are, so jump targets, the line table and `sys.monitoring`'s
instrumentation do not change. `vmExec` reads the operands where they are
and skips the rest of the sequence when both are ints and the result fits;
otherwise it runs the instructions one by one. `FUSED_ARITH` goes on
through each further load of an int local or constant and `BINARY_OP`
after it (`i * 2 % 7`, `a + b - c`), keeping the result in a Loup int,
and pushes or stores only the last: a result in between above 1023 would
be an allocation. It stops at the first operand or result it cannot do
(another type, an overflow, a negative operand of `%` or `//`, an
`OPC_MON`) and pushes what it has, so the rest runs one by one from
there. The reason is the cost of
the value stack in Loup: copying a `Value` onto a list and dropping it
takes about 20 ns, reading one in place about 1 ns
([loup-notes.md](loup-notes.md) #19). For the same reason a handler reads
what it needs in a `match` that changes nothing and writes the stack
afterwards: a `match` whose arm also writes the list takes a copy of the
value it matches. A popped value that is not used is bound (`let _ =
vs.s.pop();`): a bare `pop();` is released through a lookup by name
([loup-notes.md](loup-notes.md) #41). The frequent instructions are arms of `vmExec`'s own
`match` (comprehensions' `LIST_APPEND`, `SET_ADD` and `MAP_ADD`
included); the rest go through `vmMisc`, a call that costs about 35 ns more.
That `match` is bound (`let _arm: int = match op { ... }`, each arm ending
in `0`): a `match` used as a statement frees a result it never has, once
per arm ([loup-notes.md](loup-notes.md) #42).

`FUSED_SUBSCR` is a local subscripted by a local or an int or str
constant (`l[i]`, `d['k']`): an item of a list or tuple in range, or a
dict's value under an int or str key, is read in place, into the local
of a `STORE_FAST` after it. `FUSED_STORE_SUBSCR` is the same before
`STORE_SUBSCR`, the value made by anything (`l[i] = v`, a dict that is
not frozen). `FUSED_LOAD_ATTR` is a local before `LOAD_ATTR` (`self.x`):
it answers what `LOAD_ATTR` would from the instance's own attributes,
a class attribute that is no descriptor, or a class's attribute, and a
name with a data descriptor goes to `vmPropGetter` as `LOAD_ATTR`'s does.
`x = l[i]` went from 45 ns to 15 ns, `l[i] = v` from 68 ns to 35 ns,
`v = o.x` from 41 ns to 20 ns. A local that a lambda or an inner
function captures is a cell, read by `LOAD_DEREF`, which none of these
take.

Augmented assignment to an attribute (`COPY 1`, `LOAD_ATTR`, ...,
`SWAP 2`, `STORE_ATTR`) or an item (`COPY 2`, `COPY 2`, `BINARY_SUBSCR`,
..., `SWAP 3`, `SWAP 2`, `STORE_SUBSCR`) is done in the `COPY` and `SWAP`
arms: `COPY`'s pushes an instance's own attribute, read where the object
is, or the item of the container and index under the top, and `SWAP`'s
pops the value and the operands in the order the store takes them and
stores (`vmSetAttrFast`, `setAttr`, `setItem`). Anything else (a class
attribute or a property, `OPC_MON` in place of the next instruction)
copies and swaps as before. `o.total += 1` went from 150 ns to 93 ns,
`d[k] += 1` from 210 ns to 127 ns.

A frame's function is not a register of the loop: it stays on the value
stack under the frame's locals, at `base - 1`, from the call to the
return, and what needs it (`sys.monitoring`'s events, `super()`,
`vmMisc`) reads it there. A saved caller frame (`VmFrame.setRegs`) does
not hold it either. Each copy of it was a counted copy per call.

A call the loop does not run inline (a call from a builtin, a callee the
arms below do not handle) goes through `vmCall`. `vmBindFast` binds its
arguments straight into the parameters on the value stack; only a call
with an error to report (too many arguments, an unknown or repeated
keyword, a missing argument) falls back to `bindArgsFull`, which binds
into a scope and writes the message. `CALL` runs a call that leaves out
defaults inline too, pushing the defaults after the arguments, and a call
of a function with `*args`, keyword-only parameters or `**kwargs` binds
with `vmBindFast` too and runs inline; when `vmBindFast` cannot, the
arguments go back and the general call reports the error. A function
whose parameters are plain ones and then `*args`, given at least the
plain ones and no keywords, skips `vmBindFast`: the rest of the
arguments become the tuple where they are on the stack, with no list of
them made (`FuncDef.starOnly`, read once by `Interp.vmStarOnly`; a
constructor's `__init__` needs a plain first parameter for the
instance). A method with `*args` called with none went from 364 ns to
260 ns, against 188 ns for one without. (Not a
function made by `types.FunctionType`, which has a code override and
globals that may be any mapping.) `vmCall` takes its value stack from the pool
generators use (`vmStackPool`) and gives it back when the call returns.
Three costs these paths avoid, each measured as most of a call: binding a
list field to a local (`let params = pfn.fd.params;` copies the list:
read it in place), an empty `{}` passed as the keyword arguments (it is
a new dict each time: `Interp.noKwargs`), and a dict made for `**kwargs`
when the function has none.

The code that starts an inline frame sits after the dispatch `match`, not
in `CALL`'s arm: an arm that wants a call gives the argument count plus
one as the `match`'s value (0 otherwise), after arranging the stack as
`CALL` would find it (the function, then the arguments). That is how the
other call shapes run as frames of the same loop:

- The compiler keeps a place under the receiver of a method call with
  positional arguments (`PUSH_NULL` before the receiver, as CPython keeps
  one; it also pushes a receiver that is a plain local). `CALL_METHOD` on
  an instance whose class has the method as a function puts the function
  in that place, and the receiver becomes the first argument: no bound
  method, no argument list, and nothing moves (Loup's list has no
  insert: before, the receiver and the arguments moved up one place, a
  copy and a release each; `o.m(1, 2)` went from 180 ns to 141 ns). A
  classmethod's function takes the place and the class the receiver's,
  and a staticmethod's function, or one found through a class
  (`Base.method(self)`), takes the place with the arguments moved down
  over the receiver. A call the VM does not make itself leaves its
  value in the place, and so do `vmMethodFast`'s methods.
  `CALL_METHOD_KW` and `CALL_METHOD_EX` have no place and move the
  arguments as before.
  The class attribute found for an instance is kept by name index
  (`CodeObj.mcVal`) with the id of the instance's class and `classVer()`
  (`CLASS_VER`, which `PyClass.setAttr`, `delAttr`, `setMro` and
  `setBases` move, the only ways a class's attributes and MRO change):
  the next call of that name on an instance of that class looks in no
  class dict, only in the instance's own attributes. A method two classes
  up went from 163 ns a call to 137 ns.
- `CALL_KW` on a function of plain parameters moves the keyword values to
  their parameters' places, with defaults between them
  (`Interp.kwScratch`); so does `CALL_KW` of a class whose call only runs
  `__init__` (below), for `__init__`'s parameters after `self`
  (`vmKwArrange`). `CALL_METHOD_KW` puts the method under its receiver as
  `CALL_METHOD` does, then places the keywords the same way
  (`vmMethodKwArrange`). The order found is kept on the function for the
  next call with the same tuple of keyword names (`PyFunction.kwMemo`, a
  `KwMemo`): each keyword constant is a tuple with an id of its own
  (`constTupleId`). Defaults come from `PyFunction.pdefs`, the run of
  parameters with a default that ends the list, kept in parameter order
  from `pdefFrom` on (`readyPdefs`, made at the first call that needs it
  and dropped by `setDefaults` when `__defaults__` or `__kwdefaults__`
  is assigned): `CALL`'s filling of left-out parameters reads them the
  same way, so neither looks a default up by name (`f(1)` with three
  defaults 149 ns to 125 ns).
  `kwScratch` is emptied with pops: `clear()` of a list of values drops
  each through the runtime's general drop, which reads the element type
  from a descriptor string. A call the memo knows, with its keywords in
  their parameters' order (`KwMemo.mono`) and the parameters it leaves out
  among `pdefs` (`KwMemo.firstDef`), skips `kwScratch`: `vmKwInPlace`
  moves each keyword value up to its parameter's place on the stack and
  puts the defaults between them, from the last parameter down, so no
  value is overwritten before it moves (`k(1, c=3)` 179 ns to 135 ns,
  `o.m(1, c=3)` 265 ns to 220 ns). loup-python's own `lib/*.py` passes arguments
  by name, so these are its commonest calls (`re.search` makes two).
- `CALL_KW` of the builtin `dict` with keyword arguments only makes the
  dict from the names and values where they are (`vmDictOfKeywords`),
  with no keyword dict to copy: `dict(a=1, b=2)` went from 966 ns to
  460 ns.
- `CALL_EX` (a call that unpacks, `f(*args)`) with no keyword arguments
  is a `CALL` of the argument list's items (`vmExArrange`): the compiler
  gives such a call `None` for its keyword dict instead of an empty dict
  (`Compiler.cArgsEx`), and `LIST_EXTEND` of a tuple or list, not a
  subclass's instance, copies the items without the iterable check or a
  list in between (`vmExtendFast`).
- A `CALL_EX` whose keyword dict is empty (not frozen, not a namespace's:
  `vmKwEmpty`) is that `CALL` too, so `f(*args, **kwargs)` that forwards no
  keywords is a plain call. `CALL_METHOD_EX` (`obj.m(*args, **kwargs)`) on
  an instance does the same (`Interp.vmMethodExArrange`), finding the
  method as `callMethod` does: an attribute of the instance's own as it
  is, a function of the class bound, anything else through `getAttr`. A
  call whose only keywords are one `**mapping` gives it to the call as
  its keyword dict when it is a plain dict of str keys (`DICT_MERGE` with
  `DM_SOLE`, `vmKwPlain`), with no merge into a new dict; the callee's
  `**kwargs` is still a dict of its own. `f(*args, **kwargs)` went from
  1484 ns to 332 ns, `functools.partial(f, 1)()` from 2.8 µs to 1.5 µs.
- A call whose only arguments are `*x`, or `*x` and then `**y`, pushes `x`
  itself where the argument list would be (`Compiler.cStarOnlyArgs`): an
  exact tuple or list is spread as a list would be (`vmExArrange`,
  `vmMethodExArrange`), anything else is checked and iterated by
  `CALL_EX` after `**y` is evaluated (`vmStarItems`), as CPython's
  `CALL_FUNCTION_EX` does; the tree walker defers the check the same way
  (`evalArgsRest`). A function of plain parameters followed by `*args`,
  `**kwargs` or both (`FuncDef.starOnly`, `4 * plain + star + 2 *
  dstar`) called with positional arguments only runs inline with its
  extra arguments as a tuple and a new empty dict for `**kwargs`
  (`vmStarOnly`). `f(*t)` into `def f(a, b)` went from 265 ns to 141 ns,
  into `def f(*a, **k)` from 657 ns to 372 ns, and `def f(a, b, **kw)`
  called `f(1, 2)` from 380 ns to 241 ns.
- `CALL` of an instance whose class's `__call__` is a function (as
  `userMethod` finds it, kept on the class in `PyClass.callVal` while
  `classVer()` stands) runs it inline as a method call:
  `vmInstCallArrange` moves the arguments up one place, puts the function
  in the instance's place and the instance under the arguments. Only
  below `INST_CALL_INLINE_DEPTH` (256) Python frames: CPython calls
  `__call__` through C, so recursion through it (or through `lru_cache`
  or `partial`) ends in a stack overflow there, which
  `tests/cases/native_stack` expects here too. `o(1)` went from 345 ns to
  163 ns.
- `functools.lru_cache`'s wrapper and `functools.partial` are classes of
  `lib/_functools.py` that it registers with the VM
  (`_loup.vm_class`: `PyRuntime.lruClassId`, `partialClassId`). `CALL`
  of an instance of exactly one of them, while its `__call__` is the one
  registered, is made in the loop: a wrapper's hit of one int or str
  argument (not `typed`, `maxsize` not 0) is found in its `_cache`
  (`vmLruHit`; a bounded cache's link is moved to the end as
  `_extract_link` and `_append_link` do, and `_hits` counts it), and a
  partial with no placeholders or keywords of its own puts its function
  in its place and its arguments under the call's (`vmPartialArrange`,
  below `INST_CALL_INLINE_DEPTH` frames). Everything else runs
  `__call__`. An `lru_cache` hit went from 2.4 µs to 173 ns,
  `partial(two, 1)()` from 1.4 µs to 183 ns. The check reads the
  callee's class in a `match` that writes nothing, so other calls pay
  for no copy of the callee.
  A hit of several arguments, or of one that is not an exact int or str,
  hashes them as CPython hashes the key's tuple (`vmLruFindSeq`:
  `pyHashTupleStart`, `Step`, `End`) when each is an int, bool, float,
  str, None, a class without a metaclass's `__hash__` or `__eq__`, an
  instance of class statements' classes without them, or a tuple of
  those up to three deep (`vmLruPlain`), and compares the cached keys of
  that hash by identity, then `==` (`vmLruSame`). A hit of two arguments
  went from 6.0 µs to 565 ns, and `Generic[T]`, whose typing caches are
  such wrappers, from 10.0 µs to 2.6 µs.
- Native code that calls a Python function (`callValueBound`, a
  comparison's or a dunder's method, `map`, `filter`, a sort or `min`
  key) calls `callValue1` or `callValue0`, and `Interp` makes a compiled
  function of plain parameters run from its arguments pushed on the VM's
  stack (`callFuncN`, `vmCallN`), with no argument list or keyword
  dict, in the entry frame `VmStack.entry` keeps for these calls
  (`entryAt`). `a == b` of a class with `__eq__` went from 418 ns to
  229 ns, a `sorted` key from 350 ns to 251 ns an item.
- `LOAD_ATTR` of `__class__` on an instance is its class unless a class
  of it defines `__class__` (`vmInstClassAttr`), which the class keeps
  for the `classVer()` it was found at (`PyClass.clsPlainVer`). It and
  `type(x)` give the class's one `Value` (`PyClass.classValue`), not a
  new one each time, which Loup would not release
  ([loup-notes.md](loup-notes.md) #24).
  `getattr(o, name, default)` and `hasattr(o, name)` of a name that the
  instance and its MRO do not have, on a class with no `__getattr__` or
  `__getattribute__` of its own, give the default or False without the
  `AttributeError` (`vmInstMiss`). On a class, a builtin type's
  descriptors are searched only for a name among theirs
  (`PyRuntime.typeDescrNames`). `getattr(o, 'x', None)` went from
  283 ns to 135 ns, `getattr(C, 'x', None)` from 694 ns to 308 ns.
- `LOAD_ATTR` of a property whose getter is a function calls the getter
  (not when the class has `__getattr__`, which takes over when the getter
  raises AttributeError). `Interp.vmPropGetter` takes the property from
  the class attribute kept for the name (`vmClassAttrKept`, the cache
  `CALL_METHOD` keeps), asks `slotMemberFor` only when it is no property,
  and keeps whether the class has `__getattr__` on the class
  (`PyClass.gaKnown`, `vmClassHasGetattr`), both while no class changes
  (`classVer()`, read once): a read went from 201 ns to 179 ns.
- `LOAD_ATTR` of a name an instance does not have, when the class
  attribute of the name is no descriptor (a number, str, bytes, None, a
  tuple, list or dict, or a class whose metaclass is `type`), gives it
  without the general lookup (`Interp.vmInstClassAttr`): the class
  attribute is the one `CALL_METHOD` keeps for the name and class
  (`CodeObj.mcVal`), or looked up and kept there. Not for an instance with
  a `__dict__` object or a builtin payload, or a class with its own
  `__getattribute__`, and not for a name starting with `__`: a class keeps
  some of those, as `__qualname__`, that its instances do not show. A
  class constant read as `self.k` went from 144 ns to 55 ns.
- `CALL_METHOD` on a super object bound to an instance (`super().m(...)`,
  `super(C, self).m(...)`) runs a function the super finds as a method
  call of the instance, inline (`Interp.vmSuperFunc`): the first class
  statement's class past the super's class in the MRO of the instance's
  class whose own attributes have the name, when the attribute is a
  function. Super's own attributes, anything else found and a builtin
  class on the way go through `superLookup`. `super().__init__()` in a
  constructor went from 1046 ns to 594 ns.
  A function's absence there is not the end: `super().__init__()` with
  no arguments that reaches object's `__init__` past class statements'
  classes with no `__init__` of their own does nothing
  (`vmSuperInitIsObject`), and a builtin type's method past them (a dict
  or list subclass's `super().__setitem__(k, v)`, `super().append(v)`)
  is called on the instance's builtin value, the receiver that
  `superLookup` binds it to (`vmSuperNative`), with item reads, stores,
  deletes, `in` and `len` done in place (`vmNativeDunder`). An in-place
  operator, whose result is the instance, and `__getitem__` of a class
  with `__missing__` take `superLookup`, which binds dict's `__getitem__`
  to the instance so that `__missing__` answers a missing key.
  `super().__setitem__` went from 1328 ns to 915 ns, `super().append`
  from 748 ns to 571 ns, `super().__init__()` reaching object from
  934 ns to 443 ns.
- `with` compiles to `WITH_ENTER` and, after the body and on each way out
  of it (`unwindOne`), `WITH_EXIT 1` followed by a `POP_TOP`; `WITH_EXIT
  0`, from bytecode an earlier build cached, drops `__exit__`'s value
  itself. When the manager is an instance whose class has both
  `__enter__` and `__exit__` (as `withCheck` asks) and the one to call is
  a function there, the VM puts it and the manager, and three Nones for
  `__exit__`, where a `CALL` would have them and runs it inline
  (`Interp.vmWithArrange`); anything else goes through
  `callSpecialMethod`. Such a `with` went from 943 ns to 263 ns.
- `CALL` of a class whose call only makes an instance and runs `__init__`
  (`PyRuntime.ctorIsPlain`: a metaclass with no `__call__` of its own,
  object's `__new__`, no builtin, module or exception base, and no
  abstract methods of its own, an empty frozenset or tuple counting as
  none, `abstractNonEmpty`) puts `__init__` in the
  class's place and the new instance under the arguments. The caller's
  saved frame keeps the instance (`VmFrame.setCtor`), and `RETURN_VALUE`
  leaves it as the call's value after checking that `__init__` returned
  None. The answer of `ctorIsPlain` is kept on the class
  (`PyClass.ctorPlain`) and forgotten, for the subclasses too, when
  `__new__`, `__abstractmethods__`, the MRO or the metaclass changes.
  For a class with a metaclass the answer is good only while no class's
  `__call__` has been set or deleted since (`PyClass.ctorCallVer`,
  `CALL_VER`), as a metaclass or a base of one given a `__call__` would
  call the class instead. A subclass of an `abc.ABC` went from 1057 ns
  to 422 ns.
  The `__init__` found is kept on the class too (`PyClass.initVal`,
  `Interp.vmClassInit`) with the `classVer()` of its lookup, as
  `CALL_METHOD` keeps a method, and looked up again once any class
  attribute or MRO has changed (`C(1, 2)` went from 435 ns to 421 ns).
  When that `__init__` is object's and the call has no arguments, the
  instance alone takes the class's place (`Interp.vmCtorArrange`), and
  object's `__init__` is known by its builtin's id (`Interp.objInitId`,
  learnt from its name the first time), not by comparing the name each
  call: `E()` went from 116 ns to 108 ns.
- The commonest builtin functions and methods run in the loop by number,
  with their arguments read on the stack: no argument list and no search
  by name. A builtin function carries its number (`PyBuiltin.fid`, set by
  `mkBuiltin` from `fastFuncId`): `CALL` of `len`, `abs`, `repr`, `ord`,
  `chr`, `next`, `hash`, `sum`, `min` or `max` with one argument (`min` and
  `max` of a list or tuple of ints only, `intsExtremeAt`), or of
  `isinstance`, `min`, `max`, `getattr`, `hasattr` or `next` with two, goes to
  `vmBuiltinFast`. So do
  `int`, `str`, `float`, `list`, `tuple` and `type` with one argument:
  the builtin types themselves carry a number (`PyClass.fid`, set by
  `mkClass` from `fastClassId`; a subclass is another class and has
  none), and `vmConvertFast` converts only what runs no Python code (an
  int, bool, float or str to int or float, a builtin value to str, a
  list or tuple to either, the sum of ints that fits) and leaves the rest
  to the general call. `vmCallTypeFast` makes `range` of one to three
  ints, `enumerate`, `zip`, `reversed`, `bool`, `set`, `iter`, `sorted`,
  `any` and `all`, and `list()`, `tuple()`, `dict()`, `set()`, `str()`,
  `int()`, `float()`, `bool()` and `object()` with no argument, as their
  constructors would, from the arguments on the stack (each of those types
  carries a number too, matched on its kind and name). A `range(...)` that
  `GET_ITER` follows, a `for` loop's, makes no range object
  (`vmRangeLoop`): the loop's cursor takes the range's place on the stack
  as well as its own, which nothing but `FOR_ITER` reads, and `GET_ITER` is
  skipped. `range(5)` went from 263 ns to 76 ns, `bool(n)` from 167 ns to
  54 ns, a call whose body is `for i in range(k)` from 429 ns to 186 ns.
  A code object numbers its
  names once (`CodeObj.mids`, from `fastMethodId`, filled on the first
  `CALL_METHOD` that reaches `vmMethodFast`), which then serves `upper`,
  `lower`, the strips, `startswith`, `endswith`, `split`, `join`,
  `replace`, `find`, `format`, `count` and the `is*` predicates of a str
  (`vmStrFast`; `join` appends each item to the result in place, with no
  list of the parts), `append`, `pop`, `extend`, `reverse` and `sort` of a list
  (`vmListFast`), and `get`,
  `items`, `keys`, `values`, `setdefault` and `pop` of a dict
  (`vmDictFast`), and `add` and `discard` of a set (`vmSetFast`), and `send`, `close` and
  `throw` of a generator or coroutine (`vmGenFast`: `gen.send(1)` 756 ns
  to 185 ns). Each takes only the arguments it handles in a few
  lines (`s.split()` and `s.split(",")`, not `maxsplit`; `l.extend` of a
  list or a tuple; `strip()` finding ASCII whitespace at the ends by
  bytes, `stripChars`, and by characters only when an end is past ASCII:
  475 ns to 153 ns), puts the value in the place under the receiver and
  pops the receiver and the arguments, and leaves every other call, with
  the stack as it was, to `callMethod` and `typeMethod`, which find the
  method by name and take a list. It decides that before it runs
  anything that can run Python code (a key's `__hash__`, an
  `__index__`), so nothing runs twice; once it has, it finishes the
  call, errors included. Str and list subclasses, frozendicts and
  frozensets are not served.
- Any other method call on an int, float, tuple, set or frozenset
  (`x.bit_length()`, `st.update(l)`) skips making the bound method: the
  first call of a name on a type asks `getAttrOpt` whether it is one of
  the type's builtin methods, and `Interp.builtinMethodKind` keeps the
  answer (`bmKinds`, eight bits per type under the name; those types
  cannot be changed), so later calls go straight to `callBuiltinNamed`.
  Other names (`(5).real()`, a missing attribute) go the general way.
  `checkMethodArity` now knows the methods of int and float that take no
  arguments too. `x.bit_length()` went from 330 ns to 182 ns.
- A str of ASCII characters (`byteLength() == len()`) is tested byte by
  byte in the `is*` predicates (`strPredicate`), is its own bytes in
  `encode` to UTF-8, ASCII or Latin-1, and `countSub` counts a str in
  one by bytes, not by splitting it. `s.encode()` went from 1252 ns to
  208 ns, `s.count("a")` from 722 ns to 86 ns, `s.isdigit()` from 248 ns
  to 68 ns.

Each of these falls back to the general call when its conditions do not
hold, and none is taken while `sys.monitoring` or a trace function is on
(`vmInline`).

A call that leaves the loop passes "no keyword arguments" as a dict, and
which dict matters: Loup lends a callee a local or a parameter, but
copies a dict that is a field (of the interpreter or of any other
object, `let` or `var`) or a module-level value, each time it is passed
to a method it cannot see through. That copy was an allocation and a
free per builtin call. So `vmExec` takes an empty dict as a parameter
(`okw`, an Option): `vmCall` hands on its own `kwargs` when that is
empty, `vmRunBody` makes one for the module's frame, and `FOR_ITER`
gives its own to the generator it resumes (`genResumeK`). A generator
that something else resumes has none, and its calls pass
`this.noKwargs`, copied as before. The dispatch tables of the builtin
functions and methods (`dspCallGlobal`, `dspStrMethod`, `methArity` and
the like) are read with `contains_key` and an index: `get(name) ?? n`
allocates the Option it returns. `True` and `False` on the VM's own
paths are `vTrue` and `vFalse`, counted copies, not new `Value.VBool`s.

Every int is a `Value.VInt`, whose payload is a block the Loup runtime
allocates and frees (about 11 ns for the pair, measured; the ask to the
Loup project is `ak_JD1JXSVH7ADS`). These keep that, and the other
allocations a step would make, out of the common loop:

- `BINARY_OP` adds, subtracts, multiplies and divides floats, and a
  float with an int, itself (`floatArith`), as `PyRuntime.floatOp` does;
  a division by zero and the other operators go to `binop`.
- An f-string's `FORMAT_VALUE` with no spec or conversion leaves a str as
  it is and makes an int its text (`vmFormatPlain`), and `BUILD_STRING`
  joins strs where they are on the stack (`vmBuildStringFast`), two or
  three with `+` and no list (`f"{i}-{i}"` went from 312 ns to 234 ns);
  both leave anything else to `vmMisc`.
- `FOR_ITER` followed by `UNPACK_SEQUENCE 2` (`for i, x in ...`) over
  `enumerate()`, a `zip()` of two iterables or `dict.items()` pushes the
  pair's two items as the unpacking would leave them and skips it
  (`vmForPair`): no tuple is made and taken apart for each item. The
  count past `sys.maxsize`, other iterators, and tracing or monitoring
  (`vmInline`) take the general way. `UNPACK_SEQUENCE` of an exact tuple
  pushes its items without copying its list first.
- `PyRuntime.smallInts` holds the ints 0 to 1023 as values. The VM's int
  arithmetic (`FUSED_ARITH`, `BINARY_OP`'s int path), `FOR_ITER`'s items
  and `list(range(...))` (`toList` makes a range's ints itself, not
  through an iterator) take an int in that range from the table, a
  counted copy. Nothing can tell such a value from a new one: ints have
  no identity here (`is` and `id` go by the number).
- `PyRuntime.charVals` holds the one-character strs of U+0000 to U+00FF
  as values, as CPython keeps them. `chr()`, an index into a str of
  ASCII characters (the VM's `getItem`, and `getItemSlow`) and
  iteration over a str take a character in that range from it, a
  counted copy: `is` and `id` go by a str's text here, so nothing can
  tell it from a new one. `iter()` of a str of ASCII characters (its
  byte length is its length) is an `IT_STRA` iterator, which reads the
  str where it is, byte by byte, instead of a list of all its
  characters made first; `__length_hint__`, `__reduce__` and
  `__setstate__` turn it into that list (`strIterItems`) and go on as
  for any other sequence iterator. Other strs still make the list.
  `iter()` of a tuple keeps the tuple (`PyIter.itSrc`, `tupleIter`) and
  reads its items where they are, as a list's iterator keeps the list:
  handed its `items`, the iterator took a copy of the whole list, each
  item held, every time a loop over a tuple began. `__length_hint__`
  reads the tuple's length, and `__reduce__` and `__setstate__` take the
  copy first (`PyIter.ensureItems`, through `strIterItems`). A loop over
  a tuple of five went from 115 ns to 60 ns an item, `zip(l, t)` from
  97 ns to 69 ns a pair.
- A `for` loop over a range or a list keeps its position in an object,
  not in an int on the stack: `GET_ITER` pushes the iterable and a
  private `PyRange` whose `cur` field `FOR_ITER` changes in place.
  The value stack also keeps the loop that stepped last on it
  (`VmStack.forN`, `forIp`, `forCur`, and the range's stop and step or
  the list), so the loop's next step reads none of the stack; each read
  of the stack is a counted copy and its release. They hold for the
  `FOR_ITER` at that ip with the stack at that length. A `FOR_ITER` is
  reached only from its loop's `GET_ITER` or from inside the loop, and
  the frames run above it (called inline, or by another `vmExec` on the
  same stack) have their loops higher on the stack, so only a `GET_ITER`
  can bring another loop there, and it clears them; a stack going back
  to the pool lets go of its loop (`clearFor`). Only a generator's own
  frames run on its stack, so it keeps its loop between resumes. A step
  of `for i in range(1000)` went from 24 ns to 18 ns. (In `vmExec`'s own
  variables the loop cost every call a placeholder's count and release,
  and a generator, whose each resume is a call, kept nothing: resuming
  one took 4 ns more instead of 8 ns less.)
- A str of ASCII characters (as many bytes as characters) gets the
  cursor a list gets from `GET_ITER`, and `FOR_ITER` reads its next
  character by byte from the runtime's table of one-character strs
  (`charVals`), in the kept loop as kind 3 (`VmStack.forStr`). Iterating
  an 8-character str went from 777 ns to 316 ns.

An instance attribute is answered from the instance's own attributes
(`Interp.getAttrOpt`) unless its class has `__getattribute__`
(`PyClass.customGA`) or an attribute of that name that comes first
(`PyClass.shadow`: the properties, classmethod and staticmethod objects
and instances found as class attributes, which may be data descriptors).
Both are kept for the subclasses as well, when a class gets such an
attribute and when an MRO is set. `object`'s own `__getattribute__` does
not count: it used to, which sent every attribute read and method call
through the full lookup. Nor do the `__dict__` and `__weakref__`
descriptors every class gets: they marked every class as having
properties, so every read took the property check (`vmPropGetter`) and
every store a set lookup. An instance's own attributes never hold those
two names, because their stores never take the direct path
(`vmSetAttrFast` refuses `__class__`, `__dict__` and `__weakref__`).
For an instance of a class that has a property, `LOAD_ATTR` tests
`shadow` itself and calls `vmPropGetter` only for a name in it (a read
of another attribute 42 ns to 38 ns, against 31 ns with no property on
the class).

An attribute of a plain module (no `ModuleType` subclass) whose name is
no dunder is read from its namespace directly (`getAttrOpt`), unless it
is a lazy import still to resolve or the module is `builtins`; the
module type's own attributes are all dunders, and a missing name goes
the general way to `__getattr__`. `PyRuntime.typeOf` answers the
commonest builtin values from `tyFast`, filled by `setupTypes`, instead
of looking the class up by name, and `isinstance` answers an exact type
match before any `__instancecheck__`, as CPython's `PyObject_IsInstance`
does. The full lookup (`genericGetAttrOpt`) asks the
class for a property or a data descriptor first, then the instance's
`__dict__` and attributes, then the class again.

An attribute store (`STORE_ATTR`) on an instance is done in the VM
(`Interp.vmSetAttrFast`) when the class's stores go the generic way: no
`__setattr__` but object's, and not an exception or a traceback, whose
stores `genericSetAttr` treats apart (`PyRuntime.storesArePlain`, kept
in `PyClass.setPlain` and forgotten with `ctorPlain`, which a change of
`__setattr__` also forgets). A name not in `shadow`, other than
`__class__` and `__dict__`, then goes straight into the instance's
attributes, when its class gives instances a `__dict__` and it has no
`__dict__` object (`pyd`) or builtin payload (`ext`) yet. The answers
the class keeps (`setPlain`, `dictKind`) are read there before the
functions that work them out are called, and the name is compared with
`__class__`, `__dict__` and `__weakref__` only when it starts with `__`:
each call and compare cost more than the store (`o.a = v` went from
64 ns to 58 ns). A `__slots__`
member is read and written the same way, in the instance's attributes,
when the class attribute of the name is the member of a slot of that
name that applies to the class (`PyRuntime.slotMemberFor`, from
`slotKeys` and `descrOwners`): `LOAD_ATTR` answers it as an instance
attribute (`vmPropGetter`). The answer is kept per class and name
(`PyClass.slotYes`, `slotNo`) until any class attribute or MRO changes
(`CLASS_VER` in `values.loup`). A member stored under another name or on
an unrelated class still goes through its descriptor. Through
`setAttr`'s lookups a store took 140 ns, a slot read or store through
the member's builtin about 600 ns.

`PyClass.shadow` names the attributes that can come before an
instance's own: a property, a classmethod or staticmethod, an instance that
may be a descriptor (`shadowOwn` for the class's own). Reads and stores of
those names take the full lookup. A name leaves `shadowOwn` when its
attribute is deleted or replaced by a value that is none of those, and
leaves `shadow`, here and in the subclasses, when no class of the MRO
still has it (`unmarkProp`). Before, a name never left, so every
dataclass field with a `default_factory` (a `Field` object in the class
body, which the decorator deletes) was read the full way: 246 ns, now
43 ns.

`setattr(o, name, v)` and `object.__setattr__(o, name, v)` reach the same
store (`vmSetattrCall`): both have numbers (`FN_SETATTR`,
`FN_OBJSETATTR`), so the VM calls them with their arguments on its stack.
For the second a class's own `__setattr__` does not matter, which
`vmSetAttrFast` is told by `viaObject`. What it refuses is called as any
builtin. A frozen dataclass of two fields went from 1611 ns to 691 ns.

`LOAD_ATTR` on a class made by a `class` statement whose metaclass is
`type` (`PyClass.meta` None) answers a name not starting with `__` from
the class's MRO when the attribute there is no descriptor: a number,
str, bytes, container, function or class, which `type.__getattribute__`
gives as it is (`Interp.vmClassAttrFast`). `type`'s own data descriptors
all have dunder names, so none can come first. Anything else, and any
other metaclass, goes to `getAttr`.

`LOAD_ATTR` of a class keeps what it found for the class and
`classVer()` in the code object (`vmClassAttrCached`: `CodeObj.caVal`,
`caCls`, `caVer`); a class with a metaclass is read the same way unless
the metaclass has `__getattribute__`, ever (`customGA`), or the name
(`metaLookup`), and an instance value of class statements' classes
without `__get__` counts as plain (`plainClassValue`). `setMeta` and
`PyInstance.setCls` move the version too. `Color.RED` went from 215 ns
to 43 ns, a metaclass's class's attribute from 158 ns to 44 ns.

`LOAD_GLOBAL` keeps the builtins it reads (`CodeObj.gcVal`, by name
index): finding `len` hashes the name three times, once in the globals
and twice in the builtins. A cached builtin is good while its stamps are
current: `Scope.ver`, which a store of a new name in those globals
replaces (the name could now be a global; stamps come from one counter,
so a stamp also tells which globals the code ran with), and
`PyRuntime.builtinsVer`, which counts the changes of the builtins. A
store to a global that exists changes neither, so a loop at module level
does not drop the cache.

A function's code keeps the globals it reads in the same lists, with the
two stamps of the globals' values in place of those (`Scope.sver`): a
count of the stores and deletes of names in those globals, and a key
below 0 that is that scope's alone, made from the same counter (and in
`gcB`, which is how a kept global is told from a kept builtin). The
count is the scope's own, so a store of a global, which `setVar` and
`setVarRaw` count, touches nothing shared; a shared counter made a loop
at module level about 4% slower. Every change of a scope's names goes
through `setVar`, `delVar` and their raw forms, which the scope's dict
(`globals()`, a module's `__dict__`) calls for its own stores and
deletes. The code of a module or a class body keeps none, since its own
stores would keep dropping them. Reading a global in a function, and
dropping it, went from 22 ns to 20 ns, and `fib(20)`, which reads `fib` twice a call, from
2.41 ms to 2.31 ms.

Opcode names follow CPython where one exists, and the header of
`compiler.loup` lists where the encoding differs. `LOUP_PYTHON_VM=0` turns
the VM off for everything except generator and coroutine bodies, which the
tree walker cannot pause.

## Generators

A generator is a paused bytecode frame, as in CPython. A generator
function compiles like any other function, with the same instructions and
fast locals, plus `YIELD_VALUE` and `YIELD_FROM`. Calling one binds the
arguments into the slots of a new `VmFrame` and returns a `PyGen`
(`Interp.vmMakeGen`; `CALL` of a simple function given all its
parameters copies them from its own stack, with no argument list or
keyword dict, `vmMakeGenAt`) that holds:

- the frame (code, instruction index, globals, the function);
- a `VmStack` of its own: the fast locals and the value stack, and the
  exceptions its except and finally blocks are handling. Stacks are
  recycled through `Interp.vmStackPool` when a generator finishes or is
  closed (`genDrop`);
- the line, and the `handling` entries saved at a pause (`SavedHandling`),
  which `sys.exception()` reads while it runs;
- the return value.

`genResume` (`next`, `send`, `throw`) runs the frame with `vmExec`, the
same loop that runs functions, on the generator's stack in place, until a
yield, a return or an uncaught exception. A plain function called from the
generator runs inline in that loop on the same stack (the frames above the
generator's are `VmStack.frames`), and a `for` loop over a generator
resumes it directly. (Running the generator's frame in the loop's own
`vmExec`, switching the value stack and the registers at each resume and
pause as CPython's `FOR_ITER_GEN` does, was built and measured: keeping
and restoring a dozen registers costs as much reference counting as
the `vmExec` call it saves, 104 ns an item before and 110 ns after.) A
generator expression is a generator function the
compiler makes (`genExpFuncDef`), with its first iterator evaluated in the
enclosing scope and passed as its argument, so the rest is evaluated
lazily.

Every construct compiles in a generator as it does in a function:

- **try/except/finally:** an exception table maps each instruction to its
  handler, stack depth and exception depth (CPython 3.11+'s zero-cost
  scheme). Except clauses push and pop the `handling` stack that
  `sys.exception()` and bare `raise` read.
- **Leaving a block:** `break`, `continue` and `return` run each enclosing
  block's cleanup inline (popping iterators, calling `__exit__`, running
  finally bodies), as CPython's compiler does with its fblock stack.
- **yield from:** `YIELD_FROM` forwards `send` and `throw` to the
  iterator it delegates to (`Interp.subSend`, `subThrow`) and pauses on
  each value it yields; the result is the iterator's `StopIteration.value`.
- **close():** throws `GeneratorExit` at the paused yield, so finally
  blocks and `__exit__` run; a return on GeneratorExit gives close() its
  value.
- **PEP 479:** a `StopIteration` that escapes the frame becomes
  `RuntimeError`.
- A `yield` or `await` can stand anywhere CPython allows it, operands
  computed before it waiting on the value stack: in a chained comparison,
  a `match` subject or guard, a `del` target, the decorators, defaults
  and bases of a nested definition, a `try`/`except*`.

`gi_frame` (`Interp.genFrameObj`) makes the generator's frame object
once (`PyGen.genFrameObject`); it reads the frame's fast locals in the
generator's value stack, paused or running, and keeps a copy of them when
the generator finishes (`genFrameDetach`). Loup's own `gen func` is not
used: `yield` has no native lowering, and the toolchains resume gen funcs
differently ([loup-notes.md](loup-notes.md) #15 and #16).

## Code objects

A function's `__code__` is made on first access (`Interp.funcCodeOf`)
and cached per definition (`FuncDef.codeIdx`), so every function one `def`
makes shares it. It is an instance of the `code` class, like `compile()`'s
result, with the `co_*` attributes set and a `PyFuncCode` (the `FuncDef`)
in its `ext` slot. `co_cellvars` and `co_freevars` come from
`parser.scopeVarsOf`, a walk of the body (CPython's symbol table rules:
list, set and dict comprehensions inlined; generator expressions, lambdas,
nested functions and class bodies separate). The enclosing functions are
found through the closure's chain of scopes, so parsing pays nothing for
it. `replace()` copies the instance. Assigning `__code__` accepts a code
object of the same `FuncDef` and keeps it in `PyFunction.codeOverride`; its
`CO_ITERABLE_COROUTINE` bit sets `PyFunction.iterCoro`, which
`vmMakeGen` passes to the generator (`types.coroutine`).

## Monitoring

`sys.monitoring` (PEP 669) is lib/_monitoring.py over the native module
`_loupmon` (`Interp.monFunc`), which keeps the tools' events and callbacks.
`Interp.monOn` is the union of every tool's events; when it is 0 nothing
below runs, and vmExec pays only `monOn` checks outside its hot path (a
call or return runs inline in vmExec only while it is 0, `Interp.vmInline`).

- **Calls and frames.** The VM's call instructions call `monCallRest` and
  the like instead of `callValue` (CALL, then C_RETURN or C_RAISE for
  anything but a Python function); vmExec's entry calls `monEntry`
  (PY_START, PY_RESUME, PY_THROW). The YIELD hooks fire PY_YIELD and
  STOP_ITERATION, and the exception path `monRaise`, `monHandled` and
  `monUnwind` (RAISE, RERAISE, EXCEPTION_HANDLED, PY_UNWIND).
- **Instrumented instructions.** For LINE, INSTRUCTION, JUMP, BRANCH and
  PY_RETURN, `monSync` writes `OPC_MON` over the opcodes that fire (which
  `monitor.loup`'s `monWhyOf` picks: line starts, jumps and their
  destinations, returns), keeping the originals in `CodeObj.monOrig`.
  vmExec hands `OPC_MON` to `vmMisc`, whose `monStep` fires the events,
  puts the original opcode back for one execution and returns to it;
  `monRearm` writes `OPC_MON` again at the next jump back, call return or
  frame entry. A code object is re-instrumented when the events change
  (`monVer`), and the running frames at once (`monSyncRunning`).
  `code.opAt` reads an opcode through the instrumentation.
- **The tree walker** fires the same events from `execStmt`, the
  compound statements (`monTwIf`, `monTwFor`, `monTwTry`, ...),
  `evalCall` and `callFunction`, at offset 0; a module body it runs is a
  frame of the module's code (`twModuleBody`).
- **Callbacks** run through `monFire`, the higher tool first, with
  `monBusy` set so that they fire no events. `DISABLE` turns one location
  off (`CodeObj.monOff`) until `restart_events()`.
- **Stand-ins for C modules.** `_loupmon.hide(__file__)` makes a library
  module's functions report as C functions (CALL and C_RETURN, nothing
  inside): `_monitoring`, `_lsprof` (cProfile's profiler, over tool 2),
  `faulthandler` and `_tracemalloc` use it. `_loupmon.thread_frames()`
  gives faulthandler every thread's frames. The modules standing in for
  C modules (`_io`, `posix`, ...) report as C functions too, but Python
  code they call back fires its events (`monInitTables`).
- **`sys.settrace` and `sys.setprofile`** are tools 7 and 6, as in
  CPython: `legacySync` turns their events on while some thread has such
  a function (INSTRUCTION too once a frame sets `f_trace_opcodes`), and
  `legacyEvent` turns each event into the trace or profile function's
  call ('call' at PY_START and PY_RESUME, 'exception' at RAISE and
  STOP_ITERATION, 'c_call' at CALL of anything but a Python function,
  ...), with tracing off while it runs. A frame's `f_lineno` set in a
  'line' event or a LINE, JUMP or BRANCH callback (`frameJump`,
  `tracing.jumpPlan`) is applied by `monStep` after the callbacks
  (`monJumpApply` pops the stack entries the jump leaves). The place
  `PUSH_NULL` keeps under a method call's receiver is an entry of its
  own kind (`SK_NULL`, CPython's Null; the compiler records its depth
  in `Compiler.nullPos` while it records the stacks): a jump may pop it,
  and any entry can stand for it, but it stands for no other entry, so
  a jump from a call's arguments into an expression is refused.

## Coroutines and async generators

**Coroutines.** A coroutine is a `PyGen` of kind `GK_CORO` running its
function's code, and an async generator is kind `GK_AGEN`. `vmMakeGen`
picks the kind from `FuncDef.isAsync` and `isGen`.
`await x` compiles to `GET_AWAITABLE` (CPython's `_PyCoro_GetAwaitableIter`,
with its errors) followed by the `YIELD_FROM` used by `yield from`. So an
await pauses the whole chain of coroutines and passes the innermost
yielded value up to whatever calls `send`.

**async for and async with.**
- `async for` is `GET_AITER`, then each step is `GET_ANEXT` with an await,
  under an exception-table handler (`END_ASYNC_FOR`) that ends the loop on
  StopAsyncIteration.
- `async with` is `ASYNC_WITH_ENTER` and an await of `__aenter__()`. Its
  handler (`ASYNC_WITH_EXC`, an await, `ASYNC_WITH_EXC_END`) awaits
  `__aexit__(type, exc, None)` and suppresses the exception when the
  result is true.
- `break`, `continue` and `return` await `__aexit__(None, None, None)` on
  the way out (block kind `FB_ASYNC_WITH`).

**Step objects.** An async generator is driven through step objects. Each
is also a `PyGen`, with kind `GK_ASEND` or `GK_ATHROW` and no frame of its
own (`Interp.stepResume`):
- `__anext__()` and `asend(v)` return an `async_generator_asend`;
- `athrow()` and `aclose()` return an `async_generator_athrow`.

A step resumes its async generator and tells the generator's own `yield`
from an await inside it by the `GF_LAST_YIELDED` bit of `PyGen.genFlags`:
- a `yield` completes the step with `StopIteration(value)`;
- an await's value passes up to the event loop;
- the generator's end raises StopAsyncIteration.

`coro.__await__()` (`coroutine_wrapper`) and `anext(it, default)`
(`anext_awaitable`) are step kinds too. All these objects work with the
existing `send`, `throw`, `close` and iteration paths.

**Asynchronous comprehensions.** A list, set or dict comprehension with
`await` or `async for` is inlined in the coroutine like any other
(PEP 709): an `async for` level is `GET_AITER`, then `GET_ANEXT` with an
await under a handler that ends the level on StopAsyncIteration. An
asynchronous generator expression is an async generator frame.

**Syntax checks.** `parser.AsyncChecker` runs after parsing and applies
CPython's placement rules with its messages. It is a separate pass because
a comprehension is recognised only after its first expression has been
parsed.

## Modules

`importModule(name)` returns `sys.modules[name]` if present. Otherwise
`loadModule` finds it as CPython's `PathFinder` does:

1. a **native module** written in Loup (`Builtins.nativeModule`): first a
   Loup extension module listed in `src/ext/extensions.txt` (see "Loup
   extension modules" below), then `builtins` (the builtins namespace,
   which `getAttrOpt` and `setAttr` keep in step with `builtinsDict`),
   `math` (and `math.integer`, also importable as `_math_integer`), `sys`,
   `time`, and the private helpers `_os`, `_io`,
   `_regex` and `_loup` (`sys.builtin_module_names` also names `posix`,
   which is `lib/posix.py` over `_os`, because CPython's `os` looks for it
   there);
2. otherwise each entry of the **search path**, in order: `sys.path` for a
   top-level module (`sysPathEntries`; before `sys` is first imported, its
   starting value, `Builtins.defaultSysPath`), the package's `__path__`
   for a submodule. An entry is a directory holding `name.py`, or
   `name/__init__.py` (a package). A directory `name` with neither is
   kept as a portion of a namespace package (PEP 420), made only if no
   later entry has a module (`namespacePackage`).

The **embedded library** stands at the library directory's entry of
`sys.path` (`Builtins.stdlibPath`, normally the last one; or after the
last entry when it is missing). There `embeddedModule` runs
`libSource(name)` from `src/pylib.loup`, which holds the text of
`lib/name.py` or `lib/name/__init__.py`, with `__file__` reported as
`<lib>/...`. An embedded package's `__path__` is `<lib>/pkg`: for that
entry the embedded submodule comes first, then CPython's files in
`<library dir>/pkg`. So the script's directory and `$PYTHONPATH` shadow
loup-python's own modules, and those shadow CPython's files.

`stdlibPath` is `<prefix>/lib/loup-python3.15`, where
`tools/install_stdlib.py` copies CPython's library. The prefix is
`$PYTHONHOME`, else the directory above the executable's; a development
build (`build/loup-python`) uses `build/lib/loup-python3.15` when only that
one holds the library (its landmark is `os.py`, as for CPython). `loup run`
has no executable path, so there the library needs `$PYTHONHOME`, which
`bin/loup-python` sets to `build/` when the build tree has the library.

`execModuleSource` parses the source and runs it in a fresh module scope. It
sets `__name__`, `__doc__`, `__package__`, `__path__`, `__file__` and
`__builtins__`, and registers the module before running it so circular
imports work, and removes it again if its code raises, so a later import
runs it afresh. Module-level `__getattr__` (PEP 562) is honored by
attribute access and `from m import x`.

**importlib's machinery.** `lib/_frozen_importlib.py` and
`lib/_frozen_importlib_external.py` are CPython's `_bootstrap` and
`_bootstrap_external`, adapted. `Interp.installMachinery` imports them the
first time a program uses the import system's Python side: reading
`sys.meta_path`, `sys.path_hooks` or `sys.path_importer_cache` (sys's
module `__getattr__`), a module's `__spec__` or `__loader__`
(`moduleSpecAttr`), `import importlib`, a namespace package, a zip entry
on `sys.path`. It records what `_install` put in those three
(`defaultFinders`, `defaultHooks`, `defaultCacheClasses`) and puts
`zipimporter` first in `sys.path_hooks`. While they hold only that,
`importModule` keeps the native search above (`importHooksChanged`); once
a program adds a finder or hook, or a cache entry of another class,
`loadModule` hands the import to `_frozen_importlib._find_and_load_hooked`
(`importHooked`). `_find_and_load` in turn calls the native import
(`_loup.import_module`), and what the machinery itself runs on
(`_thread`, `_weakref`, `warnings`, `_io`, `marshal`) is imported with
`_loup.import_bootstrap`, which ignores the hooks. Natively loaded modules
get their `__spec__` and `__loader__` from `_loup_fix_module` when first
read, or when their dict is shown once the machinery is installed
(`specForDict`). A replaced `builtins.__import__` is called by the import
statement (`replacedImport`, `execImportHooked`).

**Lazy imports (PEP 810).** The parser turns `lazy import ...` and
`lazy from ... import ...` into `Stmt.LazyImport`, wrapping the ordinary
import statement. It rejects the forms CPython rejects, tracking whether
it is inside a function, a class or a `try`. Running the statement
(`Interp.bindLazyImport`) binds each name to a `lazy_import` instance, which
carries a `PyLazyImport` (values.loup) in its `ext` slot. The import runs
on the first read that CPython resolves:
- a name read at module level or in a class body (`Interp.lookup`);
- a global read (`lookupGlobal`, and the VM's `LOAD_GLOBAL`);
- a module attribute access (`PyRuntime.getAttrOpt`).

`reifyLazy` runs and caches the import. `resolveLazyName` then rebinds the
name that was read. A function local holding a placeholder stays
unresolved, as in CPython. `PyRuntime.lazyModules` plays the part of
`sys.lazy_modules`: a missing package attribute that names a pending
`lazy import a.b` loads `a.b`.

**Syntax the parser rewrites.** Some newer syntax is turned into ordinary
code at parse time, calling hooks in library modules through names that
start with `.`. No Python code can spell such a name, so user code cannot
shadow it. A global lookup that misses them all (`lookupGlobal`, the VM's
`LOAD_GLOBAL`) ends in `Interp.intrinsicGlobal`, which resolves `.typing`
to `_typing` and `.templatelib` to `_templatelib`:
- **Type parameters (PEP 695).** `def f[T](...)`, `class C[T]` and
  `type X[T] = v` become an immediately called lambda, the annotation scope
  `<generic parameters of f>` (`FuncDef.annScope`: `qualPrefix` skips it,
  so names keep CPython's qualified names). The lambda makes each parameter
  with `.typing._make_type_param` (bounds, constraints and defaults as
  lambdas, evaluated on first use), then makes the function from an
  `Expr.Lambda` holding the real `FuncDef`, which binds no name, or the
  class with `Generic[T]` appended to its bases. A generic def's defaults
  are evaluated outside the scope and passed in as `.default0`, ...; a
  generic class's statement binds its name with `global` or `nonlocal`
  from inside the scope, where CPython binds it. `type X = v` becomes
  `.typing._make_alias("X", qualname, params, lambda: v)`.
- **Template strings (PEP 750).** `t"..."` becomes
  `.templatelib._make(strings, values, expressions, conversions, specs)`;
  `parseFStringText` gives each field's source text.

The lexer scans f-string and t-string bodies with `stringBodyEnd` and
`fieldEnd` (lexer.loup), which descend into replacement fields, so a field
can hold strings that reuse the outer quote (PEP 701). `parseFString`'s
`scanFieldExpr` skips nested strings with the same scanner.

**Files.** `open()` is `_io.open` from `lib/_io.py` (CPython's `_pyio`,
adapted), under CPython's own `io.py`; the builtin `open` imports `_io` on
first use (`Builtins.bOpen`), and `_io` then makes its `open` the builtin.
`FileIO` calls `posix`'s descriptor functions. Only the standard streams
are native: `mkFile` objects of class `TextIOWrapper`, which `print()`,
`input()` and `fileMethod` serve without Python code. `print()` writes to
`sys.stdout` as the program left it (`Builtins.stdoutTarget`).

Library modules are Python, so most of the standard library can be ported
from CPython almost as is. Write the speed-critical cores natively instead,
as private modules (`_regex`, or Loup extension modules such as `_random`),
and keep the public API in Python.
`re` is the model: `lib/re/__init__.py` holds `Pattern`, `Match` and the
module functions, and `_regex.compile/exec/scan/subst` do the matching.

## Processes and sockets

The C modules for processes and networking are Python files in `lib/`
over a few dozen `_os` natives (`Builtins.osSystemFunc` and `socketFunc`,
over `PosixNative`): the natives make the system calls and pack or unpack
C structures as bytes, and the Python side (`posix.py`, `select.py`,
`fcntl.py`, `resource.py`, `_socket.py`, `_posixsubprocess.py`) does
CPython's argument checks, messages, timeouts and EINTR retries. CPython's
`subprocess.py`, `selectors.py`, `socket.py` and `asyncio` run unmodified
over them.

`_os.fork_exec` (`Builtins.forkExec`) starts a program the way
`_posixsubprocess.c` does, with one difference in how a failure is
reported. Before the fork, the parent copies everything the child needs
(argv, envp, the paths to try, the cwd, the groups) into C memory
(`PosixNative.charArray`), so that the child only makes system calls: it
must not read memory through the scratch file it shares with the parent
(loup-notes.md #26). The child runs `childSetup` (the descriptor
juggling, cwd, umask, session, process group, ids), calls `preexec_fn`
after giving itself its own scratch file, then `childExec` (closing the
parent's other descriptors and trying each executable). Each failed step
writes a 5-byte record, a stage code and errno's bytes, to a
close-on-exec report pipe; the parent reads it until the exec closes it
or the child exits, and `lib/_posixsubprocess.py` turns the records into
the `OSError:<hex errno>:noexec` report that `subprocess.py` reads from
its error pipe.

Darwin has no pidfd, so `posix.pidfd_open` is a kqueue watching the
process's exit: asyncio then picks its pidfd child watcher, which needs no
thread.

## Syntax trees

loup-python runs on its own tree (`ast.loup`), so the `ast` module has a
parser of its own:

- `ast.parse` and `compile(..., PyCF_ONLY_AST)` go to `astCompile`
  (`astcompile.loup`), which runs `AstParser` (`astparse.loup`) on the
  lexer's tokens. It follows CPython's grammar rule by rule and builds the
  `_ast` instances directly, with positions as UTF-8 byte offsets, the
  optimizer's work for `PyCF_OPTIMIZED_AST` (constant `__debug__`,
  dropped docstrings at level 2, `'%s' % (a,)` as an f-string), type
  comments and `feature_version`. Source is read with universal newlines.
  Its errors are CPython's: the invalid_* rules, the tokenizer's checks
  (numbers, brackets, indentation, f-strings) and which error wins when
  there are several.
- When loup's own parser rejects source (`compile`, `exec`, `eval`,
  import), `sourceSyntaxError` asks `AstParser` for CPython's SyntaxError,
  and otherwise (an error CPython's compiler reports) places loup's message
  on the node it is about (`errorNode`). loup's parser need only reject
  what CPython rejects; the message comes from `AstParser`.
- After parsing, `SymCheck` (`symcheck.loup`) raises the symbol table's
  errors as symtable.c does (at once, in source order) and keeps the first
  of the compiler's own (starred targets, `yield` outside a function,
  patterns) to raise after it, so that the error reported is CPython's
  when a source has several. `SynWarnings` (`synwarn.loup`) then collects
  the compiler's SyntaxWarnings.
- `compile(tree, ...)` calls `lib/_astcompile.py`'s `compile_tree`. It
  converts and checks the tree as CPython's obj2ast and `_PyAST_Validate`
  do, and writes it out as tokens; `parseTokens` (`parser.loup`) parses
  them into a module, kept in the code object's `PyAstCode`, and checks
  and warns about it as for source.

`tools/ast_diff.py` compares `ast.dump(..., include_attributes=True)` with
CPython's for every library file.

## Threads

Python threads are OS threads under a global interpreter lock, as in
CPython's default build. `gil.loup` holds the GIL, a libdispatch semaphore
with one permit: one thread at a time runs interpreter code, which is all
code that touches loup-python's heap (Values, the interpreter object, the
scratch file of `PosixNative`). A thread waiting for the GIL wakes every
switch interval (`sys.setswitchinterval`, 5 ms) and sets a drop request;
the running thread sees it at its next check point
(`Builtins.signalCheckpoint`, every 4096 backward jumps, calls or
tree-walker blocks, where signals are looked at too) and lets the GIL go,
and the semaphore hands it to the waiter. Blocking C calls (sleeps, reads
and writes, `select`/`poll`/`kevent`, socket calls, `waitpid` and the other
waits, `getaddrinfo`, `flock`, stdin) run between `gilRelease()` and
`gilReacquire()`. Only the C call itself: the memory it reads or writes is
a buffer of its own while threads run (`PosixNative.callBuf`), filled and
read through the scratch file with the GIL held. Until a second thread
starts, the GIL does not exist and these calls cost nothing.

The interpreter object holds the running thread's state in its fields
(the frame stack, the exceptions being handled and their tracebacks, the
trace and profile functions, the native recursion depth, the `repr`
recursion set, the regex subject, `_contextvars`' current context, ...).
Each thread has a `PyThreadState` (`pythread.loup`), and gil.loup knows
which thread's state the fields hold. A thread that takes the GIL while
they hold another's calls `Interp.switchTo` (gil.loup reaches the
interpreter through the `GilClient` interface), which saves them into the
other thread's record and loads its own (`threadSave`, `threadLoad`). A
thread that takes the GIL back after a blocking call, with no other
thread having run, finds its own state there, so a single-threaded
program never switches.

A thread is made with `pthread_create()` (a 16 MiB stack, as CPython's on
macOS, or `threading.stack_size()`), detached; it runs gil.loup's
`gilThreadMain`, whose address `addressOf()` gives, which takes the GIL
and calls the Python bootstrap (`threadRun`). When the bootstrap returns,
the thread marks its `_ThreadHandle` done and releases the handle's lock,
which wakes the threads joining it. Loup's own `Thread.spawn` is not used
for Python threads, nor anywhere: its threads have the platform's 512 KiB
stack, too small for the interpreter, and a reachable `Thread.spawn` makes
every reference count update atomic. Only the GIL's holder runs Loup code
that allocates or counts (loup-notes.md #32).

Locks (`lib/_thread.py`'s `lock` and `RLock`, `PyLock` in their extension
slot) are records under the GIL: a thread that finds one held queues its
number in the lock's waiters and waits, without the GIL, on its own
semaphore; a release wakes the first waiter, which takes the lock unless
another thread came first, or is handed it when it has waited 1 ms. The
main thread waits in 20 ms slices to run signal handlers and the signals
`_thread.interrupt_main()` leaves (`pendingSignals`), which only the main
thread runs. `_thread._local` keeps one dict per thread in its
`PyLocalData` and puts the running thread's into the instance (its `pyd`)
on each attribute access. A module still being imported by one thread
(`moduleIniting`) makes another thread that imports it wait.

At exit, `Interp.runMain` calls `threading._shutdown()` (joining the
threads that are not daemons), then the `atexit` functions; from then on a
daemon thread that takes the GIL stops, and the process ends with
`_exit()` while one is left. In a forked child (`os.fork()`, and
`subprocess`'s `preexec_fn`), `afterForkChild` keeps only the calling
thread, as the main thread, with a new GIL and semaphore, and marks the
other threads' handles done.

Under `loup run`, which cannot call the C library, the GIL never starts:
starting a thread raises `RuntimeError`.

## The module cache

`Interp.parseCached` gives an imported module's syntax tree and code,
read from its cache file when that one is current, else parsed and
compiled, with the file then written, as CPython does with `.pyc` files.
The main script is not cached. `Interp.moduleCode` hands the code read or
compiled there to the module's execution.
- **Where.** A source file's cache is `<dir>/__pycache__/<name>.loup-python-315.lpc`,
  or `<sys.pycache_prefix><dir>/<name>.loup-python-315.lpc`. An embedded
  module's is `<library dir>/__pycache__/<module>.embedded.loup-python-315.lpc`
  (none when the library directory is missing). Nothing is written when
  `sys.dont_write_bytecode` is true. Writes go through a temporary file and
  a rename, and their failures are ignored.
- **Key.** The file starts with a key that must match: `CODEC_VERSION`
  (a fingerprint of `src/ast.loup`), the executable's size and
  modification time (any rebuild changes them), and the source file's
  size and modification time (`embedded` for embedded modules). Under
  `loup run` there is no executable to stat, so there is no cache.
- **Format.** `src/astcodec.loup`, generated from `src/ast.loup` by
  `tools/gen_astcodec.py`: the magic `LPYC` and a format byte, the key, a
  string table, then the statements, each variant as its index and its
  fields in declaration order (varints, string-table indexes, list
  lengths, option flags). `FuncDef`'s and `ClassDef`'s fields are listed in
  the tool, which fails when a new field is not. `AstReader` checks every
  read against the end of the data, so a damaged file decodes as `None`
  and the module is parsed instead.
- **Code.** After the statements comes the module's code object tree
  (`src/codecache.loup`), written with the same writer and string table:
  each `CodeObj`'s instructions, names, slots, constants (tagged: None,
  bools, ints, floats, complex, str, bytes, Ellipsis, tuples), and its
  line and exception tables run-length encoded. A code object refers to
  the `FuncDef` and `ClassDef` it belongs to by `cacheIdx`, the node's
  number in the order the codec writes and reads them; a node the tree
  does not hold (a generator expression's function) is written whole.
  With `LOUP_PYTHON_VM=0` the file holds the tree alone.
- **Functions decoded when needed.** With the VM on, the reader leaves
  two parts of a function undecoded, each written with its length in
  bytes first:
  - the body of a function with no `def`, `class` or `lambda` in it
    (`AstWriter.bodyMode`, which also writes the docstring): the
    `FuncDef` keeps the reader (`bodySrc`, a `BodySource`) and the
    position, `docString()` answers from the docstring written beside
    it, and `ensureBody()` decodes the body (`AstReader.bodyAt`).
    Everything that reads `FuncDef.body` calls `ensureBody` first: the
    tree walker (`callFunction`, `monTwFrame`), `parser.scopeVarsOf`
    (which `__code__` reaches), the compiler, `codeinfo`, `unparse`,
    `synwarn` and `symcheck`. A body that cannot be read becomes
    `raise SystemError(...)`;
  - the code object of a function that makes no function or class
    (`codecache.writeCode`, `AstWriter.lengthFirst`): `readSubcodes`
    puts a placeholder `CodeObj` in its place (`lazySrc`, `lazyAt`),
    `MAKE_FUNCTION` hands that to the `FuncDef` (`codeSrc`, `codeAt`)
    and leaves `vmIdx` at 0, and `vmPrepare`, which every call path
    reaches for a function with `vmIdx` 0, decodes it first
    (`vmLazyCode`, `readCodeAt`). If the code cannot be read, the body
    is compiled instead.

  A `ClassDef`'s `staticAttrs` are written too, so a class's
  `__static_attributes__` needs no method bodies. The reader stays
  alive while a function of its module is undecoded; its node tables
  are dropped after the module's decode (`releaseNodes`).
- **Cost.** Decoding the tree takes about a seventh of the time parsing
  does, and reading the code saves compiling it. A warm
  `import typing, dataclasses, enum, collections` takes 31 ms (40 ms
  before functions were decoded when needed): 3.1 ms reading the 25
  files, 3.3 ms decoding their trees and 2.6 ms their code, and most of
  the rest running the module bodies. A cold import compiles every function of
  the module at once. The reader
  takes the file's bytes as `readBytes` gives them (one made from a local
  would copy them), and `readCode` reads each list inside `CodeObj`'s
  constructor, where it is moved, not copied. A module's source is kept
  whole for its tracebacks' lines and split into lines only when one is
  needed (`keepSource`, `splitSource`).

Run `python3 tools/gen_astcodec.py` after any change to `src/ast.loup`.

## Loup extension modules

Python code can import modules written in Loup
([specs/loup-extensions.md](../specs/loup-extensions.md)).

- **Defining a module.** An extension module's `register(m: ExtModule)`
  fills in functions, constants and types as closures (`extapi.loup`).
- **Building the Python module.** On first import, `Builtins.extModule`
  turns that into a `PyModule`:
  - each function becomes a builtin with owner kind `OK_EXT`, keyed by its
    qualified name in `extFuncs`;
  - each type becomes an ordinary `PyClass` (`extClass`), with
    `__init__`, its methods and the getters and setters of its attributes
    as `OK_EXT` builtins. The getters and setters sit inside `property`
    wrappers, so binding and descriptor lookup are the usual ones.
- **Calling.** `callBuiltinNamed` sends `OK_EXT` calls to `callExt`
  first. It finds the function in `extFuncs` with one lookup, checks the
  receiver of a method, binds the arguments (`ExtCall.bind`, with
  CPython's messages), runs the closure, and turns a Loup exception
  escaping it into the matching Python exception (`runExt`).
- **What a call allocates.** Every extension call makes an `ExtCall`, so
  it makes little else: its constructor takes the parameter spec and the
  positional arguments, which become the start of `vals` (one copy);
  `bind` adds the defaults and keyword arguments after them, and the
  extra positional arguments (`*args`) after the named parameters. Which
  parameters the caller passed are bits of `givenMask` (an `ExtParams`
  takes at most 62 parameters), and Argument Clinic's required flags are
  made once, in `ExtParams.required`. `enc('text')` of `_json` went from
  770 ns to 440 ns, `binascii.crc32(b)` from 900 ns to 560 ns. The
  arguments are still copied once: a list given to a constructor is, even
  one a call returns, so making the `ExtCall` from the VM's stack saved
  nothing.
- **The Loup object.** An instance's Loup object is in `PyInstance.ext`
  (an `ExtBox` holding an `ExtObject`, values.loup).
- **Plain Loup modules.** They are bound by glue that
  `tools/gen_loup_bindings.py` generates. It converts arguments and
  results by declared type, and wraps each bound class in a holder that
  implements `ExtObject`.

## The regex engine

`lib/_sre.py` is loup-python's `_sre`. It holds `re.Pattern` and
`re.Match` over the native `_regex` handle, and CPython's `_sre` entry
points (`compile`, the constants, the case helpers), so both loup-python's
`re` and CPython's run on it. `_sre.compile` compiles the pattern text and
ignores the SRE code CPython's `re._compiler` made.

`src/regex.loup` implements Python's `re` syntax as a backtracking VM:

1. `RxParser` turns the pattern into an `RxNode` tree. It produces CPython's
   error messages and positions.
2. `RxCompiler` emits instructions (`CHAR`, `CLASS`, `SPLIT`, `JMP`, `SAVE`,
   `ASSERT`, `BACKREF`, `LOOK`, …).
3. `RxVM` runs them with an explicit backtrack stack.

Some details:

- Lookarounds and atomic groups run as sub-matches (`LOOK`); possessive
  quantifiers compile to atomic groups.
- Repetitions of a body that can match empty use `SETMARK`/`CHECKMARK` to
  stop empty iterations the way CPython does: `*`, `+` and `{n,}` loops,
  and each optional iteration of a bounded `{m,n}`, where an empty one
  ends a greedy repeat with its captures and fails a lazy one
  (`(?i:[ab]*\s??){,2}`, the fuzzer's seed 13 at depth 3).
- A repeat of one character, class or `.` is one instruction, as in
  CPython's `REPEAT_ONE` and `MIN_REPEAT_ONE`: `OPC_REPONE` takes as many
  as it can and its backtrack entry gives one back at a time;
  `OPC_REPONEL` takes the least count and its entry takes one more at a
  time. Each is one three-int entry on the backtrack stack (a negative
  kind) in place of a `SPLIT` per character.
- A literal prefix or first-character set lets `search` skip impossible
  start positions.
- `RxSubject` caches the subject's code points between calls.
- `RxVM.exec` runs once per match and clears the spans and marks of the
  last one in place (`reset`). `re.sub` with a template reads each match's
  spans from `RxVM.caps` while it scans (`Builtins.regexSubst`), and the
  spans `finditer`, `findall` and a single match get are a tuple built in
  place (`regexSpans`), ints below 1024 from the small-int table.
- Each compiled program keeps its `RxVM` (`Builtins.rxVms`), which every
  call of it uses with the running thread's subject (`useSubject`): no
  new VM and lists per match. Every int argument is read before the
  subject is loaded, since an `__index__` is Python code that may match
  too, and `_regex.*` is the first name `moduleFunc` tests. A call of
  `_regex.exec` went from 1.1 µs to 0.7 µs. `lib/_sre.py` converts `pos`
  and `endpos` with `__index__` (`_ssize`) before it compares them.
- The commonest calls skip `_sre.py`'s Python code: a str pattern on an
  exact str with int bounds. `search`, `match`, `fullmatch` and
  `prefixmatch` call `_regex.match(pattern, string, pos, endpos, mode,
  Match)` (`Builtins.regexMatchObject`), which reads the pattern's
  `_handle` and `_bytes`, clamps the bounds, runs the VM and makes the
  `Match` instance with the attributes `Match.__init__` gives it, in its
  order (`newMatch`), without running it. `findall` calls
  `_regex.findall` (`regexFindall`), which slices the matches' text as it
  scans, and `split` calls `_regex.split` (`regexSplit`, with an int
  `maxsplit` of 0 or more), which slices the pieces and the groups' text
  as it scans: `p.split(text)` of 7.7k characters went from 1089 µs to
  188 µs. Either returns `NotImplemented` for any other call (bytes, a str
  subclass, a bound that needs `__index__` or is out of range), and the
  Python code then does what it did, with its errors. `finditer` calls
  `_regex.matchlist` (`regexMatchList`), which makes every `Match` in one
  call, and returns an iterator over them; `_finditer`, the generator it
  was, takes the other calls. `list(p.finditer(s))` of 36 matches takes
  17.8 µs, against 43.2 µs through the generator. `_exec` makes its `Match`es with
  `_regex.matchobj` instead of six keyword arguments. A template without a backslash is one literal
  (`_parse_template`), and `_subject` asks for the buffer protocol only
  past the str and bytes checks. `p.match(s)` went from 3.7 µs to 1.3 µs,
  `findall` of 36 matches from 29 µs to 7.9 µs, `finditer` of them from
  62 µs to 43 µs and `sub` from 14 µs to 10.5 µs.
- `Match.group`, `m[k]`, `start`, `end` and `span` read group 0 and an
  int group in range themselves (`type(k) is int` and a chained compare
  with the pattern's group count), without calling `_index` and
  `_group`, each a Python call costing more than the rest. `_index`
  reads an int subclass as its int value (`int.__pos__`), with none of
  its methods called, and looks any key other than an index up in
  `groupindex`, as CPython does: an unhashable one raises the dict's
  `TypeError`. `m.group()` went from 1.43 µs to 0.83 µs and `m.group(1)`
  from 2.17 µs to 1.30 µs.

## Extending the interpreter

**A builtin function**

1. Add the name to `globalFuncNames()` in builtins.loup.
2. Add it to `dspCallGlobal` with a chunk number.
3. Handle it in that chunk's `callGlobalCn`.

If it needs the caller's scope (as `locals` does), also list it with the
scoped builtins in `setupBuiltins` and handle it in `Interp.scopedBuiltin`.

**A method of a builtin type**

1. Add the name to the type's set in `setupMethodNames` (typemethods.loup),
   so attribute lookup finds it.
2. Add it to the type's `dsp*Method` table and handle it in that chunk.

**A native module function**

Register it with `addFuncs` in `nativeModule`, then handle it in the
module's function dispatcher (for example `mathFuncC1`…`C6` through
`dspMathFunc`).

**A module written in Loup**

1. Write it as plain Loup (public functions and classes) or against the
   low-level interface (`register(m: ExtModule)`), under `src/ext/` or on
   `LOUPPATH`.
2. Add a line to `src/ext/extensions.txt` (`bindings` for plain Loup), and
   run `python3 tools/gen_extensions.py`.
3. Add a golden test with a pure-Python twin in `tests/cases/support/`, so
   the expected output comes from CPython (see `loup_extensions`).

**A library module**

1. Write `lib/name.py`, or `lib/name/__init__.py` for a package, following
   the CPython module.
2. Run `python3 tools/embed_pylib.py`.
3. Add a golden test, and add a row to the README table and the spec table.

**Hot paths**

Measure before and after. A good benchmark is a loop that runs the
operation 100,000 times. Then:

- Keep fast paths short, because the cost of a call grows with the callee's
  size.
- Avoid copying lists: a Loup list assigned to a variable is copied, but
  indexing through a field path (`this.subj.codes[i]`) is not.
