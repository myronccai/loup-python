# loup-python: supported Python subset

This spec defines what loup-python implements. The reference is
**CPython 3.15**: a program in the supported subset prints the same stdout,
exits with the same status, and ends stderr with the same last line as
CPython 3.15. Every known difference is listed under
[Deviations](#deviations). An unlisted difference is a bug.

Golden tests (`tests/cases/*.py`) and differential fuzzers
(`tools/fuzz_regex.py`) check conformance against recorded CPython output.

## 1. Running programs

- **Invocation**: `bin/loup-python script.py [args...]`, which runs the
  native build `build/loup-python` (`tools/build_native.sh`) or falls back to
  `loup run src/main.loup script.py [args...]`.
- **Paths and arguments**
  - `sys.argv` is `[script, args...]`, with `sys.argv[0]` as typed.
  - `__file__` of `__main__` is absolute, as are `sys.path[0]` and the
    `__file__` of imported modules.
- **Imports**
  - `sys.path` starts as CPython's: the script's directory, the entries of
    `$PYTHONPATH` (made absolute; an empty one is the current directory),
    then the library directory. A top-level import searches `sys.path` as
    it is at that moment, a submodule its package's `__path__`. Each entry
    is a directory searched for `name.py`, then `name/__init__.py`; a
    directory `name` with neither is a portion of a namespace package
    (PEP 420). Non-string entries are skipped.
  - loup-python's own library modules (section 5.2, embedded in the
    executable) stand at the library directory's place in `sys.path`: the
    script's directory and `$PYTHONPATH` shadow them, and they shadow
    CPython's files. An embedded package finds the submodules it lacks
    among CPython's files of that package (`encodings.cp437`).
  - The library directory, `<prefix>/lib/loup-python3.15`, holds CPython
    3.15's standard library as files, installed by
    `tools/install_stdlib.py` (`build/lib/loup-python3.15` for a
    development build). The prefix is `$PYTHONHOME`, else the directory
    above the executable's. Under `loup run` only `$PYTHONHOME` gives it,
    which `bin/loup-python` sets to `build/` when the library is there.
    Without the library only loup-python's own modules exist.
  - Imported modules are cached as parsed trees, as CPython caches
    bytecode: in `__pycache__/<name>.loup-python-315.lpc` beside the
    source, or under `sys.pycache_prefix` (`$PYTHONPYCACHEPREFIX`), and for
    loup-python's own modules in the library directory's `__pycache__`.
    A cache file is used while the source's size and modification time and
    the executable's are unchanged. `sys.dont_write_bytecode`
    (`$PYTHONDONTWRITEBYTECODE`) turns writing off. There is no cache under
    `loup run`.
- **Exit status**
  - 0 on success and 1 for an uncaught exception.
  - `sys.exit(n)` / `raise SystemExit(n)` gives `n & 255`. `SystemExit` is an
    ordinary catchable exception: `finally` blocks run, and a non-integer code
    is printed to stderr with status 1.
- **Tracebacks**: printed in CPython's format (`Traceback (most recent call
  last):`, `File "...", line N, in name`, the source line, then
  `Type: message`). Only the last exception of a chain is printed (see
  section 6).
- **Standard streams**
  - stdout and stderr are buffered and flushed at exit and on
    `flush()`/`input()`.
  - stdin is read in full on first use (`input()`, `sys.stdin`).

## 2. Language

### 2.1 Supported

- **Expressions**
  - All arithmetic, bitwise, comparison (chained), boolean and conditional
    operators.
  - Literals: f-strings with nested format specs, conversions and the `=`
    specifier, and 3.12's syntax (PEP 701): a replacement field may hold
    strings with the same quote, nested f-strings, backslashes, comments
    and line breaks; template strings (`t"..."`, PEP 750), which make
    `string.templatelib.Template` objects; `...`; `:=`.
  - Lambdas; subscripts and slices (including extended slices and assignment
    to slices).
  - Starred unpacking in calls, assignments, list/tuple/set/dict displays and
    `**` in dict displays.
  - List, set and dict comprehensions and generator expressions.
- **Statements**
  - Assignment, augmented assignment and annotated assignment; `del`, `pass`,
    `assert`.
  - Control flow: `if`, `while` and `for` with `else`, `break`, `continue`,
    `return`.
  - Scopes: `global`, `nonlocal`.
  - Exceptions: `try`/`except`/`else`/`finally`, `raise ... from ...`, and
    `except A, B:` without parentheses (PEP 758, new in 3.14).
  - `with` (multiple items, also parenthesized as in 3.10), and `match`
    with every pattern kind (literal,
    capture, wildcard, value, sequence, mapping, class with `__match_args__`,
    OR, AS, guards).
  - `import`, `from ... import`, `from ... import *`, relative imports, and
    module-level `__getattr__` (PEP 562). An `AttributeError` raised by a
    module `__getattr__` is reported with the standard message, not the
    hook's own.
  - `lazy import` and `lazy from ... import` (PEP 810, new in 3.15). The
    name is bound to a `lazy_import` placeholder. The import runs when a
    module-level or class-body read, a global read from a function, a
    module attribute access or a `from` import first reads the name; that
    name is then rebound to the result. A function local that holds a
    placeholder is not resolved, as in CPython; the placeholder's
    `resolve()` runs the import and returns the result, and other attribute
    access raises CPython's `AttributeError`. A missing package attribute
    that names a pending `lazy import a.b` loads `a.b`, as CPython's
    `sys.lazy_modules` does. An import that fails is retried on the next
    read, and its error's `__cause__` is CPython's `ImportError("lazy import
    of '...' raised an exception during resolution")`. The statement is a
    `SyntaxError` inside a function, a class or a `try` statement, with
    `*`, or from `__future__`, with CPython's messages.
- **Functions**
  - Default values; positional-only (`/`) and keyword-only (`*`) parameters,
    with CPython's errors (a positional-only name passed by keyword goes to
    `**kwargs`, or is an error); `*args`, `**kwargs`.
  - Closures and decorators.
  - Annotations, evaluated lazily on first access to `__annotations__`.
  - `__name__`, `__qualname__`, `__module__`, `__doc__`, `__defaults__`
    (positional defaults), `__kwdefaults__` (keyword-only ones) and
    `__dict__` attributes.
  - Docstrings of functions, classes and modules (a module's `__doc__`
    included), stored as the 3.13+ compiler stores them: tabs expanded, the
    first line's leading spaces and the later lines' common indentation
    removed.
  - Type parameters (PEP 695, with PEP 696 defaults): `def f[T]`,
    `class C[T]`, `type X[T] = ...`, bounds (`T: int`), constraints
    (`T: (str, bytes)`), `*Ts`, `**P`, and `*args: *Ts` (PEP 646). Bounds,
    constraints, defaults and alias values are evaluated on first use. As
    in CPython, the parameters live in an annotation scope that the
    function, the class body and the alias see but the enclosing scope does
    not; a generic function's defaults are evaluated outside it; a generic
    class gets `Generic[T]` as its last base and `__type_params__` in its
    namespace; and functions and classes have `__type_params__` (`()` when
    not generic). The objects are `_typing`'s (section 5.2).
  - `__code__`, a code object shared by every function one `def` makes.
    It has CPython's `co_name`, `co_qualname`, `co_filename`,
    `co_firstlineno`, `co_argcount`, `co_posonlyargcount`,
    `co_kwonlyargcount`, `co_nlocals`, `co_varnames`, `co_cellvars`,
    `co_freevars` and `co_flags` (the same flag bits: generator, coroutine,
    nested, docstring, method, ...) and `replace()`. A function's
    `__code__` can be set to a `replace()` of its own code, which is how
    `types.coroutine` marks a generator function.
