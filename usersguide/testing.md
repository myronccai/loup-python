# Testing

loup-python is tested by comparing its output with CPython 3.15's. There are
three tools: golden tests, ad-hoc differential probes, and a regex fuzzer.

## Golden tests

`tests/cases/*.py` are Python scripts. `tests/expected/<name>.out` holds what
CPython 3.15 printed for each one, in this format:

```text
<everything the script wrote to stdout>
--- exit <status>
<the last line of stderr, if any>
```

Recording the exit status and the last stderr line means uncaught
exceptions and `sys.exit` are checked too: the last stderr line of a
traceback is the exception message. Each script runs from `tests/cases/`
with the arguments `arg1 arg2` and an empty stdin.

```sh
tests/run.sh --bin build/loup-python          # run every case on the native build
tests/run.sh --bin build/loup-python lib_re numeric   # run some cases
tests/run.sh --loup /path/to/loup             # under `loup run` (default: $LOUP, then loup on PATH)
LOUP_PYTHON_VM=0 tests/run.sh --bin build/loup-python # with the bytecode VM off
DIFFLINES=60 tests/run.sh lib_re              # show more of a failing diff
tests/run.sh --regen lib_abc                  # record expected output with python3
```

- A case gets 120 seconds.
- The runner exits 1 if any case fails.
- Before you finish a change, rebuild (`tools/build_native.sh`) and run
  the suite three ways on the self-hosted Loup 1.35.0 toolchain:
  - natively (`--bin build/loup-python`);
  - natively with `LOUP_PYTHON_VM=0`;
  - under `loup run` (`--loup`).

  The native run of all cases takes under a second. Under `loup run` it
  takes several minutes.

### Adding a case

1. Write `tests/cases/<topic>.py`. Print results rather than asserting, so a
   failure shows exactly what differs. Exercise edge cases and error
   messages: `except E as e: print(type(e).__name__, e)`.
