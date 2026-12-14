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

All 204 golden tests pass on Loup 1.35.0 natively and with
`LOUP_PYTHON_VM=0`, and the 181 that need no C library (no `# lanes:
native` line) also under `loup run`. See
[usersguide/testing.md](usersguide/testing.md).

## Performance

Native build, Loup 1.35.0, on an Apple M2 Pro, measured on 2026-12-11.
Times are the best of three runs (five for startup); execution rows time
the workload inside the script.

| Workload | CPython 3.12 | CPython 3.15 | loup-python | vs 3.12 |
|---|---|---|---|---|
| `fib(20)`, recursive | 0.58 ms | 0.42 ms | 2.3 ms | ~4x |
| 100k-iteration arithmetic loop | 9.4 ms | 7.1 ms | 22 ms | ~2.5x |
| The same loop inside a function | 4.8 ms | 3.4 ms | 10 ms | ~2x |
| Counting 18k words in a dict | 0.87 ms | 0.66 ms | 3.7 ms | ~4x |
| Generators: a 100k-item generator and a 50k-item `sum(genexp)` | 4.4 ms | 3.5 ms | 22 ms | ~5x |
| Coroutines: 100k `await`s of an `async def` call | 7.3 ms | 6.6 ms | 41 ms | ~5.5x |
| `re.sub(r"\s+", " ", ...)` on 7.7k characters | 0.14 ms | 0.12 ms | 0.19 ms | ~1.5x |
| Startup: `print(1)` | 15 ms | 12 ms | 4.6 ms | faster |
| Startup with `import typing, dataclasses, enum, collections` | 26 ms | 18 ms | 36 ms, with the module cache written | ~1.5x |

Yes, these numbers are bad.. That is the first priority to investigate the implementation
to see why the performance is not comparable.

### Compared with RustPython

RustPython is a Python interpreter written in Rust. These numbers compare
it with loup-python and CPython 3.15 on 2026-12-13, on the same M2 Pro.
loup-python is the native build of commit 83085bb (VM perf round 23).
RustPython is release 0.5.0, built with `--release` and the features
`stdlib,stdio,host_env,freeze-stdlib,importlib,threading` (0.6.0 needs
rustc 1.95). One script ran on all three interpreters, which took turns
for three rounds. Each workload is timed inside the script, and each
cell is the best of fifteen runs (five per round). The machine was under
load from other jobs (load average 8 to 10), so read the ratios as
approximate. The loup-python rows here agree with the table above.
To rerun the comparison, use
`python3 tools/bench_compare.py --rustpython PATH`. Its docstring gives
the `cargo install` command for RustPython, and the workloads are in
`tools/bench_workloads.py`.
Times are in milliseconds. The last column is RustPython's time divided
by loup-python's, so above 1 means loup-python is faster:

| Workload | CPython 3.15 | loup-python | RustPython 0.5.0 | loup-python vs RustPython |
|---|---|---|---|---|
| `fib(20)`, recursive | 0.42 | 2.38 | 6.56 | 2.8x faster |
| 100k-iteration arithmetic loop, module level | 7.27 | 25.75 | 20.04 | 1.3x slower |
| The same loop inside a function | 4.52 | 12.29 | 15.63 | 1.3x faster |
| Counting 18k words in a dict | 0.61 | 3.59 | 4.27 | 1.2x faster |
| Generators: a 100k-item generator and a 50k-item `sum(genexp)` | 3.53 | 23.37 | 21.62 | 1.1x slower |
| Coroutines: 100k `await`s of an `async def` call | 6.70 | 37.53 | 38.63 | about the same |
| `re.sub(r"\s+", " ", ...)` on 7.7k characters | 0.14 | 0.20 | 2.98 | 15x faster |
| 100k method calls `o.m(i)` | 1.82 | 16.95 | 41.85 | 2.5x faster |
| 100k instance attribute reads `o.v` | 0.94 | 5.11 | 17.63 | 3.5x faster |
| 100k property reads `o.p` | 1.75 | 19.71 | 45.92 | 2.3x faster |
| 100k `C(i)` with an `__init__` | 5.42 | 33.80 | 82.25 | 2.4x faster |
| 20k `str(i).zfill(6).upper()`, then join and split | 2.50 | 14.47 | 11.22 | 1.3x slower |
| Sorting 100k ints | 7.93 | 23.72 | 1326 | see below |

