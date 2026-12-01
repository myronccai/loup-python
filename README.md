# loup-python

A Python 3 interpreter written in [Loup](https://code-craft.ai/references/loup).
It runs a large subset of Python 3.15: the language, the builtin types, and
part of the standard library. Output is checked line for line against CPython
3.15.

It compiles to bytecode after CPython's design and runs it on a VM, with a
tree-walking evaluator for the parts the compiler does not cover yet.
Generators are paused bytecode frames. CPython cannot be embedded in Loup,
so everything is reimplemented: the lexer, parser, compiler, object model,
big integers, string formatting, a regular expression engine and the
library modules. loup-python is built as a native executable.

## Quick start

You need the self-hosted Loup 1.35.0 toolchain: the `loup` driver with
`loup-build` and `loup-llvm`. Stage0 (`loup-bootstrap`) is not supported.

```sh
LOUP=/path/to/prefix/bin/loup tools/build_native.sh   # build build/loup-python
python3 tools/install_stdlib.py                       # copy CPython 3.15's library for it (optional)
bin/loup-python script.py arg1 arg2                   # run a script
loup run src/main.loup script.py arg1 arg2            # interpret the sources instead
```

loup-python has its own versions of the modules listed below, built in.
`tools/install_stdlib.py` copies CPython 3.15's standard library (found with
`uv python find 3.15`, or given with `--python` or `--from`) to
`build/lib/loup-python3.15`, or with `--prefix P` to `P/lib/loup-python3.15`
beside an installed `P/bin/loup-python`. Imports search it after the built-in
modules, so CPython's modules that loup-python has no version of are found
there; [specs/stdlib-modules.md](specs/stdlib-modules.md) says which of them
work.

`bin/loup-python` runs `build/loup-python` when it is newer than every file
in `src/`. Otherwise it falls back to `loup run`, using `$LOUP` or `loup` on
PATH. `LOUP_PYTHON_VM=0` runs everything except generators on the tree
walker.

`sys.argv`, stdin and stdout, the exit status, uncaught tracebacks and
`sys.exit` all behave as they do under CPython.

## What works

