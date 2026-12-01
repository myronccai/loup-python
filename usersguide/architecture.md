# Architecture

loup-python tokenizes a script, parses it into an AST, and runs it on two
engines that work together:

- a **bytecode VM**, after CPython's design. Module bodies and functions
  compile to code objects (`src/compiler.loup`), and Python-to-Python calls
  run in one interpreter loop on a shared value stack. Generators are paused
  bytecode frames.
- a **tree walker** that evaluates the AST directly. It runs everything the
  compiler does not cover yet, and the yield-free statements and
  expressions inside generators.

loup-python is built as a native executable with the self-hosted Loup
toolchain (`tools/build_native.sh`), and also runs under `loup run`. This
guide explains how the pieces fit and how to extend them.

## From command line to output

1. `src/main.loup` reads the script and makes its directory absolute (this
   becomes `sys.path[0]`), against the current directory from the C
   library (`$PWD` under `loup run`). It then creates an `Interp` and calls
   `runMain`.
2. `parseProgram` (`src/parser.loup`) calls `tokenize` (`src/lexer.loup`),
   then parses the tokens with recursive descent into the AST types of
   `src/ast.loup`. These are `Expr`, `Stmt`, `Pattern` and friends, all Loup
   enums. An `Analyzer` pass then records, for each function body:
   - the names it binds (its locals);
   - its `global`/`nonlocal` declarations;
   - whether it contains `yield`.
3. `Interp.runMain` compiles the module body (`compileModule`) and runs it
   with `vmRun`. With `LOUP_PYTHON_VM=0` it runs the body with the tree
   walker's `execBlock` instead. An uncaught Python exception prints a
   CPython-style traceback and exits with status 1. `SystemExit` sets the
   exit status.

## Source files