- **Classes**
  - Multiple inheritance (C3 MRO), `super()` with and without arguments,
    class decorators.
  - `@property`, `@staticmethod`, `@classmethod`, and user descriptors
    (`__get__`/`__set__`/`__delete__`, `__set_name__`).
  - Attribute hooks: `__slots__`, `__getattr__`, `__getattribute__`,
    `__setattr__`, `__delattr__`.
  - Class creation hooks: `__init_subclass__`, `__class_getitem__`,
    `__mro_entries__`.
  - `__qualname__` (`Outer.Inner`, `f.<locals>.C`), used by the repr as in
    CPython; `__name__` and `__module__` can be assigned.
  - `__firstlineno__` and `__static_attributes__` (3.13), and
    `__subclasses__()`.
  - Metaclasses, as in CPython:
    - The metaclass comes from `metaclass=` or the most derived of the
      bases' metaclasses, with CPython's conflict error. A function may
      serve as the metaclass.
    - `__prepare__`: the body runs in the namespace it returns, through its
      `__setitem__` and `__getitem__`.
    - `__new__` and `__init__`, with `super()` reaching `type.__new__`;
      3-argument `type()` defers to the bases' metaclass.
    - `__call__`, with `super().__call__`.
    - The metaclass's methods, class methods and properties seen on the
      class, but not on its instances.
    - `__setattr__` and `__delattr__` on the class.
    - `__repr__`, `__str__`, `__len__`, `__iter__`, `__reversed__`,
      `__contains__`, `__getitem__`, `__bool__`, `__dir__`,
      `__instancecheck__` and `__subclasscheck__` acting on the class.
  - `abc.ABCMeta` and `enum.EnumType` are real metaclasses. CPython 3.15's
    own `enum.py` runs unmodified, and so does its `http`. A class with a
    non-empty `__abstractmethods__` cannot be instantiated (`object.__new__`
    refuses it).
  - The descriptor protocol of `property`, `staticmethod` and
    `classmethod` (`__get__`, `__set__`, `__delete__`). `__new__` in a
    class body is made a static method.
  - The rich comparison, arithmetic (with reflected and in-place forms),
    container, iterator, context manager, `__call__`, `__hash__`, `__bool__`,
    `__len__`, `__index__`, `__format__`, `__repr__` and `__str__` protocols.
  - Subclasses of `int`, `float`, `str`, `list`, `tuple`, `dict`, `set` and
    the exception classes.
- **Generators** (paused bytecode frames, as in CPython)
  - `yield` and `yield from` in any statement or expression, except the
    few places listed in 2.2.
  - `send`, `throw` (forwarded through `yield from`), and `close`, which
    raises `GeneratorExit` at the paused `yield` so `finally` blocks and
    `__exit__` run.
  - `yield` inside `try`/`except`/`finally`, `with`, loops and `match`.
  - `return value` becomes `StopIteration.value`. A `StopIteration` that
    escapes a generator becomes `RuntimeError` (PEP 479).
  - `yield from` and `await` send to, throw into and close any iterator
    with `send`, `throw` and `close`, and take its result from
    `StopIteration.value`.