- **Language**
  - Functions: closures, `nonlocal`/`global`, default, keyword-only and
    positional-only parameters, `*args`/`**kwargs`, decorators, lambdas.
  - Classes: multiple inheritance with C3 MRO, `super()`, properties,
    descriptors, `__slots__`, metaclasses, `__init_subclass__`, `__class_getitem__`,
    `__mro_entries__`, operator overloading.
  - Generators (`send`, `throw`, `close`, `yield from`), comprehensions and
    generator expressions.
  - Coroutines and async generators: `async def`, `await`, `async for`,
    `async with`, asynchronous comprehensions, `aiter`/`anext`, and
    CPython's `asyncio` on a kqueue event loop (native builds).
  - Exceptions with chaining (`from`, `__cause__`, `__context__`) and
    CPython-style tracebacks.
  - `with`, `match` (structural pattern matching), the walrus operator,
    f-strings (including `=` and format specs), and `exec`/`eval`.
  - 3.12 f-strings (PEP 701: nested quotes, backslashes, comments and
    line breaks in replacement fields) and template strings (`t"..."`,
    PEP 750).
  - Type parameters and type aliases (PEP 695): `def f[T]`, `class C[T]`,
    `type X[T] = ...`, with bounds, constraints and defaults evaluated on
    first use.
  - Exception groups and `except*` (PEP 654), split across the clauses and
    re-raised as CPython combines them.
  - `print()` follows a replaced `sys.stdout` (`contextlib.redirect_stdout`).
  - Imports along `sys.path` (the script's directory, `$PYTHONPATH`,
    CPython's library on disk) and packages' `__path__`: modules, packages,
    namespace packages, relative imports, 3.15's `lazy import` (PEP 810), a
    live `sys.modules`, `types.ModuleType` and `importlib.import_module`/
    `reload`.
- **Types**
  - `int` has arbitrary precision. CPython's `float` division, modulo, `repr`
    and hash are reproduced, and int/float comparisons are exact.
  - `complex`, with CPython 3.14's arithmetic, repr, hash and string
    syntax.
  - `bytes` and `bytearray`, with every method, `str.encode` and
    `bytes.decode` (UTF-8, UTF-16, UTF-32, ASCII and Latin-1 natively, the
    other codecs through the codec registry), and binary files and
    `io.BytesIO`.
  - `frozendict` and `sentinel` (both new in 3.15), and `memoryview` over
    bytes.
  - Union types: `int | str` and `typing.Union[...]` are one type, as since
    3.14.
  - Also `str`, `list`, `tuple`, `dict`, `set`, `frozenset`, `range` (with
    bounds of any size), `slice` and `bool`, plus the builtin exception
    hierarchy.
  - Frame objects from `sys._getframe()`.
- **Native modules** (written in Loup): `builtins`, `math`, `sys`, `time`, and
  the private helpers `_random`, `_os`, `_regex` and `_loup`. `_os`
  calls the C library natively (stat, getcwd, chdir and the rest).
- **Loup extension modules**: Python code can import modules written in Loup
  and call them like any Python module. Plain typed Loup functions and
  classes get generated bindings, and a low-level interface covers the rest
  ([specs/loup-extensions.md](specs/loup-extensions.md)). Extensions are
  built into the binary; list them in `src/ext/extensions.txt`.
- **Library modules** (written in Python, in `lib/` and embedded at build time):

  | Module | Notes |
  |---|---|
  | `re` | Own backtracking engine: lookaround, backreferences, atomic groups, possessive quantifiers, conditionals, inline flags; `str` and `bytes` patterns |
  | `collections`, `collections.abc` | `deque`, `defaultdict`, `OrderedDict`, `Counter`, `namedtuple`, `ChainMap`, `UserDict`/`UserList`/`UserString`; every ABC with its mixins, `register` and structural checks |
  | `dataclasses` | `field`, `InitVar`, `KW_ONLY`, `frozen`, `order`, `asdict`, `replace`, `make_dataclass` |
  | `enum` | `Enum`, `IntEnum`, `StrEnum`, `Flag`, `IntFlag`, `auto`, `unique`, `verify` |
  | `typing`, `_typing` | Aliases, `TypeVar`, `ParamSpec`, `TypeVarTuple`, `TypeAliasType`, `Generic`, `Protocol`, `NamedTuple`, `TypedDict`, `get_type_hints` (`_typing` is CPython's C module, which CPython's `typing.py` imports) |
  | `functools`, `itertools`, `operator` | Most of each module |
  | `json` | `dumps`/`loads`/`dump`/`load` with CPython's formatting and error messages |
  | `random` | Mersenne Twister: same sequences as CPython for int seeds |
  | `heapq`, `bisect`, `copy`, `abc`, `string`, `textwrap` | |
  | `types`, `_types` | Every type of CPython's `types` module; CPython's own `types.py` also imports over this `_types` |
  | `warnings` | Filters, `catch_warnings`, `@deprecated`; CPython's output format and default filters |
  | `os`, `os.path` (`posixpath`), `io` | Files, directories, file descriptors, environment variables (all of them), `str` and `bytes` paths, and processes: `fork`, the `exec*` and `spawn*` functions, `waitpid`, `kill`, `system`, `popen` |
  | `posix`, `errno`, `stat`, `_collections` | The C modules CPython's own `os` and `collections` are built on (`stat` is CPython's source), so CPython's `os.py` runs unmodified: `stat`, `lstat`, `walk`, `chdir`, `environ`, `chmod`, `readlink`, `uname`, file descriptors, processes and the rest |
  | `subprocess`, `_posixsubprocess` | CPython's `subprocess.py`, unmodified, over `_posixsubprocess.fork_exec`: pipes, `input`, `capture_output`, `cwd`, `env`, `shell`, timeouts, `preexec_fn`, sessions and process groups, CPython's errors |
  | `socket`, `_socket`, `select`, `selectors` | CPython's `socket.py` and `selectors.py` over loup-python's `_socket` and `select`: TCP, UDP and Unix sockets, IPv4 and IPv6, timeouts and non-blocking sockets, name and service lookups, `select`, `poll`, `kqueue` |
  | `asyncio` | CPython's package, unmodified: tasks, timers, streams, servers, subprocesses, queues, task groups (no `run_in_executor` thread pool) |
  | `fcntl`, `resource` | `fcntl`, `ioctl`, `flock`, `lockf`; resource limits and usage |
  | `codecs`, `_codecs`, `encodings` | CPython's `codecs.py` and `encodings` package (the Unicode codecs, ASCII, Latin-1, the escape codecs, `rot_13`, `punycode` and `cp1252`) over loup-python's `_codecs`: the codec and error-handler registries, incremental and stream codecs, custom error handlers |
  | `io`, `_io` | CPython's `io.py`, unmodified, over `_io`, which is CPython's pure-Python `_pyio` adapted: `open()` with every mode, encoding, newline and buffering option, `FileIO` over real file descriptors, the buffered classes, `TextIOWrapper` with seek and tell, `StringIO`, `BytesIO`, `IncrementalNewlineDecoder`, and the ABCs. Files left open are closed at exit |
  | `weakref`, `atexit`, `_thread` | Weak references that never expire (no object is freed yet), exit handlers, single-thread locks and what CPython's `threading` needs to import |
  | `contextvars`, `_contextvars` | CPython's `contextvars.py` over `_contextvars`: `ContextVar`, `Token` (also as a context manager), `Context` and `copy_context` |
  | `_tokenize`, `_opcode`, `_signal`, `_imp`, `importlib.util`, `importlib.machinery` | What CPython's `tokenize`, `dis`, `inspect`, `signal`, `traceback`, `logging` and `unittest` need, so they run unmodified (Python signal handlers only run for signals the program sends itself; `SIG_IGN` and `SIG_DFL` are real) |
  | `importlib` | `import_module`, `reload`, `invalidate_caches`, and stand-ins for `importlib._bootstrap` and `_bootstrap_external` with what `py_compile`, `pkgutil` and `zipimport` use (loup-python's import system is its own) |
  | `struct`, `_struct` | CPython's `struct.py` over `_struct`: every format code (3.15's complex codes included), native and standard sizes and alignment, `Struct`, `pack_into`, `unpack_from`, `iter_unpack`, CPython's rounding and error messages |
  | `gc`, `sys.monitoring` | The APIs, with their checks and state; nothing is collected (no object is freed yet) and no monitoring event fires |
  | `__future__` | |