loup-python is 2.3 to 3.5 times as fast as RustPython on calls,
attribute and property reads and constructors, where the VM work has
gone, and 15 times as fast on regular expressions. The two are about
even on generators, coroutines and dict updates. RustPython is about 20%
faster on loops at module level, where loup-python's global-variable
access costs more, and on code dominated by string methods. RustPython
0.5.0's `list.sort` took 1373 ms on 100k ints, and building the list
only 14 ms. That looks like a RustPython defect rather than a real
comparison. Against CPython 3.15, loup-python is 3 to 11 times slower on
these workloads, and RustPython 3 to 26 times slower, leaving out the
sort.

Startup, measured by `tools/bench_compare.py` as the best of five whole
runs: `print(1)` takes 5.4 ms on loup-python, 13.6 ms on CPython 3.15
and 29 ms on RustPython. `import typing, dataclasses, enum, collections`
takes 38 ms on loup-python, 23 ms on CPython 3.15 and 64 ms on
RustPython.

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

Keyword calls and swaps (2026-12-10). A method or a constructor called
with keyword arguments went the general way: an argument list and a dict
of the keywords, matched to the parameters by name. The VM now arranges
those calls as positional ones, as it already did for functions, and
each function keeps the parameter order of the keyword names it was last
called with, so a repeated call compares no names. This counts for more
than the rows suggest: the modules in `lib/` pass their arguments by
name. `a, b = b, a` builds and unpacks no tuple, as in CPython, and
`hasattr` is found by number, as `getattr` is. The middle column is
loup-python before these changes:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `f(n=1)` | 15 ns | 150 ns | 138 ns |
| `f(a=1, b=2)` | 19 ns | 282 ns | 199 ns |
| `o.m(a=1, b=2)` | 22 ns | 1018 ns | 280 ns |
| `C(a=1, b=2)`, an `__init__` with a default | 149 ns | 1212 ns | 568 ns |
| `a, b = b, a` | 2 ns | 181 ns | 69 ns |
| `hasattr(o, 'zz')`, missing | 16 ns | 384 ns | 260 ns |

The tables so far timed each loop in a function that `exec()` made.
Until 2026-12-11 such a function read every name that was not its own
through the scopes around it, not as a global: a builtin took 69 ns to
find there and 12 ns in a script's function. Their rows that name a
builtin (`len`, `abs`, `isinstance`, `str`, ...) count that difference,
about 57 ns a name, which a program did not pay. The tables from here
on are timed in a script's own functions. Their middle column is
loup-python at f2ecb9d (2026-12-10), timed the same way.

Regular expressions (2026-12-10 and 11). The engine made new lists for
each attempt to match, and `re.sub` built a tuple of spans for each
match and took it apart again; both now reuse or read what is there,
and each compiled pattern keeps its engine. `search`, `match`,
`findall` and `finditer` of a str pattern on a str are one native call
each, which makes the `Match` objects itself, instead of `_sre.py`'s
Python code; any other call still runs that code. A repeat of one
character or class (`\s+`, `.*?`) is one instruction, as in CPython,
not a branch for each character, and `Match.group` reads group 0 and an
int group itself:

| Operation | CPython 3.15 | loup-python, 2026-12-10 | loup-python |
|---|---|---|---|
| `re.sub(r"\s+", " ", text)`, 7.7k characters | 121 µs | 804 µs | 192 µs |
| `w.sub(r"<\1>", text)`, a group in the template | 181 µs | 1204 µs | 313 µs |
| `p.findall(text)` | 104 µs | 1033 µs | 169 µs |
| `list(p.finditer(text))` | 128 µs | 3350 µs | 498 µs |
| `p.split(text)` | 107 µs | 1542 µs | 1009 µs |
| `p.search('abc def')` | 123 ns | 6587 ns | 1217 ns |
| `q.match(s)`, `[ \t\n\r]*` | 89 ns | 6545 ns | 1160 ns |
| `re.match(r"<.*?>", s)` | 288 ns | 9140 ns | 3307 ns |
| `m.group()` | 27 ns | 2054 ns | 755 ns |
| `m.group(1)` | 24 ns | 3575 ns | 1232 ns |

`split` still cut the text in `_sre.py`'s Python code then; it is a
native call too since the next round (below). A `Match` is a Python
instance with six attributes, which most of what is left in `finditer`
and `search` makes.