- **Coroutines and async generators** (PEP 492, 525 and 530: paused
  frames, like generators)
  - `async def`; `await` wherever `yield` may appear; `async for` (with
    `else`); `async with` (several items, also parenthesized); asynchronous
    list, set and dict comprehensions and generator expressions (`async
    for` clauses, or `await` in them).
  - Awaitables: coroutines, objects whose `__await__` returns an
    iterator, and the generators of a `types.coroutine` function.
  - Coroutines have `send`, `throw`, `close`, `__await__` (a
    `coroutine_wrapper`), `cr_running`, `cr_await`, `cr_suspended`,
    `__name__` and `__qualname__`.
  - Async generators have `__aiter__`, `__anext__`, `asend`, `athrow` and
    `aclose`, whose awaitables are `async_generator_asend` and
    `async_generator_athrow` objects, plus `ag_running`, `ag_await` and
    `ag_suspended`. `aiter()` and `anext()` (with a default) work on any
    async iterator.
  - CPython's errors and messages, including:
    - awaiting something that is not awaitable;
    - reusing a coroutine or an `__anext__()` awaitable;
    - an async generator that ignores `GeneratorExit`;
    - the RuntimeErrors of PEP 479 and 525;
    - `async for` and `async with` on objects without the protocol;
    - the SyntaxErrors for `await`, `async for`, `async with` and
      asynchronous comprehensions outside an async function, `yield from`
      in one, and `return` with a value in an async generator.
  - `asyncio` (CPython's, from the library on disk) runs natively on a
    kqueue event loop: tasks, timers, `gather`, `wait_for`, streams,
    servers, subprocesses, queues and task groups. `run_in_executor` with
    the default thread pool raises `RuntimeError` (one thread, deviation
    29). Under `loup run` there are no sockets, so no event loop.
- **Exceptions**: the builtin hierarchy (`BaseException` down to
  `ZeroDivisionError`, `FileNotFoundError`, `RecursionError`,
  `ModuleNotFoundError`, …), with `args`, `__cause__`, `__context__`,
  `__traceback__` (opaque), `add_note`/`__notes__` and `with_traceback`.
- **Dynamic code**
  - `exec`/`eval` with optional globals and locals dicts.
  - `compile(source, filename, mode)` for source strings: it checks the syntax
    at once and returns a `code` object (with `co_filename`) that `exec` and
    `eval` accept. There are no `flags`, `dont_inherit` or AST objects.
  - `globals()`, `locals()`, `vars()`. The dict `globals()` (or a module's
    `__dict__`) returns writes through to the module: setting, updating
    and deleting names in it changes the module (deviation 24).

### 2.2 Not supported

These are reported as `SyntaxError` or `NameError`:

- `yield` inside a `try` statement that has `except*` clauses (deviation 46).
- `yield` or `await` in a chained comparison (`a < (yield) < b`), a
  `match` guard, a `del` target, or the decorators, default values or bases
  of a nested `def` or `class`. Such a `yield` or `await` raises
  `SyntaxError` when it runs.
- `__del__` is never called, and `gc` collects nothing (deviation 45). Weak
  references never expire (deviation 27).
- The buffer protocol beyond `memoryview` over `bytes` and `bytearray`
  (format `'B'`, one dimension).

## 3. Builtin types

| Type | Notes |
|---|---|
| `int` | Arbitrary precision. Small values are native int64 and switch to big integers on overflow. All operators, `divmod`, `pow` with modulus, `bit_length`, `bit_count`, `as_integer_ratio`, `int(str, base)` with underscores and prefixes. Bitwise operators on negative big integers use two's complement like CPython. |
| `complex` | IEEE doubles. Literals (`2.5j`); CPython 3.14's mixed-mode arithmetic (a real operand is not widened, so signed zeros and infinities come out as in C); CPython's division, integer and general powers, `abs`, `repr` and hash; equality and dict keys shared with equal ints and floats; `real`, `imag`, `conjugate`, `__complex__`; `complex()` from numbers, strings (`"(1+2j)"`, `"nan+infj"`) and objects with `__complex__`/`__float__`; `format()` with every float type. There is no `cmath` module yet. |
| `float` | IEEE double. `repr` is the shortest round-trip form, as in CPython. `//`, `%` and `divmod` use CPython's algorithm (signed zeros and infinities included). Also `hex`/`fromhex`, `is_integer`, `as_integer_ratio`, `round` with half-even rounding. |
| `bool` | A subclass of `int`. |
| `str` | Unicode code points. All methods. `%`-formatting, `format()` and the full format-spec mini-language. `encode` and `bytes.decode` convert UTF-8, UTF-8-SIG, ASCII, Latin-1, UTF-16 and UTF-32 (with or without byte order) natively under CPython's names and aliases, with the `strict`, `ignore`, `replace`, `backslashreplace` and (encoding) `xmlcharrefreplace` handlers; other encodings and error handlers go through the codec registry (`_codecs`), as in CPython. `UnicodeDecodeError`, `UnicodeEncodeError` and `UnicodeTranslateError` take and check CPython's arguments, and their messages come from their attributes (deviation 26). |
| `bytes`, `bytearray` | Literals (`b"..."`, `rb"..."`, ASCII only); indexing to ints, slicing, iteration, `in` (an int or a subsequence), `+`, `*`, comparisons, hashing (`bytes`), `%`-formatting (`%s`/`%b` take bytes, `%r`/`%a` give `ascii()`); every method of both types, `fromhex`/`hex`, `maketrans`/`translate`; the constructors from ints, iterables, `str` with an encoding, bytes-likes and `__bytes__`; `int.to_bytes`/`from_bytes`; `str(b, encoding)`. Subclasses of both work. Binary files read and write `bytes` (section 5.2, `io`). |
| `list`, `tuple` | All methods. `sort` is stable and supports `key`/`reverse`. |
| `dict` | Insertion-ordered. All methods; the `|` and `|=` operators. |
| `set`, `frozenset` | All methods and operators. Iteration follows insertion order (see Deviations). |
| `range`, `slice` | Complete. Ranges with bounds past 64 bits work: iteration, `len` (CPython's `OverflowError` past `sys.maxsize`), indexing, slicing (when the length fits), `in`, `index`, `count`, `reversed`, `==`. |
| `frozendict` | CPython 3.15's (PEP 814): every method, `|` (keeping the left operand's type), hashing, `fromkeys`, subclasses; item assignment and deletion raise `TypeError` and the mutating methods do not exist. |
| `memoryview` | Over `bytes` and `bytearray` (writes go through to a bytearray): indexing, slicing (a view of the same memory), iteration, `len`, `==`, hashing of read-only views, `tobytes`, `tolist`, `hex`, `count`, `index`, `toreadonly`, `release`, `with`. Every bytes-like argument accepts one. Only format `'B'` and one dimension: `cast` to another format raises `NotImplementedError`. |
| `types.UnionType` | `X \| Y` of classes, `None`, generic aliases, unions and sentinels, and `typing.Union[...]`: one type (`typing.Union`), as since 3.14. Members are flattened and deduplicated, one member is returned itself, `None` is `NoneType`, strings become `ForwardRef`s; equality and hashing ignore order; `isinstance` and `issubclass` accept a union; `__args__`, `__parameters__`, `__origin__`, substitution of type variables (`(list[T] \| int)[str]`), and CPython's errors. |
| `sentinel` | Python 3.15's sentinel builtin: `sentinel(name, /, *, repr=None)`, whose `__module__` is the caller's module; identity equality and hashing, copies are itself, `__reduce__` gives the name, and it can be a union member (deviation 32). |
| frames | `sys._getframe(depth)` and `sys._getframemodulename(depth)` give frame objects (`types.FrameType`) with `f_back`, `f_code`, `f_globals`, `f_builtins`, `f_lineno`, `f_generator` and `f_locals` (deviation 28). |
| `NoneType`, `NotImplementedType`, `ellipsis`, `function`, `method`, `module`, `type`, `property`, `staticmethod`, `classmethod`, `super`, `generator`, `coroutine`, `async_generator` | |

- **Hashes**
  - `int`, `float`, `bool` and `tuple` hashes equal CPython's (numbers
    modulo 2^61−1, tuples with xxHash). Equal numbers of different types hash
    alike.
  - `str` hashes are deterministic but differ from CPython, whose string
    hashes are randomized per process anyway.
- **Comparisons**: `int` against `float` is exact (`10**30 == 1e30` is
  `False`).

## 4. Builtin functions

`abs aiter all anext any ascii bin bool breakpoint bytearray bytes callable
chr classmethod compile complex delattr dict dir divmod enumerate eval exec
exit filter float format frozendict frozenset getattr globals hasattr hash
hex id input int isinstance issubclass iter len list locals map max
memoryview min next object oct open ord pow print property quit range repr
reversed round sentinel set setattr slice sorted staticmethod str sum super
tuple type vars zip __import__`

- `int()` and `float()` accept bytes-like arguments, as in CPython.
- The builtin classes CPython does not let a class derive from (`bool`,
  `NoneType`, `range`, `slice`, `memoryview`, `sentinel`, functions,
  methods, generators, coroutines, frames) raise CPython's "type 'X' is
  not an acceptable base type".

- `open` is `io.open` (section 5.2): every mode and option of CPython's.
- `print()` writes to `sys.stdout` as the program left it (a `StringIO` the
  program put there, `contextlib.redirect_stdout`; nothing when it is
  `None`). A file object other than the standard streams gets each piece
  in its own `write()` call, and `flush()` when `flush=True`, as from
  CPython.
- `bytearray` has 3.14's `resize()` and 3.15's `take_bytes()`.
- The builtin exceptions are CPython 3.15's (`BlockingIOError`, the
  `ConnectionError` family, `ChildProcessError`, `InterruptedError`,
  `ProcessLookupError`, `TabError`, `PythonFinalizationError` and
  `ImportCycleError` included), except `BaseExceptionGroup` and
  `ExceptionGroup` (deviation 1).
- `id()` returns a stable synthetic number, not a memory address.

## 5. Modules

### 5.1 Native (implemented in Loup)