The full list of behaviors and known differences is in
[specs/python-subset.md](specs/python-subset.md).

## What does not work

- Threads (there is one thread), and a `yield` inside a `try` statement with
  `except*` clauses.
- Processes, sockets, `select`, `fcntl` and `resource` under `loup run`,
  which cannot call the C library (they raise `OSError`).
- `unicodedata`, which most of CPython's test suite imports.
- The CJK codecs, and without CPython's library on disk the 8-bit codecs
  other than those listed above.
- Many modules not in the list above, such as `pathlib`, `ssl` and
  `threading`. With CPython's library on disk, its own sources of many more
  (`datetime`, `contextlib`, `glob`, `fnmatch`, `getopt`, `gettext`, `html`,
  `locale`, `optparse`, `tomllib`, ...) import and run unmodified; see
  [specs/stdlib-modules.md](specs/stdlib-modules.md).
- Speed. Native builds are about 3 to 10 times slower than CPython on
  compute-bound code. `loup run` is 100 to 300 times slower than that, and
  has no module cache, so it parses library modules on every run. See
  [Performance](#performance).

## Tests

`tools/run_cpython_tests.py` runs CPython 3.15's own test suite on
loup-python, with CPython's results beside it, and records them in
[specs/cpython-tests.md](specs/cpython-tests.md); most test modules still
stop at a missing C module (`_struct`, `unicodedata`, `gc`, ...).

```sh
tests/run.sh --bin build/loup-python                # golden tests on the native build
tests/run.sh --loup /path/to/prefix/bin/loup        # the same under `loup run`
tests/run.sh --regen                                # re-record expected output with CPython 3.15
python3 tools/fuzz_regex.py --seed 1 --count 150    # differential regex fuzzing against CPython
```

All 44 golden tests pass on Loup 1.35.0 three ways: the native build,
`loup run`, and with `LOUP_PYTHON_VM=0`. See
[usersguide/testing.md](usersguide/testing.md).

## Performance

Native build, Loup 1.35.0, on an Apple Silicon Mac. Times are the best of
three runs; execution rows time the workload inside the script.

| Workload | CPython 3.12 | CPython 3.15 | loup-python | vs 3.12 |
|---|---|---|---|---|
| `fib(20)`, recursive | 0.58 ms | 0.43 ms | 3.2 ms | ~5.5x |
| 100k-iteration arithmetic loop | 7.2 ms | 5.6 ms | 21 ms | ~3x |
| The same loop inside a function | 4.1 ms | 3.0 ms | 15 ms | ~4x |
| Counting 18k words in a dict | 2.1 ms | 1.8 ms | 11 ms | ~5.5x |
| Generators: a 100k-item generator and a 50k-item `sum(genexp)` | 5.1 ms | 4.5 ms | 48 ms | ~9.5x |
| Coroutines: 100k `await`s of an `async def` call | 7.6 ms | 6.6 ms | 145 ms | ~19x |
| `re.sub(r"\s+", " ", ...)` on 7.7k characters | 0.18 ms | | 1.3 ms | ~7x |
| Startup: `print(1)` | 17 ms | 13 ms | 3.6 ms | faster |
| Startup with `import typing, dataclasses, enum, collections` | 30 ms | 19 ms | 17 ms (45 ms before the module cache is written) | faster |

Imported modules are cached as parsed trees in `__pycache__`, as CPython
caches bytecode, so only the first run of a program parses them (about
4 µs per line).

Generators and coroutines are slowest because their yield-free statements
still run on the tree walker, and each coroutine call creates a frame
object. Most of the remaining time is in Loup's runtime (an
allocation for every int, atomic reference counts, an address registry)
rather than in the interpreter's own code; see
[usersguide/loup-notes.md](usersguide/loup-notes.md) #19 and #24. Under
`loup run` (1.35.0), `fib(20)` takes 1.5 s and the arithmetic loop 6.6 s.