Exceptions (2026-12-11). A raise made a traceback that copied its
frame's names, and each `except` clause went through the VM's general
exception path. Matching a class, binding the name and leaving the
handler are now arms of the VM loop; a traceback keeps the frame's code
and position; a class's place among the builtin exceptions is worked
out once; and a builtin exception made with plain arguments takes a
direct path. `getattr(o, name, default)` returns the default without
making the `AttributeError`:

| Operation | CPython 3.15 | loup-python, 2026-12-10 | loup-python |
|---|---|---|---|
| `raise E` caught by `except E` | 60 ns | 2212 ns | 801 ns |
| `ValueError('x')` | 37 ns | 746 ns | 326 ns |
| `d['a']`, the `KeyError` caught | 79 ns | 1724 ns | 812 ns |
| `o.zz`, the `AttributeError` caught | 200 ns | 2434 ns | 1305 ns |
| a call that raises, caught by its caller | 135 ns | 2801 ns | 1279 ns |
| `getattr(o, 'zz', None)` | 17 ns | 350 ns | 236 ns |

An exception that leaves a frame makes a second traceback and a
traceback instance, about 500 ns of what is left in the last two rows.

Calls, numbers and values (2026-12-11). Defaults are kept with the
function in parameter order. A function of an extension module
(`_json`, `binascii`, `_bisect`) binds its arguments into one list,
with a bit for each one given. A function with plain parameters and
`*args` packs the extra arguments where they are on the VM's stack.
`hash()` of an instance or a class is its id shifted, as in CPython,
with no string made. The compiler folds constant int and str
operations, and `if` and `while` jump on a comparison, a chained one
too, without making a bool. `1 << k` stays an int when the result fits
in one, instead of being made as a big int. `float(s)` of a plain
number is one `strtod`, and a float's shortest `repr` is worked out in
ints when it fits. A tuple's dict key takes a small int's
text from a table. `o[a:b]`
is one instruction, which cuts a str, list or tuple itself:

| Operation | CPython 3.15 | loup-python, 2026-12-10 | loup-python |
|---|---|---|---|
| `h(1)`, three defaults left out | 15 ns | 147 ns | 127 ns |
| `p.meth()`, into `*args` | 11 ns | 313 ns | 191 ns |
| `_json.encode_basestring_ascii(s)` | 22 ns | 746 ns | 399 ns |
| `binascii.crc32(b)` | 20 ns | 789 ns | 452 ns |
| `bisect_left(l, 50)`, 100 items | 36 ns | 1179 ns | 785 ns |
| `hash(k)`, an instance | 12 ns | 903 ns | 184 ns |
| `1 << k`, `k = 62` | 20 ns | 2646 ns | 54 ns |
| `1 << 10` | 0 ns, folded | 47 ns | 6 ns |
| `if 0 <= g <= 3:` | 9 ns | 121 ns | 57 ns |
| `if 0 < g:` | 4 ns | 33 ns | 18 ns |
| `float('1.25')` | 33 ns | 634 ns | 115 ns |
| `repr(x)`, `x = 3.14159` | 122 ns | 500 ns | 309 ns |
| `[]` | 11 ns | 102 ns | 67 ns |
| `dt[(i, j)]` | 32 ns | 623 ns | 366 ns |
| `s[3:5]` | 24 ns | 285 ns | 100 ns |
| `l[2:5]` | 31 ns | 389 ns | 160 ns |

The rest of a constructor call is spread over allocations and the
instance's attribute dict (`C(1, 2)` 456 ns against CPython's 60 ns).