| File | Lines | Contents |
|---|---|---|
| `main.loup` | 50 | Command-line entry point |
| `lexer.loup` | 710 | Tokens, INDENT/DEDENT, string literal decoding, the f-string and t-string body scanner |
| `parser.loup` | 3,620 | Parser and scope analysis, and the PEP 695 and t-string rewrites |
| `ast.loup` | 220 | AST enums and constants (`OP_*`, `CMP_*`, …) |
| `compiler.loup` | 1,430 | Bytecode compiler: opcodes, `compileFunction`, `compileModule`, `compileGenFunction`, `compileGenExp` |
| `values.loup` | 800 | `Value`, the object classes (`PyList`, `PyDict`, `PyClass`, `PyInstance`, `PyGen`, …) and `CodeObj` |
| `runtime.loup` | 4,440 | `PyRuntime`: object model, attribute lookup, hashing, equality, ordering, arithmetic, repr/str |
| `typemethods.loup` | 2,030 | `TypeMethods`: methods of `str`, `list`, `dict`, `set`, `int`, `float`, … and `str.format` |
| `builtins.loup` | 3,470 | `Builtins`: builtin functions and type constructors, files, the native modules, loading and calling Loup extension modules |
| `extapi.loup` | 640 | The Loup extension interface: `ExtModule`, `ExtType`, `ExtFunc`, `ExtParams`, `ExtCall` (argument binding and conversions) |
| `ext/registry.loup` | generated | The extension modules built in, from `ext/extensions.txt` by `tools/gen_extensions.py` |
| `ext/*.loup` | | Extension modules: `loupext_demo` (low-level), `loupext_api` (plain Loup) and its generated glue `glue_loupext_api` |
| `interp.loup` | 3,900 | `Interp`: statements, expressions, calls, classes, imports, tracebacks, the VM loops `vmRun` and `genRun` |
| `bigint.loup` | 960 | Arbitrary-precision integers, float/int conversion, CPython's numeric hashes, `float.hex` |
| `strutil.loup` | 910 | `repr` of strings, format specs, float formatting, Unicode tables |
| `regex.loup` | 1,690 | The regular expression engine behind `re` |
| `mtrand.loup` | 120 | Mersenne Twister for `random` |
| `posixnative.loup` | 1,970 | The C library calls behind `_os` and `posix` (stat, getcwd, chdir, environ, ids, uname, file descriptors, processes, `select`/`poll`/`kqueue`, `fcntl`/`ioctl`, resource limits, sockets and name lookups), and the scratch-file reads and writes of the memory they use (loup-notes.md #26, #30). Under `loup run`, `lib/_emulatedfds.py` emulates the descriptors |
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
  normalized back to `VInt`.
- A `frozendict` is a `VDict` whose `PyDict.frozen` is set: its type is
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
- A dict made by `globals()` or a module's `__dict__` has `linked` set:
  `dictSet` and `dictDel` also update that module scope for str keys.
- **Other keys** (None, tuples, frozensets, non-integral floats, objects)
  are indexed by a *hash key* string from `hashKeySlow`, which encodes
  equality exactly.
- **User `__hash__` keys** keep a chain of slots per hash, and Python
  equality decides among them.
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

## Exceptions and control flow

- A Python exception travels as the Loup exception `PyExc`. It holds the
  exception instance (`pyval`) and the traceback lines captured where it was
  raised.
- `raiseErr("TypeError", msg)` builds and throws one.
- `break`, `continue` and `return` are not exceptions: `execStmt` returns a
  `Flow` value (`Normal`, `Brk`, `Cont`, `Ret(v)`) that each enclosing
  construct inspects.
- `except*` clauses are ordinary `Handler`s whose type the parser wraps in
  `Expr.Starred` (`isStarHandlers` tells them apart), so the AST and its
  cache codec did not change. `Interp.handleExcStar` runs them with
  lib/_exceptiongroup.py's `_StarState`, which splits the group per clause
  and combines what is raised afterwards as CPython's
  `_PyExc_PrepReraiseStar` does. Generator bytecode does not compile them:
  a `yield` in such a `try` statement is a run-time SyntaxError
  (python-subset.md, deviation 46).
- A dict or set lookup that calls a key's `__eq__` checks `PyDict.version`
  afterwards and starts again when the comparison changed the table, as
  CPython does; slot numbers taken before user code runs must not be used
  after it.
- Tracebacks come from a frame stack: `frameFns` (what runs in each frame:
  the function, generator or module, from which `frameNameAt` and
  `frameFileAt` take the name and file) and `frameLines`, plus `curLine`,
  the innermost line. `pushFrame` saves `curLine` into the top entry and
  `popFrame` restores it. `sys._getframe()` builds frame objects from the
  same stack (`Interp.frameObject`). A function that calls `_getframe` is
  not compiled, so the innermost frame's `f_locals` can come from its
  scope.

Hashing, `repr` and comparing nested containers recurse in Loup without a
Python frame, so they count their depth themselves
(`PyRuntime.enterNative`) and raise `RecursionError` past
`NATIVE_DEPTH_LIMIT` instead of overflowing the native stack
(loup-notes.md #29).

## The bytecode VM

`compiler.loup` turns a function or module body into a `CodeObj`. It holds
(opcode, argument) pairs, constants, names, fast-local slot names, a line
table and an exception table. `Interp.vmRun` executes it. A call from
bytecode to a compiled Python function pushes a frame inside the same loop,
as CPython 3.11+ does, so it doesn't pay Loup's per-call cost.

The compiler covers a subset of the language and grows over time:

- `compileFunction` returns `None` for a body it cannot compile. That
  function keeps running on the tree walker (`FuncDef.vmIdx` is -1).
- `compileModule` hands each top-level statement it cannot compile to the
  tree walker through `EXEC_STMT`.

Opcode names follow CPython where one exists, and the header of
`compiler.loup` lists where the encoding differs. `LOUP_PYTHON_VM=0` turns
the VM off for everything except generators.

## Generators

A generator is a paused bytecode frame, as in CPython. Calling a generator
function binds its arguments in a new `Scope` and returns a `PyGen`. The
`PyGen` holds the function's generator-mode code (`compileGenFunction`,
compiled once per `FuncDef` and cached in `Interp.genCodes`) and the frame:

- the scope;
- the value stack;
- the instruction index and line;
- the exceptions its except and finally blocks are handling;
- the return register.

`genResume` (`next`, `send`, `throw`) calls `genRun`. It runs the frame
until a yield, a return or an uncaught exception, working on the `PyGen`'s
value and exception stacks in place (copying them in and out on every
resume doubled the cost of a generator step), and saves the instruction
index and return register when it pauses. A generator expression compiles the same way (`compileGenExp`), with
its first iterator on the frame's initial stack.

Generator-mode code runs in the frame's scope rather than in fast locals.
Statements and expressions that contain no `yield` run on the tree walker
(`G_EXEC`, `G_EVAL`, `G_STORE`). The compiler emits bytecode only for the
control flow around each yield:

- **Loops and branches:** `if`, `while`, `for` and `match` become jumps.
  `match` uses `MATCH_JUMP` and a jump table.
- **try/except/finally:** an exception table maps each instruction to its
  handler, stack depth and exception depth (CPython 3.11+'s zero-cost
  scheme). Except clauses push and pop the `handling` stack that
  `sys.exception()` and bare `raise` read.
- **with:** `WITH_ENTER`, `WITH_EXIT`, and `WITH_EXIT_EXC` for the
  exception path.
- **Leaving a block:** `break`, `continue` and `return` run each enclosing
  block's cleanup inline (popping iterators, calling `__exit__`, running
  finally bodies), as CPython's compiler does with its fblock stack. When a
  yield-free statement run by `G_EXEC` returns a `Flow` (`Brk`, `Cont` or
  `Ret`), the jump table after the instruction routes it to the same
  compiled cleanup.
