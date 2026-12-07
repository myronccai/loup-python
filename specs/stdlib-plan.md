# Plan: the full CPython standard library

Status: proposed, 2026-11-27. The target is CPython 3.15 (3.15.2 measured).

## 1. Goal

Every public module of CPython 3.15's standard library imports and behaves
as it does in CPython, on macOS and Linux. "Public" means the 192 names in
`sys.stdlib_module_names` without a leading underscore. Section 8 lists
the exceptions. Behavior is checked the way the rest of loup-python is
checked, against CPython, using CPython's own test suite as the acceptance
tests (section 7.3).

## 2. Where loup-python stands

Measured on 2026-11-27 with the native build. Per-module detail is in
[stdlib-modules.md](stdlib-modules.md).

| | CPython 3.15 | loup-python |
|---|---|---|
| Public library modules | 192 (296 with private ones) | 21 in `lib/` (Python, about 10k lines, rewritten or ported) and 4 in Loup (`builtins`, `math`, `sys`, `time`) |
| Pure-Python library code | about 290k lines (without the Tk GUI and IDE packages) | |
| Modules written in C (in Loup for loup-python) | about 100, of which 80 are loaded by some public module on macOS | 12 (`builtins`, `math`, `sys`, `time`, `_random`, `_os`, `_io`, `_regex` in Loup; `_types`, `_sre`, `_weakref` and `_thread` in Python) |

**Imports from CPython's sources.** With CPython 3.15's own library sources
placed where loup-python finds them first, 41 of 192 public modules import
unmodified. Most of those are empty package `__init__` files or
loup-python's own `builtins`, `math`, `sys` and `time`. About 23 are real
modules that work as they are: `abc`, `atexit`, `bisect`, `heapq`, `cmd`,
`collections`, `colorsys`, `datetime`, `difflib`, `enum`, `graphlib`,
`http`, `keyword`, `linecache`, `mimetypes`, `numbers`, `operator`,
`quopri`, `reprlib`, `stat`, `this`, `token`, `types` and `weakref`.

**2026-12-03, later.** Milestones 1, 2, 3 and 5 are done apart from what
waits on Loup (milestone 4's C-library bindings, and freeing values:
`gc`, `__del__` and weakrefs that expire). 151 public modules work from
CPython's sources ([stdlib-modules.md](stdlib-modules.md)); of the rest, 31
wait on milestone 4, and `antigravity` and `pdb` are listed only because
the survey's import of CPython's `os.py` or of an optional C module fails.
`sys.settrace`, `sys.setprofile`, `bdb`, `pdb`, `trace` and `profile` work
(`test_sys_settrace` 354 of 448, `test_bdb` 37 of 37, `test_pdb` 201 of
236). Threads are OS threads under a GIL. In CPython's test suite, 76 of
81 modules run and 6976 of their 9160 tests pass
([cpython-tests.md](cpython-tests.md)). Of the 5 that do not run,
`test_class` and `test_with` need `_testinternalcapi`, `test_collections`
needs `array`, and `test_statistics` and `test_pickle` run out of memory
because no value is ever freed.