Loops, globals, method calls and `split` (2026-12-11). Each step of a
`for` loop over a range or a list read its cursor and its range or list
from the VM's stack, each read a counted copy and its release; the value
stack now keeps the loop that stepped last, and a generator, which has a
stack of its own, keeps its loop between resumes. A function's code
keeps the globals it reads, as it kept builtins, while no name of the
module is stored or deleted (each module counts its own stores, so a
store touches nothing shared). A method call keeps the class attribute
it found for the instance's class while no class changes, so it looks
in no class dict, and an attribute store reads what the class keeps
about its stores before it calls anything. `Pattern.split` of a str is
one native call, which slices the pieces as it scans; a `maxsplit` with
`__index__`, or of the wrong type, is now taken or refused as CPython
does. The middle column is loup-python before these changes, the build
of the tables above:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `for i in range(1000)`, a step | 2.8 ns | 24.4 ns | 18.4 ns |
| `for x in l`, a step | 3.8 ns | 24.0 ns | 18.7 ns |
| `G`, a global read in a function | 2.0 ns | 16.4 ns | 14.8 ns |
| `o.m(1)`, the method two classes up | 12 ns | 159 ns | 137 ns |
| `o.a = i` | 3 ns | 64 ns | 59 ns |
| `C(1, 2)` | 66 ns | 483 ns | 440 ns |
| a generator's step | 31 ns | 161 ns | 152 ns |
| `p.split(text)`, 7.7k characters | 107 µs | 1019 µs | 177 µs |
| `w.split(text)`, a group in the pattern | 128 µs | 1577 µs | 282 µs |

Of what is left, a generator's step is still a call of the VM loop of
its own, with its frame pushed and popped around it; a constructor's is
mostly the instance's attribute dict (finding, setting and growing it)
and counting values; and each read of a local still makes two calls
into the Loup runtime.

Constructors, class attributes, properties, `with`, `super()` and `in`
(2026-12-11). A class keeps the `__init__` its constructor call found,
and reading a name an instance does not have answers a class attribute
that is no descriptor (a constant, a default) from what the method calls
keep for the name, both while no class changes; a property read finds
its property there too, and whether the class has `__getattr__` from
what the class keeps. `with` calls a manager's `__enter__` and
`__exit__` as the VM calls methods, inline, when they are functions on
its class, and `super().m(...)` runs `m` the same way when super finds a
function in a class statement's class. `in` of a list or tuple compares
an int with the ints and a str with the strs itself and skips the items
of the other kind; `in` and `not in` jump without making a bool, and the
comparisons that make one give the runtime's own `True` and `False`.
Reading an unset `__slots__` member now names the type as CPython 3.15
does. The middle column is loup-python before these changes, the build
of the table above (the same benchmark, run again):

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `C(1, 2)`, three attributes set in `__init__` | 61 ns | 429 ns | 412 ns |
| `o.k`, a class constant | 2 ns | 136 ns | 52 ns |
| `o.p`, a property | 10 ns | 201 ns | 171 ns |
| `with ctx: pass` | 32 ns | 929 ns | 257 ns |
| `Q()`, whose `__init__` calls `super().__init__()` | 80 ns | 903 ns | 489 ns |
| `50 in l`, a list of 100 ints | 265 ns | 1118 ns | 381 ns |
| `if i in s`, a set | 9 ns | 84 ns | 60 ns |
| `x = a is None` | 3 ns | 49 ns | 35 ns |

The workloads in the first table do not move with these. A plain method
call (`o.m()`) measures about 5% slower in a loop of its own after this
round, with the same work done per call: the VM loop's machine code is
laid out differently, which the workloads do not show.