2. Avoid output that legitimately differs between implementations:
   - object addresses in reprs (`<... at 0x...>`);
   - `str` hashes and set ordering (see the spec's deviations);
   - timings;
   - absolute paths. Replace them, for example
     `str(e).replace(sys.path[0], "<dir>")`.
3. Run `tests/run.sh --regen <topic>`. It records with CPython 3.15:
   `$PYTHON`, else `uv python find 3.15`, else `python3.15` on PATH.
4. Run `tests/run.sh <topic>` and fix the interpreter until the case passes.

A case that needs the C library (processes, sockets, `select`, `fcntl`,
`resource`, or a recursion too deep for the Loup interpreter's stack) has
the line `# lanes: native`: `tests/run.sh` runs it with `--bin` and skips it
under `loup run`, which reports `skipped N`. Such a case must not print
descriptor numbers, pids or ports, which differ from CPython's (spec,
deviation 47).

Helper modules for import tests live in `tests/cases/support/` (a package).

The two extension cases import modules written in Loup. Each has a
pure-Python twin in `tests/cases/support/` (`_loupext_demo.py`,
`_loupext_api.py`). CPython imports the twin; loup-python finds the Loup
extension first, because extension modules are searched before the
script's directory. So `--regen` still records CPython's output, and a
difference in any message is a failure. Keep each twin in step with its
extension.

### Current cases

| Case | Covers |
|---|---|
| `async_coroutines` | Coroutines: `await` on coroutines, `__await__` objects and `types.coroutine` generators, `send`/`throw`/`close`, `coroutine_wrapper`, the errors and messages, a round-robin scheduler, `await` inside every kind of expression and statement in CPython's order |
| `async_iteration` | Async generators (`asend`, `athrow`, `aclose`), `async for`, `async with` (also parenthesized, like plain `with`), asynchronous comprehensions and generator expressions, `aiter`/`anext`, the protocol errors, and the async SyntaxErrors |
| `builtins_misc` | Builtin functions, `print`, `sorted`, `format`, `iter`/`next`, … |
| `classes` | Inheritance, MRO, `super`, properties, descriptors, slots, dunders |
| `closures_scope` | Closures, `global`/`nonlocal`, LEGB |
| `code_objects` | Functions' `__code__` (scope analysis for `co_cellvars`/`co_freevars`, flags, `replace`, assignment), positional-only binding and its errors, `__defaults__`/`__kwdefaults__`, the `types`/`_types` types and `MappingProxyType`, the `builtins` module, class `__qualname__`, PEP 758 |
| `new_builtins` | Python 3.15's `frozendict`, `memoryview`, ranges past 64 bits, `sys._getframe` and frame objects, `types.MethodType`, `dir()` of builtin types, in-place operators of builtin subclasses, `__hash__` results |
| `weak_references` | `weakref` over `_weakref` (references, proxies, `WeakMethod`, the weak containers, `finalize`), `_thread`'s single-thread locks, and `atexit` (its output comes last) |
| `bytes_ops` | bytes and bytearray: literals, operators, every method, constructors, the codecs and their errors, `int.to_bytes`/`from_bytes`, `%`-formatting, binary files, `io.BytesIO`, `json.loads` of bytes, and 3.15's unhashable-key messages |
| `complex_numbers` | The complex type: literals, signed-zero reprs, mixed-mode arithmetic, division, powers and their overflow, hashes, the constructor's string syntax, `format()`, errors |
| `collections_ops` | `list`, `tuple`, `dict`, `set` operations and errors |
| `exceptions` | Raising, chaining, `finally`, tracebacks, exception attributes |
| `generator_frames` | Generators as paused frames: `try`/`finally`/`with` around `yield`, `break`/`continue`/`return` through cleanup, `close`/`throw` (also through `yield from`), `match`, PEP 479, `yield` inside expressions |
| `generators` | `send`/`throw`/`close`, `yield from`, generator expressions |
| `imports_local` | Local modules, packages, relative imports, `sys.modules` |
| `import_path` | The import search: `sys.path` order and changes, packages and `__path__`, namespace packages, the "not a package" error, `ImportError.name`/`name_from`/`path`, `importlib.import_module`/`reload`, `types.ModuleType` and module reprs |
| `io_files` | `open()` in every mode, encodings and newlines, seek/tell, buffered and raw files, file descriptors, the C module's error messages, `StringIO`, `BytesIO`, the io ABCs, and `print()` to file objects and a replaced `sys.stdout` |
| `runtime_support` | What CPython's own modules need from the runtime: `_tokenize`, `importlib.util`/`machinery`, `time`'s calendar functions, exception groups, `SyntaxError`'s attributes, `%` with a namedtuple or a mapping, enum's functional API and member `__new__`, `os.PathLike`, `exec()`'s `__builtins__`, `type.__dict__`, class `__annotations__` and `type.__flags__` |
| `context_vars` | `contextvars`: `ContextVar`, `Token`, `Context`, `copy_context`, their errors and reprs |
| `module_cache` | The compiled-module cache as a program sees it: cache files appear, a changed or damaged one is replaced, `sys.dont_write_bytecode` and `sys.pycache_prefix` |
| `lazy_imports` | PEP 810 lazy imports: when a name resolves and is rebound, packages and submodules, failures and retries, `resolve()`, `types.LazyImportType`, the SyntaxErrors |
| `lib_abc` | `abc`, `collections.abc` structural checks and mixins, `UserDict`/`UserList`/`UserString`, `compile` |
| `lib_collections` | `deque`, `Counter`, `OrderedDict`, `defaultdict`, `namedtuple`, `ChainMap` |
| `lib_dataclasses` | `dataclasses` |
| `lib_enum` | `enum` |
| `lib_re` | The `re` module and its error messages |
| `lib_text_os` | `string`, `textwrap`, `json`, `os`, `os.path`, `io` |
| `loup_extensions` | The Loup extension interface (`_loupext_demo`, src/ext/loupext_demo.loup): argument binding and its errors, conversions, callbacks, exceptions both ways, an extension type |
| `loup_ext_bindings` | Generated bindings of plain Loup (`_loupext_api`, src/ext/loupext_api.loup): functions, defaults, `Option` and `list` types, a bound class |
| `match_stmt` | Structural pattern matching |
| `metaclasses` | Metaclasses: `__prepare__` namespaces, `__new__`/`__init__`/`__call__` order, inheritance and conflicts, metaclass methods and properties, hooks on the class, function metaclasses, singletons, `__instancecheck__`/`__subclasscheck__`; `abc` and `enum` on real metaclasses; `__static_attributes__`; the descriptor protocol |
| `math_random` | `math`, `random` |
| `numeric` | Big ints, float formatting and hashing, exact int/float comparison |
| `strings` | `str` methods, formatting, f-strings |
| `sys_exit` | `sys.exit` and `SystemExit` |
| `uncaught` | An uncaught exception's traceback and exit status |
| `ast_nodes` | The `_ast` node classes: hierarchy, fields, defaults and errors, repr |
| `codecs_module` | `_codecs`, CPython's `codecs` and `encodings` over it, encoding and decoding through the registry |
| `file_descriptors` | File descriptors through `os`: open, read, write, seek, stat, truncate, dup, pipe, inheritance, errors |
| `fstrings_pep701` | PEP 701 f-strings: nested quotes and f-strings, backslashes, comments and nested format specs |
| `posix_module` | `posix`, `errno`, `_collections`, `sys.flags`, `sys.audit` |
| `template_strings` | PEP 750 t-strings and `string.templatelib` |
| `type_params` | PEP 695 type parameters and aliases, PEP 696 defaults |
| `union_types` | `X \| Y` and `typing.Union`, `sentinel`, 3.13+ docstrings, bytes regular expressions |
| `except_star` | `except*`: splitting groups, re-raises, nesting, `else`/`finally`, the SyntaxErrors |
| `library_shims` | `gc`, `sys.monitoring`, the `importlib` stand-ins, `*bases`/`**keywords` in a class statement, float's methods |
| `struct_module` | `struct` over `_struct`: every format code, sizes, alignment, NaNs, buffers, errors |
| `runtime_limits` | Ranges near the ends of int64, `exec`/`eval` of a function's code, dict and set lookups whose `__eq__` changes the table |
| `name_mangling` | Private names in class bodies: attributes, defs, parameters, imports, `except` and `match` targets, comprehensions, f-strings, nested and local classes |
| `bytes_paths` | `os.path` on bytes, `fsencode`/`fsdecode`, `os.environ` as a full mapping, `get_exec_path` |
| `socket_conversions` | `inet_aton`/`ntoa`/`pton`/`ntop`, byte-order functions, constants, `CMSG_*` |
| `deep_containers` | (native) RecursionError from hashing, repr and comparison of deeply nested containers |
| `subprocess_calls` | (native) `subprocess`, `os.fork`, the exec and spawn functions, `waitpid`, `kill`, `os.system`, `os.popen`, SIGPIPE |
| `select_fcntl` | (native) `select`, `poll`, `kqueue`, `selectors`, `fcntl`, `flock`, `lockf`, `resource` |
| `socket_network` | (native) TCP, UDP, `socketpair`, `makefile`, timeouts, non-blocking sockets, name and service lookups |
| `asyncio_basics` | (native) `asyncio`: tasks, timeouts, a streams server and client, subprocesses, queues, task groups |

## Differential probes

To check one behavior quickly, write a small script and diff the two
interpreters:

```sh
python3 probe.py > want.txt 2>&1
bin/loup-python probe.py > got.txt 2>&1
diff got.txt want.txt
```

Use this before claiming in the spec that something works, and while fixing
a bug. Put probe scripts in a scratch directory, not in the repository. Once
a probe passes, turn the interesting part into a golden case.

## Regex fuzzing

`tools/fuzz_regex.py` generates random patterns from a grammar of the
supported syntax. The grammar covers: It runs the native build (`--bin PATH`, default `build/loup-python`), or the
sources under `loup run` with `--loup PATH`, which must be the self-hosted
driver: it never falls back to Stage0.

- classes, anchors and word boundaries;
- greedy, lazy and possessive quantifiers;
- capturing, non-capturing and atomic groups;
- lookahead and lookbehind;
- backreferences, conditionals and inline flags.

It runs every pattern against random subjects under CPython and
loup-python, comparing `finditer` spans, groups, `lastindex`, `fullmatch`,
`sub` and `split`, and reports every differing line.

```sh
python3 tools/fuzz_regex.py --seed 1 --count 150             # one batch, on build/loup-python
python3 tools/fuzz_regex.py --seed 7 --depth 3 --keep /tmp/fz  # keep the script and outputs
python3 tools/fuzz_regex.py --loup /path/to/loup-bootstrap     # another toolchain
```

It exits 0 when the outputs agree. Run several seeds after any change to
`src/regex.loup` or `lib/re/`. When a seed fails, reduce the pattern by hand
to a minimal case and add it to `tests/cases/lib_re.py`.

## CPython's test suite

`tools/run_cpython_tests.py` runs CPython 3.15's own tests (`Lib/test`) on
loup-python, one module per process, and writes
[specs/cpython-tests.md](../specs/cpython-tests.md): passed and run tests
per module, or what stopped the module (an import error, a crash or a
timeout), and the first failure. Tests are counted by id: a test whose
subtests fail counts once, and errors in `setUpModule` or `setUpClass` are
shown apart. With `--baseline` the same driver runs on CPython 3.15 too, so
a failure CPython shares (a resource, the platform) shows as such.

```sh
python3 tools/install_stdlib.py --tests-from ~/Python-3.15.2/Lib   # uv's CPython has no Lib/test: take it from a source release
python3 tools/run_cpython_tests.py --baseline                      # the default modules
python3 tools/run_cpython_tests.py test_bool test_int              # some modules
python3 tools/run_cpython_tests.py --all --report -                # every module, no report file
```

The golden tests stay the check every change must pass; this suite
measures how much of CPython's behavior loup-python has, and which missing
modules block the most tests.

## The module cache

Imported modules are cached as syntax trees in `__pycache__/*.lpc`
(architecture.md, "The module cache"), so a second run of the golden tests
reads most library modules from the cache: run the suite twice after
changing the parser or `src/ast.loup`. `LOUP_PYTHON_CACHE_CHECK=1` makes
every parse (imports and `compile()`) encode the tree, decode it and encode
it again, and print an error when the bytes differ. Sweep the whole library
with it after changing `tools/gen_astcodec.py` or the tree types:

```sh
python3 tools/gen_astcodec.py        # after any change to src/ast.loup
cat > /tmp/sweep.py <<'PY'
import os, sys
for d, dirs, files in os.walk(sys.argv[1]):
    for f in files:
        if f.endswith(".py"):
            compile(open(d + "/" + f, encoding="utf-8").read(), d + "/" + f, "exec")
PY
LOUP_PYTHON_CACHE_CHECK=1 build/loup-python /tmp/sweep.py build/lib/loup-python3.15
```

It prints nothing when every file round-trips.

## Performance checks

There is no benchmark suite. When you change a hot path, time a loop that
runs the operation 100,000 times, with `time.time()` inside the script or
`/usr/bin/time -p` around the run, before and after the change. Startup
alone takes about 1.7 seconds, so subtract a `print(1)` run or time inside
the script. Library imports are part of startup: measure
`import <module>` when you change a module in `lib/` that other modules
import.