**2026-12-03.** `sys.monitoring` events fire from the VM and the tree
walker, and `_lsprof` (Python over them), `faulthandler` and `_tracemalloc`
(the API, no traces) exist, so CPython's `cProfile`, `profiling.tracing`,
`pstats`, `faulthandler` and `tracemalloc` run. `test_monitoring` passes 39
of 100 tests (10 before, CPython 52; 63 of 95 without
`TestCApiEventGeneration`, which skips for want of `_testcapi` with its
tool ids taken; most of the rest compare CPython's offsets),
`test_faulthandler` 41 of 51 (CPython 42) and `test_tracemalloc` 30 of 51
(CPython 41; its trace checks fail).
`sys.settrace` and `sys.setprofile` still call nothing (milestone 5).

**2026-12-03.** After `unicodedata` (a Loup extension module over tables
generated from CPython 3.15's own; `\N{...}` escapes, `namereplace`, `re`'s
`\d` and `\w` and `str`'s predicates use the same tables), 25 of the 49
default test modules run, passing 614 of their 955 tests; none stops at
`unicodedata` any more.

**2026-12-03.** `pwd`, `grp`, `termios`, `mmap` and `syslog` call the C
library; `readline` is a Python stand-in (history, no line editing).
`posix` gained `posix_spawn`, the wait calls, `dir_fd`, `statvfs`,
`sendfile`, `chown` and pseudo-terminals, and `_signal` handles signals
from other processes (a kqueue polled by the interpreter). CPython's
`tty`, `pty` and `getpass` run unmodified.

**2026-12-03.** The import system is importlib's: CPython's `_bootstrap`
and `_bootstrap_external` adapted (lib/_frozen_importlib*.py) over the
native import, with `sys.meta_path`, `sys.path_hooks`, specs and loaders,
CPython's `importlib`, `importlib.util`, `importlib.machinery` and
`zipimport`, and `_imp` complete enough for them; also CPython's command
line, `site` at startup and a basic REPL. With measurement-only stand-ins
for what other packages provide (`unicodedata`, `binascii`, `marshal`,
`_testmultiphase`), `test_cmd_line`, `test_cmd_line_script`, `test_import`,
`test_importlib`, `test_pkgutil`, `test_runpy` and `test_modulefinder` run,
passing 842 of their 1512 tests (none passed before).

**2026-12-01.** After `_posixsubprocess`, `select` (with `poll` and
`kqueue`), `fcntl`, `resource`, `_socket`, posix's process functions, `os`'s
exec, spawn and popen functions, bytes paths, private name mangling and
`sys.get_asyncgen_hooks`, 116 modules import from CPython's sources (103
before: `fcntl`, `resource`, `select`, `selectors`, `socket`,
`socketserver`, `subprocess`, `ftplib`, `poplib`, `webbrowser`, `codeop`,
`nturl2path` and `warnings` are new) and 96 work. CPython's `subprocess`,
`socket` and `asyncio` run unmodified natively. In CPython's test suite 19
of the 49 default modules run, passing 400 of their 558 tests; of the 30
that do not, 20 stop at `unicodedata` ([cpython-tests.md](cpython-tests.md)).

**2026-11-30.** After `_struct`, `gc`, `sys.monitoring`, stand-ins for
`importlib._bootstrap` and `_bootstrap_external`, `except*`, and `*bases`
and `**keywords` in class statements, 103 modules import from CPython's
sources (`dbm`, `gc`, `pickle`, `shelve`, `struct`, `tarfile`, `timeit` and
`wave` are new) and 89 work. The survey now counts a C module loup-python
has its own version of (such as `_contextvars` or `_tokenize`) as present;
the count of 71 below did not. In CPython's test suite 17 of the 49 default
modules run, passing 319 of their 435 tests; most of the rest stop at
`unicodedata` or `_socket` ([cpython-tests.md](cpython-tests.md)).

**2026-11-29, later.** After the library on disk, `_io` (CPython's `_pyio`
adapted, under CPython's `io.py`), `_contextvars`, `_tokenize`, `_opcode`,
`_signal`, `_imp`, `time`'s calendar functions and `importlib.util`, 95
modules import from CPython's sources and 71 work (`calendar`,
`configparser`, `decimal`, `fileinput`, `io`, `shlex` and `site` are new).
CPython's `unittest`, `logging`, `traceback`, `inspect`, `threading` and
`test.support` run unmodified, and `tools/run_cpython_tests.py` runs
CPython's test suite ([cpython-tests.md](cpython-tests.md)): most test
modules stop at `_struct`, `unicodedata`, `gc`, `_warnings`,
`sys.monitoring`, `_socket` or `array`.

**2026-11-29.** 66 modules import from CPython's sources and 64 work,
after union types, the `sentinel` builtin, bytes patterns in `_sre`,
`posix`, `errno`, `_collections` and `_codecs` (CPython's `os`,
`functools`, `re`, `contextlib`, `glob`, `textwrap`, `html`, `tomllib`,
`codecs`, `encodings`, `json`, `locale` and `optparse` among them).
`argparse` imports, but `ArgumentParser()` imports `shutil`, which needs
`posix`'s file-descriptor calls (`os.open`). The first blockers now:
CPython's `_io` names (`io`, `configparser`, `tokenize`, `shlex`,
`fileinput`, `pickletools`), `posix` file descriptors, `_contextvars`,
`binascii`, `_imp`, `_struct`, `_socket` and `time.struct_time`
(`calendar`, `mailbox`), and the 3.12 f-string and t-string syntax.

The first failure for the other 151, as measured on 2026-11-27:

| First blocker | Modules |
|---|---|
| An import CPython's module makes that fails | 66: CPython's `os` finds no `posix` module 39 (loup-python's own `os` is separate), `types.UnionType` 15 (`functools`, and `re`, `json`, `textwrap` and `html` through it: `int \| str` needs a native union type), `_io` names 12 (CPython's `io` wants `DEFAULT_BUFFER_SIZE`, `FileIO` and the rest) |
| A missing C module | 66: `_contextvars` 6, `binascii` 6, `errno` 4, `_socket` 4, `_imp` 4, `_ast` 3, `select` 3, then single modules |
| Syntax loup-python cannot parse | 13: 3.12 f-strings 4, template strings `t"..."` (3.14) 4, type parameters 5 (`typing`, and `copyreg`, `pickle` and `shelve` through it) |
| Other | 6: no `_codecs` (`codecs`, `encodings`, `locale`, `calendar`, `pickletools`, `tokenize`) |

