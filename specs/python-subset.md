# loup-python: supported Python subset

This spec defines what loup-python implements. The reference is
**CPython 3.15**: a program in the supported subset prints the same stdout,
exits with the same status, and ends stderr with the same last line as
CPython 3.15. Every known difference is listed under
[Deviations](#deviations). An unlisted difference is a bug.

Golden tests (`tests/cases/*.py`) and differential fuzzers
(`tools/fuzz_regex.py`) check conformance against recorded CPython output.

## 1. Running programs

- **Invocation**: `bin/loup-python [options] [-c cmd | -m module | file | -]
  [args...]`, which runs the native build `build/loup-python`
  (`tools/build_native.sh`) or falls back to `loup run src/main.loup ...`.
  The command line is CPython's (src/startup.loup, after Modules/main.c and
  Python/getopt.c): the program is `-c`'s command, `-m`'s module (run with
  `runpy`; a package runs its `__main__`), a script, a directory or zip
  file holding `__main__.py`, or stdin (`-` or no argument). The options
  `-b`, `-B`, `-d`, `-E`, `-h`/`-?`/`--help` (and `--help-env`,
  `--help-xoptions`, `--help-all`), `-i`, `-I`, `-O`, `-OO`, `-P`, `-q`,
  `-s`, `-S`, `-u`, `-v`, `-V`/`--version`, `-W`, `-x` and `-X` (also
  combined, `-IS`, `-Wd`) set `sys.flags`, `sys.warnoptions` (applied by
  `warnings`, imported at startup when there are any) and `sys._xoptions`;
  `sys.orig_argv` holds the command line. The environment variables
  `PYTHONPATH`, `PYTHONHOME`, `PYTHONSAFEPATH`, `PYTHONDONTWRITEBYTECODE`,
  `PYTHONUNBUFFERED`, `PYTHONUTF8`, `PYTHONNOUSERSITE`, `PYTHONUSERBASE`,
  `PYTHONPYCACHEPREFIX`, `PYTHONSTARTUP`, `PYTHONINSPECT`, `PYTHONVERBOSE`,
  `PYTHONOPTIMIZE`, `PYTHONWARNINGS`, `PYTHONINTMAXSTRDIGITS`,
  `PYTHONFAULTHANDLER` and `PYTHONTRACEMALLOC` are read,
  and ignored with `-E` or `-I`. Bad usage gets CPython's messages and
  status 2. With no program and a terminal on stdin, or with `-i` (or
  `$PYTHONINSPECT`) after the program, an interactive loop reads
  statements (deviation 41).
- **Paths and arguments**
  - `sys.argv` is `[script, args...]`, with `sys.argv[0]` as typed; `-c`
    gives `['-c', args...]`, `-m` the module's file, stdin `['-', ...]` or
    `['']`.
  - `__file__` of `__main__` is absolute, as are `sys.path[0]` and the
    `__file__` of imported modules. `sys.path[0]` is the script's
    directory, the current directory (`''`) for `-c`, `-m` and stdin, and
    absent with `-P`, `-I` or `$PYTHONSAFEPATH`.
- **Imports**
  - `sys.path` starts as CPython's: the script's directory, the entries of
    `$PYTHONPATH` (made absolute; an empty one is the current directory),
    the library directory, then the site directories (below). A top-level
    import searches `sys.path` as it is at that moment, a submodule its
    package's `__path__`. Each entry is a directory searched for `name.py`,
    then `name/__init__.py`; a directory `name` with neither is a portion
    of a namespace package (PEP 420); a zip file is searched by
    `zipimport`. Non-string entries are skipped.
  - The import system is importlib's: `sys.meta_path` (`BuiltinImporter`,
    `FrozenImporter`, `PathFinder`), `sys.path_hooks` (`zipimporter`,
    `FileFinder`'s hook) and `sys.path_importer_cache` work as in CPython,
    with the same precedence, and modules have their `__spec__` and
    `__loader__`. Natively, while those three hold what loup-python put
    there, an import takes a native fast path that finds what `PathFinder`
    would; once a program adds a finder or hook (or replaces
    `builtins.__import__`, which the import statement then calls), imports
    go through importlib (lib/_frozen_importlib.py and
    lib/_frozen_importlib_external.py, CPython's `_bootstrap` and
    `_bootstrap_external` adapted). The machinery is installed when a
    program first uses it (`import importlib`, `sys.meta_path`, a module's
    `__spec__`), which takes about 5 ms (deviation 42).
  - `site` (CPython's) runs at startup unless `-S` or `-I`: the
    site-packages directories of the prefixes, the user site (`-s`,
    `$PYTHONNOUSERSITE`), `.pth` files, `sitecustomize` and
    `usercustomize`, and virtual environments (a `pyvenv.cfg` beside the
    executable or one directory up, as `python -m venv` or a hand-made
    environment leaves it, sets `sys.prefix`). When none of these are
    there, loup-python adds the directories itself without importing
    `site`, as CPython's `site` would have.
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
  - Imported modules are cached as parsed trees with their bytecode, as
    CPython caches bytecode: in `__pycache__/<name>.loup-python-315.lpc`
    beside the source, or under `sys.pycache_prefix`
    (`$PYTHONPYCACHEPREFIX`), and for loup-python's own modules in the
    library directory's `__pycache__`.
    A cache file is used while the source's size and modification time and
    the executable's are unchanged. `sys.dont_write_bytecode`
    (`$PYTHONDONTWRITEBYTECODE`) turns writing off. There is no cache under
    `loup run`.
- **Exit status**
  - 0 on success and 1 for an uncaught exception.
  - `sys.exit(n)` / `raise SystemExit(n)` gives `n & 255`. `SystemExit` is an
    ordinary catchable exception: `finally` blocks run, and a non-integer code
    is printed to stderr with status 1.
- **Tracebacks**: an uncaught exception is printed by CPython's own
  `traceback` module (`traceback._print_exception_bltin`, imported when
  first needed, as CPython 3.13+ does), so the output is CPython's:
  chained exceptions, exception groups (`max_group_width`, nesting),
  `__notes__`, "[Previous line repeated N more times]", "Did you mean"
  suggestions for `NameError`, `AttributeError` and `ImportError` ("Did you
  forget to import 'sys'?"), and the `~~~^^^` markers under the part of a
  line that failed (PEP 657 positions; `-X no_debug_ranges` and
  `$PYTHONNODEBUGRANGES` turn them off), in color where
  `_colorize.can_colorize()` allows it (`$PYTHON_COLORS`, `$FORCE_COLOR`,
  `$NO_COLOR`, `TERM=dumb`). A SyntaxError in the main script prints
  without a "Traceback" header, with CPython's message and carets; one in
  an imported module shows the import's frames. `sys.excepthook`,
  `sys.__excepthook__`, `sys.unraisablehook` and `sys.__unraisablehook__`
  work as in CPython, and `sys.last_exc` (with `last_type`, `last_value`
  and `last_traceback`) is set (deviations 56 and 57).
- **Standard streams**
  - stdout and stderr are buffered and flushed at exit and on
    `flush()`/`input()`.
  - stdin is read as it is needed: `input()`, `readline()` and iteration
    wait for a line (a terminal's answer to a prompt is enough), `read()`
    for the end of the input. `input()` writes its prompt to `sys.stdout`
    and reads `sys.stdin.readline()` when a program has replaced either.
  - Each stream's `buffer` (`sys.stdout.buffer.write(b"...")`,
    `sys.stdin.buffer.read()`) is a binary stream of the same file
    descriptor (deviation 30).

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
  - List, set and dict comprehensions and generator expressions, with
    unpacking (PEP 798: `[*a for a in x]`, `{*a for a in x}`,
    `{**d for d in x}`, `(*a for a in x)`).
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
    `__dict__` attributes, with CPython's checks on what is assigned or
    deleted; `__dict__` is the function's own (writes through it set
    attributes, and a dict assigned to it replaces it).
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
    `co_freevars`, `co_flags` (the same flag bits: generator, coroutine,
    nested, docstring, method, ...), `co_names` and `co_consts` (CPython's
    order and contents, the docstring first and the code objects of nested
    functions included), `co_stacksize`, `co_code` and `co_exceptiontable`
    (deviation 14), `replace()` and `__replace__`, `_varname_from_oparg`,
    and CPython's equality and hashing. A function's `__code__` can be set
    to a `replace()` of its own code, which is how `types.coroutine` marks
    a generator function.
  - `__closure__`: a tuple of `cell` objects (`types.CellType`), one per
    free variable, live views of the variables (`cell_contents` reads,
    sets and deletes them), with the implicit `__class__` cell of methods
    that use `super()` or `__class__`. `__closure__`, `__globals__` and
    `__builtins__` are read-only.
  - The function class holds CPython's descriptors of these attributes:
    `getset_descriptor`s (`types.FunctionType.__code__`, `__defaults__`,
    `__name__`, ...) and `member_descriptor`s (`__globals__`,
    `__closure__`, `__doc__`, `__module__`, `__builtins__`), from which
    `types` takes `GetSetDescriptorType` and `MemberDescriptorType`.
- **Classes**
  - Multiple inheritance (C3 MRO), `super()` with and without arguments,
    class decorators.
  - `@property`, `@staticmethod`, `@classmethod`, and user descriptors
    (`__get__`/`__set__`/`__delete__`, `__set_name__`).
  - Attribute hooks: `__slots__`, `__getattr__`, `__getattribute__`,
    `__setattr__`, `__delattr__`. An instance's `__dict__` can be
    replaced by another dict (the values of `__slots__` names stay).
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
    the exception classes, and of `types.ModuleType` (instantiated, and
    their properties, methods and `__getattr__` seen on the module).
  - `obj.__class__ = cls` on instances and modules, with CPython's checks
    and messages: classes of the same layout (the same builtin base,
    `__slots__`, `__dict__` and `__weakref__`), never for immutable
    builtin types, and a module only to a `ModuleType` subclass.
    `obj.__dict__ = d` and `del obj.__dict__` too. A `__class__` property
    defined on a class (as weak proxies define one) overrides
    `obj.__class__`.
  - The pickling protocol, as in CPython's C code: `object.__reduce_ex__`
    for protocols 0 to 5 (through `copyreg._reduce_ex` below 2),
    `object.__reduce__`, `object.__getstate__` (with `__slots__`, giving
    `(dict, slots)`), `__getnewargs__` and `__getnewargs_ex__`,
    `copyreg.__newobj__` and `__newobj_ex__`, a class's own `__reduce__`
    or `__reduce_ex__` taking precedence, and CPython's errors. The
    builtin types have their own: `__getnewargs__` of the immutable
    numbers, strings and tuples, `__reduce__` of `set`, `frozenset`,
    `bytearray`, `range`, `slice`, `enumerate`, `zip`, `map`, `filter`,
    `reversed`, the iterators of sequences, strings, bytes, ranges and dict
    views (with `__setstate__` where CPython has it), exceptions (`args`
    and `__dict__`; `OSError`, `ImportError` and `AttributeError` theirs),
    `NotImplemented`, `Ellipsis`, builtin functions and methods (by name,
    or `getattr(self, name)`), and `functools.partial`, `deque`,
    `defaultdict`, `OrderedDict`, `Counter` and `SimpleNamespace`.
    `memoryview`, `property`, `staticmethod`, `classmethod`, generators,
    weak references, functions without a global name and modules refuse,
    as in CPython (a weak proxy reduces its referent).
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
    `cr_frame` (`None` once finished), `cr_code`, `cr_origin` (`None`),
    `__name__` and `__qualname__`; generators have `gi_frame`, `gi_code`,
    `gi_running`, `gi_suspended` and `gi_yieldfrom`, and async generators
    `ag_frame` and `ag_code`, so `inspect.getgeneratorstate`,
    `getcoroutinestate` and `getgeneratorlocals` work.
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
    servers, subprocesses, queues and task groups, and `to_thread` and
    `run_in_executor` in threads (deviation 19). Under `loup run` there
    are no sockets, so no event loop.
- **Threads** (native builds): OS threads under a global interpreter lock,
  as in CPython's default build. One thread runs Python code at a time;
  a thread that has waited a switch interval (`sys.setswitchinterval`,
  5 ms) for the lock gets it at the running thread's next check point,
  and sleeps, I/O, sockets, `select`/`poll`/`kqueue`, process waits and
  lock waits run without it. Each thread has its own frames, exception
  being handled, trace and profile functions and contextvars context.
  Signal handlers run in the main thread; `fork()` keeps only the calling
  thread; at exit the threads that are not daemons are joined before the
  `atexit` functions run, and daemon threads are abandoned (deviation 19).
- **Exceptions**: the builtin hierarchy (`BaseException` down to
  `ZeroDivisionError`, `FileNotFoundError`, `RecursionError`,
  `ModuleNotFoundError`, …), with `args`, `__cause__`, `__context__`,
  `__suppress_context__`, `add_note`/`__notes__`, `with_traceback` and
  `__traceback__`: a chain of traceback objects (`tb_frame`, `tb_lineno`,
  `tb_lasti`, an assignable `tb_next`), one entry added for each frame the
  exception passes through, as in CPython (a bare `raise` adds none, `raise
  e` adds one again). `sys.exc_info()` and `sys.exception()` give the
  exception being handled; `types.TracebackType(...)` makes entries;
  `generator.throw()` takes a traceback. CPython's `traceback` module runs
  unmodified over them (`StackSummary`, `FrameSummary`,
  `TracebackException`, `walk_tb`, `extract_tb`, `format_exception`,
  `print_exc`), and so do `logging`, `unittest`, `doctest`, `pdb`-style
  `tb_next` walks and `code.InteractiveInterpreter`.
- **Dynamic code**
  - `exec`/`eval` with optional globals and locals dicts (by position or
    keyword), on source strings, bytes or code objects, in a frame of their
    own. Without dicts they run with the calling frame's globals and
    locals, also when called through a value (`builtins.eval`,
    `map(eval, ...)`); in a function the locals are a snapshot (PEP 667),
    so the code's stores do not reach the function's variables. With
    separate locals, the names the code declares `global` anywhere are
    stored in the globals, and the functions it defines see only the
    globals, as in CPython (deviation 55).
  - `compile(source, filename, mode)` for source strings and bytes (decoded
    by their PEP 263 coding declaration): it checks the syntax at once and
    returns a `code` object (with `co_filename`) that `exec` and `eval`
    accept. A SyntaxError has CPython's message, `lineno`, `offset`,
    `end_lineno`, `end_offset` and `text` (deviation 27). Executing a
    `'single'` code object passes the value of each top-level expression
    statement to `sys.displayhook`, which doctest relies on (deviation 48);
    `'single'` takes one statement, as in CPython. With
    `ast.PyCF_ALLOW_TOP_LEVEL_AWAIT` (`python -m asyncio`), source whose
    module level awaits compiles to a `CO_COROUTINE` code object: `eval()`
    and `types.FunctionType(code, globals)()` give the coroutine that runs
    it (deviation 65). `types.FunctionType` also takes a module's code
    object, as the asyncio REPL uses it.
  - `exec()` and `eval()` read the builtins from the globals'
    `__builtins__` (a dict, a module or any mapping), so
    `eval(s, {"__builtins__": {}})` sees no builtins, and take any mapping
    as locals (its `__getitem__`, `__setitem__` and `__delitem__` hold the
    names).
  - Syntax trees: `ast.parse` and `compile(..., PyCF_ONLY_AST)` (also
    `PyCF_OPTIMIZED_AST`, `type_comments` and `feature_version`) build
    CPython's tree in the `exec`, `eval`, `single` and `func_type` modes,
    with every position as a UTF-8 byte offset. `compile(tree, filename,
    mode)` checks a tree with CPython's errors (obj2ast and the AST
    validator) and returns a code object for it.
  - `globals()`, `locals()`, `vars()` and `dir()`, also called through a
    value. `globals()` is the module's namespace itself: the same dict as
    the module's `__dict__`, every function's `__globals__` and every
    frame's `f_globals`, and a change made either way is seen by the
    other. `locals()` in a function is a snapshot; in a module or class
    body it is the namespace. A class body's `global` statement stores the
    names in the module.

### 2.2 Not supported

- `__del__` is never called, and `gc` collects nothing (deviation 34). Weak
  references never expire (deviation 18).
- The buffer protocol covers `bytes`, `bytearray`, `memoryview`, `mmap`,
  `array` and classes with `__buffer__` (PEP 688). An exporter's `__release_buffer__`
  runs when its memoryview is released (`release()`, `with`) or after a
  copy (`bytes(obj)`), not when an unreleased memoryview is garbage
  (nothing is freed, deviation 34).

## 3. Builtin types

| Type | Notes |
|---|---|
| `int` | Arbitrary precision. Small values are native int64 and switch to big integers on overflow. All operators, `divmod`, `pow` with modulus, `bit_length`, `bit_count`, `as_integer_ratio`, `int(str, base)` with underscores and prefixes. Bitwise operators on negative big integers use two's complement like CPython. |
| `complex` | IEEE doubles. Literals (`2.5j`); CPython 3.14's mixed-mode arithmetic (a real operand is not widened, so signed zeros and infinities come out as in C); CPython's division, integer and general powers, `abs`, `repr` and hash; equality and dict keys shared with equal ints and floats; `real`, `imag`, `conjugate`, `__complex__`; `complex()` from numbers, strings (`"(1+2j)"`, `"nan+infj"`) and objects with `__complex__`/`__float__`; `format()` with every float type. `cmath` (section 5.2). |
| `float` | IEEE double. `repr` is the shortest round-trip form, as in CPython. `//`, `%` and `divmod` use CPython's algorithm (signed zeros and infinities included). Also `hex`/`fromhex`, `is_integer`, `as_integer_ratio`, `round` with half-even rounding. |
| `bool` | A subclass of `int`. |
| `str` | Unicode code points. All methods. `%`-formatting, `format()` and the full format-spec mini-language. `isprintable`, `isalpha`, `isdecimal`, `isdigit`, `isnumeric`, `isalnum`, `isidentifier`, `splitlines` and `repr()` follow the Unicode 17.0.0 database, as `unicodedata` does. `encode` and `bytes.decode` convert UTF-8, UTF-8-SIG, ASCII, Latin-1, UTF-16 and UTF-32 (with or without byte order) natively under CPython's names and aliases, with the `strict`, `ignore`, `replace`, `backslashreplace` and (encoding) `xmlcharrefreplace` handlers; other encodings and error handlers go through the codec registry (`_codecs`), as in CPython. `UnicodeDecodeError`, `UnicodeEncodeError` and `UnicodeTranslateError` take and check CPython's arguments, and their messages come from their attributes. Lone surrogates work as in CPython, with the `surrogateescape` and `surrogatepass` handlers (deviation 17). |
| `bytes`, `bytearray` | Literals (`b"..."`, `rb"..."`, ASCII only); indexing to ints, slicing, iteration, `in` (an int or a subsequence), `+`, `*`, comparisons, hashing (`bytes`), `%`-formatting (`%s`/`%b` take bytes, `%r`/`%a` give `ascii()`); every method of both types, `fromhex`/`hex`, `maketrans`/`translate`; the constructors from ints, iterables, `str` with an encoding, bytes-likes and `__bytes__`; `int.to_bytes`/`from_bytes`; `str(b, encoding)`. Subclasses of both work. Binary files read and write `bytes` (section 5.2, `io`). |
| `list`, `tuple` | All methods. `sort` is stable and supports `key`/`reverse`. |
| `dict` | Insertion-ordered. All methods; the `|` and `|=` operators. |
| `set`, `frozenset` | All methods and operators. Iteration follows insertion order (see Deviations). |
| `range`, `slice` | Complete. Ranges with bounds past 64 bits work: iteration, `len` (CPython's `OverflowError` past `sys.maxsize`), indexing, slicing (when the length fits), `in`, `index`, `count`, `reversed`, `==`. |
| `frozendict` | CPython 3.15's (PEP 814): every method, `|` (keeping the left operand's type), hashing, `fromkeys`, subclasses; item assignment and deletion raise `TypeError` and the mutating methods do not exist. |
| `memoryview` | Over `bytes` and `bytearray` (writes go through to a bytearray): indexing, slicing (a view of the same memory), iteration, `len`, `==`, hashing of read-only views, `tobytes`, `tolist`, `hex`, `count`, `index`, `toreadonly`, `release`, `with`. Every bytes-like argument accepts one. `cast` to the native single-character formats and to shapes, with CPython's errors (deviation 39). |
| `types.UnionType` | `X \| Y` of classes, `None`, generic aliases, unions and sentinels, and `typing.Union[...]`: one type (`typing.Union`), as since 3.14. Members are flattened and deduplicated, one member is returned itself, `None` is `NoneType`, strings become `ForwardRef`s; equality and hashing ignore order; `isinstance` and `issubclass` accept a union; `__args__`, `__parameters__`, `__origin__`, substitution of type variables (`(list[T] \| int)[str]`), and CPython's errors. |
| `sentinel` | Python 3.15's sentinel builtin: `sentinel(name, /, *, repr=None)`, whose `__module__` is the caller's module; identity equality and hashing, copies are itself, `__reduce__` gives the name, and it can be a union member (deviation 22). |
| frames | `sys._getframe(depth)`, `sys._getframemodulename(depth)` and `inspect.currentframe()` give frame objects (`types.FrameType`, made on first use) for every running function, module, class body, `exec`/`eval` code, generator and coroutine, chained by `f_back`: `f_code`, `f_globals`, `f_builtins`, `f_locals`, `f_lineno` (live), `f_lasti`, `f_trace`, `f_trace_lines` and `f_trace_opcodes` (kept), `f_generator` and `clear()`. A function frame's `f_locals` is a `FrameLocalsProxy` (PEP 667): a live mapping that writes through to the variables, cells and free variables included; elsewhere it is the namespace dict (deviation 53). |
| `cell`, `mappingproxy` | Cells (`types.CellType`) as in CPython: `cell_contents`, construction, comparisons (deviation 54). A class's `__dict__` and `vars(C)` are a read-only live `mappingproxy` (`types.MappingProxyType`) with every read method, `\|` and CPython's errors (deviation 15). |
| `NoneType`, `NotImplementedType`, `ellipsis`, `function`, `method`, `module`, `type`, `property`, `staticmethod`, `classmethod`, `super`, `generator`, `coroutine`, `async_generator` | |

- **Hashes**
  - `int`, `float`, `bool` and `tuple` hashes equal CPython's (numbers
    modulo 2^61−1, tuples with xxHash). Equal numbers of different types hash
    alike.
  - `str` hashes are deterministic but differ from CPython, whose string
    hashes are randomized per process anyway.
  - `frozenset` hashes differ from CPython's and depend on the order in
    which a program first hashed frozensets: each distinct contents gets a
    number, so frozensets of frozensets hash in time linear in their size.