- **yield from:** `YIELD_FROM` forwards `send` and `throw` to the
  iterator it delegates to (`Interp.subSend`, `subThrow`) and pauses on
  each value it yields; the result is the iterator's `StopIteration.value`.
- **close():** throws `GeneratorExit` at the paused yield, so finally
  blocks and `__exit__` run.
- **PEP 479:** a `StopIteration` that escapes the frame becomes
  `RuntimeError`.

A pause inside an expression the compiler has no bytecode for is
**spilled**. Examples are a call with keyword arguments, a dict or set
display, a starred element, a slice and an f-string (`Compiler.gSpill`).
Each operand up to the last one that pauses is computed first, in
order, into a hidden frame variable (`.tN`). The tree walker then
evaluates the node over those variables, so the order of evaluation stays
CPython's. `raise`, `assert` and augmented assignments to attributes and
subscripts are compiled the same way. A `yield` or `await` that is still
unsupported raises `SyntaxError` when it runs: one in a chained
comparison, a `match` guard or a `del` target. Loup's own `gen func` is not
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
`makeGenerator` passes to the generator (`types.coroutine`).

## Coroutines and async generators

**Coroutines.** A coroutine is a `PyGen` of kind `GK_CORO` running its
function's generator-mode code, and an async generator is kind `GK_AGEN`.
`makeGenerator` picks the kind from `FuncDef.isAsync` and `isGen`.
`await x` compiles to `GET_AWAITABLE` (CPython's `_PyCoro_GetAwaitableIter`,
with its errors) followed by the `YIELD_FROM` used by `yield from`. So an
await pauses the whole chain of coroutines and passes the innermost
yielded value up to whatever calls `send`. The parser marks a statement
containing `await`, `async for` or `async with` like one containing
`yield`, so only those statements are compiled to bytecode.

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
from an await inside it by `PyGen.lastYielded`:
- a `yield` completes the step with `StopIteration(value)`;
- an await's value passes up to the event loop;
- the generator's end raises StopAsyncIteration.

`coro.__await__()` (`coroutine_wrapper`) and `anext(it, default)`
(`anext_awaitable`) are step kinds too. All these objects work with the
existing `send`, `throw`, `close` and iteration paths.

**Asynchronous comprehensions.** A list, set or dict comprehension with
`await` or `async for` runs in a frame of its own: a coroutine whose code
(`compileComp`, stored in `CodeObj.subcodes`) builds the result and
returns it. `MAKE_ASYNC_COMP` creates it and the enclosing frame awaits it,
as CPython did before 3.12. An asynchronous generator expression is an
async generator frame.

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
   `math`, `sys`, `time`, and the private helpers `_random`, `_os`, `_io`,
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
sets `__name__`, `__file__`, `__package__` and `__path__`, and registers the
module before running it so circular imports work, and removes it again if
its code raises, so a later import runs it afresh. Module-level `__getattr__`
(PEP 562) is honored by attribute access and `from m import x`.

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
as private modules (`_regex`, `_random`), and keep the public API in Python.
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

## The module cache

`Interp.parseCached` gives an imported module's syntax tree, read from its
cache file when that one is current, else parsed, with the file then
written, as CPython does with `.pyc` files. The main script is not cached.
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
- **Cost.** Decoding takes about a seventh of the time parsing does;
  `import typing, dataclasses, enum, collections` drops from 43 ms to
  17.5 ms.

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
- **Calling.** `callBuiltinNamedSlow` sends `OK_EXT` calls to `callExt`.
  It checks the receiver of a method, binds the arguments
  (`ExtCall.bind`, with CPython's messages), runs the closure, and turns a
  Loup exception escaping it into the matching Python exception.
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
  stop empty iterations the way CPython does.
- A literal prefix or first-character set lets `search` skip impossible
  start positions.
- `RxSubject` caches the subject's code points between calls.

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