**Parsing.** 681 of the 694 library source files already parse (636 before
`lazy import`, `async`, PEP 758 and `complex` were added on 2026-11-27).
The other 13 fail on:

| Construct | Files |
|---|---|
| `type X = ...` aliases or type parameters | 7 |
| Template strings | 3 |
| 3.12 f-strings (nested quotes, backslashes) | 3 |

**C modules.** These counts come from CPython itself: how many public
modules really load each C module when imported (method in
stdlib-modules.md).

| C module | Public modules that load it |
|---|---|
| `_io` | 154 |
| `_abc` | 114 |
| `builtins` | 100 |
| `_types` | 94 |
| `itertools` | 92 |
| `_operator`, `_thread`, `_weakref` | 84 |
| `posix` | 81 |
| `_collections`, `_stat`, `errno` | 80 |
| `_functools` | 67 |
| `_sre` | 48 |
| `_contextvars` | 40 |
| `_codecs`, `time` | 35 |
| `_warnings` | 28 |
| `_imp` | 27 |
| `fcntl` | 22 |
| `math`, `_math_integer` | 20 |
| `grp`, `pwd` | 18 |
| `_struct` | 17 |
| `_ast`, `_tokenize`, `binascii` | 16 |
| `_opcode` | 14 |
| `_locale`, `select`, `zlib` | 13 |
| `_bz2`, `_lzma`, `_signal`, `_socket` | 12 |

**Language gaps**, beyond the syntax above:
- the buffer protocol beyond `memoryview` over bytes (`bytes`,
  `bytearray`, `complex`, `memoryview` and `frozendict` were done on
  2026-11-27 and 2026-11-28);
- metaclasses, which are accepted and ignored;
- weak references that expire, and `__del__` (both wait for Value release;
  `_weakref` exists, with references that never expire);
- `__reduce_ex__` (the protocol `copy` and `pickle` use; done 2026-12-03);
- `except*`;
- 3.14's unparenthesized `except A, B:`.

Assigning `obj.__class__` was silently ignored (fixed 2026-12-03: it has
CPython's checks, on instances and modules).

**Startup.** loup-python parses library source on each import, at 5.5 µs
per line natively. CPython compiles at 2.6 µs per line, and normally skips
even that by loading cached bytecode.

## 3. Approach

CPython's library is mostly Python running on top of C modules. loup-python
follows the same split.

1. **Run CPython's library sources unmodified.** Vendor CPython 3.15.x's
   `Lib/` (the PSF license allows redistribution with its notice), pinned
   to a release and refreshed with each point release.
   - Fixes go into loup-python, never into the vendored files.
   - A module that cannot run unmodified gets an override file in a
     separate overlay directory. Each override is listed in section 6 of
     python-subset.md.
2. **C modules become Loup extension modules**
   ([loup-extensions.md](loup-extensions.md)). Each one is either written
   in Loup, against CPython's documentation and its C source, or bound
   with `extern native` to the C library CPython wraps. Loup's native build
   has a zero-overhead C interface.
3. **Use CPython's pure-Python fallbacks first.** Where CPython ships one,
   loup-python uses it. A Loup accelerator comes later, and only when
   measurement says it pays. The fallbacks:
   - `_pydecimal`, `_pydatetime`, `_pyio`, `_py_abc`, `_py_warnings`;
   - the pure-Python parts of `pickle`, `json`, `heapq`, `bisect`,
     `operator`, `asyncio`, `ElementTree`, `zoneinfo`, `statistics`, `uuid`
     and `queue`;
   - `locale`'s emulation.
4. **Retire loup-python's own library modules.** As CPython's version of
   each of the 21 modules in `lib/` runs, the `lib/` copy is deleted. That
   gives one source of truth and exact behavior.

The C modules fall into four groups:

| Group | Count | Approach |
|---|---|---|
| Has a pure-Python fallback in CPython | about 20 | Use the fallback |
| Wraps a C library | about 15 | Bind the library: zlib, libbz2, liblzma, libzstd, OpenSSL (`_ssl`, `_hashlib`), SQLite, libffi (`_ctypes`), ncurses, readline, dbm. expat is written in Loup instead (loup-xml.md) |
| Neither | about 40 | Write in Loup (section 5) |
| Windows-only, Tk, CPython internals | about 15 | Out of scope (section 8) |

## 4. Milestones

Each milestone ends with a measurable result: modules that import from
CPython's unmodified source, and CPython test files that pass. The module
counts are from stdlib-modules.md (as generated on 2026-11-27) and are
cumulative with "works today" (20).

### Milestone 1: language and the Loup extension interface

Unlocks: every library file parses; `abc`, `builtins` and `zipimport`
import; the groundwork for everything after.

- **The Loup extension interface** (loup-extensions.md; first version
  done), with `math`, `sys`, `time`, `_random`, `_os`, `_io` and `_regex`
  moved onto it.
- **Syntax:**
  - `lazy import` (PEP 810; done 2026-11-27);
  - template strings and `string.templatelib` (PEP 750; done 2026-11-29);
  - 3.12 f-strings (PEP 701; done 2026-11-29: CPython's `dataclasses`
    parses, and with t-strings `annotationlib` gets as far as `_ast`);
  - `_ast`'s node classes (done 2026-11-29, generated from CPython: its
    `ast` imports; `annotationlib` then needs PEP 649's `type.__dict__`
    descriptors);
  - `ast.parse` and `compile()` to and from syntax trees (done
    2026-12-03: src/astparse.loup builds CPython's tree, positions and
    SyntaxErrors; lib/_astcompile.py checks a tree and hands it to the
    parser; `tools/ast_diff.py` compares every library file with CPython);
  - type parameters and `type` aliases (PEP 695; done 2026-11-29, with
    `_typing`: CPython's `typing.py` now gets as far as `annotationlib`'s
    template strings);
  - unparenthesized `except` (PEP 758; done 2026-11-27);
  - `async def`, `await`, `async for`, `async with` and async
    comprehensions, as coroutine objects on the generator-frame machinery
    (done 2026-11-27);
  - `except*` with `ExceptionGroup` (PEP 654);
  - deferred annotations and `annotationlib` (PEP 649/749).