- **Comparisons**: `int` against `float` is exact (`10**30 == 1e30` is
  `False`).

## 4. Builtin functions

`abs aiter all anext any ascii bin bool breakpoint bytearray bytes callable
chr classmethod compile complex delattr dict dir divmod enumerate eval exec
exit filter float format frozendict frozenset getattr globals hasattr hash
hex id input int isinstance issubclass iter len list locals map max
memoryview min next object oct open ord pow print property quit range repr
reversed round sentinel set setattr slice sorted staticmethod str sum super
tuple type vars zip __build_class__ __import__`

- `int()` and `float()` accept bytes-like arguments, as in CPython.
- The builtin classes CPython does not let a class derive from (`bool`,
  `NoneType`, `range`, `slice`, `memoryview`, `sentinel`, functions,
  methods, generators, coroutines, frames) raise CPython's "type 'X' is
  not an acceptable base type".

- `open` is `io.open` (section 5.2): every mode and option of CPython's.
- `breakpoint()` calls `sys.breakpointhook`, which honors
  `$PYTHONBREAKPOINT` as CPython's does (`pdb.set_trace` by default, `0`
  to do nothing); `input()` reads `sys.stdin` and writes the prompt to
  `sys.stdout` as the program left them.
- `print()` writes to `sys.stdout` as the program left it (a `StringIO` the
  program put there, `contextlib.redirect_stdout`; nothing when it is
  `None`). A file object other than the standard streams gets each piece
  in its own `write()` call, and `flush()` when `flush=True`, as from
  CPython.
- `bytearray` has 3.14's `resize()` and 3.15's `take_bytes()`.
- The builtin exceptions are CPython 3.15's (`BlockingIOError`, the
  `ConnectionError` family, `ChildProcessError`, `InterruptedError`,
  `ProcessLookupError`, `TabError`, `PythonFinalizationError`,
  `ImportCycleError`, and `BaseExceptionGroup` and `ExceptionGroup`,
  which are written in Python (section 5.2), included).
- `id()` returns a stable synthetic number, not a memory address. Values
  that are not objects here (`None`, `bool`, numbers, strings, bytes) get
  ids from their value, in ranges no object's id falls in, so that
  `pickle`'s and `deepcopy`'s memos (keyed by `id()`) never confuse two
  of them; equal strings and numbers share an id.

## 5. Modules

### 5.1 Native (implemented in Loup)

