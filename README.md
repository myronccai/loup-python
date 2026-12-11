# loup-python

A Python 3 interpreter written in [Loup](https://code-craft.ai/references/loup).
It runs a large subset of Python 3.15: the language, the builtin types, and
part of the standard library. Output is checked line for line against CPython
3.15.

It compiles to bytecode after CPython's design and runs it on a VM, with a
tree-walking evaluator for the code `exec()` is given as source (and for
`LOUP_PYTHON_VM=0`). Generators and coroutines are paused bytecode
frames. CPython cannot be embedded in Loup,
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
bin/loup-python -c 'print(1)'                         # CPython's command line: -c, -m, -I, -S, -W, -X, ...
bin/loup-python                                       # the interactive prompt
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
    generator expressions, with unpacking (PEP 798, `[*a for a in x]`).
  - Coroutines and async generators: `async def`, `await`, `async for`,
    `async with`, asynchronous comprehensions, `aiter`/`anext`, and
    CPython's `asyncio` on a kqueue event loop (native builds).
  - Exceptions with chaining (`from`, `__cause__`, `__context__`) and
    traceback objects (`__traceback__`, `sys.exc_info()`,
    `types.TracebackType`). Uncaught exceptions print exactly as in CPython
    3.15, through CPython's own `traceback` module: chains, exception
    groups, notes, "Did you mean" suggestions and the `~~~^^^` markers of
    PEP 657, in color on a terminal.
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
  - CPython's command line (`-c`, `-m`, a script, a directory or zip
    file, stdin, and the options and environment variables that set
    `sys.flags`), `site` (site-packages, `.pth` files, virtual
    environments, `help()`) and a basic interactive prompt.
  - Imports along `sys.path` (the script's directory, `$PYTHONPATH`,
    CPython's library on disk, site-packages, zip files) and packages'
    `__path__`: modules, packages, namespace packages, relative imports,
    3.15's `lazy import` (PEP 810), a live `sys.modules` and
    `types.ModuleType` and its subclasses. The import system is
    importlib's: `sys.meta_path`, `sys.path_hooks`, a replaced
    `builtins.__import__`, specs and loaders, `importlib.util`, `pkgutil`,
    `runpy`, `zipimport`, with a native fast path while no hook is
    installed.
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
    bytes, with `cast` to the struct formats and to shapes.
  - Deferred annotations (PEP 649/749, `annotationlib`) and
    `from __future__ import annotations` (PEP 563), lone surrogates in
    `str`, and CPython's compile-time `SyntaxWarning`s.
  - Union types: `int | str` and `typing.Union[...]` are one type, as since
    3.14.
  - Also `str`, `list`, `tuple`, `dict`, `set`, `frozenset`, `range` (with
    bounds of any size), `slice` and `bool`, plus the builtin exception
    hierarchy.
  - Frame objects (`sys._getframe()`, `inspect.currentframe()`, `gi_frame`)
    for every running function, with live `f_lineno` and PEP 667
    `f_locals`; code objects with `co_names` and `co_consts`; cells; and
    a class's `__dict__` as a `mappingproxy`.
- **Native modules** (written in Loup): `builtins`, `math` (with
  `math.integer`), `sys`, `time`, and the private helpers `_os`, `_regex`,
  `_loupthread` and `_loup`. `_os` calls the C library natively (stat,
  getcwd, chdir and the rest). The Loup extension modules `binascii`,
  `cmath`, `_random`, `_sha2` and `_statistics` are CPython's C modules of
  those names.
- **Loup extension modules**: Python code can import modules written in Loup
  and call them like any Python module. Plain typed Loup functions and
  classes get generated bindings, and a low-level interface covers the rest
  ([specs/loup-extensions.md](specs/loup-extensions.md)). Extensions are
  built into the binary; list them in `src/ext/extensions.txt`.
- **Library modules** (written in Python, in `lib/` and embedded at build time):

  | Module | Notes |
  |---|---|
  | `re` | Own backtracking engine: lookaround, backreferences, atomic groups, possessive quantifiers, conditionals, inline flags; `str` and `bytes` patterns; `Scanner` |
  | `collections`, `collections.abc` | `deque`, `defaultdict`, `OrderedDict`, `Counter`, `namedtuple`, `ChainMap`, `UserDict`/`UserList`/`UserString`; every ABC with its mixins, `register` and structural checks |
  | `dataclasses` | `field`, `InitVar`, `KW_ONLY`, `frozen`, `order`, `asdict`, `replace`, `make_dataclass` |
  | `typing`, `_typing` | Aliases, `TypeVar` (and `T`, `KT`, `VT`, ...), `ParamSpec`, `TypeVarTuple`, `TypeAliasType`, `Generic`, `Protocol`, `is_protocol`, `get_protocol_members`, `NamedTuple`, `TypedDict`, `ReadOnly`, `TypeIs`, `Pattern`, `Match`, `get_type_hints`, CPython's `__all__` (`_typing` is CPython's C module, which CPython's `typing.py` imports; that runs too, but imports about 15 ms slower) |
  | `itertools` | Most of the module |
  | `json`, `_json` | CPython's `json` package, unmodified, from CPython's library on disk, over `_json` written in Loup (`src/ext/json.loup`, after Modules/_json.c): the C scanner and encoder, so `dumps` and `loads` of large documents run 60 to 80 times faster than in Python, with CPython's output, hooks and error messages |
  | `random`, `_random` | CPython's `random.py`, unmodified, over `_random` (a Loup extension): the same sequences as CPython for int, float, str, bytes and bytearray seeds |
  | `binascii` | Every function of CPython 3.15's `binascii` (base64 with alphabets and strict modes, base32, base85, Ascii85, Z85, uu, quoted-printable, hex, `crc32`, `crc_hqx`), as a Loup extension; CPython's `base64` and `quopri` run on it |
  | `cmath` | Every function and constant of CPython 3.15's `cmath`, natively bit-identical results (special values, signed zeros, errors) |
  | `math.integer` | `comb`, `factorial`, `gcd`, `isqrt`, `lcm`, `perm` (the same functions as `math`'s), and `math`'s other 3.15 functions `fma`, `fmax`, `fmin`, `isnormal`, `issubnormal`, `signbit` |
  | `marshal` | CPython 3.15's format (version 6) and errors for every type but code objects; `dump`/`load` with files |
  | `_sha2`, `_statistics` | SHA-224/256/384/512, and the accelerator of `statistics` (CPython's `statistics.py` and `tempfile.py` run unmodified) |
  | `abc` | |
  | `functools`, `enum`, `types`, `operator`, `heapq`, `bisect`, `string`, `textwrap`, `warnings`, `weakref` | CPython's own modules, unmodified, from CPython's library on disk: they use their pure-Python fallbacks for the C modules loup-python does not have (`_functools`, `_heapq`, `_bisect`, `_warnings`, and the operator functions of `_operator`, which holds only `_compare_digest` for `hmac` and `secrets`) |
  | `_types`, `_string` | The C modules CPython's `types.py` and `string` import: every type of the `types` module; the `str.format()` parsers behind `string.Formatter` |
  | `copy`, `copyreg`, `_reduce` | CPython's `copy.py` and `copyreg.py`, unmodified, over `object.__reduce_ex__`, `__getstate__` and the reduce methods of the builtin types, which `_reduce` implements as CPython's C code does (protocols 0 to 5, `__getnewargs_ex__`, slots, CPython's errors). With CPython's library on disk, its `pickle.py` (the pure-Python pickler), `pickletools` and `shelve` run unmodified at every protocol |
  | `os`, `os.path` (`posixpath`), `io` | Files, directories, file descriptors, environment variables (all of them), `str` and `bytes` paths, and processes: `fork`, the `exec*` and `spawn*` functions, `waitpid`, `kill`, `system`, `popen` |
  | `posix`, `errno`, `stat`, `_collections` | The C modules CPython's own `os` and `collections` are built on (`stat` is CPython's source), so CPython's `os.py` runs unmodified: `stat`, `lstat`, `walk`, `chdir`, `environ`, `chmod`, `readlink`, `uname`, file descriptors, processes and the rest: `posix_spawn`, `wait3`/`wait4`/`waitid`, `dir_fd` and `follow_symlinks`, `statvfs`, `sendfile`, `chown`, pseudo-terminals (`openpty`, `forkpty`) |
  | `pwd`, `grp`, `termios`, `mmap`, `syslog`, `readline` | The C modules over the C library, so CPython's `tty`, `pty` and `getpass` run unmodified; `mmap` maps files and anonymous memory; `readline` keeps the history and its file, but does not edit lines |
  | `subprocess`, `_posixsubprocess` | CPython's `subprocess.py`, unmodified, over `_posixsubprocess.fork_exec`: pipes, `input`, `capture_output`, `cwd`, `env`, `shell`, timeouts, `preexec_fn`, sessions and process groups, CPython's errors |
  | `socket`, `_socket`, `select`, `selectors` | CPython's `socket.py` and `selectors.py` over loup-python's `_socket` and `select`: TCP, UDP and Unix sockets, IPv4 and IPv6, timeouts and non-blocking sockets, name and service lookups, `select`, `poll`, `kqueue` |
  | `asyncio` | CPython's package, unmodified: tasks, timers, streams, servers, subprocesses, queues, task groups, `to_thread` and `run_in_executor` (in threads), and the asyncio REPL (`python -m asyncio`, top-level `await`) |
  | `fcntl`, `resource` | `fcntl`, `ioctl`, `flock`, `lockf`; resource limits and usage |
  | `_csv` | CPython's C module in Python, so CPython's `csv` runs unmodified: dialects, the registry, `reader` and `writer` with every quoting mode and CPython's errors |
  | `pyexpat`, `_loupxml` | CPython's `pyexpat` over loup-python's own XML parser (written in Loup, behaving as expat 2.11.0), so CPython's `xml.etree.ElementTree`, `xml.dom`, `xml.sax`, `plistlib` and `xmlrpc` run unmodified ([specs/loup-xml.md](specs/loup-xml.md)) |
  | `array` | Every typecode of CPython 3.15's `array` with its conversions and errors, pickling, and a live buffer (`memoryview`, `readinto`) |
  | `zlib` | CPython's `zlib` over the system's libz, with CPython's exact output and errors, so CPython's `gzip`, `zipfile` and `tarfile` compress and decompress (natively; not under `loup run`) |
  | `codecs`, `_codecs`, `encodings` | CPython's `codecs.py` and `encodings` package (the Unicode codecs, ASCII, Latin-1, the escape codecs, `rot_13`, `punycode` and `cp1252`) over loup-python's `_codecs`: the codec and error-handler registries, incremental and stream codecs, custom error handlers |
  | `io`, `_io` | CPython's `io.py`, unmodified, over `_io`, which is CPython's pure-Python `_pyio` adapted: `open()` with every mode, encoding, newline and buffering option, `FileIO` over real file descriptors, the buffered classes, `TextIOWrapper` with seek and tell, `StringIO`, `BytesIO`, `IncrementalNewlineDecoder`, and the ABCs. Files left open are closed at exit |
  | `_weakref`, `atexit` | Weak references that never expire (no object is freed yet), exit handlers |
  | `_thread` | OS threads with a global interpreter lock, as in CPython's default build, so CPython's `threading`, `queue`, `concurrent.futures` (`ThreadPoolExecutor`), `socketserver`'s `ThreadingMixIn` and `asyncio.to_thread` run unmodified: locks, reentrant locks, thread-local data, `excepthook`, daemon threads, `sys.setswitchinterval`. Sleeps, I/O, sockets, `select`/`poll`/`kqueue`, process and lock waits run without the GIL; signal handlers run in the main thread; `fork()` keeps only the calling thread |
  | `contextvars`, `_contextvars` | CPython's `contextvars.py` over `_contextvars`: `ContextVar`, `Token` (also as a context manager), `Context` and `copy_context` |
  | `_tokenize`, `_opcode`, `_signal`, `_imp` | What CPython's `tokenize`, `dis`, `inspect`, `signal`, `traceback`, `logging`, `unittest` and importlib need, so they run unmodified (signal handlers run for signals from other processes too, in loops and blocking calls, with PEP 475's retries: Ctrl-C raises `KeyboardInterrupt`; `alarm`, `setitimer`, `sigwait`, `set_wakeup_fd` and `pthread_sigmask` work) |
  | `importlib`, `importlib.util`, `importlib.machinery`, `zipimport` | CPython's, over `_frozen_importlib` and `_frozen_importlib_external` (CPython's `_bootstrap` and `_bootstrap_external`, adapted to run over the native import) |
  | `struct`, `_struct` | CPython's `struct.py` over `_struct`: every format code (3.15's complex codes included), native and standard sizes and alignment, `Struct`, `pack_into`, `unpack_from`, `iter_unpack`, CPython's rounding and error messages |
  | `ast`, `_ast` | CPython's `ast.py`, unmodified, over `_ast`: `ast.parse` and `compile(..., PyCF_ONLY_AST)` build CPython's exact tree (every node, field and UTF-8 position, all four modes, `optimize`, `type_comments`) with CPython's SyntaxErrors, and `compile()` turns a tree back into a code object after CPython's checks; `unparse`, `dump`, `literal_eval`, `walk`, `NodeTransformer` and the location helpers work |
  | `symtable`, `_symtable` | CPython's `symtable.py`, unmodified, over `_symtable`, a port of CPython's Python/symtable.c: the scopes and flags of every name in every block (functions, classes, comprehensions, annotation and type-parameter scopes), with symtable.c's SyntaxErrors |
  | `gc` | The API, with its checks and state; nothing is collected (no object is freed yet) |
  | `sys.monitoring`, `_lsprof`, `faulthandler`, `_tracemalloc` | PEP 669's events, fired by the VM and the tree walker (calls, returns, generators, exceptions, lines, instructions, jumps, branches; `DISABLE`, local events, several tools), so CPython's `cProfile`, `profiling.tracing` and `pstats` run over `_lsprof`; `faulthandler`'s tracebacks in CPython's format (every thread, to a file or descriptor, after a timeout, on a signal, `-X faulthandler`); `tracemalloc`'s API, which records no allocations |
  | `sys.settrace`, `sys.setprofile` | Trace and profile functions over `sys.monitoring`, as in CPython ('call', 'line', 'return', 'exception', 'opcode'; 'c_call', 'c_return', 'c_exception'; per thread and for all threads; setting `f_lineno` in VM function frames), so CPython's `bdb`, `pdb` (also `breakpoint()`), `trace` and `profile` run unmodified (python-subset.md deviations 31, 66 to 73) |
  | `unicodedata` | Written in Loup (`src/ext/unicodedata.loup`) over tables generated from CPython 3.15's own module (Unicode 17.0.0, `tools/gen_unicodedata.py`): every function, `ucd_3_2_0`, normalization, names with aliases and named sequences, grapheme clusters (`iter_graphemes`), CPython's error messages. `\N{...}` escapes, the `namereplace` handler, regex `\d`/`\w`, `str`'s Unicode predicates and its case operations (titlecase, case folding, final sigma) use the same tables |
  | `__future__` | |