- **Types:** `bytes`, `bytearray` and `complex` (done 2026-11-27, with
  `str.encode`, `bytes.decode` and binary-mode files), and `memoryview`
  (the buffer protocol).
- **Data model:**
  - real metaclasses: `__prepare__`, metaclass `__call__`, `__new__` and
    `__init__`, `__instancecheck__` and `__subclasscheck__`; the
    `__class_*__` hooks loup-python had instead are removed (done
    2026-11-27: CPython's `enum` runs unmodified);
  - weak references (`_weakref`), with `__del__` (done 2026-11-28 with
    references that never expire, since no object is freed yet; they
    become real when Value release works);
  - `__reduce_ex__` and `copyreg` (done 2026-12-03: `object.__reduce_ex__`,
    `__getstate__` and the builtin types' reduce methods as in CPython's C
    code; CPython's `copy.py` and `copyreg.py` replace loup-python's
    `copy`, and its `pickle.py`, `pickletools` and `shelve` run unmodified);
  - `__class__` assignment (done 2026-12-03, with `__dict__` assignment
    and `types.ModuleType` subclasses);
  - `sys._getframe` with frame and code objects that carry `f_back`,
    `f_globals`, `f_locals`, `f_lineno`, `f_code` and `co_*` (functions'
    `__code__`, with every `co_*` but the bytecode ones, done 2026-11-27);
- **Small modules:** a `builtins` module and `_types` (both done
  2026-11-27), and `_typing`.

Exit: all 694 vendored library files parse; the modules marked 1 import;
python-subset.md section 2.2 shrinks to `yield` placement only.

### Milestone 2: core runtime modules

Unlocks 89 modules (112 cumulative), including:
- `collections`, `functools`, `itertools`, `operator`, `typing`, `enum`,
  `dataclasses`, `abc`, `copy`, `types`;
- `re`, `json`, `string`, `textwrap`, `struct`, `base64`;
- `datetime`, `decimal`, `fractions`, `statistics`, `random`;
- `argparse`, `pprint`, `difflib`, `codecs`, `io`, `os`, `os.path`,
  `calendar`, `ipaddress`, `contextlib`, `inspect`.

| C module | Approach |
|---|---|
| `_io` | `_pyio` first; a Loup accelerator later (done 2026-11-29: lib/_io.py is `_pyio` adapted, under CPython's own `io.py`) |
| `_sre` | Loup: CPython's `re` compiles patterns to SRE opcodes, so this is an SRE engine (the existing `_regex` engine takes another format) |
| `_collections` | Loup: `deque`, `defaultdict`, `_count_elements`, `_tuplegetter` (done in Python 2026-11-29, without `_tuplegetter`, which CPython's `collections` does without) |
| `_functools` | Loup: `partial`, `reduce`, `cmp_to_key`, `_lru_cache_wrapper` (until then CPython's `functools` uses its pure-Python fallbacks: done 2026-12-03, lib/functools.py deleted; since 2026-12-06 `lib/_functools.py` stands in for the C module, so that CPython's `test_functools` runs its C variants) |
| `itertools` | Loup (loup-python has a Python version to start from) |
| `_operator`, `_abc`, `_warnings`, `_json`, `_heapq`, `_bisect`, `_pickle`, `_datetime`, `_decimal`, `_statistics`, `_locale` | CPython's pure-Python fallbacks (done 2026-12-03 for `operator`, `heapq`, `bisect` and `warnings`: their `lib/` copies are deleted; loup-python keeps its own `abc`, which imports faster; `_statistics` is a Loup extension after all, 2026-12-03: the fallback rounds differently from the C module, which CPython's compiler builds with fused multiply-adds). `_json` is done in Loup instead (`src/ext/json.loup`), and `lib/json/` is deleted: CPython's `json` runs over it; `_heapq` and `_bisect` are Loup extensions too since 2026-12-06 (`src/ext/heapqmod.loup`, `src/ext/bisectmod.loup`), so that CPython's `test_heapq` and `test_bisect` run their C variants |
| `_codecs` and the `encodings` package | Loup: UTF-8, UTF-16, UTF-32, Latin-1, ASCII and charmap codecs; the CJK codecs wait for milestone 4 (done 2026-11-29 as `lib/_codecs.py` over the native str/bytes codecs, with CPython's `codecs.py` and the `encodings` modules that need nothing more; the other 8-bit tables wait for the library on disk) |
| `_struct`, `binascii`, `_string`, `_stat`, `errno`, `atexit` | Loup (small); `errno`, `atexit`, `_struct` and `_string` done in Python (`_string` on 2026-12-03, under CPython's own `string`), and CPython's `stat` needs no `_stat`; `binascii` done 2026-12-03 as a Loup extension, src/ext/binascii.loup, because base64 and crc32 in Python ran 20 times slower than CPython |
| `_scproxy` | Python (done 2026-12-06: lib/_scproxy.py reads the system's proxy settings from `scutil --proxy`, so that `urllib.request`, and `pydoc` through it, import on macOS) |
| `unicodedata` | Loup, with tables generated from the Unicode database (done 2026-12-03: `src/ext/unicodedata.loup` over `src/unicodedb.loup`, with tables `tools/gen_unicodedata.py` generates from CPython 3.15's own module; the lexer, `re` and `str` use them too) |
| `math`, `_math_integer`, `cmath`, `time`, `_random` | Loup: extend the existing modules (done 2026-12-03 but for `time`: `_math_integer` shares `math`'s functions, `cmath` and `_random` are Loup extensions, and CPython's `random.py` runs unmodified, with `_sha2` in Loup for its str and bytes seeds) |
| `_contextvars` | Loup (done 2026-11-29 in Python, lib/_contextvars.py, under CPython's own `contextvars.py`) |
| `_thread`, `_signal` | Loup, single-threaded first (locks, `get_ident`, `signal` constants); `_thread` with OS threads and a GIL done 2026-12-03 (milestone 3) |
| `posix` | Loup, the core first: `stat`, `open`, `read`, `write`, `close`, `scandir`, `environ`, `getcwd`, `urandom` (done 2026-11-29 without the descriptor calls: `lib/posix.py` over `_os`, which calls the C library through `src/posixnative.loup`; usersguide/loup-notes.md #25 and #26 say why) |
| `_imp`, `marshal`, `gc`, `_opcode`, `_sysconfig` | Loup: shims and data tables (`_imp` done 2026-12-03 in Python, lib/_imp.py, under importlib's machinery; `marshal` done 2026-12-03 in Python, lib/marshal.py, without code objects) |
| `_ast`, `_tokenize` | Loup: CPython's node classes and token stream, on loup-python's own parser and lexer |

Exit:
- the modules marked 2 import from CPython's source;
- CPython's test files pass, apart from documented CPython-only tests, for
  `json`, `re`, `collections`, `functools`, `itertools`, `operator`,
  `typing`, `dataclasses`, `enum`, `datetime`, `decimal`, `fractions`,
  `statistics`, `string`, `textwrap`, `struct`, `base64`, `argparse` and
  `copy`;
- the corresponding `lib/` copies are deleted (done 2026-12-03 for
  `functools`, `enum`, `types`, `operator`, `heapq`, `bisect`, `string`,
  `textwrap`, `warnings`, `weakref`, `struct`, `io` and `contextvars`;
  `typing`, `dataclasses`, `collections`, `re`, `json`, `abc` and
  `itertools` keep loup-python's copies, because CPython's import 5 to 15 ms
  slower or need what loup-python lacks).

### Milestone 3: operating-system services

Unlocks 29 modules (141 cumulative): `subprocess`, `socket`, `selectors`,
`select`, `socketserver`, `threading` (real threads), `pathlib`, `shutil`
(through `pwd`/`grp`), `logging`, `traceback`, `unittest`, `queue`, `uuid`,
`pty`, `tty`, `getpass`, `pydoc` and `mailbox`.

- **Loup:**
  - `posix` complete, including `fork` and `exec`, pipes, `waitpid` and
    `kill`;
  - `fcntl`, `pwd`, `grp`, `termios`, `resource`, `syslog`, `mmap` (done
    2026-12-03);
  - `select` (with `poll`, `kqueue` and `epoll`), `_socket`,
    `_posixsubprocess`, `_posixshmem`, `_multiprocessing`;
  - `_signal` complete (done 2026-12-03 on Darwin).
- **Fallbacks:** `_queue`, `_uuid`, `_asyncio`.
- **Bound to the C library:** `readline` (for now a Python stand-in
  without line editing, python-subset.md deviation 39).
- **Threads.** `_thread` with OS threads and a GIL, as in CPython's default
  build. loup-extensions.md section 7 covers what this means for
  extensions. (Done 2026-12-03: `src/gil.loup`, `src/threads.loup` and
  `lib/_thread.py`; CPython's `threading`, `queue`, `concurrent.futures`
  and `asyncio.to_thread` run unmodified, natively; python-subset.md
  deviation 19.)

Exit: the modules marked 3 import; CPython's tests pass for `subprocess`,
`socket`, `selectors`, `threading`, `pathlib`, `shutil`, `logging`,
`tempfile` and `os`.

### Milestone 4: C library bindings

Unlocks 32 modules (173 cumulative): `asyncio` (also needs `ssl`), `ssl`,
`hashlib`, `hmac`, `secrets`, `zlib`, `gzip`, `bz2`, `lzma`, `zipfile`,
`tarfile`, `sqlite3`, `pyexpat` and `xml`, `csv`, `array`, `ctypes`,
`curses`, `dbm`, `zoneinfo`, `multiprocessing`, `smtplib`, `imaplib`,
`ftplib`, `poplib`, `plistlib`, `venv` and `ensurepip`.

- **Bound through `extern native`:**
  - zlib, libbz2, liblzma, libzstd (zlib done 2026-12-04:
    `src/zlibnative.loup` binds the system's libz, moving data through
    PosixNative's scratch file, and `lib/zlib.py` keeps CPython's loops
    and errors, with output identical to CPython's);
  - OpenSSL, for `_ssl`, `_hashlib` and `_hmac` (or HACL* for the
    `_md5`, `_sha1`, `_sha2`, `_sha3` and `_blake2` builtins);
  - SQLite, ncurses, dbm;
  - libffi, for `_ctypes`.
- **Loup:** `array`, `_csv`, `_multibytecodec` and the CJK codecs (`array`
  done 2026-12-04 in Python, `lib/array.py`, a port of arraymodule.c over
  `struct`, its buffer a live view of a `bytearray`); `pyexpat` (done
  2026-12-07: `data.xmlparser`, an expat 2.11.0 workalike in pure Loup
  meant for Loup's stdlib, under `lib/pyexpat.py`; it works under
  `loup run` too; loup-xml.md); `_csv` (done 2026-12-07 in Python,
  `lib/_csv.py`, after Modules/_csv.c; CPython's `test_csv` passes).
- **Fallbacks:** `_zoneinfo`, `_elementtree`.

Exit: the modules marked 4 import; CPython's tests pass for `zlib`,
`gzip`, `zipfile`, `tarfile`, `hashlib`, `ssl`, `sqlite3`, `csv`, `array`,
`xml.etree`, `asyncio` (core) and `zoneinfo`.

### Milestone 5: introspection and tooling

Unlocks 11 modules (184 cumulative): `pdb`, `bdb`, `trace`, `profile`,
`cProfile`, `dis`, `opcode`, `symtable`, `tracemalloc` and `faulthandler`.

- **Tracing:** `sys.settrace`, `sys.setprofile` and `sys.monitoring` events
  from both the VM and the tree walker. (Done 2026-12-03: the trace and
  profile functions run over `sys.monitoring`, and CPython's `bdb`, `pdb`,
  `trace` and `profile` run unmodified; python-subset.md deviations 31 and
  66 to 73.)
- **`_lsprof`, `_symtable`, `_tracemalloc`, `faulthandler`.** (`_symtable` done 2026-12-03 in Python,
  lib/_symtable.py, a port of Python/symtable.c under CPython's own `symtable`.)
- **`dis`, `opcode` and `_opcode`** describe loup-python's own bytecode.
  CPython's opcode numbering is not a goal; this is documented as a
  deviation.
- **`ast.parse`, `compile(..., PyCF_ONLY_AST)` and `tokenize`** give results
  identical to CPython's for the whole library (`ast.parse`: done but for
  the files that need NFKC identifiers, `\N{...}` escapes or lone
  surrogates; see `tools/ast_diff.py`).

Exit: the modules marked 5 import; CPython's tests pass for `pdb`, `bdb`,
`trace`, `profile`, `ast` and `tokenize`.

## 5. Work list of C modules

Each C module is a Loup extension module unless it says otherwise. The
"needed by" counts are from section 2.

| Milestone | Write in Loup | Bind a C library | Use CPython's fallback |
|---|---|---|---|
| 1 | `builtins`, `_weakref`, `_types`, `_typing` | | `_abc` |
| 2 | `_sre`, `_collections`, `_functools`, `itertools`, `_codecs`, `_struct`, `binascii`, `unicodedata`, `_string`, `_stat`, `errno`, `atexit`, `math`, `_math_integer`, `cmath`, `time`, `_random`, `_contextvars`, `_thread` (single), `_signal` (basic), `posix` (core), `_imp`, `marshal`, `gc`, `_opcode`, `_sysconfig`, `_ast`, `_tokenize`, `_json` (done) | | `_io` (`_pyio`), `_operator`, `_warnings`, `_heapq`, `_bisect`, `_pickle`, `_datetime`, `_decimal`, `_statistics`, `_locale` |
| 3 | `posix` (full), `fcntl`, `pwd`, `grp`, `termios`, `resource`, `syslog`, `mmap`, `select`, `_socket`, `_posixsubprocess`, `_posixshmem`, `_multiprocessing`, `_thread` (threads), `_signal` (full), `_interpreters` | `readline` | `_queue`, `_uuid`, `_asyncio` |
| 4 | `array` (done), `_csv` (done), `_multibytecodec`, the `_codecs_*` CJK modules, `pyexpat` (done) | `zlib`, `_bz2`, `_lzma`, `_zstd`, `_ssl`, `_hashlib`, `_hmac`, `_sqlite3`, `_ctypes`, `_curses`, `_dbm` | `_zoneinfo`, `_elementtree` |
| 5 | `_lsprof`, `_symtable`, `_tracemalloc`, `faulthandler`, `_suggestions` | | |

## 6. Infrastructure

1. **Survey tool.** `tools/stdlib_survey.py` regenerates
   stdlib-modules.md: the import sweep on loup-python, the C-module
   measurement on CPython, and the syntax scan.
   - It must never import `antigravity` in CPython, because that opens a
     web browser.
   - It must tolerate `this`, which prints the Zen of Python on import.
   - Run it at every milestone exit, and when a module's status changes.
2. **The library on disk.** Done on 2026-11-29: `tools/install_stdlib.py`
   copies CPython's library to `<prefix>/lib/loup-python3.15/` (or
   `build/lib/loup-python3.15/` for a development build), and imports
   search `sys.path` and packages' `__path__` as CPython does, with the
   embedded modules at the library directory's place
   (python-subset.md, section 1).
   - Ship CPython's library as files (`<prefix>/lib/loup-python3.15/`),
     searched after the script's directory and `PYTHONPATH`, as CPython
     does.
   - Embedding 290k lines into `src/pylib.loup` would add about 12 MB of
     source text to the binary and to every Loup compile.
   - Embedding a small frozen core stays possible, for single-file
     deployment.
3. **A code cache.** Done on 2026-11-29 for syntax trees (bytecode is
   still compiled on each run): imported modules' trees are cached in
   `__pycache__/*.loup-python-315.lpc` (architecture.md, "The module
   cache"). Before it, the lexer's quadratic f-string scan and two copies of
   the token list were fixed, which made parsing 1.5 to 7 times faster
   (about 4 µs per line).
   - At 5.5 µs per line, a large import chain such as `unittest` (with
     `logging`, `traceback`, `inspect`, `ast` and `argparse`) would spend
     100 ms or more parsing on every run.
   - Cache each module's compiled form (AST and bytecode) on disk, as
     `__pycache__` does, keyed by source size, mtime and loup-python's
     build id.
   - 3.15's `lazy import`, used by the library itself, also cuts import
     work (supported since 2026-11-27).
4. **CPython's test suite.** Done on 2026-11-29: `tools/run_cpython_tests.py`
   (testing.md, "CPython's test suite") runs it from the library on disk
   and records the results in [cpython-tests.md](cpython-tests.md).
   - Vendor `Lib/test` (with `test.support`), and add a runner,
     `tools/run_cpython_tests.py <test_module>`.
   - Record pass, fail and skip counts per module in stdlib-modules.md.
   - Tests marked `@cpython_only` are skipped, and anything else skipped is
     listed in python-subset.md.
   - The golden tests stay for loup-python's own checks.
5. **The 3.15 retarget first.** Done on 2026-11-27: the golden outputs are
   recorded from CPython 3.15, like the vendored library, and `sys` reports
   3.15.2. Further 3.15 behavior changes are implemented as their tests
   come up.

## 7. Loup prerequisites

These are Loup toolchain issues the plan depends on (usersguide/loup-notes.md):

| Need | Status in Loup 1.35.0 | Needed by |
|---|---|---|
| Releasing `Value` | Never released in loup-python: the release pass rejects the type (loup-notes #24; #18 is worked around) | Real programs (now) |
| Cheaper allocation and counting | One `calloc` per enum value, atomic counts, an address registry (#19) | Speed (any time) |
| Weak references in `host.native` | Specified (`weak`); to be verified | Milestone 1 (`_weakref`) |
| `extern native` C bindings on the self-hosted toolchain | Specified; `libm` is linked this way | Milestones 3 and 4 |
| OS threads, mutexes and thread-locals in `host.native` | Used through the C library (`pthread_create`, libdispatch semaphores); the GIL keeps Loup's plain reference counts consistent, since a reachable `Thread.spawn` would make every count atomic, and its 512 KiB stack is too small (loup-notes #32) | Milestone 3 (threads done 2026-12-03) |
| `runtime.compile` | Specified, not implemented | Loading Loup extensions at run time (loup-extensions.md section 8) |
| Hosted shared libraries (`loup build --lib shared`) | Refused on the self-hosted toolchain | Loading compiled Loup extensions at run time |
| `loup-doc --format json` with parameter defaults and constructors | Missing both | The extension binding generator |

## 8. Out of scope

- **Windows-only modules:** `msvcrt`, `nt`, `winreg`, `winsound`, `_winapi`,
  `_overlapped` and `_wmi`.
- **Tk:** `tkinter`, `idlelib`, `turtle` and `turtledemo`, which need Tk.
  They can be reconsidered if Loup's desktop UI can host Tk.
- **CPython internals:**
  - `_remote_debugging` and the `profiling` sampling profiler, which read
    CPython's process memory;
  - CPython's exact bytecode and `.pyc`/`marshal` formats (`dis` covers
    loup-python's own bytecode instead);
  - `sys.getrefcount` values and `gc` internals beyond collecting.

## 9. Risks

- **Size.** loup-python is about 22.7k lines of Loup. A rough estimate for
  this plan is another 50–100k lines:
  - the language work, 10–15k;
  - the C modules, 40–80k;
  - infrastructure, about 5k.

  `posix`, `_socket`, `_io`, `_sre`, `unicodedata` and the bindings are the
  largest pieces.
- **Garbage cycles.** Python programs make reference cycles all the time:
  tracebacks hold frames, frames hold locals, classes hold their methods.
  Loup's reference counting frees acyclic garbage only, and `gc.collect()`
  is expected to reclaim cycles. A cycle collector for Python objects may
  be needed before long-running programs are practical.
- **Finalization timing.** CPython code and tests assume `__del__` and
  weakref callbacks run as soon as the last reference goes. That holds for
  acyclic objects under reference counting, but not for cycles until a
  collector exists.
- **Speed of the fallbacks.** `_pydecimal`, `_pyio` and `_pydatetime` are
  slow even on CPython. Programs that lean on them need the Loup
  accelerators sooner.
- **CPython-specific tests.** Some tests check implementation details
  beyond `@cpython_only`, such as reference counts, `id()` reuse and exact
  bytecode. Each skip is listed rather than silently ignored.
- **Loup.** The prerequisites in section 7 are owned by the Loup team. A
  blocked prerequisite blocks its milestone, but not the others.

## 10. First tasks

1. `tools/stdlib_survey.py`, reproducing stdlib-modules.md. Done on
   2026-11-27: it runs in about 7 seconds.
2. The Loup extension interface (loup-extensions.md). Done on 2026-11-27:
   - the low-level interface;
   - generated bindings for plain Loup;
   - `_loupext_demo` and `_loupext_api`, with golden tests checked against
     pure-Python twins.

   Still to do: moving the existing native modules onto it.
3. Re-record the golden outputs with CPython 3.15. Done on 2026-11-27.
4. Milestone 1's syntax work, ordered by files unblocked: `lazy import`
   (26 files), `async` (22) and PEP 758 (1), done on 2026-11-27; then type
   parameters (7), template strings (3), 3.12 f-strings (3) and `except*`.
   Functions' `__code__`, `_types` and `builtins` were done the same day:
   CPython's own `types` now imports.
5. The milestone 1 runtime work, by modules unblocked: real metaclasses
   (done 2026-11-27: CPython's `enum` and `http` now work); `_weakref` (the
   first blocker of 79 modules; done 2026-11-28 with references that never
   expire, together with `range` past 64 bits, `sys._getframe` and frame
   objects, `frozendict`, `memoryview`, `_thread` and `atexit`, which the
   same modules needed next: CPython's `collections` and `weakref` now
   work); `_sre` on loup-python's regex engine and
   `complex` (both done 2026-11-27); `bytes` and `bytearray` (done
   2026-11-27: CPython's `datetime` now works); type parameters, which
   CPython's `typing` (and through `int | str`, `copyreg`, `pickle` and
   `shelve`) needs; and `_codecs` (`codecs`, `encodings`, `locale`,
   `calendar`, `pickletools`, `tokenize`; done 2026-11-29).
   Once compiled modules are cached, loup-python's own `enum` can give way
   to CPython's, which runs unmodified but takes about 13 ms more to
   import.