| Module | Contents |
|---|---|
| `math` | All functions and constants of CPython 3.15's `math`, with its 3.15 error messages. `erf`, `erfc`, `expm1`, `log1p`, `asinh`, `acosh` and `atanh` come from the C library natively (as in CPython); `gamma` and `lgamma` are CPython's own algorithm. |
| `sys` | `argv`, `exit`, `path` (section 1), `modules` (live: injecting a module works), `stdin`/`stdout`/`stderr`, `version`, `version_info` (3.15.2), `get_int_max_str_digits`/`set_int_max_str_digits`, `platform`, `maxsize`, `float_info`, `getrecursionlimit`/`setrecursionlimit`, `flags`, `audit`/`addaudithook` (deviation 33), `executable` (the program's absolute path), `prefix`, `base_prefix`, `exec_prefix`, `base_exec_prefix` (`$PYTHONHOME`, else the directory above the executable's), `platlibdir`, `dont_write_bytecode`, `pycache_prefix`, `hash_info`, `excepthook`/`__excepthook__` (deviation 41), `getfilesystemencoding`/`getfilesystemencodeerrors`, `builtin_module_names`. |
| `time` | `time`, `perf_counter`, `monotonic`, `sleep`, `*_ns` variants. |
| `builtins` | The builtins namespace as a module, kept in step both ways: `builtins.name = value` makes `name` a builtin. |
| `_random`, `_os`, `_regex` | Private helpers used by `random`, `os` and `posix`, and `re`. Natively `_os` calls the C library (stat, getcwd, chdir, mkdir, file descriptors and the rest, through `src/posixnative.loup`); under `loup run` it falls back to Loup's `io.fs`, and `lib/_emulatedfds.py` emulates the descriptors. |
| `_loup` | `builtin_function(func, name)`: a Python function made to act as a C function, named `module.function`. It does not bind as a method when stored on a class and prints as `<built-in function function>`; the library's stand-ins for CPython's C modules (`_codecs`) use it. `library_source(name)`: the embedded source of a library module, or `None` (`importlib.reload`). |

### 5.1a Loup extension modules

Modules written in Loup that Python code imports like any module
([loup-extensions.md](loup-extensions.md)). They are listed in
`src/ext/extensions.txt` and found before the script's directory. The test
extensions `_loupext_demo` and `_loupext_api` are built in. Calls to
extension functions bind their arguments with the error messages of a
function defined in Python.

### 5.2 Library (Python sources in `lib/`, embedded in `src/pylib.loup`)