| Module | Contents |
|---|---|
| `math`, `math.integer` | All functions and constants of CPython 3.15's `math`, with its 3.15 error messages (3.15's `fma`, `fmax`, `fmin`, `isnormal`, `issubnormal` and `signbit` included). `math.integer` (CPython's `_math_integer`, also importable under that name) holds `comb`, `factorial`, `gcd`, `isqrt`, `lcm` and `perm`, the same function objects as `math`'s. `erf`, `erfc`, `expm1`, `log1p`, `asinh`, `acosh` and `atanh` come from the C library natively (as in CPython); `gamma` and `lgamma` are CPython's own algorithm. |
| `sys` | `argv`, `orig_argv`, `exit`, `path` (section 1), `modules` (live: injecting a module works), `meta_path`, `path_hooks`, `path_importer_cache` (section 1), `stdin`/`stdout`/`stderr`, `version`, `version_info` (3.15.2), `implementation` (`name` `loup_python`, `cache_tag` `loup-python-315`), `get_int_max_str_digits`/`set_int_max_str_digits`, `platform`, `maxsize`, `float_info`, `getrecursionlimit`/`setrecursionlimit`, `flags`, `warnoptions` and `_xoptions` (from the command line, section 1), `audit`/`addaudithook` (deviation 23), `executable` and `_base_executable` (the program's absolute path), `prefix`, `base_prefix`, `exec_prefix`, `base_exec_prefix` (`$PYTHONHOME`, else the directory above the executable's; a virtual environment's directory in `prefix` and `exec_prefix`), `platlibdir`, `dont_write_bytecode`, `pycache_prefix`, `hash_info`, `excepthook`/`__excepthook__`, `unraisablehook`/`__unraisablehook__`, `exception`, `exc_info`, `last_exc`/`last_type`/`last_value`/`last_traceback` (section 1), `getfilesystemencoding`/`getfilesystemencodeerrors`, `builtin_module_names`, `stdlib_module_names`, `ps1`/`ps2` (in the interactive loop), `getswitchinterval`/`setswitchinterval`, `_current_frames`, `settrace`/`gettrace`, `setprofile`/`getprofile`, `call_tracing`, `breakpointhook`/`__breakpointhook__` (deviation 31), `_settraceallthreads`/`_setprofileallthreads`, `_is_gil_enabled` (`True`), `get_coroutine_origin_tracking_depth`/`set_coroutine_origin_tracking_depth` (kept per thread; no coroutine records its origin) (deviation 19), `is_remote_debug_enabled` (False: there is no PEP 768 remote debugging, and `remote_exec` raises `RuntimeError`). |
| `time` | `time`, `perf_counter`, `monotonic`, `sleep`, `*_ns` variants. |
| `builtins` | The builtins namespace as a module, kept in step both ways: `builtins.name = value` makes `name` a builtin. |
| `_os`, `_regex` | Private helpers used by `os` and `posix`, and `re`. Natively `_os` calls the C library (stat, getcwd, chdir, mkdir, file descriptors and the rest, through `src/posixnative.loup`); under `loup run` it falls back to Loup's `io.fs`, and `lib/_emulatedfds.py` emulates the descriptors. |
| `_loup` | `builtin_function(func, name)`: a Python function made to act as a C function, named `module.function`. It does not bind as a method when stored on a class and prints as `<built-in function function>`; the library's stand-ins for CPython's C modules (`_codecs`) use it. `library_source(name)`: the embedded source of a library module, or `None`. The import machinery's helpers (`import_module`, `import_bootstrap`, `machinery`, `module_code`, `library_code`, `create_builtin`, `embedded_origin`, `decode_source`, `stdlib_dir`), which lib/_frozen_importlib*.py and lib/_imp.py call. |

### 5.1a Loup extension modules

Modules written in Loup that Python code imports like any module
([loup-extensions.md](loup-extensions.md)). They are listed in
`src/ext/extensions.txt` and found before the script's directory. The test
extensions `_loupext_demo` and `_loupext_api` are built in. Calls to
extension functions bind their arguments with the error messages of a
function defined in Python, or, for a module ported from C code that
Argument Clinic wrote (`ExtFunc.useClinic`, `ExtModule.useClinicForAll`),
with Argument Clinic's (deviation 45).

These extension modules are CPython's C modules of the same names:

| Module | Contents |
|---|---|
| `binascii` | Every function of CPython 3.15's `binascii`: `a2b_base64`/`b2a_base64` (with `strict_mode`, `padded`, `alphabet`, `ignorechars`, `wrapcol`, `newline`), `a2b_base32`/`b2a_base32`, `a2b_base85`/`b2a_base85`, `a2b_ascii85`/`b2a_ascii85`, `a2b_z85`/`b2a_z85`, the alphabet constants, `a2b_qp`/`b2a_qp`, `a2b_uu`/`b2a_uu`, `hexlify`/`unhexlify`/`a2b_hex`/`b2a_hex` with `sep` and `bytes_per_sep`, `crc32`, `crc_hqx`, `Error` and `Incomplete`, with the C module's errors. |
| `cmath` | Every function and constant of CPython 3.15's `cmath` (Modules/cmathmodule.c), with its special-value tables, signed zeros and errors. |
| `_random` | `Random` with CPython's Mersenne Twister, seeding (int, `None` from `os.urandom`, any other hashable by its hash), `getstate`/`setstate` and `getrandbits`, with the C module's errors. CPython's `random.py` runs on it unmodified. |
| `_sha2` | `sha224`, `sha256`, `sha384`, `sha512` and their hash types (`update`, `digest`, `hexdigest`, `copy`, `name`, `digest_size`, `block_size`), which `random` uses to seed from `str` and `bytes`. |
| `_statistics` | `_normal_dist_inv_cdf`, which CPython's `statistics.py` uses. |
| `_bisect` | `bisect_left`, `bisect_right`, `insort_left` and `insort_right`, which CPython's `bisect.py` uses: `lo` and `hi` as Py_ssize_t (`hi=None` or `-1` for `len(a)`), `key`, the sequence protocol's errors ("dict is not a sequence", "'set' object does not support indexing"), `a.insert` for insort, and Argument Clinic's argument errors. |
| `_heapq` | `heappush`, `heappop`, `heapify`, `heapreplace`, `heappushpop` and their `_max` variants, which CPython's `heapq.py` uses, with CPython's order of comparisons (`heapify`'s cache friendly order past 2500 items), its `RuntimeError` when a comparison changes the heap's size, and `__about__`. |

`unicodedata` is one too (`src/ext/unicodedata.loup`, over
`src/unicodedb.loup` and the tables `tools/gen_unicodedata.py` generates
into `src/unidata.loup` from CPython 3.15's own module): CPython 3.15's
module for Unicode 17.0.0, with every function (`lookup`, `name`,
`decimal`, `digit`, `numeric`, `category`, `bidirectional`, `combining`,
`east_asian_width`, `mirrored`, `decomposition`, `normalize`,
`is_normalized`, `block`, `extended_pictographic`,
`grapheme_cluster_break`, `indic_conjunct_break`, `isxidstart`,
`isxidcontinue`, `iter_graphemes`), `unidata_version`, the `UCD` type and
`ucd_3_2_0` (the Unicode 3.2.0 database of IDNA and `stringprep`), algorithmic
names, name aliases and named sequences, CPython's argument checks and
error messages. The lexer (`\N{...}` in string literals and f-strings),
`re`, the `unicode_escape` codec, the `namereplace` handler and `str`'s
predicates use the same database. Deviation 36.

`_json` is one too (`src/ext/json.loup`, after Modules/_json.c):
`scanstring`, `make_scanner` (the type `_json.Scanner`, called as
`scanner(string, idx)`, with the context's `strict`, `object_hook`,
`object_pairs_hook`, `array_hook`, `parse_float`, `parse_int` and
`parse_constant`), `make_encoder` (`_json.Encoder`, called as
`encoder(obj, current_indent_level)`), `encode_basestring_ascii` and
`encode_basestring`, with the C module's results, `JSONDecodeError`s
(message and position), circular-reference and argument errors, and
`float.__repr__`/`int.__repr__` for float and int subclasses. CPython's
own `json` package (library on disk) runs over it unmodified; importing
`json` takes about 8 ms natively, most of it for `re`, `codecs` and
`_codecs`. Deviation 50.

`_loupxml` (`src/ext/loupxml.loup`) is loup-python's own: it exposes
`data.xmlparser` (`src/data/xmlparser.loup`), an XML 1.0 and Namespaces
parser in pure Loup that reproduces expat 2.11.0 and is meant for Loup's
standard library, to `lib/pyexpat.py` ([loup-xml.md](loup-xml.md)).

### 5.2 Library (Python sources in `lib/`, embedded in `src/pylib.loup`)

| Module | Supported | Deviations |
|---|---|---|
| `re` | `compile`, `search`, `prefixmatch` (3.15's name for `match`), `match`, `fullmatch`, `findall`, `finditer`, `split`, `sub`, `subn`, `escape`, `purge`, flags (`I`, `M`, `S`, `X`, `A`, `U`), `Pattern`, `Match` (groups, spans, `expand`, `lastindex`, `lastgroup`, `regs`), `re.PatternError` (alias `re.error`) with CPython's messages and positions (`OverflowError` for a repeat count of `MAXREPEAT` or more), `Scanner`, the positional `count`, `maxsplit` and `flags` with 3.13's `DeprecationWarning`. `str` and `bytes` patterns: a bytes pattern matches bytes-like strings by ASCII rules and gives bytes. Pattern syntax: classes, escapes, anchors, `\b \B \A \Z \z`, greedy, lazy and possessive quantifiers, capturing, named and non-capturing groups, backreferences, lookahead, fixed-width lookbehind, atomic groups, conditionals `(?(g)y\|n)`, global and scoped inline flags, comments, verbose mode. | `re.LOCALE` and `re.DEBUG` have no effect. |
| `_sre` | CPython's `_sre` API over loup-python's regex engine: `compile`, `MAGIC`, `CODESIZE`, `MAXREPEAT`, `MAXGROUPS`, the case helpers and `template`. `re.Pattern` and `re.Match` live here, so CPython's `re` package can run on it. | `compile()` takes the pattern text; the SRE code CPython's `re._compiler` makes is ignored, so CPython's `re.Scanner`, which compiles a parsed pattern, does not work over it (loup-python's `re` has its own `Scanner`). |
| `collections`, `_collections` | `deque`, `defaultdict`, `OrderedDict`, `Counter`, `namedtuple`, `ChainMap`, `UserDict`, `UserList`, `UserString` (ported from CPython: they wrap `self.data`). `deque`, `defaultdict` and `_count_elements` are in `_collections`, which CPython's own `collections` imports. | |
| `collections.abc` | Every ABC of CPython 3.15 with its mixin methods, `register`, and the structural `__subclasshook__` checks (`isinstance([], Iterable)`, `isinstance(len, Callable)`, …). The builtin containers are registered as in CPython. | The structural checks use `getattr`, which also finds attributes a builtin class does not define itself. |
| `dataclasses` | `dataclass` (`init`, `repr`, `eq`, `order`, `frozen`, `unsafe_hash`, `kw_only`, `match_args`), `field`, `InitVar`, `KW_ONLY`, `fields`, `asdict`, `astuple`, `replace`, `make_dataclass`, `is_dataclass` | `slots=True` is ignored. |
| `typing` | `Any`, `Union` (`types.UnionType`), `ForwardRef`, `Optional`, `Literal`, `Annotated`, `ClassVar`, `Final`, `Callable`, the generic aliases, `TypeVar`, `ParamSpec`, `TypeVarTuple`, `TypeAliasType`, `NoDefault`, `Generic`, `Protocol`, `NamedTuple`, `TypedDict`, `NewType`, `cast`, `overload`, `final`, `get_origin`, `get_args`, `get_type_hints` (with `format=`), `TYPE_CHECKING`, `ReadOnly`, `TypeIs`, `TypeForm`, `NoExtraItems`, `Pattern` and `Match` (made on first use), `is_protocol`, `get_protocol_members`, `evaluate_forward_ref`, `disjoint_base`, the module's `TypeVar`s (`T`, `KT`, `VT`, `T_co`, ...) and CPython's `__all__` | loup-python's own, shorter `typing`: CPython's `typing.py` also runs unmodified, but takes about 15 ms more to import (26 ms against 11 ms). Protocols are not checked structurally (`runtime_checkable` only marks them), and the private helpers CPython's tests use are missing. |
| `_ast` | CPython's C module: the 126 AST node classes (`AST`, `expr`, `BinOp`, ...) with CPython 3.15's hierarchy, `_fields`, `_attributes`, `_field_types` (also their `__annotations__`), `__match_args__` and docstrings, and the `PyCF_*` flags, generated by `tools/gen_ast.py`. Nodes are built, printed (`repr` to three levels), reduced and replaced as in CPython, and so are those of subclasses with their own `_fields` and `_field_types`. CPython's `ast.py` imports unmodified over it; `ast.parse`, `compile()` of trees and the helpers (`unparse`, `literal_eval`, `NodeTransformer`, ...) work. | Deviation 27. |
| `_functools` | CPython's C module (lib/_functools.py, after Modules/_functoolsmodule.c), which CPython's `functools` imports over its pure-Python code: `partial` (read-only `func`, `args` and `keywords`, `Placeholder`, flattening a partial of a plain partial, `__setstate__`'s checks, pickling, binding as a method), `Placeholder`, `reduce` and `cmp_to_key` (built-in functions, so they do not bind as methods, with Argument Clinic's argument errors), the `functools.KeyWrapper` keys, and `_lru_cache_wrapper` (a call's arguments hashed once, `cache_info`, `cache_clear`, copying and pickling as itself), with CPython's messages | Deviation 80. |
| `_csv` | CPython's C module (lib/_csv.py, after Modules/_csv.c), so CPython's `csv` runs unmodified: the `Dialect` type (its parameter checks and messages, taking parameters from a registered name or any object, read-only attributes, no pickling), `register_dialect`, `unregister_dialect`, `get_dialect`, `list_dialects`, `field_size_limit`, and the `reader` and `writer` objects: every quoting mode (`QUOTE_STRINGS` and `QUOTE_NOTNULL` included), escapes, `skipinitialspace`, `strict`, records over several lines, `line_num`, the field size limit, and CPython's errors. `tools/csv_fuzz.py` compares it with the C module | Deviation 84. |
| `pyexpat` | CPython 3.15's C module (lib/pyexpat.py, over `_loupxml`; [loup-xml.md](loup-xml.md)), with expat 2.11.0's behavior: `ParserCreate` (encoding, namespace separator, `intern`), `ErrorString`, `ExpatError`/`error`, `XMLParserType` with every handler, `Parse`, `ParseFile`, `SetBase`/`GetBase`, `GetInputContext`, `ExternalEntityParserCreate`, `SetParamEntityParsing`, `UseForeignDTD`, reparse deferral, the billion-laughs and allocation limits, the position and error attributes, `buffer_text`/`buffer_size`/`buffer_used`, `ordered_attributes`, `specified_attributes`, `namespace_prefixes`; handler exceptions and results as in CPython; encodings expat knows plus any single-byte codec; the `errors` and `model` modules, `features`, `version_info`. `xml.parsers.expat`, `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.dom.pulldom`, `xml.sax` and `plistlib` (CPython's, on disk) run over it. | Deviations 82 and 83. |
| `_scproxy` | CPython's C module (lib/_scproxy.py, after Modules/_scproxy.c), which `urllib.request` imports on macOS: `_get_proxy_settings()` and `_get_proxies()`, the system's proxy settings with the C module's results, read from `scutil --proxy` when called | It runs `/usr/sbin/scutil`; when that fails (always under `loup run`, which runs no processes), `_get_proxy_settings()` returns `None` and `_get_proxies()` an empty dict, as the C module does without system settings. |
| `_suggestions` | CPython's C module (lib/_suggestions.py, after Python/suggestions.c): `_generate_suggestions(candidates, item)`, the closest name that `traceback` offers in "Did you mean" hints, with the C code's distance over UTF-8 bytes and its bounds | |
| `_string` | CPython's C module (lib/_string.py, after Objects/stringlib/unicode_format.h): `formatter_parser` and `formatter_field_name_split`, with CPython's results and errors, which CPython's `string.Formatter` is built on. CPython's `string` and `string.templatelib` (over the types in `_templatelib`) run unmodified. | |
| `_operator` | `_compare_digest` with the C module's checks and messages (lib/_operator.py), which `hmac.compare_digest` and `secrets.compare_digest` are; CPython's `operator` keeps its pure-Python functions (`from _operator import *` imports nothing). | |
| `_remote_debugging` | The names and result types of CPython's C module (lib/_remote_debugging.py), so `asyncio.tools` and `python -m asyncio` import; inspecting another process raises `RuntimeError` (deviation 64). | |
| `marshal` | `dumps`, `loads`, `dump`, `load`, `version` (6): CPython 3.15's format for every type it writes, shared references (FLAG_REF) included, with the C module's errors | Deviation 44. |
| `_warnings` | The names CPython's `warnings` imports from its C module (`filters`, `warn`, `warn_explicit`, `_defaultaction`, `_onceregistry`, the lock functions, `_warnings_context`), taken from `_py_warnings`, with the default filters installed | Deviation 9. |
| `_datetime` | CPython's `_pydatetime` classes under the C module's name, and `datetime_CAPI` (a capsule with no C API behind it) | Error messages are `_pydatetime`'s where they differ from the C module's: subtracting or comparing naive and aware datetimes says "cannot mix naive and timezone-aware time" (C: "can't subtract offset-naive and offset-aware datetimes"). |
| `_typing` | CPython's C module: `TypeVar`, `ParamSpec`, `ParamSpecArgs`, `ParamSpecKwargs`, `TypeVarTuple` (with PEP 696 defaults, lazily evaluated bounds and the substitution hooks), `TypeAliasType`, `NoDefault`, `Generic` and `Union`, which `typing` imports (CPython's `typing.py` too); `Generic`'s class hooks call `typing`'s functions, as in CPython. It also holds what the parser's PEP 695 code calls. | Deviation 26. |
| `itertools` | All functions of CPython 3.15; `tee` returns CPython's `_tee` objects (shared values, `__copy__`, re-entry and use from another thread raise `RuntimeError`) | The other iterators are generator objects, so `type()` and `repr` differ. |
| `random` | CPython 3.15's `Lib/random.py`, unmodified, over `_random` (section 5.1a): the same sequences as CPython for every seed (int, float, `str`, `bytes`, `bytearray`, version 1 and 2 seeding) | `getrandbits` makes at most 2**24 bits at a time (deviation 46). |
| `copy`, `copyreg` | CPython 3.15's `Lib/copy.py` and `Lib/copyreg.py`, unmodified: `copy`, `deepcopy` (`__copy__`, `__deepcopy__`, the memo, recursive and shared objects), `replace`, `Error`; `copyreg.pickle`, `constructor`, the extension registry, `_reconstructor`, `__newobj__`, `__newobj_ex__`, `_slotnames` | `import copy` takes about 15 ms natively (it imports `weakref`), against 0.4 ms for loup-python's former `copy`; `dataclasses` imports it lazily. |
| `_reduce` | loup-python's own: `object.__reduce_ex__`, `__reduce__` and `__getstate__` and the reduce methods of `set`, `bytearray` and the exceptions, after Objects/typeobject.c (`reduce_newobj`, `object_getstate_default`, `_PyObject_GetNewArguments`) and Objects/exceptions.c. The commonest case (an instance with a `__dict__` and no hooks, at protocol 2 or more) is done natively. | |
| `pickle`, `pickletools`, `shelve` (library on disk) | CPython's, unmodified, with the pure-Python `_Pickler` and `_Unpickler` at protocols 0 to 5: `dumps`, `loads`, `Pickler` (`persistent_id`, `dispatch_table`, `reducer_override`), `Unpickler` (`persistent_load`, `find_class`), `copyreg`'s extension codes, `pickletools.dis`, `optimize` and `genops`; `shelve.Shelf` over any mapping | `_pickle` (lib/_pickle.py) holds the pure-Python classes, not CPython's C accelerator, so there is no `PickleBuffer` (out-of-band buffers) and error messages are the pure-Python classes' (`EOFError` without "Ran out of input"). `shelve.open`: `dbm.sqlite3` needs `sqlite3`, and reading a `dbm.dumb` file needs `ast.literal_eval` (deviation 27). |
| `abc`, `__future__` | Complete for normal use | `abc` follows CPython's pure-Python `ABCMeta` (`_py_abc`); its registry and caches hold their classes strongly (no weak references yet). `__future__.annotations` is accepted but annotations stay evaluated. |
| `_types` | CPython's C module: every type of CPython 3.15's `types`, `SimpleNamespace`, `MappingProxyType` (the type of a class's `__dict__`), `FrameLocalsProxyType` (`lib/_framelocals.py`), `GenericAlias`, and a helper for annotations (deviation 37). CPython's own `types.py` runs unmodified over it. | The C-slot descriptor types have no instances. |
| `os`, `os.path` | Paths (CPython 3.15's own `posixpath` and `genericpath`, for str and bytes), `getcwd`, `listdir`, `scandir`, `walk`, `mkdir`, `makedirs`, `remove`, `rmdir`, `rename`, `system`, `popen`, `fdopen`, `fsencode`, `fsdecode`, `getenv`, `environ` (every variable), `get_exec_path`, the `exec*` and `spawn*` functions (CPython's code), `fork`, `getpid`, `cpu_count`, `process_cpu_count`, and every other public name of `posix` (`stat`, the file descriptor calls, `waitpid`, `kill`, the `O_*` and `SEEK_*` constants, ...), which it loads on first use | loup-python's own, shorter `os`: CPython's `os.py` imports unmodified over `posix` and has the rest (`fwalk`, `makedirs` with `exist_ok`, ...), but takes about 60 ms to import natively against 9 ms. Under `loup run` `islink` is always false and `realpath` does not resolve links. |
| `posix` | What CPython's `os` is built on: `stat`, `lstat`, `stat_result`, `listdir`, `scandir`/`DirEntry`, `mkdir`, `rmdir`, `remove`/`unlink`, `rename`/`replace`, `chdir`, `getcwd`/`getcwdb`, `access`, `chmod`, `umask`, `readlink`, `symlink`, `link`, `environ`, `putenv`/`unsetenv`, `fspath`, `strerror`, `getpid`, `getppid`, the user and group ids, `uname`, `cpu_count`, `urandom`, `times`, `system`, `isatty`, `waitstatus_to_exitcode`, `terminal_size`, file descriptors (`open`, `close`, `closerange`, `read`, `pread`, `write`, `pwrite`, `lseek`, `fstat`, `ftruncate`, `truncate`, `fsync`, `fchmod`, `dup`, `dup2`, `pipe`, `get_inheritable`, `set_inheritable`, `get_blocking`), `utime`, `set_blocking`, `get_terminal_size`; processes (`fork`, `register_at_fork`, `execv`, `execve`, `_exit`, `waitpid`, `wait`, `kill`, `killpg`, the `W*` functions, `getpgid`, `setpgid`, `getpgrp`, `setpgrp`, `setsid`, `getsid`, `pidfd_open`, `wait3`, `wait4`, `waitid`, `posix_spawn`, `posix_spawnp` with every option, `nice`, `getpriority`, `setpriority`), `dir_fd`, `follow_symlinks` and `effective_ids` with CPython's `supports_*` sets, `chown`, `lchown`, `fchown`, `chflags`, `lchflags`, `lchmod`, `fchdir`, `mkfifo`, `mknod`, `major`/`minor`/`makedev`, `statvfs`/`fstatvfs` (`statvfs_result`), `pathconf`, `sysconf`, `confstr`, `getloadavg`, `sendfile`, `readv`/`writev`/`preadv`/`pwritev`, `lockf`, pseudo-terminals (`openpty`, `forkpty`, `login_tty`, `ttyname`, `posix_openpt`, `grantpt`, `unlockpt`, `ptsname`, `tcgetpgrp`), the group and id setters, and the `F_OK`/`O_*`/`SEEK_*`/`EX_*`/`W*`/`P_*`/`PRIO_*`/`CLD_*`/`POSIX_SPAWN_*` constants, with CPython's `OSError` subclasses and errno. | Deviation 21. |
| `errno` | Every name of CPython 3.15's `errno` (Darwin's or Linux's values) and `errorcode` | |
| `stat` | CPython 3.15's `Lib/stat.py`, unmodified | |
| `codecs`, `_codecs` | CPython 3.15's `Lib/codecs.py`, unmodified, over loup-python's `_codecs`: `register`/`unregister`/`lookup` with CPython's name normalization and cache, `encode`/`decode`, `register_error`/`lookup_error` and the eight built-in handlers, and every codec function (UTF-8, UTF-7, UTF-16, UTF-32 with byte orders and `final`, ASCII, Latin-1, charmap with `charmap_build`'s `EncodingMap`, the escape codecs, `readbuffer_encode`) with CPython's results, errors and messages. `str.encode` and `bytes.decode` use the registry for encodings they do not convert natively. | Deviations 17 and 24. |
| `encodings` | CPython 3.15's package, unmodified: `__init__`, `aliases`, the UTF-8, UTF-8-SIG, UTF-7, UTF-16 and UTF-32 codecs, `ascii`, `latin_1`, `charmap`, `unicode_escape`, `raw_unicode_escape`, `undefined`, `rot_13`, `punycode` and `cp1252`. The other 8-bit tables (`cp437`, `iso8859_2`, ...) come from CPython's library on disk. | The CJK codecs and `bz2_codec` do not work (deviation 24). |
| `_weakref` | `ref`, `proxy` (forwarding attributes and every operator), `getweakrefcount`, `getweakrefs`, the reference and proxy types, `WeakMethod`, `KeyedRef`, `WeakValueDictionary`, `WeakKeyDictionary`, `WeakSet`, `finalize`. Weak references are refused for the types CPython refuses them for. CPython's own `weakref` and `_weakrefset` import unmodified over `_weakref`. | References never expire (deviation 18). |
| `atexit` | `register`, `unregister`; the functions run last-first when the main module ends, after `sys.exit` or an uncaught exception; an exception in one goes to `sys.unraisablehook` ("Exception ignored in atexit callback"), as in CPython | |
| `_thread` | CPython 3.15's API (`dir(_thread)` is CPython's): `start_new_thread`, `start_joinable_thread`, `_ThreadHandle`, `lock`/`LockType`/`allocate_lock` and `RLock` with CPython's argument checks, reprs and errors, `_local`, `get_ident` (`pthread_self`), `get_native_id`, `interrupt_main`, `stack_size`, `set_name`/`_get_name`, `_excepthook`, `_ExceptHookArgs`, `_shutdown`, `_count`, `TIMEOUT_MAX`. Threads are OS threads under a global interpreter lock, as in CPython's default build, so CPython's `threading`, `queue`, `concurrent.futures`, `socketserver`'s `ThreadingMixIn` and `test.support.threading_helper` run unmodified | Deviation 19. |
| `importlib`, `importlib.util`, `importlib.machinery`, `importlib._abc` | CPython 3.15's files (lib/importlib/), over `_frozen_importlib` and `_frozen_importlib_external` (section 1): `import_module`, `reload`, `invalidate_caches`, `__import__`, `find_spec`, `module_from_spec`, `spec_from_file_location`, `spec_from_loader`, `LazyLoader`, `source_hash`, `cache_from_source`, `ModuleSpec`, `BuiltinImporter`, `FrozenImporter`, `PathFinder`, `FileFinder`, `SourceFileLoader`, `SourcelessFileLoader`, `NamespaceLoader`, `EmbeddedLoader` (loup-python's own modules), the suffix lists. `importlib.abc`, `importlib.metadata`, `importlib.resources`, `pkgutil`, `runpy` and `modulefinder` come from CPython's library on disk. | Deviations 29 and 42. |
| `io`, `_io` | `io` is CPython 3.15's `Lib/io.py`, unmodified, over `_io`, which is CPython's `Lib/_pyio.py` adapted (lib/_io.py's docstring lists the changes): `open()` and `open_code()` with every mode, `buffering`, `encoding`, `errors`, `newline`, `closefd` and `opener`; `FileIO` over the file descriptors of `posix`; `BufferedReader`, `BufferedWriter`, `BufferedRandom` and `BufferedRWPair`; `TextIOWrapper` with seek, tell, `reconfigure` and universal newlines; `StringIO` (after Modules/_io/stringio.c), `BytesIO`, `IncrementalNewlineDecoder` and `text_encoding`; the ABCs `IOBase`, `RawIOBase`, `BufferedIOBase` and `TextIOBase`, with the classes registered. Errors give the C module's messages. `open` is `builtins.open`. | Deviation 30. |
| `contextvars`, `_contextvars` | CPython 3.15's `Lib/contextvars.py`, unmodified, over `_contextvars` (after Python/context.c): `ContextVar` (`get`, `set`, `reset`), `Token` (`var`, `old_value`, `MISSING`, and as a context manager), `Context` (a mapping, `run`, `copy`) and `copy_context`, with CPython's errors. | Each thread has its own current context; a new thread starts with an empty one, as in CPython. `hash()` of a Context names the type `Context` in its error. |
| `_collections_abc` | The same classes as `collections.abc` (loup-python defines the ABCs there), for the CPython modules that import `_collections_abc` | |
| `_tokenize` | `TokenizerIter`, so CPython's `tokenize` works: CPython 3.11's pure-Python tokenizer under the C module's interface, with 3.14's `t` prefixes | An f-string or t-string is one STRING token (3.12+ gives FSTRING_START, FSTRING_MIDDLE and FSTRING_END). |
| `_symtable` | CPython's C module, ported to Python from Python/symtable.c (lib/_symtable.py): `symtable(source, filename, compile_type, *, module=None)` and its constants, with the symbol table entries (`type`, `name`, `lineno`, `id`, `nested`, `symbols` with the `DEF_*` and scope bits, `varnames`, `children`) of every block CPython makes: functions, classes, lambdas, comprehensions (inlined as PEP 709 inlines them), annotation scopes (PEP 649), type parameters, type aliases and TypeVar bounds, constraints and defaults; name mangling; and symtable.c's SyntaxErrors with their positions. CPython's `symtable` runs unmodified over it | Deviation 51. |
| `_opcode` | CPython 3.15's tables (`has_arg`, `has_const`, ..., the intrinsic and binary operator names), generated by `tools/gen_opcode.py`, so CPython's `opcode`, `dis` and `inspect` import | They describe CPython's bytecode, not loup-python's: `stack_effect()` raises `ValueError`. |
| `_signal` | CPython's API over a table of handlers: `signal`, `getsignal`, `raise_signal`, `strsignal`, `valid_signals`, `default_int_handler`, `siginterrupt`, `set_wakeup_fd`, `pthread_sigmask`, `pthread_kill`, `sigpending`, `sigwait`, `alarm`, `pause`, `setitimer`, `getitimer`, `ItimerError`, the constants (Darwin's, or Linux's); handlers run for signals from other processes too | Deviation 32. |
| `pwd`, `grp` | `getpwuid`, `getpwnam`, `getpwall`, `struct_passwd`; `getgrgid`, `getgrnam`, `getgrall`, `struct_group`, with CPython's checks and messages | |
| `termios` | `tcgetattr`, `tcsetattr`, `tcsendbreak`, `tcdrain`, `tcflush`, `tcflow`, `tcgetwinsize`, `tcsetwinsize`, `error` and Darwin's constants; CPython's `tty`, `pty` and `getpass` run on it unmodified | |
| `mmap` | `mmap` over files and anonymous memory: `read`, `write`, `find`, `rfind`, `seek`, `readline`, `move`, `flush`, `madvise`, slices, `ACCESS_*`, `trackfd`, and Darwin's constants | Deviation 39. |
| `syslog` | `openlog`, `syslog`, `closelog`, `setlogmask`, `LOG_MASK`, `LOG_UPTO`, the constants | |
| `array` | CPython 3.15's `array` module (`lib/array.py`): every typecode (`'Zf'` and `'Zd'` included) with the C module's conversions, errors and machine sizes (`'l'` and `'L'` are 8 bytes, `'u'` is a 4-byte `wchar_t`), slices, `byteswap`, bytes, files, unicode, pickling through `_array_reconstructor` (every machine format), iterators, `typecodes`, and the buffer: `memoryview(a)` is a live view, so `readinto()` and writes through it change the array. memoryview takes the formats `'w'`, `'Zf'` and `'Zd'` of array's buffers | Deviation 39 (no `BufferError` when resizing an exporting array). An `array.array` instance has a `__dict__` holding its storage, and the unhashable-type message names it `array`, not `array.array`. |
| `zlib` | Every function and constant of CPython 3.15's `zlib` over the system's libz (`src/zlibnative.loup`): `compress`, `decompress`, `compressobj` and `decompressobj` with every option (`zdict`, raw, zlib and gzip containers, `max_length`, `unused_data`, `unconsumed_tail`, `copy`), `_ZlibDecompressor`, `crc32`, `adler32` and their `_combine` functions, with the C module's errors. The output is CPython's, byte for byte, when both use the same zlib (1.2.12 on macOS). CPython's `gzip`, `zipfile`, `tarfile` and the `zlib_codec` run on it | Not under `loup run` (importing it raises `ImportError`, as on a CPython built without zlib). |
| `readline` | The history (`add_history`, `get_history_item`, `remove_history_item`, `replace_history_item`, `read_history_file` and `write_history_file` in libedit's format, `set_history_length`), the completer and its delimiters, the hooks, `backend` (`'editline'`) | Deviation 39. |
| `_imp` | What importlib and `test.support` call: the import lock (a no-op: a thread importing a module another thread is importing waits for it, per module, deviation 19), `is_builtin`, `create_builtin`, `source_hash` (SipHash-1-3, as CPython's), `check_hash_based_pycs`, the frozen-module calls (there are none), `extension_suffixes` (`[]`) | |
| `zipimport` | CPython 3.15's `Lib/zipimport.py`: `zipimporter` (its hook is first in `sys.path_hooks`), so a zip file in `sys.path` or run as the program works, for source files stored or compressed (compressed entries need `zlib`) | `.pyc` entries need `marshal` and CPython's bytecode (deviation 29). |
| `_frozen_importlib`, `_frozen_importlib_external` (`importlib._bootstrap`, `importlib._bootstrap_external`) | CPython 3.15's `Lib/importlib/_bootstrap.py` and `_bootstrap_external.py` adapted (their changes are marked "loup-python"): the import machinery of section 1, with every private helper CPython's modules and tests use. They run over the native import: `_find_and_load` calls it, and it calls them back when a program's finders or hooks are installed. | Deviations 29 and 42. |
| `struct`, `_struct` | CPython's `struct.py` over loup-python's `_struct` (lib/_struct.py, after Modules/_struct.c): every format code, 3.15's `F`, `D`, `Zf` and `Zd` included, with native (LP64) and standard sizes and alignment, `pack`, `pack_into`, `unpack`, `unpack_from`, `iter_unpack`, `calcsize`, `Struct`, `error`, `_clearcache`; half floats rounded as `PyFloat_Pack2`, signaling NaNs as `PyFloat_Pack4`; the C module's messages | Slower than C. Buffers are `bytes`, `bytearray` and `memoryview`. |
| `gc` | The API, with its checks and state: `collect` (runs `gc.callbacks`), `enable`, `disable`, thresholds, debugging flags, `freeze`, `get_stats`, `is_tracked`, `get_referents` | Deviation 34: nothing is collected. |
| `subprocess`, `_posixsubprocess` | CPython 3.15's `subprocess.py`, unmodified, over loup-python's `_posixsubprocess.fork_exec` (after Modules/_posixsubprocess.c): pipes, `input`, `capture_output`, `cwd`, `env`, `shell`, timeouts, `preexec_fn`, `start_new_session`, `process_group`, `umask`, user and group ids, `pass_fds` and `close_fds`, with CPython's errors for a missing program or directory | Deviation 35. |
| `select`, `selectors` | `select`, `poll` objects and `kqueue`/`kevent` objects over the C library's calls, with Darwin's constants and CPython's checks; CPython's `selectors` over it (its `DefaultSelector` is `KqueueSelector`, as on macOS) | Under `loup run` every descriptor is ready at once and `kqueue` raises `OSError`. |
| `fcntl` | `fcntl`, `ioctl` (with mutable buffers), `flock`, `lockf`, Darwin's constants | |
| `resource` | `getrlimit`, `setrlimit`, `getrusage` (`struct_rusage`), `getpagesize`, the constants, CPython's errors | |
| `socket`, `_socket` | CPython 3.15's `socket.py`, unmodified, over loup-python's `_socket` (after Modules/socketmodule.c): TCP, UDP and Unix sockets, IPv4 and IPv6 addresses, timeouts and non-blocking mode, `socketpair`, `getaddrinfo`, `getnameinfo`, `gethostbyname`(`_ex`), `gethostbyaddr`, the service, protocol and interface lookups, `inet_aton`/`ntoa`/`pton`/`ntop`, Darwin's constants | Deviation 35. |
| `asyncio` | CPython 3.15's package, unmodified, on the kqueue event loop (section 2.2); the asyncio REPL (`python -m asyncio`) with top-level `await` | |
| `sys.get_asyncgen_hooks`, `sys.set_asyncgen_hooks` | PEP 525's hooks (lib/_asyncgen.py): `firstiter` is called on an async generator's first step | The `finalizer` is never called (deviation 34). |
| `sys.monitoring` | PEP 669 (lib/_monitoring.py, src/monitor.loup): tool ids, `events`, `register_callback`, `set_events`, `set_local_events`, `restart_events` and the rest, with CPython's checks and messages. Every event fires, from the VM and the tree walker alike, with CPython 3.15's arguments: PY_START, PY_RESUME, PY_RETURN, PY_YIELD, PY_THROW, PY_UNWIND, CALL, C_RETURN, C_RAISE, RAISE, RERAISE, EXCEPTION_HANDLED, STOP_ITERATION, LINE, INSTRUCTION, JUMP, BRANCH_LEFT and BRANCH_RIGHT; several tools at once, `DISABLE` (per location, until `restart_events()`), none inside a callback. | Deviations 58 and 59. |
| `_lsprof` (`cProfile`, `profiling.tracing`) | CPython's Modules/_lsprof.c in Python over `sys.monitoring` (tool `PROFILER_ID`): `Profiler(timer, timeunit, subcalls, builtins)` with `enable`, `disable`, `clear` and `getstats` (`profiler_entry`, `profiler_subentry`), so CPython's `cProfile`, `profiling.tracing` and `pstats` run unmodified with CPython's counts and function names | Deviation 62. |
| `faulthandler` | CPython's Modules/faulthandler.c in Python: `enable`, `disable`, `is_enabled`, `dump_traceback` (every thread, in CPython's format, to a file or a descriptor), `dump_traceback_later`, `cancel_dump_traceback_later`, `register`, `unregister`, `dump_c_stack`; `-X faulthandler` and `$PYTHONFAULTHANDLER` | Deviation 60. |
| `_tracemalloc` (`tracemalloc`) | CPython's API (`start`, `stop`, `is_tracing`, `get_traceback_limit`, `get_traced_memory`, `reset_peak`, `clear_traces`, `_get_traces`, `_get_object_traceback`, `get_tracemalloc_memory`), so CPython's `tracemalloc.py` runs; `-X tracemalloc` and `$PYTHONTRACEMALLOC` | Deviation 61: nothing is traced. |
| `time` (calendar side), `_time` | `struct_time`, `gmtime`, `localtime`, `mktime`, `asctime`, `ctime`, `strftime`, `strptime` (CPython's `_strptime`), `timezone`, `altzone`, `daylight`, `tzname`, `tzset`, `thread_time`, `get_clock_info`, in `lib/_time.py`, which `time` loads on first use. `localtime`, `mktime` and `strftime` call the C library. | Under `loup run` local time is UTC and `strftime` is written in Python for the C locale. |
| `help`, `copyright`, `credits`, `license` | What CPython's `site` adds to builtins, made by lib/_loupsite.py over CPython's `_sitebuiltins` the first time a program names one when `site` did not run (not with `-S` or `-I`) | Deviation 42. |
| `BaseExceptionGroup`, `ExceptionGroup` | Builtins (lib/_exceptiongroup.py, loaded when first named): construction with CPython's checks, `message`, `exceptions`, `split`, `subgroup`, `derive`; `except*` splits them across clauses as CPython does |  |

Other standard library modules come from CPython's library on disk
(section 1) when it is installed, and raise `ModuleNotFoundError` when it is
not. Among them, CPython's own `functools`, `enum`, `types`, `operator`,
`heapq`, `bisect`, `string`, `textwrap`, `warnings` and `weakref` run
unmodified over the modules above (`functools` over `_functools`, `heapq`
and `bisect` over the `_heapq` and `_bisect` extensions), with their
pure-Python fallbacks for the operator functions of `_operator`, which
loup-python does not have; so do `struct`, `io`, `contextvars` and
`string.templatelib`. [stdlib-modules.md](stdlib-modules.md) says which of them work.

## 6. Deviations

The complete list of known differences from CPython 3.15. Sections 2.2 and 5.2
give the details.

1. A class namespace has no `__classdictcell__` or `__classcell__` (CPython
   3.14 passes these cells to `__prepare__` namespaces and `type.__new__`).
   The implicit `__class__` cell of a class's methods holds that class for
   good: `nonlocal __class__` in a method can store only the class itself
   back into it (anything else raises `NotImplementedError`) and cannot
   delete it.
   On a class, `getattr(C, name)`
   finds only `mro`, `__subclasses__`, `__instancecheck__`,
   `__subclasscheck__` and `__prepare__` among `type`'s own methods
   (CPython finds all of them, such as `C.__call__`); the others are
   reachable as `type.__call__(C)` and through `super()`.
2. `__del__` is never called, and an unfinished generator, coroutine or
   async generator is never closed when it becomes garbage. Its `finally`
   blocks run only on `close()`, `aclose()` or `throw()`, and CPython's
   "coroutine ... was never awaited" `RuntimeWarning` is never printed.
3. `set`/`frozenset` iterate in insertion order, not hash order.
4. `str` and `frozenset` hashes differ. Numeric, tuple, `None`, `slice` and `range` hashes match.
5. PEP 563 (`from __future__ import annotations`, src/unparse.loup):
   a string's `u` prefix is lost (`u'x'` gives `"'x'"`), private names are
   the mangled ones (`__Y` in class `C` gives `'_C__Y'`), and the
   `annotations` compiler flag of `compile()` is not read.
6. Library deviations listed in 5.2.
7. Speed: the native build is about 3 to 10 times slower than CPython 3.12
   on compute-bound code, and starts faster (2.6 ms for `print(1)`). Under
   `loup run` it is 100 to 300 times slower again (Loup 1.35.0). Long loops
   also use far more memory than CPython, because Loup's native build does
   not yet free loup-python's boxed values (usersguide/loup-notes.md #24).
8. Compile-time `SyntaxWarning`s (src/synwarn.loup and the lexer) are
   CPython's for invalid escapes, `is` with a literal, a likely missing
   comma, `assert` of a tuple, `return`, `break` and `continue` leaving a
   `finally` block, and numbers run into keywords, but they have no column
   offset, an escape in a string inside an f-string's replacement field
   is not reported, and a module loaded from loup-python's cache of
   parsed modules warns no more (as from a `.pyc`).
9. `warnings` is CPython's own module over its pure-Python `_py_warnings`;
   `_warnings` (lib/_warnings.py) hands it the same functions and state,
   so the C module's own behavior differs in details: the default filter
   for `__main__` holds `re.compile('__main__')` where CPython's has the
   string `'__main__'`.
10. `typing.Union` (`types.UnionType`) is a class written in Python
    (`_types`), so `dir()` of it lists `__module__` and its methods are
    Python functions, not slot wrappers. Unions behave as CPython's.
11. Under `loup run` only, `math.erf`, `erfc`, `expm1`, `log1p`, `asinh`,
    `acosh` and `atanh` can differ from CPython in the last digit, because
    `loup run` cannot call the C library (usersguide/loup-notes.md #23).
12. Lazy imports: there is no `sys.lazy_modules`,
    `sys.set_lazy_imports`, `sys.get_lazy_imports` or lazy-imports filter,
    no `-X lazy_imports` option or `PYTHON_LAZY_IMPORTS`, and a module's
    `__lazy_modules__` list is ignored (its imports stay eager).
13. There is no `sys.set_asyncgen_hooks` and no coroutine origin tracking
    (`cr_origin` is `None`).
    `types.coroutine` marks generator functions only; it returns other
    callables unchanged.
14. Code objects carry no bytecode: `co_code` holds an instruction
    stream made for tools that scan it with `dis` (as
    `inspect.getclosurevars` does), CPython's `RESUME`, then one
    `LOAD_GLOBAL`, `LOAD_NAME`, `LOAD_ATTR`, `STORE_GLOBAL`, `STORE_NAME`,
    `STORE_ATTR`, `IMPORT_NAME` or `IMPORT_FROM` (with CPython's opargs
    and caches) for each name the code uses, in order, and a final
    `LOAD_CONST`/`RETURN_VALUE`; it is not the code that runs, and
    `co_exceptiontable` is empty. `co_stacksize` is an estimate (the
    deepest nesting of expressions), and there is no `co_linetable`.
    `co_positions()` and `co_lines()` list loup-python's own instructions
    (two code units each, with CPython's positions for them), so their
    number and order differ from CPython's (and from `co_code`'s), and so
    does `tb_lasti`; a position that only the tree walker reached is
    listed after the instructions. `exec` and `eval` take `compile()`'s
    code objects and those of functions without free variables.
    `__code__` can be set only to a
    `replace()` of the function's own code. `co_varnames` lists locals in
    order of first assignment (CPython: first use), so the order can
    differ when a name is read before it is bound.
15. A builtin type's `__dict__` (a `mappingproxy`) lists its methods as
    new function objects on each read (they compare equal to
    `getattr(T, name)`, which is the same object on each lookup, but are
    not it). Private names (`__x` in a class
    body) are mangled as in CPython.
16. A builtin type's methods are builtin functions: `list.append`,
    `int.__add__` and `(1).__add__` are `builtin_function_or_method`
    (CPython: `method_descriptor`, `wrapper_descriptor` and
    `method-wrapper`), so their reprs differ (`<built-in function append>`
    for CPython's `<method 'append' of 'list' objects>`) and `isinstance`
    with `types.MethodDescriptorType`, `types.WrapperDescriptorType` or
    `types.MethodWrapperType` is false. Their `__module__` is None, where
    CPython's method descriptors, slot wrappers and method-wrappers have
    none (as builtin functions without one, `doctest` could not place
    them); an error naming one of these types names
    `builtin_function_or_method`.
17. Loup strings cannot hold lone surrogates, so a `str` stores U+D800 to
    U+DFFF as the unassigned code points U+DD800 to U+DDFFF (plane 13).
    A string that really holds one of those code points (from `chr()`, a
    `\U` escape or decoding) reads back as the surrogate, and strings with
    surrogates sort after characters from U+E000 up to U+DD7FF (CPython
    sorts them before).
18. Weak references never expire, because loup-python frees no object yet
    (usersguide/loup-notes.md #24): `weakref.ref` always returns its
    object, callbacks never run, `WeakValueDictionary`, `WeakKeyDictionary`
    and `WeakSet` keep every entry, and `getweakrefcount` counts every
    reference made. A `finalize` runs when called or at exit.
19. Threads (section 2.1). The running thread gives up the global
    interpreter lock at the check points where signals are looked at
    (every 4096 backward jumps, calls or tree-walker blocks; deviation 32),
    so a thread asking for it waits a switch interval plus up to that many
    steps of the running thread, and a long C-level operation (a big sort,
    a regex match) keeps it, as in CPython. Locks let a thread that comes
    first take a released lock, unless a waiter has waited 1 ms, which is
    then handed it (CPython's `PyMutex` rule). The main thread waits for a
    lock, or sleeps, in 20 ms slices while other threads exist, so a
    signal handler or `_thread.interrupt_main()` runs up to 20 ms late
    there. A thread that imports a module another thread is still
    importing waits for it (polling every 200 µs), and gets it as it is
    when that would deadlock, as CPython does. Idents are `pthread_self()`
    values; OS threads are detached, so an ended thread's ident may be
    reused at once (CPython keeps it until the thread is joined). New
    threads get a 16 MiB stack unless `threading.stack_size()` set one.
    An exception in a thread is printed from threading's
    `_bootstrap_inner` frame down, as in CPython, and an exception in a
    `start_new_thread` function goes to `sys.unraisablehook`.
    `sys._current_frames()` makes each thread's top frame object when it is
    called; `sys._settraceallthreads`/`_setprofileallthreads` set the
    function in every thread (deviation 31). A
    thread name that the OS cut inside a UTF-8 character ends in `?`
    where CPython has a surrogate (deviation 17). Weak references never
    expire, so `threading._dangling` keeps ended threads and a
    `_DummyThread` is never dropped from `threading._active`; and since
    nothing is freed, each lock operation leaves a few hundred bytes
    behind (a million-operation queue workload grows by gigabytes). At
    exit, after the `atexit` functions, a daemon thread that takes the
    lock stops, and the process ends with `_exit()` if one is still there.
    Under `loup run`, which cannot call the C library, no thread starts
    (`RuntimeError`), and acquiring a held lock without a timeout raises
    `RuntimeError` instead of blocking forever.
20. Under `loup run`, which cannot call the C library, a script given by a
    relative path is found from the `PWD` environment variable, and so is
    `os.getcwd()`; `posix.chdir`, `symlink` and `link` raise `OSError`.
    Native builds use the C library.
21. `posix` has no `_fcopyfile` (shutil copies without it) and no
    `_path_normpath`. Under `loup run`, `dir_fd`, `follow_symlinks=False`
    and the other options of the C library's `*at()` calls raise
    `NotImplementedError`. `readv` and `preadv` read once and fill the
    buffers in turn. `pidfd_open`, which CPython has only on Linux,
    exists on Darwin too: it is a kqueue that becomes readable when the
    process exits, which lets asyncio watch child processes without a
    thread. `os.environ`, `putenv` and `unsetenv` change the environment
    programs loup-python starts get (subprocess, `os.system`, the exec and
    spawn functions), not the C library's. Bytes paths must be UTF-8
    (deviation 49). Processes, `select`, `fcntl`, `resource` and sockets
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
22. A `sentinel` keeps its repr in a visible `_sentinel_repr` attribute and
    has an attribute dict; CPython's has neither.
23. `sys.audit` calls the hooks `sys.addaudithook` added, but loup-python
    raises no audit events itself (CPython raises them for `open`, `exec`,
    imports and more). `sys.flags` is set from the command line (section
    1), with `hash_randomization` 0 (deviation in section 3: `str` hashes
    are not randomized).
24. `encodings` holds the codecs listed in section 5.2. The other 8-bit
    codecs come from CPython's library on disk (section 1), and raise
    `LookupError` without it; the CJK codecs and `bz2_codec` fail, and
    `zlib_codec` works natively only. The codec registry is set up when it is first used rather
    than at startup, so `encodings` is not in `sys.modules` before then.
25. `_loup` is loup-python's own module (section 5.1), listed in
    `sys.builtin_module_names`.
26. A PEP 695 annotation scope inside a class body does not see the class's
    names: `class A: k = int` then `def m[T: k](self)` or `type X = k`
    raises `NameError` when the bound or value is evaluated (CPython reads
    them through `__classdict__`). Calling a type alias raises
    `TypeError: 'TypeAliasType' object is not callable` (CPython names it
    `typing.TypeAliasType`).
27. Syntax trees and SyntaxErrors come from loup-python's own parser for
    them (src/astparse.loup), written after CPython's grammar; the
    interpreter itself runs on a different tree. A tree given to
    `compile()` is checked as CPython checks it, then written out as tokens
    for that parser, so its code objects are those of the equivalent
    source. The differences:
    - Identifiers are not NFKC-normalized (`ｗｉｄｔｈ` stays as written),
      and the non-ASCII characters an identifier may hold are approximated
      without `unicodedata`; `\N{...}` escapes are not supported.
    - The rarer SyntaxErrors can differ from CPython's in message or
      position; `tools/ast_diff.py` and the `ast_errors` test list the
      common ones that match.
    - `compile()` of source raises the errors CPython's symbol table and
      compiler report (src/symcheck.loup and the parser), with their
      messages and, mostly, positions. Some of the compiler's errors come
      from loup-python's parser (`return`, `break` and `continue` in the
      wrong place, `await` outside an async function), so when a source
      holds several errors one of these can be reported ahead of a
      symbol table error or of an earlier compiler error (CPython:
      `*a = 1` then `break` reports the starred target). A pattern
      error's position is found on the `case` line, and is missing when
      the pattern goes on to later lines.
    - `feature_version` rejects the syntax CPython checks from Python 3.8
      on (assignment expressions, positional-only parameters, `match`,
      `except*`, type parameters and their defaults, `type` statements,
      t-strings, `except` without parentheses), not the checks for 3.4 to
      3.7 (`async`, `@`, variable annotations).
    - With `type_comments`, a type comment where CPython's grammar has no
      place for one is ignored instead of being a SyntaxError.
    - A tree whose keyword argument, lambda parameter or `global` name is a
      keyword (`True`, `None`, ...), which CPython compiles, raises a
      SyntaxError, since it cannot be written as source.
    - A tree nested more than 1200 levels deep raises `RecursionError` in
      `compile()` (CPython goes deeper, to its C stack limit).
    - A SyntaxError raised by `compile()` or `ast.parse` inside an `except`
      block has no `__context__` (as for every error the interpreter itself
      raises there).
28. The library's stand-ins for CPython's C functions (`posix` and the
    others in `lib/`) are Python functions, so a missing or extra argument
    gets Python's message ("open() missing 2 required positional
    arguments: 'path' and 'flags'"), not Argument Clinic's ("open()
    missing required argument 'path' (pos 1)"). `_codecs` gives Argument
    Clinic's.
29. The import system is importlib's (section 1), with these differences.
    There are no frozen modules (`__hello__`, `__phello__`) and no C
    extension modules (`_imp.extension_suffixes()` is `[]`). The cache
    files are loup-python's own (`.lpc`, a syntax tree with
    loup-python's bytecode, which `SourceLoader.get_code` reads and
    writes through the native import): no `.pyc` is ever written or read, so `py_compile`,
    `compileall`, `zipimport` on `.pyc` files,
    `modulefinder` (it scans bytecode) and code objects passed to
    `marshal` do not work; `spec.cached` still names the `.pyc`
    `cache_from_source` gives. loup-python's own modules (section 5.2) are
    loaded by `importlib.machinery.EmbeddedLoader`, with `<lib>/name.py` as
    their origin and `__file__` and no `spec.cached`; `importlib.resources`
    cannot read files of those packages. `sys.path` has no `python315.zip`
    or `lib-dynload` entry. `test.support.import_fresh_module` with
    `_frozen_importlib` blocked gets the same machinery (there is no
    separate pure-Python copy).
30. `io`: the standard streams `sys.stdin`, `sys.stdout` and `sys.stderr`
    are loup-python's own objects, which print as CPython's
    `<_io.TextIOWrapper name='<stdout>' ...>` but are not instances of
    `io.TextIOWrapper` or `io.TextIOBase`, and cannot seek. Their
    `buffer`s (`_io.BufferedWriter`, `_io.BufferedReader`) are native too:
    they have no `raw`, a write through one goes out at once after the text
    stream's pending text, and stdin's reads its lines as bytes. Files are Python objects (CPython's `_pyio`), so file I/O is
    slower than CPython's C, and importing `_io` takes about 2 ms (5 ms
    with `posix`) on a program's first `open()`. A UTF-8 text file decoded
    in pieces reports an invalid byte sequence that is cut at a piece's
    end one read later than CPython. Streams are never finalized: a file
    left open is flushed and closed at exit, after the atexit handlers
    (CPython closes it as soon as it is garbage). A `TextIOWrapper` gathers
    UTF-8 writes as the C module does, but notices a buffer closed under
    it only at the next flush, not at the write.
31. `sys.settrace` and `sys.setprofile` are built on `sys.monitoring`, as
    in CPython (its tools 7 and 6), in the bytecode VM and the tree walker:
    the events (generators' 'call' at each resume, 'opcode',
    `f_trace_lines`, `f_trace_opcodes`, a trace function that returns
    None or raises), `sys.call_tracing`, per-thread functions and setting
    `f_lineno` follow CPython 3.15, so its `bdb`, `pdb`, `trace` and
    `profile` run unmodified; deviations 66 to 73 list the differences.
    `sys.getrefcount` returns 2.
    `sys.implementation.name` is `loup_python`, so CPython's tests marked
    `@cpython_only` are skipped.
32. Signals: for a signal with a Python handler (SIGINT has one from the
    start), loup-python installs a C handler that does nothing, and a
    kqueue filter (EVFILT_SIGNAL) that records the signal. The interpreter
    reads the kqueue every 4096 backward jumps, calls or tree-walker
    blocks, and when a C call fails with EINTR, and then runs the handlers
    in the main thread, so a handler runs up to 4096 loop iterations later
    than in CPython (about a millisecond). Interrupted calls are retried
    unless a handler raises (PEP 475), and `time.sleep` waits on the
    kqueue. Under `loup run`, which cannot call the C library, handlers
    run only for signals the program sends itself. `SIG_IGN` and `SIG_DFL`
    reach the C library, and SIGPIPE and SIGXFSZ are ignored from the
    start, as in CPython (a write to a closed pipe raises
    `BrokenPipeError`). The kqueue is Darwin's: a Linux build needs
    another way (signalfd), as it needs other C library bindings
    (deviation 21).
33. `type.__flags__` has CPython's bits for a plain class (`0x561c` for a
    user class, `0x1502` for a builtin), the subclass bits and
    `Py_TPFLAGS_IS_ABSTRACT`, but not every bit CPython sets for builtin
    types.
34. `gc` is loup-python's own (lib/gc.py). loup-python frees no object
    (usersguide/loup-notes.md #24), so `gc.collect()` finds nothing and
    returns 0 (after running `gc.callbacks`); `get_objects()` and
    `get_referrers()` return empty lists, because objects cannot be
    enumerated; `get_referents()` covers containers and instances only. The
    collector's state (enabled, thresholds, debugging flags) is kept and
    reads back.
35. Processes and sockets. `_posixsubprocess.fork_exec` waits until the
    child has run its program (or failed) before it returns, and writes
    CPython's error report for subprocess itself; `close_fds` closes the
    descriptors the parent had open when it was called. `_socket` has no
    `sendmsg`, `recvmsg`, `sethostname` or `CAPI`, and a socket left open is
    not closed or warned about when it is garbage (nothing is collected,
    deviation 34). Descriptor numbers are one higher than CPython's: the
    scratch file loup-python reads C memory through is descriptor 3
    (usersguide/loup-notes.md #26). An unhashable `select.kevent` is named
    `kevent` in the TypeError (CPython: `select.kevent`).
36. `unicodedata`'s types are extension types (section 5.1a), so some
    details of CPython's C types differ: `UCD`, `Segment` and
    `GraphemeBreakIterator` can be subclassed and copied (CPython: "not an
    acceptable base type", "cannot pickle"), a method taken from the class
    prints as a built-in function, `UCD.unidata_version` is a property, and
    `dir()` of an instance lists `__getattr__`. `_ucnhash_CAPI` is no
    capsule but an object with `getname(code, with_alias_and_seq)` and
    `getcode(name, with_named_seq)`, the C API that `namereplace` uses.
    `\N{...}` in source code does not depend on the `unicodedata` module,
    so it works even with `sys.modules['unicodedata'] = None` (CPython:
    "\N escapes not supported (can't load unicodedata module)"). The first
    `lookup()` or `\N{...}` of a process builds the name index (about
    10 ms natively).
37. PEP 649/749: the `__annotate__` functions of functions, classes and
    modules are made when first needed, not by the compiler. A module's or
    class's `__conditional_annotations__` holds the lines of the annotated
    assignments that ran, not their indices; a class's set is kept out of
    its `__dict__`, and its `__annotate__`'s `__classdict__` cell holds the
    class namespace. Annotations in parentheses (`(x): int`) count as
    simple. A function made by `types.FunctionType` with another globals
    dict runs on the tree walker (a generator or coroutine function on the
    VM, deviation 63).
38. Ints, floats, complex numbers, strs and bytes are values, not
    objects: two equal ones are the same object (`"".join(["a", "b"]) is
    "ab"`, `int("100000") is int("100000")` and `float("nan") is
    float("nan")` are true; CPython: false), so `(float("nan"),) ==
    (float("nan"),)` is true too. Tuples and frozensets keep their
    identity.
39. `mmap`, `memoryview` and `readline`. A `memoryview` (or another
    buffer) of an `mmap` holds a copy of its bytes: writing through it does
    not change the mapping. Because loup-python frees no object (deviation
    34), a `memoryview` never pins its object: resizing a `bytearray`, an
    `array` or `io.BytesIO` with live views, or closing an `mmap`, never
    raises `BufferError`. `memoryview.cast` takes the native single-character
    formats; a multi-dimensional view supports `tolist`, `tobytes`, `hex`,
    `==` and indexing by a tuple, as in CPython, but not item assignment. `readline` is loup-python's own module without libedit:
    `input()` reads a plain line, with no editing, completion or
    automatic history; the completer and the hooks are kept but never
    called, and `parse_and_bind` and `read_init_file` do nothing. The
    history and its file (libedit's format) work.
40. Pickling and copying. The builtin iterators (of lists, tuples, ranges,
    strings, bytes, dict views, sets, sequences, callables, `reversed`) are
    one type, `iterator`, whose `__reduce__` and `__setstate__` are those
    CPython gives each iterator type (`type(iter([]))` is not
    `list_iterator`, and `type(it).__dict__` lists `__reduce__` only).
    `deque` and the other
    library classes written in Python without `__slots__` keep their
    fields in their `__dict__`, which their `__reduce__` leaves out. There is no
    `method_descriptor` type: `list.append` and `[].append` are both
    `builtin_function_or_method`, and `int.__new__ is int.__new__` is
    false. `pickle` runs CPython's pure-Python pickler (no C `_pickle`).
41. The interactive loop (`-i`, or no program with a terminal on stdin) is
    CPython's basic REPL (src/repl.loup), on a terminal too: prompts from
    `sys.ps1` and `sys.ps2`, `$PYTHONSTARTUP`, `sys.displayhook` and `_`,
    CPython's messages for syntax errors and exceptions, but no line
    editing, history, completion, colors or the 3.13 REPL's commands. An
    expression statement inside a block (`for x in y: x`) does not show
    its value.
42. importlib's machinery is installed when a program first uses it
    (about 5 ms), not at startup: until then `sys.modules` has no
    `_frozen_importlib`, natively loaded modules have their `__spec__` and
    `__loader__` made when first read (`vars()`, `globals()` and
    `__dict__` hold them once the machinery is installed), and
    `sys.path_importer_cache` holds only the entries importlib's
    `PathFinder` added. `exit` and `quit` are builtin functions whose repr
    is `_sitebuiltins.Quitter`'s ("Use exit() or Ctrl-D (i.e. EOF) to
    exit"), also with `-S`. When `site` did not run, `help`, `copyright`,
    `credits` and `license` are made as `site` makes them the first time
    a program names one (lib/_loupsite.py), so `dir(builtins)` lacks them
    until then.
43. Command line: `$PYTHONIOENCODING` is read but the standard streams stay
    UTF-8; `-v` and `$PYTHONVERBOSE` print no import trace and `-X
    importtime` no timings; `-b` and `-bb` set their warning filter, but
    loup-python raises no `BytesWarning`; `-u` streams have no
    `write_through`; `-d`, `-R` and the `-X` options other than `dev`,
    `utf8`, `int_max_str_digits`, `faulthandler` and `tracemalloc` only show in `sys.flags` and
    `sys._xoptions`. `-VV` prints `Python 3.15.2 (loup-python) [Loup]` (`sys.version`,
    in the form CPython's has, which `platform` parses:
    `platform.python_implementation()` is `'CPython'`), and the
    usage text names the executable as CPython does.
44. `marshal` cannot write or read code objects (`ValueError:
    unmarshallable object`; loup-python's code objects hold no CPython
    bytecode), so `.pyc` files cannot be made or loaded. CPython flags an
    object for sharing (FLAG_REF) when its reference count is above one,
    which loup-python cannot see; lib/marshal.py guesses it as a constant
    in the source would have it, so a value built at run time can come out
    flagged differently. The output reads back the same either way.
45. A Loup extension function's argument errors are those of a function
    defined in Python (`f() takes 2 positional arguments but 3 were
    given`), where CPython's C functions word some differently (`f expected
    2 arguments, got 3`), unless the module binds its functions as
    Argument Clinic does: `binascii`, `cmath` and `_bisect` do, with
    Argument Clinic's messages ("f() missing required argument 'x' (pos
    2)", "m.f() takes no keyword arguments") and "Did you mean"
    suggestions. `_heapq`, `_json`, `_random`, `_sha2` and `unicodedata`
    check their own arguments and give CPython's messages, but for the
    methods of `_random` and `_sha2` types. Extension modules have no
    `__loader__` or `__spec__`. `_bisect` treats loup-python's
    `collections.OrderedDict` and `defaultdict`, which are Python classes,
    as sequences, as it does a dict subclass written in Python; CPython's
    are C types, "not a sequence".
46. `random.getrandbits(k)` and `_random.Random.getrandbits` raise
    `MemoryError` for `k` above 2**24 (16777216): building an int from its
    words is quadratic in its size in loup-python. Below the cap results
    equal CPython's.
47. Under `loup run` only, `math.fma`, `math.hypot`, `math.dist`,
    `math.cbrt`, `cmath` and `statistics.NormalDist` can differ from
    CPython in the last digit: `loup run` cannot call the C library's
    `fma` and `cbrt`, and CPython's C compiler contracts `a*b+c` into one
    fused multiply-add (usersguide/loup-notes.md #23). `math.signbit` of
    a NaN can be wrong there too.
48. `compile(..., 'single')` accepts several statements (CPython raises
    `SyntaxError`), and executing the code displays only top-level
    expression statements: one inside a compound statement
    (`for x in xs: x`) displays nothing.
49. Bytes that are not UTF-8 in `sys.argv` and `os.environ` become U+FFFD
    rather than surrogate escapes (`os.fsencode(sys.argv[1])` does not give
    the original bytes back), and a bytes path given to `os` must be UTF-8.
50. A `RecursionError` from recursion inside the interpreter's own code
    (nested containers being compared, hashed or printed, `_json` nesting,
    a `__call__` that is itself a callable object) says "maximum recursion
    depth exceeded while ..." ("... while decoding a JSON array from a
    unicode string", "... while calling a Python object"), where CPython
    3.15 reports the C stack it used ("Stack overflow (used 8144 kB) while
    ..."). That recursion stops 15000 levels deep natively and 1000 under
    `loup run`, whose interpreter overflows its native stack sooner (a
    crash, not a `RecursionError`, if Python recursion has already used
    much of it). Python recursion that nests the interpreter natively (a
    call through an object's `__call__`, a property, `__getattr__`, a
    builtin calling back) raises "Stack overflow (used N kB)", as
    CPython's does, once less than 256 KiB of the thread's stack is left
    (measured natively only); the message has no " while calling a Python
    object", and a property's getter, which CPython runs as an inlined
    frame that reaches the recursion limit instead, nests too.
    `import_fresh_module` of `_json` (or of another extension module)
    gives a module whose types are the first import's.
51. `_symtable` (section 5.2) is Python: about 30 ms for a 500-line
    module natively, 50 times CPython's time. An entry's `id` is a
    unique int, not the address of its syntax tree node, and the entry
    type has no member descriptors (`type(entry).name` raises
    `AttributeError`). Wrong argument counts give a Python function's
    message. A SyntaxError's `text`, read from the named file, ignores
    the file's coding cookie. As for `compile()` (deviation 27),
    identifiers are not NFKC-normalized and no SyntaxWarning is emitted.
    `symtable()` raises every scope error symtable.c raises, as
    `compile()` does (deviation 27).
52. A code object's `co_cellvars` and `co_freevars` can differ from
    CPython's (and from what `symtable` reports) where the results do
    not: an inlined comprehension's iteration variable captured by a
    closure inside it is no cell of the enclosing function
    (`[lambda: x for x in xs]`: CPython has `co_cellvars == ('x',)` and
    the lambda's `co_freevars == ('x',)`), and a method using `super()`
    or `__class__` has no `__class__` in `co_freevars`. An assignment
    expression's target in a comprehension comes after the iteration
    variable in `co_varnames` (CPython: before).
53. Frames: a running frame's `f_lasti` is -1 (there are no bytecode
    offsets, deviation 14; a traceback entry's returned frame has its
    `tb_lasti`, and the frame of the event a trace function or monitoring
    callback is called for has one: deviation 67). `FrameLocalsProxy`
    (`lib/_framelocals.py`) is a Python class, so its methods are Python
    functions rather than slot wrappers. A function frame's `f_locals`
    leaves out the variables of a list, set or dict comprehension running
    in it (`locals()` called inside the comprehension has them).
54. A function's cells are made when its `__closure__` is first read (and
    kept), so two functions closing over the same variable have different
    but equivalent cells (CPython: one cell object).
55. In code that `exec()` or `eval()` runs with separate locals (or with a
    function's snapshot of them), generator expressions read those locals
    as list, set and dict comprehensions do; CPython inlines only the
    comprehensions, so its generator expressions raise `NameError` for
    them.
56. Traceback positions (PEP 657) come from loup-python's own parser,
    and a few differ from CPython's, which changes or drops the `~~~^^^`
    line under the source: literals, displays and f-string replacement
    fields have no position of their own, so an error inside an f-string
    field or a `[*x]` display is shown at the whole statement; an error
    unpacking a `for` loop's or comprehension's target has no markers
    (CPython marks the target); `with 5:` raises `AttributeError` at the
    expression (CPython: `TypeError`); the entry of a frame whose `class`
    statement failed shows the statement's first line (CPython: the whole
    statement, body included).
57. A traceback entry's frame object (`tb_frame`) is the frame's own
    object while the frame runs (`tb.tb_frame is sys._getframe()` holds).
    For a frame that has returned before `tb_frame` is first read, it is
    a finished frame made from what the exception saw as it passed:
    `f_locals` holds the frame's variables then, `f_lineno` is the
    entry's `tb_lineno` (CPython's is the frame's last line, which
    differs when a `finally` block or a `with` statement's exit ran after
    it), and `f_back` is the caller while the caller still runs (else
    None). Such a frame is told from a later run of the same code at the
    same depth only by what runs there, so an entry kept until the same
    function runs again at the same depth reads that run's frame.
58. `sys.monitoring` callbacks get offsets in loup-python's own bytecode
    from the VM (even numbers, as in CPython, but not CPython's values),
    and 0 from the tree walker (`LOUP_PYTHON_VM=0`, and the code the VM
    does not compile). They are consistent: a JUMP's or BRANCH's
    destination is the next event's offset, and `DISABLE` turns one
    location off. INSTRUCTION fires for loup-python's instructions, which
    are not CPython's; in the tree walker, `DISABLE` turns an event off for
    a whole line of a code object. Line numbers are CPython's.
59. `sys.monitoring` events that differ from CPython 3.15's: a generator
    expression's CALL gets the iterator of its outermost iterable (CPython:
    the iterable); `list()`, `tuple()`, `set()`, `all()` and `any()` of a
    generator expression are calls (CALL, C_RETURN), where CPython compiles
    a loop (STOP_ITERATION); a `class` statement fires no CALL or C_RETURN
    of `__build_class__` (its body's PY_START and PY_RETURN fire); an
    exception leaving a comprehension fires no RERAISE and
    EXCEPTION_HANDLED of CPython's inlined-comprehension cleanup; a `break`
    ending a `while True:` body fires a JUMP, and a `return` that both a
    `break` and the end of a `for` loop reach fires LINE after the loop
    ends (CPython lays these blocks out differently); a generator dropped
    unfinished is never closed (deviation 34), so it fires no events then.
    The Python functions of loup-python's stand-ins for CPython's C modules
    in `lib/` (`_io`, `_thread`, `_collections`, `posix`, ...) report as C
    functions (CALL and C_RETURN, no events inside; profilers see built-in
    functions, and `f_back` passes over their frames while a trace or
    profile function is set); Python code they call back fires its events.
    Those of `_monitoring`, `_lsprof`, `faulthandler` and `_tracemalloc`
    also hide the Python code they call.
60. `faulthandler.enable()` installs no handler for fatal signals
    (SIGSEGV, SIGFPE, SIGABRT, SIGBUS, SIGILL): a Loup program cannot make
    a C function to install, and interpreter code cannot run while one is
    delivered, so a real fatal signal kills the process with no traceback
    (`faulthandler._sigsegv()` and the other test helpers write the report
    `enable()` asked for, then die by their signal). There is no C stack:
    `dump_c_stack()` and the fatal reports write CPython's `<cannot get C
    stack on this system>`. `register()` installs a Python signal handler,
    which writes the traceback when the interpreter next checks for
    signals (deviation 32) and shows in `signal.getsignal()`.
    `dump_traceback_later()`'s watchdog is an interpreter thread, left out
    of the dumps, and so are the frames of loup-python's stand-ins for C
    modules.
61. `tracemalloc` traces nothing: loup-python's objects live in the Loup
    runtime's memory, which has no allocation hook, so `start()` records
    only that tracing is on and the traceback limit; snapshots are empty,
    `get_traced_memory()` is `(0, 0)` and `get_object_traceback()` is
    `None`.
62. `_lsprof` is Python over `sys.monitoring`, so profiling is slow: a
    profiled call costs about 20 microseconds natively, and call-heavy code
    runs 50 to 170 times slower under `cProfile` (CPython: 4 to 7 times).
63. A generator or coroutine function made by `types.FunctionType` with
    globals that are a dict subclass reads the dict's items directly, not
    through the subclass's `__getitem__` (other functions use it, as
    CPython does for non-exact dicts).
64. `_remote_debugging`, which reads another CPython process's memory
    (`python -m asyncio ps PID`, `python -m profiling.sampling`), has
    CPython's names and result types, but every call that would inspect a
    process raises `RuntimeError`; `is_python_process()` is `False` and
    `zstd_available()` `False`.
65. Top-level await code (`PyCF_ALLOW_TOP_LEVEL_AWAIT`) runs as an
    `async def <module>()` function that declares every name the module
    level binds global: given separate locals, `eval()` binds them in the
    globals, and `locals()` at its top level is the function's. Its
    traceback entries name the frame `<module>`, as CPython's do.
66. Setting a frame's `f_lineno` (deviation 31) works, with CPython's checks
    and messages (its `frame_setlineno` algorithm, ported in
    src/tracing.loup), in the function frames the bytecode VM runs, from a
    'line' trace event or a LINE, JUMP or BRANCH monitoring callback. It
    raises `ValueError` in frames the tree walker runs
    (`LOUP_PYTHON_VM=0`, code the compiler does not cover), in module and
    class code, from a generator's 'call' at a resume and from its
    'return' at a yield (CPython allows those two), and where loup-python
    cannot work out the stack ("can't jump here: ..."). A backward jump
    over a list comprehension warns about no comprehension variable
    (CPython inlines comprehensions).
67. The `f_lasti` of the frame whose event is reported is an offset in
    loup-python's bytecode whose line in `co_lines()` is the frame's
    `f_lineno`; where no instruction has that line, `co_lines()` and
    `co_positions()` gain an entry past the code's end for it. Other
    running frames have -1 (deviation 53).
68. Line events within a statement: a call whose arguments are on lines
    of their own fires LINE for the call's first line only (CPython: for
    each argument's line and the call's line again), and a decorated `def`
    or `class` fires its events on the first decorator's line (the syntax
    tree keeps no line of the keyword), so CPython's LINE events for the
    keyword's line and for each decorator applied are missing.
    `trace --count` counts lines accordingly.
69. A generator dropped unfinished is never closed (deviation 34), so no
    'call', 'exception' or 'return' event (and no profile 'call' and
    'return') fires for its close, and `__del__` methods do not run under
    a trace function.
70. In the tree walker (`LOUP_PYTHON_VM=0`) 'opcode' events fire where a
    line starts and after each call returns (the tree walker has no
    instructions: deviation 58), and `f_lineno` cannot be set
    (deviation 66).
71. `eval()` and `exec()` with a frame's `FrameLocalsProxy` for locals
    (as pdb passes) run over a dict of its items, whose changes are written
    back to the frame afterwards; CPython looks names up in the proxy as
    the code runs. Other mappings are used as CPython uses them.
72. `trace`: `--listfuncs` and `--trackcalls` name methods without their
    class (`gc.get_referrers` finds nothing, deviation 34), and writing
    the results fails with `FileNotFoundError` once a module embedded from
    `lib/` (`<lib>/random.py`, ...) has counts, as those have no file.
    `profile`: `python -m profile -o FILE script.py` fails to write the
    stats, whose simulated call is keyed by the script's code object
    (deviation 44).
73. `pdb`: `break function` stops at the line of the function's third
    instruction (pdb reads `dis` of the stand-in `co_code` against the
    compiled code's `co_positions()`), the `$name` convenience variables
    are a syntax error (`tokenize` differs), and a call spread over
    several lines stops once (deviation 68).
74. Builtin types, their methods and the functions of `builtins`,
    `math`, `time`, `sys` and the other modules loup-python makes builtin
    have CPython 3.15's docstrings and `__text_signature__`s (tables
    `tools/gen_typedicts.py` generates into src/typedicts.loup), as do the
    getset and member descriptors of builtin types (`complex.real`,
    `memoryview.ndim`). The classes and functions of the modules written in
    Python that stand in for C modules (`_collections.deque`,
    `itertools.chain`, `_functools.partial`, section 5.2) have
    loup-python's own docstrings, which differ from CPython's, and some
    of their methods have none.
75. A `class` statement makes its class without calling
    `builtins.__build_class__`, so replacing that has no effect. Called
    directly, `__build_class__(func, name, *bases, **kwds)` resolves the
    bases, prepares the namespace, runs `func` and calls the metaclass;
    `func`'s names are its own locals, as in CPython for a function that
    is not a class body. Code that `exec()` runs with a `__builtins__`
    mapping lacking `__build_class__` still cannot define a class
    (CPython's `NameError`).
76. A subclass of `super` takes its arguments explicitly: called with
    none inside a method (`mysuper()`), it raises `RuntimeError: super():
    no arguments` where CPython's `super.__init__` finds the method's
    `__class__` cell and first argument. `super.__init__` cannot set up a
    `super` object a second time (`super.__init__(s, C, x)` on an existing
    one raises `NotImplementedError`); an instance of a subclass is
    initialized by it as in CPython.
77. A class's `__dict__` holds only str keys. A namespace given to
    `type(name, bases, ns)` (or a metaclass's `__new__`) with another key
    gives CPython's `RuntimeWarning` ("non-string key in the __dict__ of
    class ...") and the key is left out, where CPython keeps it.
78. A `class` body may bind `__qualname__` to a property, which becomes
    the instances' `__qualname__` (the class keeps its own); CPython
    raises `TypeError` ("type __qualname__ must be a str"). loup-python's
    library classes standing in for C types (`typing.Union`) give their
    instances a `__qualname__` this way. Any other non-str value raises
    as in CPython. The class statement does not put `__classcell__` (or
    `__classdictcell__`) in the namespace a metaclass's `__new__` sees:
    `__class__` and `super()` find the class without the cell.
79. A `str` subclass's instance assigned to a class's `__name__` or
    `__qualname__` is kept as a plain `str`: the attribute then reads back
    as `str`, where CPython gives the instance assigned.
80. `_functools` (section 5.2) is Python: `partial.func`, `args` and
    `keywords` are descriptors of a Python class, not
    `member_descriptor`s; a `KeyWrapper`'s errors name its type
    `KeyWrapper` (CPython: `functools.KeyWrapper`); the methods
    `cache_info` and `cache_clear` have no `__text_signature__`; and a
    call through a partial object or a cached function adds a Python frame
    (shown in tracebacks as `<lib>/_functools.py`), so recursion through a
    cached function takes two frames a level and reaches the recursion
    limit in half the calls, as with CPython's pure-Python `lru_cache`.
    Keyword names
    unpacked from a mapping (`f(**{key: value})`) whose keys are
    instances of a `str` subclass reach the function as plain `str`s: the
    subclass's `__hash__` and `__eq__` are not called again, and the
    function's `**kwargs` holds `str` keys (CPython keeps the instances).
81. A tuple remembers its hash and, separately, its key in dicts, so its
    items' `__hash__` runs once for `hash()` and once for dict and set
    operations (CPython 3.15: once in all).
82. `pyexpat` (section 5.2) is Python over `_loupxml`. Its parser's
    methods are Python functions: `type(p.Parse)` is `method` (CPython:
    `builtin_method`), a wrong number of arguments gives Python's message
    ("xmlparser.Parse() missing 1 required positional argument: 'data'";
    CPython: "Parse() takes at least 1 positional argument (0 given)"),
    and `inspect.signature` works on all of them (CPython raises
    `ValueError` for `ExternalEntityParserCreate`). `dir(XMLParserType)`
    lists the class's private helpers (`dir()` of a parser leaves them
    out), the module has a `__file__`, and `expat_CAPI` is absent.
    `GetInputContext()` in a UTF-16 document returns the context in
    UTF-8, as the parser reads UTF-16 converted (CPython: the UTF-16
    bytes).
83. There is no `_elementtree` (it needs `pyexpat.expat_CAPI`), so
    `xml.etree.ElementTree` runs its Python `Element`, `XMLParser` and
    `TreeBuilder`, as CPython does without the C module. A target's
    `data()` then receives the text between two other events joined in
    one call (the Python `XMLParser` sets `buffer_text`), where
    `_elementtree` calls it for each piece expat reports.
84. `_csv` (section 5.2) is Python. Its functions and the writer's methods
    are Python functions, so a wrong number of arguments gives Python's
    message ("get_dialect() missing 1 required positional argument:
    'name'"; CPython: "get_dialect() missing required argument 'name'
    (pos 1)"), they have no `__text_signature__`, and `dir(_csv)` and
    `dir()` of a reader or writer also list private names. The reader
    and the writer run in Python: natively, 50,000 plain rows through
    `io.StringIO` take about 50 times CPython's time to read and 60
    times to write (about 1.1 s and 1.5 s), and 20,000 rows with quoted
    fields about 200 times (about 2.5 s each way).
85. Assigning `C.__eq__` after the class statement makes `C`'s instances
    unhashable (CPython: only a class body that defines `__eq__` sets
    `__hash__` to None, so they keep `object.__hash__`).
86. `super().__iadd__(x)` in a list subclass extends the list but returns
    a plain `list`, not the instance.
87. Running one compiled code object twice with `exec` makes new code
    objects for its functions and classes each time (CPython: they are
    constants of the code object).
88. An attribute name given as a str subclass (`setattr(o, Name("x"), 1)`)
    is stored as a plain `str` in `o.__dict__` (CPython keeps the object
    given).
89. Deleting a `__slots__` member from its class (`del C.x`) leaves the
    value an instance had in it readable as `o.x` (CPython: the member's
    value is unreachable, and `o.x` raises AttributeError).
90. A list changed while `list.sort` sorts it is reported ("list modified
    during sort") only when it is not empty at the end: comparisons that
    append to it and pop it empty again go unreported (CPython raises
    ValueError for any change). CPython's `test_sort.test_bug453523`,
    whose comparisons do so at random, fails in about one run of four.