## Layout

```text
src/        the interpreter (Loup); main.loup is the entry point
src/ext/    Loup extension modules and their generated registry and glue
lib/        library modules written in Python, embedded into src/pylib.loup
tools/      build_native.sh, embed_pylib.py (regenerates src/pylib.loup), install_stdlib.py, fuzz_regex.py
tests/      golden tests: cases/*.py, expected/*.out, run.sh
bin/        loup-python launcher (native build, else `loup run`)
build/      the native executable and build/lib/loup-python3.15 (not checked in)
specs/      the supported Python subset and its deviations from CPython
usersguide/ architecture, Loup toolchain notes, testing, coding standards
```

After editing anything in `lib/`, run `python3 tools/embed_pylib.py`.

## Documentation

- [AGENTS.md](AGENTS.md): orientation for contributors and agents.
- [usersguide/architecture.md](usersguide/architecture.md): how the
  interpreter is organized.
- [usersguide/loup-notes.md](usersguide/loup-notes.md): Loup toolchain issues
  this code works around.
- [usersguide/testing.md](usersguide/testing.md): golden tests and fuzzing.
- [usersguide/coding-standards.md](usersguide/coding-standards.md): the
  standards for Loup and Python code in this repository.
- [specs/python-subset.md](specs/python-subset.md): the supported language and
  library, and every known deviation from CPython 3.15.

## License

loup-python is a derivative work of Python 3.15 and is distributed under the
Python Software Foundation License Version 2 (`PSF-2.0`). [LICENSE](LICENSE)
is CPython 3.15.2's license file, unchanged. [NOTICE](NOTICE) gives
loup-python's copyright and the summary of changes to Python that the license
asks a derivative work to include.
