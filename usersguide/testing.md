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
                                              # with PYTHONHOME=build when build/ holds CPython's library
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
  takes several minutes. Under `loup run` the interpreter cannot find
  CPython's library from its own path, so set
  `PYTHONHOME=$PWD/build` for the cases that import it (the `ast_*`
  cases import CPython's `ast.py`).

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
deviation 35).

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
| `async_iteration` | Async generators (`asend`, `athrow`, `aclose`), `async for`, `async with` (also parenthesized, like plain `with`), asynchronous comprehensions and generator expressions, `aiter`/`anext`, the protocol errors (with the suggestion to use `with`), and the async SyntaxErrors |
| `builtins_misc` | Builtin functions, `print`, `sorted`, `format`, `iter`/`next`, … |
| `classes` | Inheritance, MRO, `super` (bound and unbound super objects: their members, `__get__`, argument checks, copying and pickling; storing a method's own class into `__class__`; the `__class__` cell of a method a decorator replaced; subclasses of `super`; a metaclass `mro()` that reads the namespace; `type.__call__`), properties, descriptors, slots, dunders, rich comparisons whose method lookup fails, method hashes |
| `closures_scope` | Closures, `global`/`nonlocal`, LEGB |
| `code_objects` | Functions' `__code__` (scope analysis for `co_cellvars`/`co_freevars`, flags, `replace`, assignment), positional-only binding and its errors, `__defaults__`/`__kwdefaults__`, the `types`/`_types` types and `MappingProxyType`, the `builtins` module, class `__qualname__`, PEP 758 |
| `new_builtins` | Python 3.15's `frozendict`, `memoryview`, ranges past 64 bits, `sys._getframe` and frame objects, `types.MethodType`, `dir()` of builtin types, in-place operators of builtin subclasses, `__hash__` results |
| `weak_references` | `weakref` over `_weakref` (references, proxies, `WeakMethod`, the weak containers, `finalize`), `_thread`'s single-thread locks, and `atexit` (its output comes last) |
| `bytes_ops` | bytes and bytearray: literals, operators, every method, constructors, the codecs and their errors, `int.to_bytes`/`from_bytes`, `%`-formatting, binary files, `io.BytesIO`, `json.loads` of bytes, and 3.15's unhashable-key messages |
| `complex_numbers` | The complex type: literals, signed-zero reprs, mixed-mode arithmetic, division, powers and their overflow, hashes, the constructor's string syntax, `format()`, errors |
| `collections_ops` | `list`, `tuple`, `dict`, `set` operations and errors |
| `exceptions` | Raising, chaining, `finally`, tracebacks, exception attributes, and the TypeErrors of a `with` whose manager's type lacks `__enter__` or `__exit__` |
| `exec_namespaces` | `exec()` and `eval()` with namespaces that are not plain dicts, as CPython 3.15 runs them: frozendict globals and locals, dict subclasses with their own item methods, `__builtins__` mappings without `__build_class__` or with their own `__import__` (and a from-import of what it returns), `builtins.__build_class__` called directly, and `compile()`'s flags check. |
| `generator_frames` | Generators as paused frames: `try`/`finally`/`with` around `yield`, `break`/`continue`/`return` through cleanup, `close`/`throw` (also through `yield from`), `match`, PEP 479, `yield` inside expressions |
| `generators` | `send`/`throw`/`close`, `yield from`, generator expressions, and the data attributes `dir()` lists for generators, coroutines and async generators |
| `imports_local` | Local modules, packages, relative imports, `sys.modules`, and the package `__import__` takes a relative import from (`__package__`, `__spec__.parent`, `__name__` with an ImportWarning) |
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
| `json_module` | CPython's `json` over `_json`: `dumps` and `loads` with every option and hook, subclasses and enums, circular references, `JSONEncoder`, the decode errors and their positions, `_json`'s functions, types and argument errors |
| `symtable_module` | `_symtable` and CPython's `symtable`: the blocks, flags and scopes of names in functions, classes, comprehensions, annotation scopes, type parameters and aliases, name mangling, `global` and `nonlocal`, the entry type, the argument checks, and symtable.c's SyntaxErrors with their positions |
| `loup_extensions` | The Loup extension interface (`_loupext_demo`, src/ext/loupext_demo.loup): argument binding and its errors, conversions, callbacks, exceptions both ways, an extension type |
| `loup_ext_bindings` | Generated bindings of plain Loup (`_loupext_api`, src/ext/loupext_api.loup): functions, defaults, `Option` and `list` types, a bound class |
| `match_stmt` | Structural pattern matching |
| `metaclasses` | Metaclasses: `__prepare__` namespaces, `__new__`/`__init__`/`__call__` order, inheritance and conflicts, metaclass methods and properties, hooks on the class, function metaclasses (and their own `__prepare__` attribute), singletons, `__instancecheck__`/`__subclasscheck__`; `abc` and `enum` on real metaclasses; `__static_attributes__`; the descriptor protocol |
| `math_random` | `math`, `random` |
| `numeric` | Big ints, float formatting and hashing, exact int/float comparison |
| `strings` | `str` methods, formatting, f-strings |
| `sys_exit` | `sys.exit` and `SystemExit` |
| `uncaught` | An uncaught exception's traceback and exit status |
| `ast_nodes` | The `_ast` node classes: hierarchy, fields, defaults and errors, repr |
| `ast_parse` | `ast.parse` and `compile(..., PyCF_ONLY_AST)`: trees with every position, the four modes, `optimize`, docstrings, f- and t-strings, type parameters, patterns, `except` without parentheses, lazy imports |
| `ast_compile` | `compile()` of syntax trees: code objects that run, transformed and hand-built trees, CPython's obj2ast and validation errors, trees optimized with `PyCF_OPTIMIZED_AST` |
| `ast_errors` | SyntaxError attributes (message, positions, text) from the parser, the tokenizer, f-strings, indentation, source encodings and the compiler |
| `ast_helpers` | `ast.unparse` round trips, `dump`'s options, `literal_eval`, `walk`, `NodeVisitor`/`NodeTransformer`, `get_source_segment`, `increment_lineno`, `fix_missing_locations`, `compare`, universal newlines, the optimizer's docstring removal and `%` formatting, `AST` subclasses with their own `_field_types` |
| `codecs_module` | `_codecs`, CPython's `codecs` and `encodings` over it, encoding and decoding through the registry |
| `file_descriptors` | File descriptors through `os`: open, read, write, seek, stat, truncate, dup, pipe, inheritance, errors |
| `fstrings_pep701` | PEP 701 f-strings: nested quotes and f-strings, backslashes, comments and nested format specs |
| `posix_module` | `posix`, `errno`, `_collections`, `sys.flags`, `sys.audit` |
| `template_strings` | PEP 750 t-strings and `string.templatelib` |
| `type_params` | PEP 695 type parameters and aliases, PEP 696 defaults |
| `str_surrogates` | Lone surrogates in `str`: escapes, `repr`, predicates, `unicodedata`, the codecs and their handlers, `json`, `re`, `os.fsencode`/`fsdecode`, the standard streams |
| `annotations_deferred` | PEP 649/749: `__annotate__` of functions, classes and modules, `annotationlib`'s formats, conditional annotations, cells, `__closure__` and `types.FunctionType` |
| `annotations_future` | PEP 563: annotations as CPython's compiler writes them, and the checks of future imports |
| `syntax_warnings` | Compile-time `SyntaxWarning`s with CPython's messages and lines, and an `error` filter |
| `memoryview_buffer` | `memoryview`: step slicing, write-through, `cast`, `tolist`, `hex`, comparisons, and the buffer users |
| `union_types` | `X \| Y` and `typing.Union`, `sentinel`, 3.13+ docstrings, bytes regular expressions |
| `except_star` | `except*`: splitting groups, re-raises, nesting, `else`/`finally`, the SyntaxErrors |
| `library_shims` | `gc`, `sys.monitoring`, importlib's private helpers, `*bases`/`**keywords` in a class statement, float's methods |
| `import_hooks` | importlib's machinery: `sys.meta_path` finders and their precedence, path entry hooks, specs and loaders of natively loaded modules, namespace package paths, a hand-made zip file on `sys.path`, module subclasses, `importlib.util`, a replaced `builtins.__import__`, `ImportError`'s attributes, fromlist entries |
| `struct_module` | `struct` over `_struct`: every format code, sizes, alignment, NaNs, buffers, errors |
| `runtime_limits` | Ranges near the ends of int64, `exec`/`eval` of a function's code, dict and set lookups whose `__eq__` changes the table |
| `name_mangling` | Private names in class bodies: attributes, defs, parameters, imports, `except` and `match` targets, comprehensions, f-strings, nested and local classes |
| `bytes_paths` | `os.path` on bytes, `fsencode`/`fsdecode`, `os.environ` as a full mapping, `get_exec_path` |
| `socket_conversions` | `inet_aton`/`ntoa`/`pton`/`ntop`, byte-order functions, constants, `CMSG_*` |
| `deep_containers` | (native) RecursionError from hashing, repr and comparison of deeply nested containers |
| `json_deep` | (native) RecursionError from `_json` on deeply nested documents and objects |
| `subprocess_calls` | (native) `subprocess`, `os.fork`, the exec and spawn functions, `waitpid`, `kill`, `os.system`, `os.popen`, SIGPIPE |
| `select_fcntl` | (native) `select`, `poll`, `kqueue`, `selectors`, `fcntl`, `flock`, `lockf`, `resource` |
| `socket_network` | (native) TCP, UDP, `socketpair`, `makefile`, timeouts, non-blocking sockets, name and service lookups |
| `asyncio_basics` | (native) `asyncio`: tasks, timeouts, a streams server and client, subprocesses, queues, task groups |
| `command_line` | (native) The command line through subprocesses: `-c`, `-m`, scripts, directories, zip files and stdin as the program, the options and environment variables, `sys.flags`, `-W` filters, usage errors and exit statuses, the interactive loop with `-i` |
| `import_system` | (native) The import system with CPython's library on disk: `importlib.util`, `pkgutil`, `runpy`, `zipimport`, `importlib.metadata` and `importlib.resources` on files a test makes |
| `site_venv` | (native) `site` at startup: a hand-made virtual environment (`pyvenv.cfg`), site-packages, `.pth` files, `sitecustomize`, `-S`, `-I`, `-s`, and the builtins `site` adds (`help`, `copyright`, `credits`, `license`), none with `-S` |
| `binascii_module` | binascii (src/ext/binascii.loup): every function of CPython 3.15's binascii, with its alphabets, strict modes, padding, wrapping, separators and errors (`stdlib_users` checks the base64 and quopri modules on it). |
| `builtin_calls` | Builtin functions' arguments and results as in CPython 3.15: `pow`'s keywords and errors, `sum`'s compensated float and complex sums, `vars` through a `__dict__` property, `dir`'s checks (a module subclass's `__dict__`), the errors of setting or deleting an attribute on an object without a `__dict__`, `sentinel`'s attributes (a read-only `__name__`, a deletable `__module__`, a str subclass name), and `__flags__` of builtin types and of classes (CPython's `Py_TPFLAGS_*`: managed dict and weakref, inline values, inherited bits). |
| `builtin_protocols` | Builtin types' protocols as CPython 3.15 has them: dict and set iterators that read the table as they go, frozendict, set construction, the slots of builtin types called directly (NotImplemented for operands they do not take), the hashes of `None`, slices and ranges, slice ordering and `indices` past 64 bits, `in`'s error and identity check, `enumerate` counts past `sys.maxsize`, `reversed` over a live sequence, subclasses of `enumerate`, `zip`, `map`, `filter` and `reversed`, and copies between dicts and sets that keep the keys' hashes. |
| `builtin_subclass_args` | Subclasses of complex and frozenset take their constructor arguments, an immutable base gets every argument, and isinstance follows a `__class__` property. |
| `c_module_shims` | `_warnings` and `_datetime`, which CPython's warnings, datetime and tests import: the default filters, warn, `catch_warnings`, `datetime_CAPI`. |
| `cmath_exact` | (native) cmath's results bit for bit (float.hex), natively, where loup-python calls the same C library as CPython: the fused multiply-adds and the combined sine and cosine CPython's compiler uses must be reproduced exactly (src/ext/cmath.loup). `cmath_module` checks the rest. |
| `cmath_module` | cmath: every function, special values and signed zeros, errors and the argument conversions (`src/ext/cmath.loup`, a port of `cmathmodule.c`). Results are shown to 12 significant places: under `loup run` libm.loup's fallbacks can differ from the C library in the last place. `cmath_exact` checks the native results bit for bit. |
| `code_details` | Code objects beyond their variables: `co_names`, `co_consts`, `co_stacksize`, `co_code` and `co_exceptiontable` (as bytes), `replace()`, equality and hashing, `_varname_from_oparg`, and one shared code object per definition. |
| `compile_errors` | `compile()`'s SyntaxErrors with CPython's messages and locations: the symbol table's (global/nonlocal, walrus in comprehensions, type parameters), the compiler's (`__debug__`, repeated keywords), and the parser's (argument order, del targets, star expressions, string prefixes, match/case, except-as, defaults). `ast.parse()` reports only the parser's. |
| `comprehension_unpacking` | PEP 798: unpacking in comprehensions. [*a for ...] and {*a for ...} add a's items, {**d for ...} merges the mappings, and (*a for `...`) yields the items with a loop (not yield from: `send()` does not reach the inner generator). Errors: a non-iterable or non-mapping element; dict unpacking in a display or call needs a mapping. CPython 3.15's SyntaxErrors (with locations) for an unpacking that is one branch of a conditional, a conditional after `**` in a display, and a dict-comprehension `**` with a value or a second element; `{**a if c else b for ...}` runs. |
| `copy_protocol` | `object.__reduce_ex__` and the reduce methods of builtin types, `copy.copy` and `copy.deepcopy` through them (CPython's `copy.py`), and `obj.__class__` and `obj.__dict__` assignment with CPython's checks. |
| `eval_source` | `eval()` and `exec()`: string literals in eval mode are not docstrings, leading blanks of eval's source, bytes source, `eval`/`exec`/`globals` called as values, IndentationError from `compile()`. |
| `fault_tracemalloc` | faulthandler (tracebacks in CPython's format, to a file or an fd) and tracemalloc (start/stop; loup-python traces nothing). |
| `format_and_slots` | Format specs (grouping characters against the presentation type, `0` after an explicit fill, the str and `c` checks), the `Value after *` error of list, tuple and call displays (not of a set's), dict views compared with sets, the ordering slots of builtin types called directly, and `object.__init__`'s argument checks. |
| `frame_objects` | Frame objects: `sys._getframe()` and `inspect.currentframe()` for module, function, class-body, `exec`/`eval`, generator and coroutine frames, `f_back` chains, live `f_lineno`, `f_locals` (PEP 667: a write-through proxy in a function, the namespace elsewhere), `locals()` snapshots, `eval`/`exec`/`locals` called as values, `gi_frame`/`cr_frame`/`ag_frame`, and the inspect, traceback, warnings and logging code that walks frames. |
| `gap_fixes` | Gaps found while checking the remaining work against CPython's tests: `_operator._compare_digest` (hmac, secrets), every class's `__doc__`, unbound methods of builtin types (self checks, subclass instances, `__class_getitem__`), a recursive `__call__`, str keys equal to str subclass keys with their own `__hash__` (StrEnum), linear-time substring search, clamped huge indices, impossible repeats, container dunder arity. |
| `lib_internals` | What CPython's own functools, enum, types, string and doctest need from the interpreter, and the internals of the modules loup-python keeps its own copies of (re, typing). |
| `marshal_module` | The marshal module: dumps and loads of every type it writes, in each format version, the shared references of version 3 and later, sets in their sorted order, slices and frozendicts, dump and load with files, and the errors of reading bad data. The dumps are made inside functions from literals, where CPython's reference counts (which decide which objects it flags as shared) are the ones loup-python's marshal assumes. |
| `math_integer` | `math.integer` (CPython 3.15's `_math_integer`): comb, factorial, gcd, isqrt, lcm and perm, the same function objects as math's; and the other math functions new in 3.15 (fma, fmax, fmin, isnormal, issubnormal, signbit). |
| `merge_fixes` | Fixes made while merging the lang, json, frames and traceback packages: dict keys of different kinds that are equal, a dict changed by a key's `__eq__` during ==, builtin dunders on a builtin's subclass, huge format widths, deep frozendict hashing, `locals()` in module and class comprehensions, the buffer protocol (PEP 688), `sys.intern`, closures, `__class__` cells and traceback frames. |
| `module_subclass` | `types.ModuleType` subclasses: construction, properties, `__getattr__`, `__class__` assignment, repr through the class, ImportError keywords. |
| `monitoring_events` | `sys.monitoring` (PEP 669): the events of calls, returns, generators, exceptions, lines and branches, as CPython 3.15 fires them; DISABLE, local events, two tools at once and a callback that raises. Offsets are left out (loup-python's are its own). |
| `namespaces` | Namespaces as objects: a module's `globals()` is its `__dict__` (and every function's `__globals__` and frame's `f_globals`), a class's `__dict__` is a read-only live mappingproxy, `types.MappingProxyType`, and closures' cells (`__closure__`, `types.CellType`, the implicit `__class__` cell). |
| `os_services` | (native) pwd and grp, termios on a pseudo-terminal with tty and pty, mmap, syslog and readline's history (results compared structurally: no user names, ids, descriptors or paths are printed). |
| `pdb_stdin` | pdb driven through stdin: where, step, next, list, up/down, return, `p`/`pp`, breakpoints, continue and display, with Pdb(stdin=..., stdout=...). |
| `pickle_protocol` | (native) CPython's `pickle.py` (the pure-Python `_Pickler` and `_Unpickler`) at every protocol: round trips of builtin, library and user objects, shared and recursive references, `__getstate__`/`__setstate__`, `__reduce__`, copyreg's extension registry, persistent ids, refusals, and `pickletools.dis` output. |
| `posix_extras` | (native) The posix functions beyond the basics: `dir_fd` and `follow_symlinks` with the supports_* sets, chown and chflags, mkfifo and mknod, statvfs and pathconf, wait3, wait4 and waitid, sendfile, openpty and forkpty, `posix_spawn`, nice and getpriority (results compared structurally: no ids, descriptors or paths are printed). |
| `profiling_stats` | cProfile (`profiling.tracing` over `_lsprof`) and pstats: call counts and function names, as CPython 3.15 reports them (times left out). |
| `random_module` | random is CPython 3.15's `random.py`, unmodified, over the `_random` extension module (src/ext/randommod.loup) and `_sha2` (src/ext/sha2.loup): the same sequences as CPython for int, float, str, bytes and bytearray seeds, and _random.Random's own behavior and errors. |
| `setprofile_events` | `sys.setprofile`: call and return of Python functions, `c_call`, `c_return` and `c_exception` of builtins (whose function is the argument), the profile function's result ignored (threads: `settrace_threads.py`). |
| `settrace_events` | `sys.settrace`: the events a trace function sees (call, line, return, exception), generators resuming, nested functions, a trace function that returns None for a frame, `f_trace_lines`, one that raises and `sys.call_tracing` (threads: `settrace_threads.py`). |
| `settrace_threads` | (native) Trace and profile functions of threads: `threading.settrace` and `threading.setprofile` (the functions a new thread starts with), and `threading.settrace_all_threads` / `setprofile_all_threads`, which also reach a thread already running. |
| `sha2_module` | `_sha2` (src/ext/sha2.loup): SHA-224, SHA-256, SHA-384 and SHA-512 with CPython 3.15's interface and errors (`random.py` seeds str and bytes with `_sha2.sha512`). |
| `signals` | (native) Signals from outside the process: handlers run at the interpreter's check points (in a loop, in `time.sleep`, in a blocking read), SIGINT from another process raises KeyboardInterrupt, an uncaught one ends the process as SIGINT does, alarm and setitimer, `set_wakeup_fd`, `pthread_sigmask` with sigpending and sigwait, siginterrupt, and the module's errors. |
| `slots_dict` | `__slots__` values live outside the instance `__dict__` (as in CPython): `__dict__`, `vars()`, copy, pickle and functools.partial's `__reduce__`. |
| `stdlib_users` | (native) (Under `loup run` CPython's library is not on the path: these modules come from `it.`) CPython 3.15's modules over the small C modules: statistics (over the `_statistics` extension module, `src/ext/statisticsmod.loup`), tempfile (over random), pickle of `random.Random`, and base64 and quopri (over binascii). |
| `str_case` | str case operations as CPython's `Objects/unicodectype.c`: titlecase, case folding, the Lowercase/Uppercase properties, Lt, and the final-sigma rule. |
| `string_module` | `_string` (`lib/_string.py`, after CPython's `unicode_format.h`) and CPython 3.15's string module over it: `formatter_parser`, `formatter_field_name_split`, `string.Formatter`, `string.Template` and the constants. |
| `threads_basics` | (native) Threads: start and join, results through `queue.Queue`, names and idents, `start_new_thread`, exceptions in threads (`threading.excepthook` and _thread's unraisable report), daemon threads, join timeouts, and the per-thread state the interpreter switches (the frames of tracebacks, the exception being handled, `sys.exc_info`, recursion). |
| `threads_pool` | (native) Thread-local data, `concurrent.futures.ThreadPoolExecutor`, asyncio's `to_thread` and `run_in_executor`, context variables in threads, a generator running in one thread that another tries to resume, and imports from several threads at once, and the sys state each thread has. |
| `threads_process` | (native) Threads and the process: signal handlers run in the main thread only, `signal.signal()` from another thread fails, `_thread.interrupt_main()` (also reaching a main thread that retries at the recursion limit, gh-102056), `fork()` from a thread (only that thread lives on in the child), thread names for the system, and exit: non-daemon threads are joined before the atexit functions run, daemon threads are abandoned. |
| `threads_single` | The `_thread` and threading APIs in the main thread alone (this case also runs under `loup run`, where no other thread can start): locks and their argument checks, reentrant locks, reprs, thread-local data, the main thread's handle, `stack_size`, and synchronization objects with timeouts. |
| `threads_sync` | (native) Synchronization between threads: Lock, RLock, Condition, Semaphore, Event, Barrier, a producer/consumer over `queue.Queue`, many threads contending a lock (an exact count), lock timeouts, and the GIL released while threads sleep or wait. |
| `tee_and_frozensets` | `itertools.tee` as CPython's `_tee` type (shared values, copies, a tee of a tee, re-entry raises `RuntimeError`), a set looked up as a frozenset by a set's `in`, `remove` and `discard`, and frozensets of frozensets (von Neumann numerals 40 deep) hashed in linear time |
| `trace_profile_counts` | `trace.Trace` (line counts, called functions, callers, the trace listing) and profile with pstats, on top of `sys.settrace` and `sys.setprofile`. |
| `traceback_library` | The traceback module and its users, on real traceback objects: StackSummary, FrameSummary, TracebackException, `walk_tb`, `extract_tb`, `format_exception`, `print_exc`, `format_exc`, exception groups and notes, `logging.exception`, unittest failure output and warnings' source lines. |
| `traceback_objects` | Traceback objects: `__traceback__`, `sys.exc_info()`, `tb_next` chains, `types.TracebackType`, re-raising, chaining and `generator.throw()`. |
| `traceback_positions` | PEP 657 positions: the column ranges of traceback entries and the ~~~^^^ carets traceback prints under them, where CPython shows them and where it leaves them out. |
| `traceback_printing` | (native) What an uncaught exception prints, run through `sys.executable`: chains, exception groups, notes, repeated lines, suggestions, SyntaxError, KeyboardInterrupt and SystemExit, `sys.excepthook`, colors and `-X no_debug_ranges`. |
| `type_checks` | `type(name, bases, namespace)` and class attributes as CPython 3.15 checks them: the name and `__qualname__`, the namespace's type and order (an OrderedDict's), the metaclass of a non-class base, instance lay-out conflicts and `__base__` (CPython's `best_base`), a 40-deep hierarchy, the special attributes a class cannot lose, and builtin types, which Python code cannot change. |
| `unpacking_checks` | CPython's checks around unpacking: a dict, view or set that changes size while it is iterated (and stays failed), a `keys()` that returns no iterable, a keyword given twice through `**` (named after the function or method), unpacking a non-iterable, the 255-target star-unpacking limit and unpacking past it, and `BlockingIOError.characters_written` |
| `unicodedata_module` | unicodedata (`src/ext/unicodedata.loup` over `src/unicodedb.loup`): every function of the module and of `ucd_3_2_0`, their errors, grapheme clusters, and what uses the database: \N{...} escapes in literals, regular expressions and `unicode_escape`, the namereplace handler, str's Unicode predicates and `repr()`. |
| `yield_positions` | yield and await in every position CPython allows, with generator bodies running as bytecode: chained comparisons, match guards, del targets, decorators, defaults and bases of nested definitions, try/except*, comprehensions inside generators and the generator protocol around them. |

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