| Module | Supported | Deviations |
|---|---|---|
| `re` | `compile`, `search`, `prefixmatch` (3.15's name for `match`), `match`, `fullmatch`, `findall`, `finditer`, `split`, `sub`, `subn`, `escape`, `purge`, flags (`I`, `M`, `S`, `X`, `A`, `U`), `Pattern`, `Match` (groups, spans, `expand`, `lastindex`, `lastgroup`, `regs`), `re.PatternError` (alias `re.error`) with CPython's messages and positions. `str` and `bytes` patterns: a bytes pattern matches bytes-like strings by ASCII rules and gives bytes. Pattern syntax: classes, escapes, anchors, `\b \B \A \Z \z`, greedy, lazy and possessive quantifiers, capturing, named and non-capturing groups, backreferences, lookahead, fixed-width lookbehind, atomic groups, conditionals `(?(g)y\|n)`, global and scoped inline flags, comments, verbose mode. | No `\N{name}`. `re.LOCALE` and `re.DEBUG` have no effect. Unicode `\d` covers the main decimal-digit blocks and `\w` uses the host's letter test, so they can differ from CPython for rare characters. |
| `_sre` | CPython's `_sre` API over loup-python's regex engine: `compile`, `MAGIC`, `CODESIZE`, `MAXREPEAT`, `MAXGROUPS`, the case helpers and `template`. `re.Pattern` and `re.Match` live here, so CPython's `re` package can run on it. | `compile()` takes the pattern text; the SRE code CPython's `re._compiler` makes is ignored, so compiling a parsed pattern (`re.Scanner`) is not supported. |
| `collections`, `_collections` | `deque`, `defaultdict`, `OrderedDict`, `Counter`, `namedtuple`, `ChainMap`, `UserDict`, `UserList`, `UserString` (ported from CPython: they wrap `self.data`). `deque`, `defaultdict` and `_count_elements` are in `_collections`, which CPython's own `collections` imports. | |
| `collections.abc` | Every ABC of CPython 3.15 with its mixin methods, `register`, and the structural `__subclasshook__` checks (`isinstance([], Iterable)`, `isinstance(len, Callable)`, …). The builtin containers are registered as in CPython. | The structural checks use `getattr`, which also finds attributes a builtin class does not define itself. |
| `dataclasses` | `dataclass` (`init`, `repr`, `eq`, `order`, `frozen`, `unsafe_hash`, `kw_only`, `match_args`), `field`, `InitVar`, `KW_ONLY`, `fields`, `asdict`, `astuple`, `replace`, `make_dataclass`, `is_dataclass` | `slots=True` is ignored. |
| `enum` | `Enum`, `IntEnum`, `StrEnum`, `Flag`, `IntFlag`, `ReprEnum`, `auto`, `member`, `nonmember`, `unique`, `verify`, `EnumCheck`, `FlagBoundary`, on the `EnumType` metaclass | loup-python's own, shorter `enum`: CPython's `enum.py` also runs unmodified, but takes about 13 ms more to import until compiled modules are cached. |
| `enum` (functional API) | `Enum("Name", "A B C")`, `IntEnum("Name", [("A", 1)])`, `_convert_`, and a member `__new__` the enum defines | |
| `typing` | `Any`, `Union` (`types.UnionType`), `ForwardRef`, `Optional`, `Literal`, `Annotated`, `ClassVar`, `Final`, `Callable`, the generic aliases, `TypeVar`, `ParamSpec`, `TypeVarTuple`, `TypeAliasType`, `NoDefault`, `Generic`, `Protocol`, `NamedTuple`, `TypedDict`, `NewType`, `cast`, `overload`, `final`, `get_origin`, `get_args`, `get_type_hints`, `TYPE_CHECKING` | |
| `_ast` | CPython's C module: the 126 AST node classes (`AST`, `expr`, `BinOp`, ...) with CPython 3.15's hierarchy, `_fields`, `_attributes`, `_field_types`, `__match_args__` and docstrings, and the `PyCF_*` flags, generated by `tools/gen_ast.py`. Nodes are built, printed (`repr` to three levels), reduced and replaced as in CPython. CPython's `ast.py` imports unmodified over it. | Deviation 37. |
| `string`, `string.templatelib` | `string`'s constants, `capwords`, `Template` and `Formatter`; `string.templatelib` is CPython's `Lib/string/templatelib.py`, unmodified (`Template`, `Interpolation`, `convert`), over the types in `_templatelib` | |
| `_typing` | CPython's C module: `TypeVar`, `ParamSpec`, `ParamSpecArgs`, `ParamSpecKwargs`, `TypeVarTuple` (with PEP 696 defaults, lazily evaluated bounds and the substitution hooks), `TypeAliasType`, `NoDefault`, `Generic` and `Union`, which `typing` imports (CPython's `typing.py` too); `Generic`'s class hooks call `typing`'s functions, as in CPython. It also holds what the parser's PEP 695 code calls. | Deviation 36. |
| `functools` | `reduce`, `partial`, `partialmethod`, `wraps`, `update_wrapper`, `lru_cache`, `cache`, `cached_property`, `total_ordering`, `cmp_to_key`, `singledispatch` | |
| `itertools` | All functions of CPython 3.15 | The iterators are generator objects, so `type()` and `repr` differ. |
| `operator` | All functions, `itemgetter`, `attrgetter`, `methodcaller` | |
| `json` | `dumps`, `loads`, `dump`, `load`, `JSONEncoder`, `JSONDecoder`, `JSONDecodeError` | |
| `random` | Mersenne Twister with CPython's algorithms: `seed`, `random`, `randint`, `randrange`, `choice`, `choices`, `shuffle`, `sample`, `uniform`, `gauss`, distributions, `getrandbits`, `Random` | With int seeds the sequences equal CPython's. With `str` seeds they differ. |
| `heapq`, `bisect`, `copy`, `abc`, `textwrap`, `__future__` | Complete for normal use | `abc` follows CPython's pure-Python `ABCMeta` (`_py_abc`); its registry and caches hold their classes strongly (no weak references yet). `__future__.annotations` is accepted but annotations stay evaluated. |
| `types`, `_types` | Every type of CPython 3.15's `types` (from `_types`, as in CPython), `SimpleNamespace`, a read-only `MappingProxyType`, `GenericAlias`, `coroutine`, `new_class`. CPython's own `types.py` imports unmodified over this `_types`. | `FrameType`, `TracebackType`, `CellType` and the C-slot descriptor types have no instances. `resolve_bases`, `prepare_class`, `get_original_bases` and `DynamicClassAttribute` are only in CPython's `types.py`. |
| `os`, `os.path` | Paths (`posixpath`, for str and bytes), `getcwd`, `listdir`, `scandir`, `walk`, `mkdir`, `makedirs`, `remove`, `rmdir`, `rename`, `system`, `popen`, `fdopen`, `fsencode`, `fsdecode`, `getenv`, `environ` (every variable), `get_exec_path`, the `exec*` and `spawn*` functions (CPython's code), `fork`, `getpid`, `cpu_count`, `process_cpu_count`, and every other public name of `posix` (`stat`, the file descriptor calls, `waitpid`, `kill`, the `O_*` and `SEEK_*` constants, ...), which it loads on first use | loup-python's own, shorter `os`: CPython's `os.py` imports unmodified over `posix` and has the rest (`fwalk`, `makedirs` with `exist_ok`, ...), but takes about 60 ms to import natively against 9 ms. `expanduser("~user")` is not expanded, `islink` is always false and `realpath` does not resolve links. |
| `posix` | What CPython's `os` is built on: `stat`, `lstat`, `stat_result`, `listdir`, `scandir`/`DirEntry`, `mkdir`, `rmdir`, `remove`/`unlink`, `rename`/`replace`, `chdir`, `getcwd`/`getcwdb`, `access`, `chmod`, `umask`, `readlink`, `symlink`, `link`, `environ`, `putenv`/`unsetenv`, `fspath`, `strerror`, `getpid`, `getppid`, the user and group ids, `uname`, `cpu_count`, `urandom`, `times`, `system`, `isatty`, `waitstatus_to_exitcode`, `terminal_size`, file descriptors (`open`, `close`, `closerange`, `read`, `pread`, `write`, `pwrite`, `lseek`, `fstat`, `ftruncate`, `truncate`, `fsync`, `fchmod`, `dup`, `dup2`, `pipe`, `get_inheritable`, `set_inheritable`, `get_blocking`), `utime`, `set_blocking`, `get_terminal_size`; processes (`fork`, `register_at_fork`, `execv`, `execve`, `_exit`, `waitpid`, `wait`, `kill`, `killpg`, the `W*` functions, `getpgid`, `setpgid`, `getpgrp`, `setpgrp`, `setsid`, `getsid`, `pidfd_open`), and the `F_OK`/`O_*`/`SEEK_*`/`EX_*`/`W*`/`P_*` constants, with CPython's `OSError` subclasses and errno. | Deviation 31. |
| `errno` | Every name of CPython 3.15's `errno` (Darwin's or Linux's values) and `errorcode` | |
| `stat` | CPython 3.15's `Lib/stat.py`, unmodified | |
| `codecs`, `_codecs` | CPython 3.15's `Lib/codecs.py`, unmodified, over loup-python's `_codecs`: `register`/`unregister`/`lookup` with CPython's name normalization and cache, `encode`/`decode`, `register_error`/`lookup_error` and the eight built-in handlers, and every codec function (UTF-8, UTF-7, UTF-16, UTF-32 with byte orders and `final`, ASCII, Latin-1, charmap with `charmap_build`'s `EncodingMap`, the escape codecs, `readbuffer_encode`) with CPython's results, errors and messages. `str.encode` and `bytes.decode` use the registry for encodings they do not convert natively. | Deviations 26 and 34. |
| `encodings` | CPython 3.15's package, unmodified: `__init__`, `aliases`, the UTF-8, UTF-8-SIG, UTF-7, UTF-16 and UTF-32 codecs, `ascii`, `latin_1`, `charmap`, `unicode_escape`, `raw_unicode_escape`, `undefined`, `rot_13`, `punycode` and `cp1252`. The other 8-bit tables (`cp437`, `iso8859_2`, ...) come from CPython's library on disk. | The CJK codecs and the codecs that need `binascii` or `zlib` do not work (deviation 34). |
| `weakref`, `_weakref` | `ref`, `proxy` (forwarding attributes and every operator), `getweakrefcount`, `getweakrefs`, the reference and proxy types, `WeakMethod`, `KeyedRef`, `WeakValueDictionary`, `WeakKeyDictionary`, `WeakSet`, `finalize`. Weak references are refused for the types CPython refuses them for. CPython's own `weakref` and `_weakrefset` import unmodified over `_weakref`. | References never expire (deviation 27). |
| `atexit` | `register`, `unregister`; the functions run last-first when the main module ends, after `sys.exit` or an uncaught exception | An exception in one prints its last line, not a full traceback. |
| `_thread` | `allocate_lock`, `LockType`, `RLock`, `get_ident`, `get_native_id`, `_local`, `TIMEOUT_MAX`, `stack_size`, and what CPython's `threading` needs (`_ThreadHandle`, `_make_thread_handle`, `_shutdown`, `set_name`, `_excepthook`, `_ExceptHookArgs`), so it imports | One thread (deviation 29). |
| `importlib` | `import_module` (with CPython's checks and messages), `reload`, `invalidate_caches`, `__import__` | loup-python's own (deviation 39). `reload` runs the module's source again from its `__file__` (or the embedded source) in the same module, without searching for it anew. |
| `io`, `_io` | `io` is CPython 3.15's `Lib/io.py`, unmodified, over `_io`, which is CPython's `Lib/_pyio.py` adapted (lib/_io.py's docstring lists the changes): `open()` and `open_code()` with every mode, `buffering`, `encoding`, `errors`, `newline`, `closefd` and `opener`; `FileIO` over the file descriptors of `posix`; `BufferedReader`, `BufferedWriter`, `BufferedRandom` and `BufferedRWPair`; `TextIOWrapper` with seek, tell, `reconfigure` and universal newlines; `StringIO` (after Modules/_io/stringio.c), `BytesIO`, `IncrementalNewlineDecoder` and `text_encoding`; the ABCs `IOBase`, `RawIOBase`, `BufferedIOBase` and `TextIOBase`, with the classes registered. Errors give the C module's messages. `open` is `builtins.open`. | Deviation 40. |
| `contextvars`, `_contextvars` | CPython 3.15's `Lib/contextvars.py`, unmodified, over `_contextvars` (after Python/context.c): `ContextVar` (`get`, `set`, `reset`), `Token` (`var`, `old_value`, `MISSING`, and as a context manager), `Context` (a mapping, `run`, `copy`) and `copy_context`, with CPython's errors. | One thread, so one current context. `hash()` of a Context names the type `Context` in its error. |
| `_collections_abc` | The same classes as `collections.abc` (loup-python defines the ABCs there), for the CPython modules that import `_collections_abc` | |
| `importlib.util`, `importlib.machinery` | loup-python's own, over its import system: `find_spec` (a module already imported gets a spec made from its `__file__` and `__path__`), `module_from_spec`, `spec_from_file_location`, `spec_from_loader`, `resolve_name`, `decode_source`, `cache_from_source`, `source_from_cache`, `MAGIC_NUMBER`; `ModuleSpec` (CPython's), `BuiltinImporter`, `FrozenImporter`, `PathFinder`, `FileFinder`, `SourceFileLoader`, `EmbeddedLoader` (loup-python's own modules), `NamespaceLoader`, the suffix lists | Deviation 39. No `LazyLoader` or `source_hash`. |
| `_tokenize` | `TokenizerIter`, so CPython's `tokenize` works: CPython 3.11's pure-Python tokenizer under the C module's interface, with 3.14's `t` prefixes | An f-string or t-string is one STRING token (3.12+ gives FSTRING_START, FSTRING_MIDDLE and FSTRING_END). |
| `_opcode` | CPython 3.15's tables (`has_arg`, `has_const`, ..., the intrinsic and binary operator names), generated by `tools/gen_opcode.py`, so CPython's `opcode`, `dis` and `inspect` import | They describe CPython's bytecode, not loup-python's: `stack_effect()` raises `ValueError`. |
| `_signal` | CPython's API over a table of handlers: `signal`, `getsignal`, `raise_signal`, `strsignal`, `valid_signals`, `default_int_handler`, `siginterrupt`, `set_wakeup_fd`, `pthread_sigmask`, `pthread_kill`, the constants (Darwin's, or Linux's) | Deviation 43. |
| `_imp` | What importlib and `test.support` call: the import lock (a no-op with one thread), `is_builtin`, `create_builtin`, the frozen-module calls (there are none), `extension_suffixes` (`[]`) | |
| `importlib._bootstrap`, `importlib._bootstrap_external` | Stand-ins for importlib's internals with what `py_compile`, `pkgutil`, `pydoc`, `zipimport` and `modulefinder` use: `_load`, `_init_module_attrs`, `_new_module`, the path helpers (`_path_join`, `_path_split`, `_path_stat`, ...), the pyc header helpers (`_classify_pyc`, `_validate_timestamp_pyc`, ...), `_write_atomic`, `_calc_mode`, `_LoaderBasics`, `SourcelessFileLoader`, and importlib.machinery's loaders, finders and suffixes | Deviation 39. Writing or reading a `.pyc` raises `ImportError` (no `marshal`). |
| `struct`, `_struct` | CPython's `struct.py` over loup-python's `_struct` (lib/_struct.py, after Modules/_struct.c): every format code, 3.15's `F`, `D`, `Zf` and `Zd` included, with native (LP64) and standard sizes and alignment, `pack`, `pack_into`, `unpack`, `unpack_from`, `iter_unpack`, `calcsize`, `Struct`, `error`, `_clearcache`; half floats rounded as `PyFloat_Pack2`, signaling NaNs as `PyFloat_Pack4`; the C module's messages | Slower than C. Buffers are `bytes`, `bytearray` and `memoryview`. |
| `gc` | The API, with its checks and state: `collect` (runs `gc.callbacks`), `enable`, `disable`, thresholds, debugging flags, `freeze`, `get_stats`, `is_tracked`, `get_referents` | Deviation 45: nothing is collected. |
| `subprocess`, `_posixsubprocess` | CPython 3.15's `subprocess.py`, unmodified, over loup-python's `_posixsubprocess.fork_exec` (after Modules/_posixsubprocess.c): pipes, `input`, `capture_output`, `cwd`, `env`, `shell`, timeouts, `preexec_fn`, `start_new_session`, `process_group`, `umask`, user and group ids, `pass_fds` and `close_fds`, with CPython's errors for a missing program or directory | Deviation 47. |
| `select`, `selectors` | `select`, `poll` objects and `kqueue`/`kevent` objects over the C library's calls, with Darwin's constants and CPython's checks; CPython's `selectors` over it (its `DefaultSelector` is `KqueueSelector`, as on macOS) | Under `loup run` every descriptor is ready at once and `kqueue` raises `OSError`. |
| `fcntl` | `fcntl`, `ioctl` (with mutable buffers), `flock`, `lockf`, Darwin's constants | |
| `resource` | `getrlimit`, `setrlimit`, `getrusage` (`struct_rusage`), `getpagesize`, the constants, CPython's errors | |
| `socket`, `_socket` | CPython 3.15's `socket.py`, unmodified, over loup-python's `_socket` (after Modules/socketmodule.c): TCP, UDP and Unix sockets, IPv4 and IPv6 addresses, timeouts and non-blocking mode, `socketpair`, `getaddrinfo`, `getnameinfo`, `gethostbyname`(`_ex`), `gethostbyaddr`, the service, protocol and interface lookups, `inet_aton`/`ntoa`/`pton`/`ntop`, Darwin's constants | Deviation 47. |
| `asyncio` | CPython 3.15's package, unmodified, on the kqueue event loop (section 2.2) | One thread: `run_in_executor` with the default executor raises `RuntimeError`. |
| `sys.get_asyncgen_hooks`, `sys.set_asyncgen_hooks` | PEP 525's hooks (lib/_asyncgen.py): `firstiter` is called on an async generator's first step | The `finalizer` is never called (deviation 45). |
| `sys.monitoring` | PEP 669's API (lib/_monitoring.py): tool ids, `events`, `register_callback`, `set_events`, `set_local_events` and the rest, with CPython's checks and messages | Deviation 42: no event fires. |
| `time` (calendar side), `_time` | `struct_time`, `gmtime`, `localtime`, `mktime`, `asctime`, `ctime`, `strftime`, `strptime` (CPython's `_strptime`), `timezone`, `altzone`, `daylight`, `tzname`, `tzset`, `thread_time`, `get_clock_info`, in `lib/_time.py`, which `time` loads on first use. `localtime`, `mktime` and `strftime` call the C library. | Under `loup run` local time is UTC and `strftime` is written in Python for the C locale. |
| `BaseExceptionGroup`, `ExceptionGroup` | Builtins (lib/_exceptiongroup.py, loaded when first named): construction with CPython's checks, `message`, `exceptions`, `split`, `subgroup`, `derive`; `except*` splits them across clauses as CPython does | An uncaught group prints as one line, not as CPython's tree (deviation 1). |

Other standard library modules come from CPython's library on disk
(section 1) when it is installed, and raise `ModuleNotFoundError` when it is
not. [stdlib-modules.md](stdlib-modules.md) says which of them work.

## 6. Deviations

The complete list of known differences from CPython 3.15. Sections 2.2 and 5.2
give the details.

1. An uncaught exception group prints as one line, not as CPython's tree of
   its exceptions. (`except*` is supported; deviation 46 is its one limit.)
2. A class namespace has no `__classdictcell__` or `__classcell__` (CPython
   3.14 passes these cells to `__prepare__` namespaces and `type.__new__`),
   and no `__annotate_func__` (PEP 649). On a class, `getattr(C, name)`
   finds only `mro`, `__subclasses__`, `__instancecheck__`,
   `__subclasscheck__` and `__prepare__` among `type`'s own methods
   (CPython finds all of them, such as `C.__call__`); the others are
   reachable as `type.__call__(C)` and through `super()`.
3. `yield` and `await` are not supported in a few positions (2.2).
4. `__del__` is never called, and an unfinished generator, coroutine or
   async generator is never closed when it becomes garbage. Its `finally`
   blocks run only on `close()`, `aclose()` or `throw()`, and CPython's
   "coroutine ... was never awaited" `RuntimeWarning` is never printed.
5. `set`/`frozenset` iterate in insertion order, not hash order.
6. `str` hashes differ. Numeric and tuple hashes match.
7. Tracebacks have no `~~^~~` caret lines.
8. stdin is read entirely on first use.
9. `random` with `str` seeds gives different sequences.
10. Function annotations are evaluated lazily but never stringified (no
    PEP 563).
11. `str.isprintable()` differs for 41 rare Unicode format characters
    (category Cf, such as U+0600–U+0605). Regex `\d`/`\w` can differ for
    rare scripts.
12. Library deviations listed in 5.2.
13. Speed: the native build is about 3 to 10 times slower than CPython 3.12
    on compute-bound code, and starts faster (2.6 ms for `print(1)`). Under
    `loup run` it is 100 to 300 times slower again (Loup 1.35.0). Long loops
    also use far more memory than CPython, because Loup's native build does
    not yet free loup-python's boxed values (usersguide/loup-notes.md #24).
14. No compile-time warnings: CPython 3.12+ prints a `SyntaxWarning` while
    compiling code with an invalid escape sequence (`"\d"`) or a likely
    missing comma (`(1)()`); loup-python compiles silently.
15. `warnings` is loup-python's own port of CPython's `_py_warnings`. It
    behaves the same for the default filters, `simplefilter`,
    `filterwarnings`, `catch_warnings` and `@deprecated`, but finds the
    caller through the private `sys._loup_frame_info`, keeps each module's
    registry inside `warnings` rather than in `__warningregistry__`, and has
    no `-W` option or `PYTHONWARNINGS`.
16. `typing.Union` (`types.UnionType`) is a class written in Python
    (`_types`), so `dir()` of it lists `__module__` and its methods are
    Python functions, not slot wrappers. Unions behave as CPython's.
17. Under `loup run` only, `math.erf`, `erfc`, `expm1`, `log1p`, `asinh`,
    `acosh` and `atanh` can differ from CPython in the last digit, because
    `loup run` cannot call the C library (usersguide/loup-notes.md #23).
18. Lazy imports: there is no `sys.lazy_modules`,
    `sys.set_lazy_imports`, `sys.get_lazy_imports` or lazy-imports filter,
    no `-X lazy_imports` option or `PYTHON_LAZY_IMPORTS`, and a module's
    `__lazy_modules__` list is ignored (its imports stay eager).
19. An uncaught exception's traceback shows only the last exception of a
    chain: the "The above exception was the direct cause of the following
    exception:" and "During handling of the above exception, another
    exception occurred:" sections are not printed, although `__cause__`
    and `__context__` are set.
20. Generators, coroutines and async generators have no frame or code
    objects (`gi_frame`, `cr_frame`, `ag_frame`, `cr_code`, ...). There is
    no `sys.set_asyncgen_hooks` and no coroutine origin tracking.
    `types.coroutine` marks generator functions only; it returns other
    callables unchanged.
21. An asynchronous comprehension runs in a frame of its own, as in
    CPython before 3.12, so a traceback through it has a `<listcomp>`,
    `<setcomp>` or `<dictcomp>` line. A generator or coroutine paused in
    the middle of a call with keyword arguments, a display or an f-string
    holds the operands computed so far in hidden `.tN` variables, which
    `locals()` shows.
22. Code objects carry no bytecode or constants: there is no `co_code`,
    `co_consts`, `co_names`, `co_linetable`, `co_exceptiontable`,
    `co_stacksize`, `co_lines()` or `co_positions()`, and `exec` and `eval`
    take only `compile()`'s code objects. `__code__` can be set only to a
    `replace()` of the function's own code. `co_varnames` lists locals in
    order of first assignment (CPython: first use), so the order can
    differ when a name is read before it is bound.
23. A class's `__dict__` is a dict copy, not a `mappingproxy`; it has no
    `__dict__`, `__weakref__` or `__doc__` entries, and keeps
    `__qualname__`. Private names (`__x` in a class body) are mangled as in
    CPython.
24. `globals()` and a module's `__dict__` give a new dict on each call. It
    writes through to the module, but a dict kept from an earlier call does
    not see names bound after it (CPython's is the namespace itself).
25. The hash of a NaN (alone or as part of a complex) is 0; CPython 3.10+
    hashes a NaN by its identity. `complex()` given complex arguments does
    not print CPython 3.14's DeprecationWarning.
26. Text cannot hold lone surrogates, so the `surrogateescape` and
    `surrogatepass` handlers fail as `strict` does, and a lone surrogate a
    codec decodes (UTF-7, `\udc80` escapes) becomes `?`. The
    `namereplace` handler and `\N{...}` escapes in `unicode_escape` need
    `unicodedata`, which loup-python does not have yet: they raise
    `ModuleNotFoundError` and `UnicodeError` (CPython's own error when it
    cannot load `unicodedata`).
27. Weak references never expire, because loup-python frees no object yet
    (usersguide/loup-notes.md #24): `weakref.ref` always returns its
    object, callbacks never run, `WeakValueDictionary`, `WeakKeyDictionary`
    and `WeakSet` keep every entry, and `getweakrefcount` counts every
    reference made. A `finalize` runs when called or at exit.
28. A frame's `f_locals` exists for module and generator frames and for
    the innermost frame (`sys._getframe()` with depth 0); a deeper
    function frame has none. `f_lineno` is the line when
    `sys._getframe()` was called, not a live value, `f_lasti` is -1, and
    each frame gives a new `f_globals` dict (deviation 24).
29. There is one thread. `_thread` locks work, `_thread.start_new_thread`
    raises `RuntimeError`, and acquiring a held lock without a timeout
    raises `RuntimeError` instead of blocking forever. CPython's
    `threading` (from the library on disk) imports and works for the main
    thread; `Thread.start()` raises `RuntimeError`.
30. Under `loup run`, which cannot call the C library, a script given by a
    relative path is found from the `PWD` environment variable, and so is
    `os.getcwd()`; `posix.chdir`, `symlink` and `link` raise `OSError`.
    Native builds use the C library.
31. `posix` has no `posix_spawn`, `wait3`, `wait4`, `waitid`, `forkpty`,
    `nice`, `sendfile`, `chflags`, `chown` or `statvfs`; `dir_fd` raises
    `NotImplementedError`. `pidfd_open`, which CPython has only on Linux,
    exists on Darwin too: it is a kqueue that becomes readable when the
    process exits, which lets asyncio watch child processes without a
    thread. `os.environ`, `putenv` and `unsetenv` change the environment
    programs loup-python starts get (subprocess, `os.system`, the exec and
    spawn functions), not the C library's. Bytes paths must be UTF-8
    (deviation 26). Processes, `select`, `fcntl`, `resource` and sockets
    need the C library: under `loup run` they raise `OSError` (ENOSYS).
    Its C library bindings are Darwin's; a Linux build needs others
    (usersguide/loup-notes.md #26). Under `loup run`, `stat` knows a file's
    type and size only (the other fields are 0, and the inode is made from
    the path), `access` tests existence, `uname` raises `OSError`, the ids
    are 0, `urandom` reads `/dev/urandom` through `head(1)` and `environ`
    comes from `env(1)`. File descriptors are emulated there
    (`lib/_emulatedfds.py`): permission bits and times cannot be set, and a
    read of an empty pipe whose write end is open raises `BlockingIOError`
    instead of waiting.
32. A `sentinel` keeps its repr in a visible `_sentinel_repr` attribute and
    has an attribute dict; CPython's has neither.
33. `sys.audit` calls the hooks `sys.addaudithook` added, but loup-python
    raises no audit events itself (CPython raises them for `open`, `exec`,
    imports and more). `sys.flags` holds CPython's defaults, with
    `hash_randomization` 0 (deviation in section 3: `str` hashes are not
    randomized).
34. `encodings` holds the codecs listed in section 5.2. The other 8-bit
    codecs come from CPython's library on disk (section 1), and raise
    `LookupError` without it; the CJK codecs and those needing `binascii`
    or `zlib` fail. The codec registry is set up when it is first used rather
    than at startup, so `encodings` is not in `sys.modules` before then.
35. `_loup` is loup-python's own module (section 5.1), listed in
    `sys.builtin_module_names`.
36. A PEP 695 annotation scope inside a class body does not see the class's
    names: `class A: k = int` then `def m[T: k](self)` or `type X = k`
    raises `NameError` when the bound or value is evaluated (CPython reads
    them through `__classdict__`). Calling a type alias raises
    `TypeError: 'TypeAliasType' object is not callable` (CPython names it
    `typing.TypeAliasType`).
37. `compile()` cannot make an AST: with `PyCF_ONLY_AST` (`ast.parse`)
    it raises `NotImplementedError`, because loup-python's parser builds its
    own tree. The `_ast` node classes can be built and used by hand.
38. The library's stand-ins for CPython's C functions (`posix` and the
    others in `lib/`) are Python functions, so a missing or extra argument
    gets Python's message ("open() missing 2 required positional
    arguments: 'path' and 'flags'"), not Argument Clinic's ("open()
    missing required argument 'path' (pos 1)"). `_codecs` gives Argument
    Clinic's.
39. The import system is loup-python's own, not importlib's. Modules have
    no `__spec__`, `__loader__` or `__cached__` (except those made with
    `types.ModuleType`, which have CPython's `None` values, and those
    loaded through `importlib.util`), and there is no `sys.meta_path`,
    `sys.path_hooks` or `sys.path_importer_cache`. `importlib`,
    `importlib.util` and `importlib.machinery` are loup-python's own, over
    its import system, and `_imp` is a shim; CPython's
    `importlib.metadata` and `importlib.resources` do not import. A
    namespace package's `__path__` is a list (CPython's is a
    `_NamespacePath`). Zip files in `sys.path` are not searched, and
    `sys.path` has no `python315.zip` or `lib-dynload` entry. Only
    `$PYTHONPATH` and `$PYTHONHOME` are read: there are no command-line
    options (`-I`, `-E`, `-S`, `-m`, `-c`) and no `site` module. A subclass
    of `types.ModuleType` cannot be instantiated. The cache files are
    loup-python's own (`.lpc`, a syntax tree rather than bytecode):
    `py_compile`, `compileall` and `importlib.util.cache_from_source` know
    only `.pyc` files.
40. `io`: the standard streams `sys.stdin`, `sys.stdout` and `sys.stderr`
    are loup-python's own objects, which print as CPython's
    `<_io.TextIOWrapper name='<stdout>' ...>` but are not instances of
    `io.TextIOWrapper` or `io.TextIOBase`, have no `buffer`, and cannot
    seek. Files are Python objects (CPython's `_pyio`), so file I/O is
    slower than CPython's C, and importing `_io` takes about 2 ms (5 ms
    with `posix`) on a program's first `open()`. A UTF-8 text file decoded
    in pieces reports an invalid byte sequence that is cut at a piece's
    end one read later than CPython. Streams are never finalized: a file
    left open is flushed and closed at exit, after the atexit handlers
    (CPython closes it as soon as it is garbage).
41. `sys.excepthook` exists and is called for an uncaught exception when
    the program replaces it, but with `None` for the traceback (there are
    no traceback objects), and the builtin one prints only the
    exception's last line when called directly.
42. `sys.settrace` and `sys.setprofile` keep the function they are given
    (`gettrace`, `getprofile`), but loup-python calls no trace or profile
    function, and `sys.monitoring` (lib/_monitoring.py) keeps tools, events
    and callbacks with CPython's checks but fires no event. `sys.getrefcount` returns 2. `sys.meta_path`,
    `sys.path_hooks` and `sys.path_importer_cache` do not exist (deviation
    39), and `sys.implementation.name` is `loup_python`, so CPython's tests
    marked `@cpython_only` are skipped.
43. Signals: Python code's handlers run only for signals the program
    sends itself (`signal.raise_signal`, `os.kill(os.getpid(), ...)`,
    `signal.pthread_kill` to the main thread). loup-python installs no C
    handler, so a signal from outside gets the action the C library has for
    it: Ctrl-C ends the program without a `KeyboardInterrupt`. `SIG_IGN`
    and `SIG_DFL` do reach the C library, and SIGPIPE and SIGXFSZ are
    ignored from the start, as in CPython (a write to a closed pipe raises
    `BrokenPipeError`). `alarm`, `pause`, `setitimer` (with a timer) and
    `sigwait` raise `NotImplementedError`.
44. `type.__flags__` has CPython's bits for a plain class (`0x561c` for a
    user class, `0x1502` for a builtin), the subclass bits and
    `Py_TPFLAGS_IS_ABSTRACT`, but not every bit CPython sets for builtin
    types. A class's `__annotations__` is the class's own dict, `{}` when it
    has none (as in 3.14), but a class has no `__annotate__` function.
45. `gc` is loup-python's own (lib/gc.py). loup-python frees no object
    (usersguide/loup-notes.md #24), so `gc.collect()` finds nothing and
    returns 0 (after running `gc.callbacks`); `get_objects()` and
    `get_referrers()` return empty lists, because objects cannot be
    enumerated; `get_referents()` covers containers and instances only. The
    collector's state (enabled, thresholds, debugging flags) is kept and
    reads back.
46. `except*` runs on the tree walker. A `yield` inside a `try` statement
    with `except*` clauses (in its body, a clause, `else` or `finally`) is a
    `SyntaxError` when the generator reaches it, because generators run that
    statement as bytecode. A `try`/`except*` without a `yield` works in a
    generator.
47. Processes and sockets. `_posixsubprocess.fork_exec` waits until the
    child has run its program (or failed) before it returns, and writes
    CPython's error report for subprocess itself; `close_fds` closes the
    descriptors the parent had open when it was called. `_socket` has no
    `sendmsg`, `recvmsg`, `sethostname` or `CAPI`, and a socket left open is
    not closed or warned about when it is garbage (nothing is collected,
    deviation 45). Descriptor numbers are one higher than CPython's: the
    scratch file loup-python reads C memory through is descriptor 3
    (usersguide/loup-notes.md #26). An unhashable `select.kevent` is named
    `kevent` in the TypeError (CPython: `select.kevent`).