The full list of behaviors and known differences is in
[specs/python-subset.md](specs/python-subset.md).

## What does not work

- Threads under `loup run`, which cannot call the C library: starting one
  raises `RuntimeError`.
- Processes, sockets, `select`, `fcntl` and `resource` under `loup run`,
  which cannot call the C library (they raise `OSError`).
- Line editing: `readline` keeps the history, but `input()` reads a plain
  line (no libedit binding).
- `faulthandler` reports no fatal signal, and `tracemalloc` no
  allocation.
- The C accelerator `_pickle` (`pickle` uses its pure-Python classes, about
  130 times slower than the same classes on CPython and more than 1000 times
  slower than `_pickle`, and has no `PickleBuffer`), and `shelve`
  files on `dbm.sqlite3`, which needs `sqlite3`.
- `.pyc` files: loup-python caches syntax trees with its own bytecode
  (`.lpc`), not CPython's bytecode, so `py_compile`, `compileall`,
  `modulefinder` and zip files of `.pyc` files do not work; there are no
  frozen or C extension modules.
- Docstrings of builtin functions, types and methods (`len.__doc__` is
  `None`, so `help(len)` shows only the signature).
- The CJK codecs, and without CPython's library on disk the 8-bit codecs
  other than those listed above.
- Many modules not in the list above, such as `pathlib` and `ssl`. With
  CPython's library on disk, its own sources of many more
  (`datetime`, `contextlib`, `glob`, `fnmatch`, `getopt`, `gettext`, `html`,
  `locale`, `optparse`, `tomllib`, ...) import and run unmodified; see
  [specs/stdlib-modules.md](specs/stdlib-modules.md).