Comparisons, `str.format`, tuples, `split`, exceptions and keyword calls
(2026-12-11).
The comparisons that made a new bool give the runtime's own `True` and
`False`. Two tuples are compared, and `isinstance` reads a tuple of
types, with the tuple's items read where they are: each call copied the
list first ([usersguide/loup-notes.md](usersguide/loup-notes.md) #28).
Two floats are compared in the VM's own comparison. `str.format` takes a
format's pieces from its cache as one object, puts a format of up to
two fields together with `+`, and is called by the VM itself, and an
f-string of two or three parts is joined with `+`. An iterator over a
tuple reads the tuple where it is. `split()` with no separator cuts the
words of a str of ASCII characters itself as it reads the str, a tab or
a newline included: a line read from a file took the general path
before. The VM makes an exception whose class takes BaseException's
constructor itself, with its arguments read from the stack into `args`.
A keyword call repeated from the same site, with its keywords in their
parameters' order, moves the values into place on the stack itself.
`s.split(1)` and `s.partition(1)` now raise with CPython's messages. The
middle column is loup-python before these changes:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `t1 == t2`, two pairs | 19 ns | 355 ns | 88 ns |
| `t1 < t2` | 27 ns | 376 ns | 106 ns |
| `sorted` of 100 pairs | 6.8 µs | 206 µs | 62 µs |
| `isinstance(v, (int, float))` | 40 ns | 361 ns | 243 ns |
| `if a < b`, floats | 3 ns | 74 ns | 53 ns |
| `"{}-{}".format(i, i)` | 106 ns | 726 ns | 396 ns |
| `f"{i}-{i}"` | 102 ns | 316 ns | 234 ns |
| `for x in t`, a tuple of 5, per item | under 1 ns | 115 ns | 66 ns |
| `for a, b in zip(l, t)`, per pair | 7 ns | 97 ns | 64 ns |
| `text.split()`, 9 words | 153 ns | 927 ns | 777 ns |
| `line.split()`, with a tab and a newline | 102 ns | 1769 ns | 443 ns |
| `ValueError("x")` | 38 ns | 330 ns | 218 ns |
| `raise ValueError("x")`, caught in the same function | 75 ns | 865 ns | 742 ns |
| `k(1, c=3)`, `def k(a, b=2, c=3)` | 18 ns | 179 ns | 135 ns |
| `o.m(1, c=3)` | 20 ns | 265 ns | 220 ns |

The workloads in the first table do not move with these. What is left
in the rows above is mostly allocation in the Loup runtime: each object,
str or list is a block allocated and freed, and some of loup-python's
objects (a dict, an iterator, a traceback entry) are laid out larger
than the runtime's small-block lists take, so they come from `calloc`.

Builtin types, functions and methods called by the VM (2026-12-11).
`range`, `enumerate`, `zip`, `reversed`, `bool`, `set`, `iter`,
`sorted`, `any` and `all`, and `list()`, `dict()`, `object()` and the
other types with no argument are made by the VM from the arguments on the
stack, and a `for` loop over `range(...)` makes no range object. `round`
of a float to up to four places works in ints. A str of ASCII characters
is tested, encoded and counted by its bytes. The VM calls `str.count`,
`list.reverse` and `list.sort` itself, and `l.sort()` sorts a list of ints
or strs where it is. Other method calls on ints, floats, tuples and sets
go to the method without making a bound method. `reversed()`,
`int.bit_length(1)` and the other methods of int and float that take no
arguments, and an unbound method called with none, now raise with
CPython's messages. The middle column is loup-python before these
changes:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `range(5)` | 18 ns | 263 ns | 76 ns |
| `g(0)`, whose body is `for i in range(k): pass` | 41 ns | 429 ns | 186 ns |
| `enumerate(l)`, a list of 3 | 50 ns | 605 ns | 312 ns |
| `bool(n)` | 9 ns | 167 ns | 54 ns |
| `list()` | 30 ns | 196 ns | 80 ns |
| `sorted(l)`, 3 ints | 74 ns | 532 ns | 448 ns |
| `any([0, 0, 1])` | 51 ns | 455 ns | 361 ns |
| `round(f, 2)` | 138 ns | 6.8 µs | 368 ns |
| `s.encode()`, ASCII | 22 ns | 1252 ns | 208 ns |
| `s.count("a")` | 14 ns | 722 ns | 86 ns |
| `s.isdigit()` | 9 ns | 248 ns | 68 ns |
| `l.reverse()`, 3 items | 7 ns | 438 ns | 65 ns |
| `l.sort()`, 3 ints in order | 19 ns | 854 ns | 148 ns |
| `x.bit_length()` | 7 ns | 330 ns | 182 ns |
| `st.update(l)` | 26 ns | 477 ns | 320 ns |

The workloads in the first table do not move with these.

A module read from the module cache leaves its functions undecoded until
they are first needed (2026-12-11). The syntax tree of a function's body
stays in the file's bytes, with its docstring beside it, until something
reads the body (the tree walker, `__code__`, `inspect`), and the code
object of a function that makes no function or class waits for its first
call. A class's `__static_attributes__` are kept in the file. The middle
column is loup-python before this, with warm caches, best of five:

| Measurement | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `import typing, dataclasses, enum, collections` | 4.7 ms | 39.6 ms | 30.6 ms |
| the same with `argparse`, `json`, `re` and `pathlib` | 8.0 ms | 67.3 ms | 48.7 ms |
| the first four again, `sys.modules` cleared | 3.4 ms | 36.8 ms | 28.1 ms |
| peak memory with all eight | 21.2 MB | 57.5 MB | 45.8 MB |

Most of what remains is running the modules' bodies (about 18 ms of the
first row) and decoding their trees (3.3 ms) and code (2.6 ms, 6.2 ms
before); reading the 25 files takes 3.1 ms, most of it in Loup's
`readBytes`, which appends the bytes to the list one at a time.

`__slots__` members and namedtuple fields (2026-12-11). The VM took a
slot member for a property, so every read of one called the member's
getter as a builtin; it now reads the value from the instance, as it
reads an attribute of the instance's own. A namedtuple's fields were
properties over `operator.itemgetter`, as `collections` makes them when
`_collections` has no `_tuplegetter`; `_collections._tuplegetter` now
makes them natively, with CPython's messages, and the VM reads the
tuple's item itself. The loop around each is subtracted:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `s.a`, a `__slots__` member | 1.6 ns | 605 ns | 79 ns |
| `s.a`, a base class's member | 1.4 ns | 628 ns | 80 ns |
| `p.x`, a namedtuple field | 7.4 ns | 933 ns | 76 ns |

Calls that pass their arguments on, generators' methods and small
dicts (2026-12-11). An instance whose class defines `__call__` is
called as a method call in the same loop; `f(*args, **kwargs)` and
`obj.m(*args, **kwargs)` with no keywords to pass are plain calls; and a
call's only `**mapping` is passed as it is when it is a plain dict of
str keys. `send`, `close` and `throw` of a generator or a coroutine are
called by the VM itself, and `throw()` of what is no exception raises
its TypeError itself, as CPython's does, instead of throwing it into
the generator. A dict of up to four slots keeps no index of its keys,
so making one allocates two collections fewer. The loop around each is
subtracted:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `o(1)`, a class with `__call__` | 38 ns | 345 ns | 163 ns |
| `f(*args, **kwargs)`, `kwargs` empty | 30 ns | 1484 ns | 332 ns |
| a `functools.wraps` wrapper's call | 60 ns | 2006 ns | 800 ns |
| `partial(f, 1)()` | 25 ns | 2790 ns | 1484 ns |
| `itemgetter(1)(t)` | 11 ns | 720 ns | 547 ns |
| `gen.send(1)` | 27 ns | 756 ns | 185 ns |
| `gen.close()`, finished | 8.6 ns | 604 ns | 45 ns |
| `{}` | 14 ns | 263 ns | 226 ns |
| `{'a': 1, 'b': 2, 'c': 3}` | 58 ns | 623 ns | 539 ns |

An `lru_cache` hit still took 2.5 µs then (CPython 19 ns): its wrapper
is Python here and C there, and its `*args, **kwds` make a tuple and a
dict each call. The VM answers most hits itself since the next round.

`lru_cache`, `partial`, methods that builtins call, attribute misses,
subscripts and method calls (2026-12-11). `functools.lru_cache`'s
wrapper and `functools.partial` are classes of `lib/_functools.py` that
the VM knows: a cache hit of one int or str argument is answered in
the VM loop from the wrapper's own cache, and a partial with no
keywords puts its function and arguments in its place, so the function
runs as a frame of the loop. A Python method that native code calls (a
class's `__eq__`, `__len__` or `__getitem__`, a `sorted` key, the
function `map` calls) gets its arguments pushed on the VM's stack, with
no argument list. `o.__class__` is the instance's class unless a class
defines `__class__`. `getattr` with a default and `hasattr` of a name
an instance and its classes do not have, and no `__getattr__` gives,
answer without the `AttributeError`; on a class, the builtin types'
descriptors are searched only for names that are among theirs. The
compiler marks `l[i]`, `d['k']` and `o.x` of a local, and `l[i] = v`
and `d[k] = v`, as one instruction each, which reads or stores where
the operands are. A method call keeps a place for the method under its
receiver, as CPython does, so the receiver and the arguments no longer
move up one place on the VM's stack for each call. The middle column is
loup-python before these changes:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `f(5)`, an `lru_cache` hit | 20 ns | 2420 ns | 174 ns |
| `g(5)`, an `lru_cache(maxsize=128)` hit | 21 ns | 3403 ns | 237 ns |
| `partial(two, 1)()` | 25 ns | 1432 ns | 176 ns |
| `a == b`, a class's `__eq__` | 27 ns | 416 ns | 225 ns |
| `len(a)`, a class's `__len__` | 26 ns | 347 ns | 234 ns |
| `a[1]`, a class's `__getitem__` | 10 ns | 379 ns | 268 ns |
| `sorted(l, key=f)`, 10 items, per item | 28 ns | 457 ns | 356 ns |
| `o.__class__` | 2.7 ns | 199 ns | 55 ns |
| `a == b`, two dataclass instances | 56 ns | 1185 ns | 601 ns |
| `getattr(o, 'zz', None)` | 17 ns | 248 ns | 119 ns |
| `getattr(C, 'zz', None)` | 16 ns | 670 ns | 270 ns |
| `x = l[i]` | 3.3 ns | 48 ns | 14 ns |
| `l[i] = v` | 3.6 ns | 62 ns | 35 ns |
| `d[k] = d[k] + 1` | 26 ns | 134 ns | 83 ns |
| `v = o.x` | 3.1 ns | 42 ns | 19 ns |
| `v = o.K`, a class constant | 2.6 ns | 60 ns | 42 ns |
| `o.m(1, 2)` | 12 ns | 162 ns | 136 ns |
| `C.s(1)`, a staticmethod | 20 ns | 119 ns | 127 ns |
| `l.append(1); l.pop()` | 20 ns | 122 ns | 134 ns |