- Speed. Native builds are about 3 to 10 times slower than CPython on
  compute-bound code. `loup run` is 250 to 300 times slower than that, and
  has no module cache, so it parses library modules on every run. See
  [Performance](#performance).

## Tests

`tools/run_cpython_tests.py` runs CPython 3.15's own test suite on
loup-python, with CPython's results beside it, and records them in
[specs/cpython-tests.md](specs/cpython-tests.md).

```sh
tests/run.sh --bin build/loup-python                # golden tests on the native build
tests/run.sh --loup /path/to/prefix/bin/loup        # the same under `loup run`
tests/run.sh --regen                                # re-record expected output with CPython 3.15
python3 tools/fuzz_regex.py --seed 1 --count 150    # differential regex fuzzing against CPython
```

All 153 golden tests pass on Loup 1.35.0 natively and with
`LOUP_PYTHON_VM=0`, and the 130 that need no C library (no `# lanes:
native` line) also under `loup run`. See
[usersguide/testing.md](usersguide/testing.md).

## Performance

Native build, Loup 1.35.0, on an Apple M2 Pro, measured on 2026-12-10.
Times are the best of three runs (five for startup); execution rows time
the workload inside the script.

| Workload | CPython 3.12 | CPython 3.15 | loup-python | vs 3.12 |
|---|---|---|---|---|
| `fib(20)`, recursive | 0.58 ms | 0.42 ms | 2.4 ms | ~4x |
| 100k-iteration arithmetic loop | 9.4 ms | 7.0 ms | 23 ms | ~2.5x |
| The same loop inside a function | 4.8 ms | 3.5 ms | 10 ms | ~2x |
| Counting 18k words in a dict | 0.87 ms | 0.65 ms | 3.8 ms | ~4.5x |
| Generators: a 100k-item generator and a 50k-item `sum(genexp)` | 4.4 ms | 3.4 ms | 23 ms | ~5x |
| Coroutines: 100k `await`s of an `async def` call | 7.3 ms | 6.4 ms | 47 ms | ~6.5x |
| `re.sub(r"\s+", " ", ...)` on 7.7k characters | 0.14 ms | 0.12 ms | 0.82 ms | ~6x |
| Startup: `print(1)` | 15 ms | 12 ms | 4.4 ms | faster |
| Startup with `import typing, dataclasses, enum, collections` | 26 ms | 18 ms | 48 ms, with the module cache written | ~2x |

Yes, these numbers are bad.. That is the first priority to investigate the implementation
to see why the performance is not comparable.

One operation, with the loop around it subtracted (2026-12-08; the
`*args`, keyword-only, `f(*t)` and `C(1)` rows 2026-12-10). The middle column is
loup-python on 2026-12-07, before calls with defaults and keywords,
method calls, constructors, property reads and `len` ran as frames of
the calling loop; the keyword-only row's is 2026-12-09:

| Operation | CPython 3.15 | loup-python, 2026-12-07 | loup-python |
|---|---|---|---|
| `f(1)`, a plain call and return | 11 ns | 93 ns | 93 ns |
| `f(1)` with a default left out | 13 ns | 1352 ns | 106 ns |
| `f(n=1)` | 17 ns | 1543 ns | 160 ns |
| `f(1)` into `*args` | 18 ns | 1296 ns | 285 ns |
| `f(1)` with a keyword-only default | 16 ns | 301 ns | 187 ns |
| `f(*t)` | 16 ns | 1061 ns | 285 ns |
| `o.m(1)`, a method call | 12 ns | 606 ns | 145 ns |
| `C.s(1)`, a staticmethod | 21 ns | 385 ns | 118 ns |
| `o.v`, an instance attribute | 3 ns | 204 ns | 43 ns |
| `o.p`, a property | 11 ns | 656 ns | 191 ns |
| `C()` with no `__init__` | 44 ns | 370 ns | 115 ns |
| `C(1)` with an `__init__` | 52 ns | 830 ns | 302 ns |
| `len(s)` | 6 ns | 175 ns | 61 ns |

The workloads in the first table use few of these (plain calls, loops,
dict and generator steps), which is why they have not moved with them.
A function with `*args`, keyword-only parameters or `**kwargs` binds its
arguments on the VM's stack and runs as a frame of the calling loop, and
so does `f(*t)` when the call has no keyword arguments.

Every int result is a block the Loup runtime allocates and frees, about
11 ns for the pair. The VM takes the ints 0 to 1023 from a table
(`fib(20)` 2.8 ms to 2.3 ms; `x = n - 1` 27 ns to 16 ns); larger ones
still allocate, which is most of what the loop rows above have left.

Builtin functions and methods were the slowest common operations, 10 to
30 times CPython's. Two changes cut them (2026-12-09). The dict that a
builtin call passes for "no keyword arguments", and some lookups of
names, no longer allocate on every call ([usersguide/loup-notes.md](usersguide/loup-notes.md) #43).
The commonest ones are now found by number and read their arguments where
they are on the VM's stack, with no argument list: `len`, `abs`,
`isinstance`, `min`, `max`, `ord`, `repr`, `getattr`, `next`, and the
everyday methods of str, list and dict
([usersguide/architecture.md](usersguide/architecture.md), "The bytecode
VM"). The rest are still found by name and take their arguments in a list.
The middle column is before both changes:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `abs(n)` | 9 ns | 307 ns | 105 ns |
| `isinstance(s, str)` | 9 ns | 440 ns | 187 ns |
| `min(n, 3)` | 19 ns | 490 ns | 112 ns |
| `s.startswith('ab')` | 13 ns | 560 ns | 71 ns |
| `s.upper()` | 17 ns | 348 ns | 139 ns |
| `s.strip()` | 21 ns | 580 ns | 332 ns |
| `s.split()` | 43 ns | 1001 ns | 404 ns |
| `s.find('c')` | 14 ns | 489 ns | 155 ns |
| `s.replace('a', 'b')` | 36 ns | 462 ns | 171 ns |
| `','.join(l)` | 33 ns | 511 ns | 242 ns |
| `l.pop()` | 9 ns | 271 ns | 59 ns |
| `l.extend(m)` | 14 ns | 394 ns | 75 ns |
| `d.items()` | 23 ns | 421 ns | 136 ns |
| `d.setdefault('a', 1)` | 14 ns | 331 ns | 100 ns |
| `d.pop('a', None)` | 11 ns | 335 ns | 81 ns |
| `d['a']` | 8 ns | 62 ns | 58 ns |
| `str(n)` | 39 ns | 472 ns | 179 ns |
| `int(s)` | 24 ns | 1491 ns | 124 ns |
| `'%s=%d' % (s, 3)` | 83 ns | 1600 ns | 804 ns |

What is left of the fast ones is mostly the result: a new str, list or
view object, or an int past 1023, is an allocation, about 40 ns each.
`s.strip()` and `s.split()` spend most of their time in the string code
itself. `int`, `str`, `float`, `list`, `tuple` and `type` called with one
argument, `hash` and `sum` are found by number too (2026-12-10), and
`int(s)` of a few ASCII digits no longer copies the string and words its
error message before reading it. `%` is an operator, not a call; see
formatting below.

Attribute stores, `__slots__` and float arithmetic (2026-12-10). A store
to an instance attribute went through the class's `__setattr__` lookup
and its descriptors on every call, and a `__slots__` attribute through
its member descriptor's builtin setter or getter; the VM now does both
itself when the class has neither its own `__setattr__` nor a descriptor
of that name in front. A class attribute that is no descriptor is read
from the class directly when the class's metaclass is `type`. Floats are added, subtracted, multiplied and
divided in the VM, as ints were. The middle column is loup-python the
day before:

| Operation | CPython 3.15 | loup-python, 2026-12-09 | loup-python |
|---|---|---|---|
| `o.a = v`, an instance attribute | 3 ns | 140 ns | 70 ns |
| `C.a`, a class attribute | 2 ns | 120 ns | 46 ns |
| `s.a`, a `__slots__` attribute | 2 ns | 602 ns | 48 ns |
| `s.a = v` | 4 ns | 608 ns | 73 ns |
| `S(i)`, `__slots__` and two stores in `__init__` | 45 ns | 1530 ns | 410 ns |
| `P(i, i)`, a `dataclass(slots=True)` | 47 ns | 1602 ns | 467 ns |
| `x * y`, floats | 9 ns | 89 ns | 64 ns |
| `type(x)` | 4 ns | 232 ns | 126 ns |
| `sum(l)`, three ints | 29 ns | 503 ns | 135 ns |
| `list(t)` | 40 ns | 345 ns | 188 ns |

A small simulation using these (50 objects with `__slots__` vectors,
400 steps of method calls, attribute updates and float arithmetic) went
from 216 ms to 53 ms; CPython 3.12 takes 6.8 ms and 3.15 4.6 ms.

Formatting (2026-12-10). A float's fixed-point text was worked out from
its exact decimal expansion in big ints, and its shortest `repr` by the
Loup runtime trying every precision up to 17 with `snprintf` and
`strtod`; both are now done in ints where the result fits, and the
others still take those ways. `%` and `str.format` keep the formats they
take apart, a format spec is read once, and the f-string ops for a
field with no spec run in the VM:

| Operation | CPython 3.15 | loup-python, 2026-12-09 | loup-python |
|---|---|---|---|
| `f'{x:.2f}'` | 99 ns | 7274 ns | 718 ns |
| `'%.3f' % x` | 101 ns | 6365 ns | 1098 ns |
| `repr(x)`, `x = 3.14159` | 122 ns | 2750 ns | 547 ns |
| `str(x)`, `x = 0.1` | 95 ns | 1067 ns | 464 ns |
| `float('1.25')` | 33 ns | 1864 ns | 702 ns |
| `f'{n:5d}'` | 95 ns | 1535 ns | 595 ns |
| `'{}={}'.format(s, n)` | 91 ns | 1243 ns | 651 ns |
| `f'{s}={n}'` | 59 ns | 614 ns | 253 ns |

A float `repr` that needs 17 digits (`0.1 + 0.2`) still goes to the
runtime, as do fixed-point texts past three decimals or 10^15.

Indexes, slices, pairs and sorting (2026-12-10). Each index conversion
worded its error message, with the value's type name, before it looked at
the value; a slice copied itself before it was cut; `for i, x in
enumerate(l)` made a tuple for each item and took it apart again; and
`sorted` called the general comparison for each pair of ints:

| Operation | CPython 3.15 | loup-python, 2026-12-09 | loup-python |
|---|---|---|---|
| `l[1:3]` | 31 ns | 1558 ns | 359 ns |
| `s[1:3]` | 25 ns | 618 ns | 275 ns |
| `l[3] = i` | 3 ns | 192 ns | 53 ns |
| `a, b = t` | 3 ns | 87 ns | 41 ns |
| `for j, x in enumerate(l)`, 10 items | 166 ns | 3605 ns | 1479 ns |
| `for a, b in zip(l, l)`, 10 items | 241 ns | 5884 ns | 1870 ns |
| `for k, v in d.items()`, 3 items | 81 ns | 1649 ns | 808 ns |
| `sorted(l)`, 10 ints in order | 86 ns | 1686 ns | 681 ns |
| `sorted(l)`, 1000 ints reversed | 3.4 µs | 179 µs | 67 µs |

A sort with a key function still calls it through the general call path
(`l.sort(key=len)` of three strs: 2.2 µs against CPython's 75 ns).

Characters and sets (2026-12-10). Each character a str gave, by
iteration, an index or `chr()`, was a new value and string, and `iter()`
of a str listed all its characters first; `set.add` went through the
general method call. The one-character strs of Latin-1 are now kept, as
CPython keeps them, and a str of ASCII characters is iterated where it
is:

| Operation | CPython 3.15 | loup-python, 2026-12-09 | loup-python |
|---|---|---|---|
| `s[3]` | 11 ns | 251 ns | 77 ns |
| `chr(97)` | 16 ns | 399 ns | 77 ns |
| `for ch in s`, 8 characters | 62 ns | 1565 ns | 722 ns |
| `list(s)`, 8 characters | 80 ns | 1760 ns | 885 ns |
| `st.add(3)` | 19 ns | 430 ns | 120 ns |
| `st.discard(3)` | 17 ns | 448 ns | 115 ns |

Lists and tuples (2026-12-10). A list or tuple that `+`, a slice, a
display, `sorted`, `zip` or `str.split` made was built in a local list
and then copied into the new object, and `list(l)` copied its items one
by one; a tuple of constants was built each time it was evaluated, and
its dict key with it; and a tuple's dict key and `hash()` were made from
a list of its items' parts. The items now go into the new object's own
list, the compiler makes a tuple of constants once, `list(range())`
takes its ints from the small-int table, and `min` and `max` of one list
or tuple of ints are answered in the VM loop:

| Operation | CPython 3.15 | loup-python, 2026-12-09 | loup-python |
|---|---|---|---|
| `l + l`, 10 items | 38 ns | 971 ns | 595 ns |
| `l[::2]`, 10 items | 31 ns | 1466 ns | 717 ns |
| `list(l)`, 10 items | 46 ns | 485 ns | 194 ns |
| `list(range(10))` | 86 ns | 1192 ns | 796 ns |
| `[x, x, x]` | 28 ns | 223 ns | 186 ns |
| `max(l)`, 10 ints | 82 ns | 561 ns | 147 ns |
| `s.split()`, 5 words | 47 ns | 1172 ns | 580 ns |
| `(x, y)` | 12 ns | 186 ns | 147 ns |
| `t + t`, 5 items | 26 ns | 607 ns | 368 ns |
| `c in ('a', 'b', 'c')` | 21 ns | 426 ns | 98 ns |
| `dt[(1, 2)]` | 9 ns | 869 ns | 88 ns |
| `dt[(i, j)]` | 32 ns | 848 ns | 614 ns |
| `hash((i, j))` | 32 ns | 586 ns | 273 ns |
| `list(d.items())`, 10 items | 143 ns | 3466 ns | 2804 ns |
| `list(zip(l, l))`, 10 items | 316 ns | 5296 ns | 3241 ns |

A tuple is still four allocations (the object, its list, the list's
growth and the value) against CPython's one, which is most of what is
left in `(x, y)`, `zip` and `dict.items()`. Moving a list built in a
local into the new object, instead of building it there, would need
Loup's `takes`, which is not safe in native builds
([usersguide/loup-notes.md](usersguide/loup-notes.md) #44 and #46).

Imported modules are cached as parsed trees with their bytecode in
`__pycache__`, as CPython caches bytecode, so only the first run of a
program parses and compiles them (about 4 µs per line).

Generator and coroutine bodies run as bytecode in the same loop as
functions, with fast locals. A generator step still costs more than a
call: each pause and resume saves and restores the frame, and each
coroutine call
creates a generator object. Most of the remaining time is in Loup's runtime (an
allocation for every int, atomic reference counts, an address registry)
rather than in the interpreter's own code; see
[usersguide/loup-notes.md](usersguide/loup-notes.md) #19 and #24. Under
`loup run` (1.35.0), `fib(20)` takes 1.3 s and the arithmetic loop 7.8 s.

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