Two rows got slower: a staticmethod's call and the builtin methods the
VM calls itself (`l.append`, `d.get`) cost 8 to 12 ns more, as the
method's place is pushed and the receiver popped, and a
staticmethod's arguments move down over its receiver. The workloads
in the first table do not move with these changes.

Augmented assignment to an attribute or an item (2026-12-11).
`o.a += v` and `c[k] += v` copy their operands up the stack, read the
attribute or item, and swap the result under them before the store, as
CPython's bytecode does. The VM reads the attribute or item where the
operands are and stores the result into place, with no copies and no
swaps; any other kind of attribute or container takes the instructions
one by one. The loop around each is subtracted:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `o.total += 1` | 11 ns | 150 ns | 93 ns |
| `o.total -= i` | 11 ns | 147 ns | 97 ns |
| `d[k] += 1` | 28 ns | 210 ns | 127 ns |
| `l[i] += 1` | 14 ns | 194 ns | 110 ns |
| `o.items[i] += 1` | 16 ns | 184 ns | 106 ns |

Classes, calls that unpack, `%`, `super()`, strs and sorting
(2026-12-12). A class attribute read keeps what it found for the class in
the code object while no class changes, also through a metaclass; an
`lru_cache` hit of several arguments, or of classes, instances and
tuples, is found by the key's hash and identity, as the typing module's
caches are; a class statement computes its `global` names and
annotations once and keeps its body's code object. A call whose only
arguments are `*t` (and `**d`) passes `t` itself, a function of plain
parameters with `*args` or `**kwargs` called with positional arguments
runs as a frame of the loop, and `dict(a=1)` makes its dict from the
keywords where they are. A `%` format is kept taken apart, and `repr`,
`hash` and `strip()` read a str by its bytes where it is ASCII; a `for`
loop over such a str reads it by byte where it is, as it reads a list.
`super()` reaching a builtin type calls its method on the instance's
builtin value, and `super().__init__()` reaching `object` does nothing.
A tuple comparison orders two ints or two strs itself, and the general
sort is CPython's timsort without galloping, so input already in order
or reversed takes n - 1 comparisons, as in CPython. The loop around each
is subtracted:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `Color.RED`, an enum member | 4.2 ns | 215 ns | 43 ns |
| `C.x` of a class with a metaclass | 3.8 ns | 158 ns | 44 ns |
| `'__new__' in C.__dict__` | 7.7 ns | 2131 ns | 569 ns |
| A class statement with four methods | 2.5 µs | 10.2 µs | 8.8 µs |
| A subclass statement with one method | 2.4 µs | 8.5 µs | 6.3 µs |
| An `Enum` class with three members | 20 µs | 231 µs | 203 µs |
| `Generic[T]` | 391 ns | 10.0 µs | 2.6 µs |
| `f(1, 2)`, an `lru_cache` hit | 37 ns | 5969 ns | 565 ns |
| `f(*t)` into `def f(a, b)` | 16 ns | 265 ns | 141 ns |
| `f(*t)` into `def f(*a, **k)` | 38 ns | 657 ns | 372 ns |
| `f(1, 2)` into `def f(a, b, **kw)` | 20 ns | 380 ns | 241 ns |
| `dict(a=1, b=2)` | 60 ns | 966 ns | 460 ns |
| `'_%s__' % name` | 62 ns | 474 ns | 204 ns |
| `'%r' % (s,)` | 36 ns | 989 ns | 373 ns |
| `repr(s)`, 176 characters | 291 ns | 5884 ns | 571 ns |
| `hash(s)` | 17 ns | 701 ns | 106 ns |
| `for c in s`, 8 characters | 53 ns | 777 ns | 316 ns |
| `s.strip()` | 23 ns | 475 ns | 153 ns |
| `super().__setitem__(k, v)` in a dict subclass | 91 ns | 1328 ns | 915 ns |
| `super().append(v)` in a list subclass | 50 ns | 748 ns | 571 ns |
| `super().__init__()` reaching `object` | 86 ns | 934 ns | 443 ns |
| `sorted(l)`, 100 objects with `__lt__` in reverse order, per item | 29 ns | 1125 ns | 239 ns |
| `sorted(l)`, 50 tuples | 2.4 µs | 25.5 µs | 12.8 µs |

Two differences from CPython turned up and were fixed on the way: `f(*x,
**y)` checks that `x` is iterable after `**y` is evaluated, as CPython
does, and a `defaultdict` subclass's `super().__getitem__(k)` calls
`__missing__` for a missing key.

Objects as dict and set keys, and `join` (2026-12-12). An instance keyed
by its identity keeps its key text, and its class the answer that it is
so keyed, until a class changes; a Python `__hash__` is called with no
argument list, and the key text of the hash it gives is kept for the next
lookup of the same key; `join` appends to its result in place. The loop
around each is subtracted:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `d[o]`, a plain object | 11 ns | 362 ns | 114 ns |
| `o in s`, a plain object | 7.2 ns | 365 ns | 117 ns |
| `s.add(o)`, a plain object | 20 ns | 441 ns | 206 ns |
| `d[k]`, a key with a Python `__hash__` | 29 ns | 549 ns | 351 ns |
| `','.join(l)`, 5 strs | 57 ns | 307 ns | 226 ns |
| `', '.join(l)`, 100 strs | 739 ns | 2184 ns | 1688 ns |

`setattr` and `object.__setattr__` (2026-12-12). The VM calls both
itself, with the arguments where they are on its stack, and stores into
a plain instance as `o.x = v` does; whatever has a `__setattr__`, a
property or another descriptor in the way goes the general way. A frozen
dataclass's `__init__` sets each field through `object.__setattr__`. The
loop around each is subtracted:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `setattr(o, "x", i)` | 22 ns | 296 ns | 106 ns |
| `object.__setattr__(o, "x", i)` | 47 ns | 615 ns | 162 ns |
| `F(i, i)`, a frozen dataclass of two fields | 147 ns | 1611 ns | 691 ns |

Names that once had a descriptor, and classes with a metaclass
(2026-12-13). A class keeps the names whose class attribute could come
before an instance's own (a property, another descriptor, an instance);
such a name is read and stored the full way. A name stayed there after
its attribute was deleted, which every dataclass field with a
`default_factory` is: the class body holds a `Field` object there, which
the decorator deletes. The name now leaves when no class has such an
attribute of it. A class whose metaclass has no `__call__` of its own,
which `ABCMeta` has not, and a class whose `__abstractmethods__` is empty,
as `ABCMeta` sets on every class with no abstract methods, are now called
as a plain class is. The loop around each is subtracted:

| Operation | CPython 3.15 | loup-python, before | loup-python |
|---|---|---|---|
| `t.tags`, a dataclass field with a `default_factory` | 4 ns | 246 ns | 43 ns |
| `t.tags = v` | 4 ns | 190 ns | 72 ns |
| `T(i, i)`, a dataclass with such a field | 95 ns | 859 ns | 730 ns |
| `Impl(i, i)`, a subclass of an `abc.ABC` | 89 ns | 1057 ns | 422 ns |
| `C(i, i)`, a class whose metaclass is a plain `type` subclass | 86 ns | 730 ns | 413 ns |
| `S(i, i)`, a class with `__slots__` | 48 ns | 470 ns | 445 ns |

Running a `for` loop's generator in the loop itself, as CPython 3.12
does, was tried and measured: saving and restoring the loop's frame
costs as much as the call it saves (104 ns an item before, 110 ns
after), so a generator is still resumed by a call.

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
