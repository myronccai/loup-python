# Testing

loup-python is tested by comparing its output with CPython 3.15's. There are
four tools: golden tests, ad-hoc differential probes, a regex fuzzer and an
XML fuzzer. `data.xmlparser` also has Loup tests of its own.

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
| `classes` | Inheritance, MRO, `super` (bound and unbound super objects: their members, `__get__`, argument checks, copying and pickling; storing a method's own class into `__class__`; the `__class__` cell of a method a decorator replaced; subclasses of `super`; a metaclass `mro()` that reads the namespace; `type.__call__`), properties, descriptors, slots, dunders, rich comparisons whose method lookup fails, method hashes, and classmethod and staticmethod objects: their `__dict__` (the callable's names, `__annotations__`), their read-only attributes, argument checks, repr, and a callable staticmethod; a property's read-only attributes and deletable `__doc__` and `__name__`; the RuntimeWarning for a non-str key in a class namespace; a set-only metaclass descriptor; comparison methods whose `__get__` raises something other than AttributeError; a bound method's `__get__` and repr; `isinstance` and `super` reading a proxy's `__class__`; a `__dict__` or `__weakref__` inherited from any base; a slot member descriptor applied to another class's instance; `__init__` of the type `__new__` returned; `object()` without a `__dict__`; `type.__dict__`'s writable and read-only getsets; `module.__new__`; the `__dict__` and `__weakref__` getsets on other layouts; a ModuleType subclass's `__slots__`; setting and deleting a builtin object's read-only attributes; a builtin method stored on a subclass; `bytearray.__init__` and bytearray subclasses; a custom `mro()`'s layout check; `__class__` and `__bases__` assignment layouts; `__classcell__` and `__qualname__` in a namespace and in `__slots__`; a class or static method `__new__`; `with` looking up `__enter__` and `__exit__` on the type; `__bases__` assignment's layout rules and final types; str subclasses as class names; a bound special method's `__objclass__`; `__slotnames__` read with `getattr`; a metaclass `mro()` before the MRO exists, one leaving the class out, and a reentrant `__bases__` assignment; builtin descriptors' docstrings; getset and member descriptor types with `__get__`, `__set__`, `__delete__`, `__name__`, `__qualname__` and `__objclass__`; a metaclass's `__getattr__`, `super()` in a metaclass, and `object.__getattribute__`/`type.__getattribute__` without the hook; `__getattr__` after a descriptor's AttributeError; `__new__` as a descriptor (partial, partialmethod, a custom one, builtin method descriptors and their `__get__`) |
| `closures_scope` | Closures, `global`/`nonlocal`, LEGB |
| `code_objects` | Functions' `__code__` (scope analysis for `co_cellvars`/`co_freevars`, flags, `replace`, assignment), positional-only binding and its errors, `__defaults__`/`__kwdefaults__`, the `types`/`_types` types and `MappingProxyType`, the `builtins` module, class `__qualname__`, PEP 758; a function's live `__dict__` (written through, replaced, listed by `dir()`, filled by `functools.update_wrapper`), the checks on assigning and deleting its special attributes, `__class__` of builtin objects, builtin methods' `__module__`, the one empty tuple (`t[:]` and `t + ()` give `t`), a tuple's items hashed once |
| `new_builtins` | Python 3.15's `frozendict`, `memoryview`, ranges past 64 bits, `sys._getframe` and frame objects, `types.MethodType`, `dir()` of builtin types, in-place operators of builtin subclasses, `__hash__` results |
| `weak_references` | `weakref` over `_weakref` (references, proxies, `WeakMethod`, the weak containers, `finalize`), `_thread`'s single-thread locks, and `atexit` (its output comes last) |
| `bytes_ops` | bytes and bytearray: literals, operators, every method, constructors, the codecs and their errors, `int.to_bytes`/`from_bytes`, `%`-formatting, binary files, `io.BytesIO`, `json.loads` of bytes, and 3.15's unhashable-key messages |
| `complex_numbers` | The complex type: literals, signed-zero reprs, mixed-mode arithmetic, division, powers and their overflow, hashes, the constructor's string syntax, `format()`, errors |
| `collections_ops` | `list`, `tuple`, `dict`, `set` operations and errors |
| `exceptions` | Raising, chaining, `finally`, tracebacks, exception attributes, and the TypeErrors of a `with` whose manager's type lacks `__enter__` or `__exit__`; a call's argument errors in CPython's order (an unexpected or duplicate keyword before too many positional arguments, which counts keyword-only ones given); the fields of an exception's C struct (`args`, `errno`, `msg`, `__traceback__`, ...) kept out of its `__dict__`, `__str__ = object.__str__` in an exception class, and `object.__repr__` called on an exception or a builtin value |
| `exec_namespaces` | `exec()` and `eval()` with namespaces that are not plain dicts, as CPython 3.15 runs them: frozendict globals and locals, dict subclasses with their own item methods, `__builtins__` mappings without `__build_class__` or with their own `__import__` (and a from-import of what it returns), `builtins.__build_class__` called directly, `compile()`'s flags check, a function's `__builtins__`, and the builtins a function made by `types.FunctionType` takes from the code making it. |
| `generator_frames` | Generators as paused frames: `try`/`finally`/`with` around `yield`, `break`/`continue`/`return` through cleanup, `close`/`throw` (also through `yield from`), `match`, PEP 479, `yield` inside expressions |
| `generators` | `send`/`throw`/`close`, `yield from`, generator expressions, and the data attributes `dir()` lists for generators, coroutines and async generators |
| `imports_local` | Local modules, packages, relative imports, `sys.modules`, and the package `__import__` takes a relative import from (`__package__`, `__spec__.parent`, `__name__` with an ImportWarning) |
| `import_path` | The import search: `sys.path` order and changes, packages and `__path__`, namespace packages, the "not a package" error, `ImportError.name`/`name_from`/`path`, `importlib.import_module`/`reload`, `types.ModuleType` and module reprs |
| `io_files` | `open()` in every mode, encodings and newlines, seek/tell, buffered and raw files (with `FileIO`'s property docstrings), file descriptors, the C module's error messages, `StringIO`, `BytesIO`, the io ABCs, and `print()` to file objects and a replaced `sys.stdout`; `StringIO` lines and sized `readline` in every newline mode, and `readlines`' hint (`BytesIO` stops when the total reaches it, the others once it is passed) |
| `runtime_support` | What CPython's own modules need from the runtime: `_tokenize`, `importlib.util`/`machinery`, `time`'s calendar functions, exception groups, `SyntaxError`'s attributes, `%` with a namedtuple or a mapping, enum's functional API and member `__new__`, `os.PathLike`, `exec()`'s `__builtins__`, `type.__dict__`, class `__annotations__` and `type.__flags__` |
| `context_vars` | `contextvars`: `ContextVar`, `Token`, `Context`, `copy_context`, their errors and reprs |
| `module_cache` | The compiled-module cache as a program sees it: cache files appear, a changed or damaged one is replaced, `sys.dont_write_bytecode` and `sys.pycache_prefix` |
| `module_cache_bodies` | Functions read back from the module cache, whose bodies and code are decoded when first needed: docstrings (none, only one, an f-string or bytes first), nested functions, lambdas, generators, coroutines, `__static_attributes__`, annotations, `co_*` attributes, `inspect`, a `types.FunctionType` with a cell (the tree walker), tracebacks, `settrace` and `sys.monitoring`, first calls by keyword, `map`, a sort key and dunders, after `importlib.reload` too (`support/cache_bodies.py`) |
| `lazy_imports` | PEP 810 lazy imports: when a name resolves and is rebound, packages and submodules, failures and retries, `resolve()`, `types.LazyImportType`, the SyntaxErrors |
| `lib_abc` | `abc`, `collections.abc` structural checks and mixins, `UserDict`/`UserList`/`UserString`, `compile` |
| `lib_collections` | `deque`, `Counter`, `OrderedDict`, `defaultdict`, `namedtuple`, `ChainMap` |
| `lib_dataclasses` | `dataclasses` |
| `lib_enum` | `enum`; an `IntEnum` member hashes as its int (`http.HTTPStatus` members as dict keys) |
| `lib_re` | The `re` module and its error messages; greedy and lazy single-character repeats, and bounded repeats of a body that can match empty |
| `lib_text_os` | `string`, `textwrap`, `json`, `os`, `os.path`, `io`; `platform` parsing `sys.version` |
| `json_module` | CPython's `json` over `_json`: `dumps` and `loads` with every option and hook, subclasses and enums, circular references, `JSONEncoder`, the decode errors and their positions, `_json`'s functions, types and argument errors |
| `symtable_module` | `_symtable` and CPython's `symtable`: the blocks, flags and scopes of names in functions, classes, comprehensions, annotation scopes, type parameters and aliases, name mangling, `global` and `nonlocal`, the entry type, the argument checks, and symtable.c's SyntaxErrors with their positions |
| `loup_extensions` | The Loup extension interface (`_loupext_demo`, src/ext/loupext_demo.loup): argument binding and its errors, conversions, callbacks, exceptions both ways, an extension type |
| `loup_ext_bindings` | Generated bindings of plain Loup (`_loupext_api`, src/ext/loupext_api.loup): functions, defaults, `Option` and `list` types, a bound class |
| `match_stmt` | Structural pattern matching |
| `metaclasses` | Metaclasses: `__prepare__` namespaces, `__new__`/`__init__`/`__call__` order, inheritance and conflicts, metaclass methods and properties, hooks on the class, function metaclasses (and their own `__prepare__` attribute), singletons, `__instancecheck__`/`__subclasscheck__`; `abc` and `enum` on real metaclasses; `__static_attributes__`; the descriptor protocol; a metaclass's data descriptors over `__name__` and `__module__`; `__abstractmethods__` from the class's own dict (`inspect.isabstract` in `__init_subclass__`); `type.__or__`; object's class methods on builtin values; comparing classes through their metaclass's rich comparisons (and `functools.total_ordering` on a metaclass); a builtin type's methods being one object; replacing a class's metaclass through `__class__` |
| `math_random` | `math`, `random` |
| `numeric` | Big ints, float formatting and hashing, exact int/float comparison, left shifts at the edge of 64 bits and past it (to 1500 bits) with their errors; constant expressions the compiler folds and those it leaves to run time |
| `strings` | `str` methods, formatting, f-strings; `find`, `index`, `rfind`, `count`, `startswith` and `endswith` in a window of a long string (a match near the window's start costs no copy of the rest; an empty window that ends before it starts) |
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
| `inspect_signatures` | `inspect.signature` and `__text_signature__` of builtin functions, the methods of builtin types (bound and unbound), extension and wrapped module functions and builtin types; a class's from its `Name(...)\n--\n\n` docstring, not its own attribute; builtins' `__doc__` (functions, methods, slot wrappers, types, exceptions, module functions) and `inspect.getdoc` |
| `functools_module` | The C accelerator `_functools` under `functools`: `partial` (calls, repr, flattening, `Placeholder`, read-only attributes, `__setstate__`'s errors, pickling and copying, binding as a method, subclasses), `reduce` and `cmp_to_key` as built-in functions with Argument Clinic's errors, `KeyWrapper` keys, the LRU cache (hits and misses, `typed`, keyword order, a key hashed once a call, `maxsize=0`, errors, copying and pickling, methods, signatures), and `**` mappings with `str` subclass keys or a dict subclass |
| `bisect_heapq` | The C accelerators `_bisect` and `_heapq` under `bisect` and `heapq`: results with `lo`, `hi` and `key`, `insort` through `a.insert`, Argument Clinic's argument errors and Py_ssize_t conversions, the objects `_bisect` reads as sequences (mappings, dict subclasses, `__len__` or `__getitem__` alone), heap operations and their max-heap variants, the order of comparisons (`heapify`'s cache friendly order past 2500 items), a comparison that empties the heap, docstrings and signatures. |
| `struct_module` | `struct` over `_struct`: every format code, sizes, alignment, NaNs, buffers, errors |
| `runtime_limits` | Ranges near the ends of int64, `exec`/`eval` of a function's code, dict and set lookups whose `__eq__` changes the table |
| `name_mangling` | Private names in class bodies: attributes, defs, parameters, imports, `except` and `match` targets, comprehensions, f-strings, nested and local classes |
| `bytes_paths` | `os.path` on bytes, `fsencode`/`fsdecode`, `os.environ` as a full mapping, `get_exec_path` |
| `socket_conversions` | `inet_aton`/`ntoa`/`pton`/`ntop`, byte-order functions, constants, `CMSG_*` |
| `deep_containers` | (native) RecursionError from hashing, repr and comparison of deeply nested containers, and from a class whose `__repr__` is `object.__str__` |
| `native_stack` | (native) RecursionError "Stack overflow (used N kB)" from Python recursion that nests the interpreter natively (`__call__`, a property, `__getattr__`, `map`, an `lru_cache` wrapper) with the recursion limit raised, and the program going on after it; pyexpat's conversion of a deeply nested content model ("... in conv_content_model") |
| `json_deep` | (native) RecursionError from `_json` on deeply nested documents and objects |
| `subprocess_calls` | (native) `subprocess`, `os.fork`, the exec and spawn functions, `waitpid`, `kill`, `os.system`, `os.popen`, SIGPIPE |
| `select_fcntl` | (native) `select`, `poll`, `kqueue`, `selectors`, `fcntl`, `flock`, `lockf`, `resource` |
| `socket_network` | (native) TCP, UDP, `socketpair`, `makefile`, timeouts, non-blocking sockets, name and service lookups |
| `asyncio_basics` | (native) `asyncio`: tasks, timeouts, a streams server and client, subprocesses, queues, task groups |
| `command_line` | (native) The command line through subprocesses: `-c`, `-m`, scripts, directories, zip files and stdin as the program, the options and environment variables, `sys.flags`, `-W` filters, usage errors and exit statuses, the interactive loop with `-i` |
| `import_system` | (native) The import system with CPython's library on disk: `importlib.util`, `pkgutil`, `runpy`, `zipimport`, `importlib.metadata` and `importlib.resources` on files a test makes |
| `site_venv` | (native) `site` at startup: a hand-made virtual environment (`pyvenv.cfg`), site-packages, `.pth` files, `sitecustomize`, `-S`, `-I`, `-s`, and the builtins `site` adds (`help`, `copyright`, `credits`, `license`), none with `-S` |
| `binascii_module` | binascii (src/ext/binascii.loup): every function of CPython 3.15's binascii, with its alphabets, strict modes, padding, wrapping, separators and errors (`stdlib_users` checks the base64 and quopri modules on it). |
| `builtin_calls` | Builtin functions' arguments and results as in CPython 3.15: `pow`'s keywords and errors, `sum`'s compensated float and complex sums, `vars` through a `__dict__` property, `dir`'s checks (a module subclass's `__dict__`), the errors of setting or deleting an attribute on an object without a `__dict__`, `sentinel`'s attributes (a read-only `__name__`, a deletable `__module__`, a str subclass name), `__flags__` of builtin types and of classes (CPython's `Py_TPFLAGS_*`: managed dict and weakref, inline values, inherited bits), and the keyword arguments that `str`, `bytes`, `bytearray`, `slice` and `memoryview` refuse. |
| `keyword_errors` | The TypeErrors of bad arguments as CPython 3.15 words them: an unexpected keyword with its "Did you mean" suggestion (Python functions and methods, `print`, `sum`, `sorted`, `max`, `round`, `pow`, `int`, `open`, `math`, the methods of builtin types by their `__text_signature__`, exceptions), "takes no keyword arguments", the order of Argument Clinic's checks (a missing argument before an unexpected keyword), and Argument Clinic's messages in `binascii`, `cmath` and `_bisect`. |
| `builtin_protocols` | Builtin types' protocols as CPython 3.15 has them: dict and set iterators that read the table as they go, frozendict, set construction, the slots of builtin types called directly (NotImplemented for operands they do not take), the hashes of `None`, slices and ranges, slice ordering and `indices` past 64 bits, `in`'s error and identity check, `enumerate` counts past `sys.maxsize`, `reversed` over a live sequence, subclasses of `enumerate`, `zip`, `map`, `filter` and `reversed`, copies between dicts and sets that keep the keys' hashes, and operator dispatch: slot wrappers' argument checks, three-argument `pow` with subclasses, augmented assignment's errors, the reflected method of a subclass first, and when a builtin subclass's NotImplemented stands; `list()` asking `__len__` or `__length_hint__` first; and slicing a list or bytearray whose slice's `__index__` changes it (CPython's order: the slice unpacked, then the length read), with bytearray's extended slice assignment (an empty value deletes) and its messages; `list.remove`, `index`, `count`, `in` and ordering over a list that an item's `__eq__` changes; and indices past 64 bits (IndexError, also before an immutable sequence's assignment error, `range`'s out of range, OverflowError for `list.pop` and `insert`; `del` of a memoryview item); a builtin base's `__hash__` ahead of a mixin's in the MRO, the subclass named by an unhashable type's error, and the reflected `__eq__` of an instance compared with bytes, a bytearray or a range, also inside containers. |
| `attr_direct` | Attribute reads answered from the instance and what comes before them: a property given to the class or a base after the instance has the attribute, data and non-data descriptors against the instance's `__dict__`, `__getattribute__` given to a class or a base later, a changed `__bases__`, `__getattr__`, an exception's `name` as a property, slots, and methods replaced on the instance |
| `vm_call_binding` | Calls bound straight into the callee's locals: defaults, keywords, `*args`, `**kwargs`, keyword-only and positional-only parameters, unpacking, methods, classmethods, staticmethods and constructors, replaced `__defaults__` and `__kwdefaults__`, defaults in closures, generators and recursion, and the `TypeError` of every wrong call |
| `vm_ctor_method` | Calls the VM runs as frames of the caller: `__init__` of a plain class (its result checked, `self` rebound, an exception in it, recursion), `__new__`, `__init__` and methods changed after the first call, classes that are not plain (abstract, a metaclass with `__call__`, builtin and exception bases), methods, staticmethods and classmethods through instances and classes, keyword calls, property getters with and without `__getattr__`, `len` |
| `vm_small_ints` | Int results the VM takes from its table of small values (arithmetic across 0 and 1023, the values used as keys, hashes, formats), and `for` loops whose position is a cursor object: ranges of every step, break, continue and else, lists changed while looped over, one iterable in nested loops, loops paused in generators, loops left by an exception or a return, other iterators; `dict.get` and `list.append` called directly, with their errors, hashing keys and subclasses that override them |
| `vm_builtin_calls` | Builtin functions and methods called from compiled code: in plain frames, generators resumed by `for`, `next`, `sum`, `sorted` and the like, coroutines, properties and methods; `str.startswith` and `endswith` with one prefix, tuples, windows and their errors; comparisons, `not` and `isinstance` giving the two bools; methods the dispatch tables do not list, unknown ones; keyword and unpacked calls of builtins; `min` and `max` of one list or tuple (of ints, read in place, of bools, floats and big ints mixed in, empty, unorderable, with `default` and `key`); `str.split` with no separator of ASCII, Latin-1 and other text, tabs, newlines and other whitespace, and of a str subclass |
| `vm_fast_calls` | The builtin functions, types and methods the VM calls by number (`vmBuiltinFast`, `vmConvertFast`, `vmMethodFast`), and its float arithmetic: each with the arguments it takes itself and those it leaves to the general call, their errors, str, list and dict subclasses that override them, a global or a replaced builtin of the same name, `sys.settrace` on, generators and comprehensions, keys whose `__hash__` counts its calls; the argument errors of the general path (`find`, `strip`, `join`, `replace`, builtins of a fixed number of arguments, every slot and method of `object`, `__init_subclass__`); `set.add` and `set.discard` on sets, frozensets, a set subclass and unhashable or raising keys |
| `vm_kw_calls` | Calls with keyword arguments the VM arranges as positional calls (`vmKwArrange`, `vmMethodKwArrange`): functions, methods of an instance's class, functions found on a class, static and class methods, constructors whose call only runs `__init__`, subclasses, the parameter order kept per call site across sites, functions and changed `__defaults__`, and the cases that go the general way (`__new__`, a metaclass `__call__`, dataclasses, positional-only and keyword-only parameters, `__getattr__`, `__slots__`, builtins) with their errors; recursion, frames and tracebacks; `re.sub`, `re.subn`, `findall`, `split`, `finditer` and matches over the reworked scan, and `re.sub`'s error for a replacement that is not str or bytes-like |
| `vm_star_calls` | Calls that unpack (`f(*args)`) and calls of functions with `*args`, keyword-only parameters or `**kwargs`, which the VM runs as frames of the caller (`vmExArrange`, `vmBindFast` from `CALL`): every kind of callee (functions, methods, static and class methods, constructors, builtins, lambdas, generators, coroutines), keywords mixed in, their argument errors, `__kwdefaults__` changed, `sys._getframe`, cells, tracebacks, the recursion limit, `sys.settrace` on, and `x.__class__(*args)` on a builtin value |
| `fast_format` | The formatting paths that skip the general one, against the cases that take it: `%` with bare `%s`/`%r`/`%d`/`%i` and float conversions (subclasses, `__str__`, a namedtuple, a mapping, every argument-count error, `%.f`, values with `__getitem__` under `%` and bytes `%`); `str.format` with automatic fields (and numbered, named and nested ones, and its errors); f-string parts with no spec; `format()` of subclasses with no spec; floats in fixed point, shortest `repr`, `g` and `-0.0` padded; `float()` of text |
| `vm_swap_assign` | Assignments of two or three values to as many targets, which the compiler makes with `SWAP` and no tuple (`cSwapAssign`): the order the values are evaluated and the targets stored in, a repeated name, attribute, subscript and nested targets, a class namespace that records its stores, an exception before any store, `yield` on the right, and the assignments that still build and unpack (starred, four values, a different count) with their errors; `hasattr()` from the VM's fast builtin path (`FN_HASATTR`): instance, class, property and `__getattr__` results, an exception other than AttributeError, a str subclass as the name, a non-str name, the wrong argument count, and the name shadowed |
| `vm_lookup_paths` | The direct lookups and what still goes the general way: defaults filled from `PyFunction.pdefs` with `__defaults__` and `__kwdefaults__` changed, deleted or set to None between calls, constructors, methods and generators with defaults; attributes of a plain module (changed, deleted, a module `__getattr__`), of a `ModuleType` subclass with a property, and of `__builtins__`; `isinstance` with an exact type, a metaclass `__instancecheck__`, a `__class__` property and tuples; `__weakref__` and `__dict__` reads and stores on instances, `__slots__` classes and a class with properties of those names; the regex VM kept per pattern (an `__index__` that matches with the same pattern while `pos` is read, threads, bad `pos` and `endpos`); generators and coroutines made from the caller's stack, with keywords, defaults, cells and frame locals; regex results made natively (`search`, `match`, `fullmatch`, `prefixmatch`, `findall`, `finditer`, a plain `sub` template) next to what still goes through `_sre.py`'s Python code: str subclasses, bytes and bytes-like subjects, `bool` and `__index__` bounds, bounds out of range and too big, and bad templates |
| `vm_pairs_slices` | `for a, b in` over `enumerate()` (a start, past `sys.maxsize`, a generator, a list that grows, nested unpacking), `zip()` of two (strict, uneven, a generator that raises) and `dict.items()` (a dict changed while it iterates, reversed), under tracing too; unpacking of tuples and other values and its errors; slices of lists, tuples and strs with every kind of bound (`__index__` that changes the list, ints past 64 bits, steps); index conversion and its errors for each sequence type, `__index__` returning a bool |
| `sort_keys` | `sorted` and `list.sort` with int and str keys, keyed and reversed, their stability checked at many lengths; keys already in order; bools, floats, big ints, an int subclass with its own `__lt__`, tuples, NaN; key functions called once each, raising, or changing the list; the errors |
| `str_chars` | Iteration over strs of ASCII, Latin-1, wide and surrogate characters, and the str iterator's `__length_hint__`, `__reduce__`, `__setstate__` and pickling, part way through and exhausted; indexing with ints, negative ints, `__index__`, bools and wrong types; `chr()` at every boundary and its errors; all of it under tracing too |
| `vm_const_tuples` | Tuple displays of literals the compiler folds into constants, nested, next to displays built each time: as dict and set keys (a memo, a grid), membership, unpacking, operations that make new tuples, item assignment and other errors, pickling and copying |
| `vm_attr_stores` | Attribute stores and `__slots__` reads the VM does itself (`vmSetAttrFast`, `slotMemberFor`) and the cases that go the general way: `__setattr__` on the class or a base, added and deleted later; properties, data and non-data descriptors, class and static methods; `__class__` and `__dict__`; an instance whose `__dict__` was asked for; exceptions; slots with and without `__dict__`, unset slots and `__getattr__`, a property over a slot, members copied under another name or onto another class, a member replaced and restored, `__bases__` changed; plain, slotted and frozen dataclasses; tracing; reads of class attributes of every kind (numbers, strs, containers, functions, classes, descriptors, properties, inherited, added and deleted later) and through a metaclass with its own attributes, property and `__getattr__` |
| `vm_builtin_cache` | The VM's cache of builtins read by `LOAD_GLOBAL`: a global of the builtin's name added and deleted (by `def`, `globals()`, `setattr` on the module, `exec`), a builtin replaced, added and deleted through the `builtins` module, a module-level loop storing other globals, and the same code object run with other globals and with its own `__builtins__` |
| `vm_fused` | The VM's fused instructions (`x = a + b`, `i += 1`, `if a < b:`, `x = y`, `for i in range(n):`) and chains of int operations (`i * 2 % 7`, `a + b - c + 1`, stopped part way by an overflow, a float, a bool, an int subclass or a division by zero, ending in a store or a push, spread over lines), and every way out of them: overflow into big ints, division by zero and by negatives, floats, strings, bools, objects with their own operators, unbound and deleted locals, `sys.settrace` lines and `sys.monitoring` LINE, BRANCH and INSTRUCTION events over fused code, generators and closures |
| `vm_exc_paths` | Exceptions made and caught on the VM's direct paths: builtin exceptions with their arguments and the attributes each family's constructor sets (`KeyError`, `OSError`, `ImportError`, `StopIteration`, `SystemExit`, `ExceptionGroup`), and the keyword arguments each refuses; subclasses with their own `__init__`, `super().__init__`, two bases, an `OSError` subclass, an `__init__` that returns a value, keyword `__init__` and `__new__`; the constructor kept per class and forgotten when `__new__` or `__init__` is set or deleted, `__bases__` changes or a metaclass has `__call__`; `except` clauses of classes, tuples and instances, a clause that is not an exception (its `TypeError` and context) and `finally`; the frame of a traceback entry (locals, cells); the exception being handled across a `yield`, re-raised with its context, and a `StopIteration` in a generator; `getattr` with a default and `hasattr` over properties that raise, `__getattr__`, a str subclass as the name, an exception other than AttributeError, bad names and builtin values |
| `vm_value_paths` | The fast paths for values and what they leave to the general code: hashes of objects and classes (`id() >> 4`, a metaclass `__hash__`, NaN), tuple and class dict keys (small and big ints, equal keys of other types, nested tuples, a grid, a set, a cache keyed by a type), `divmod`, short and long tuples and lists, the pairs of `dict.items()`, `enumerate` and `zip`; `re.finditer` made in one native call and the generator it falls back to (bounds, empty matches, bytes, a str subclass, `pos` past either end); `float()` of every form of text and of random ones; `repr`, `str` and fixed-point formatting of floats (powers of ten, the edges of the short form, subnormals, ties, signs and zeros), `float.hex`, hashes and `as_integer_ratio`, against random values made with `struct` |
| `vm_compare_paths` | Comparisons in `if`, `while`, conditional expressions and comprehension filters, which the compiler makes into jumps (`cTestFalse`, `cCompareTestFalse`), and the VM's fused int paths for chains (`0 <= i < n`), a constant or a local on the right of an operand already on the stack (`0 < g`, `len(s) > 0`): ints, bools, floats, big ints and strs, `and` with chains, the order operands are evaluated in and the truth of each link tested (once, the last link's not at all, as in CPython), rich comparisons that return non-bools, `NotImplemented` and the `TypeError`s, `in`, `is` and `not in` links, walrus targets and lambdas; `in` of lists and tuples of ints, strs and everything that can be equal to them (bools, floats, big ints, int and str subclasses, `__eq__` that answers yes or no, with the order of the calls), identity, a NaN, a list an `__eq__` shrinks, and loops of `in` tests |
| `vm_in_paths` | `in` and `not in` tested by `if` and `while`, which the VM jumps on without making a bool, and kept: a `__contains__` that answers a truthy or falsy non-bool, one that raises, the `TypeError`s of an int, a str and an unhashable set item, the line a raise in `__contains__` is reported on, line events under `sys.settrace`, chains, `and`/`or`/`not`, a container with only `__iter__`, and the bools comparisons give (`is True`, `type(...)`, `is` and `is not`) |
| `vm_compare_values` | Comparisons that give the runtime's own `True` and `False` and those the VM makes itself: tuples by `==`, `!=` and order (nested, of different lengths, a NaN, items with `__eq__` and `__lt__` and the calls they get, a tuple subclass, `sorted` and `max`), every comparison of floats among signed zeros, infinities and a NaN, int with float, a float subclass, `== None`, str and bytes ordering, set, list and slice comparisons, `&`, `|` and `^` of bools, `!=` through `__eq__`, identity of plain objects, `isinstance` and `issubclass` with tuples (nested, empty, with a metaclass's checks, a union, the `TypeError`s), and `in` of tuples in loops |
| `vm_format_calls` | `str.format` through the VM's own call (up to two arguments) and the cached simple formats (ints, big ints, strs, floats, `None`, bools, `!r` and `!s`, specs, a class's `__format__`, `__str__` and `__repr__`, str and int subclasses, escaped braces, empty and extra arguments, non-ASCII text), the general reader (numbered and named fields, attributes and items, nested specs, keywords, `format_map`, the bound method, `str.format`, a str subclass's format), the errors and their messages, a raise in `__format__` and its traceback, more formats than the cache keeps, and f-strings of two, three and more parts |
| `vm_tuple_iter` | Iterators over tuples, which read the tuple where it is: stepping, `length_hint` before and after exhaustion, an empty tuple, `__reduce__` and `__setstate__` (negative, past the end, back to 0), pickling and `copy` of a part-used iterator, `zip` (strict too), `enumerate`, `map`, `filter`, `sorted`, `islice`, `chain`, `reversed`, `in` of an iterator, a tuple subclass, starred unpacking, and nested loops over the same tuple |
| `vm_str_split` | `str.split()` with no separator: every ASCII character between two letters, empty and all-space strs, tabs, newlines, `\x1c` to `\x1f` and the control characters that are not whitespace, one-character words, long strs, non-ASCII text and whitespace (no-break space, U+3000, U+0085, U+2028), the same results through `str.split(s)`, `split(None)`, keywords, the bound method and `rsplit`, `maxsplit`, independent result lists, str subclasses and one with its own `split`, word counting over lines, a separator that is not a str (CPython's messages for `split`, `rsplit` and `partition`), bytes and bytearray |
| `vm_exc_new` | Calling exception classes: builtin exceptions and plain subclasses with no, one, three and ten arguments (their args, str, repr, traceback, context and cause), `StopIteration.value`, `SystemExit.code`, and the classes the VM leaves to the general call (an `__init__` or `__new__` of their own, a metaclass, OSError and its errno subclasses, ImportError, AttributeError and NameError keywords, the Unicode and syntax errors, an exception group, `*args` and `**kwargs` calls); a class's `__init__` and `__new__` set and deleted after instances were made (and a base's), raising each kind with chaining, and the instances' args, notes, pickling, copies and identity |
| `vm_kw_memo` | Keyword calls repeated from one site, where the VM moves the values in place: keywords in and out of their parameters' order, defaults between and after them, all-keyword calls, methods through the instance and the class, static and class methods, constructors and a subclass's, `__defaults__` changed, shortened and removed between calls, a mutable default, one function called from sites with different keywords and through a variable, the `TypeError`s, identity of the values passed, nested and recursive calls |
| `vm_slice_paths` | Slices with no step, which the compiler makes `BINARY_SLICE` and the VM cuts itself for strs, lists and tuples: every kind of bound (None, negative, past either end, bools, ints past 64 bits, `__index__`), bytes, bytearrays, ranges, empty sequences, a tuple cut whole being itself, `__getitem__` given the slice object, str and list subclasses, the order of evaluation, a slice as a dict key, the `TypeError`s, slice stores, deletes and `+=`, memoryviews and arrays; calls of functions with plain parameters and then `*args` (too few, keywords, positional-only, defaults, keyword-only and `**kwargs` beside them, methods, static and class methods, constructors, `__init__(*args)`, closures, recursion, generators, frame locals, tracebacks); re's `Match.group`, `m[k]`, `start`, `end` and `span` with group 0, int groups, bools, int subclasses with their own comparisons, `__index__`, names, several groups, groups that did not take part, bad and unhashable groups, bytes and empty matches |
| `vm_cache_paths` | What the VM keeps between instructions, the `for` loop that stepped last, the globals a function's code read and the class attribute a method call, an attribute read or a property read found, whether a class has `__getattr__`, and the `__init__` a constructor call found: nested loops, a loop left by `break` or `return` and started again with nothing in between, loops of the same shape in called functions, lists that grow or shrink while iterated, every kind of range step, bounds past 2^62 and `sys.maxsize`, generators paused inside loops, exceptions out of loops, comprehensions, `continue` through `finally`, a rebound loop variable; a global changed by `global` stores, through `globals()` (item stores, `del`, `update`, `pop`, `setdefault`), through the module (`setattr`, `delattr`, `__dict__`), by `exec`, a builtin shadowed and uncovered, one code object run with two globals, a global stored while a loop reads it, and a class body's name; a method replaced, deleted or set with `setattr` on the class or a base, `__bases__` and `__class__` assigned, an instance attribute in front of the method, one call site seeing two classes, a method turned into a property, staticmethod or classmethod, and a class with a metaclass; an `__init__` replaced, deleted or set with `setattr` on the class or a base, `__bases__` assigned, object's `__init__` replaced and back, keyword constructor calls, one call site seeing two classes, and an `__init__` that is no function; a class attribute read through an instance after the class or a base changes it, shadowed by and uncovered from the instance, stored through the instance's `__dict__`, turned into a property, a method read without a call, descriptors with and without `__set__`, a class as the attribute, `__getattr__` and `__getattribute__`, `__class__` assigned, one read seeing two classes, instances of list, int and exception subclasses and of a class with `__slots__`, `__doc__`, `__module__`, `__qualname__` and `__name__` through an instance, a deleted class attribute, and reads at module level; a property whose getter raises AttributeError before, while and after the class or a base has `__getattr__`, a property replaced by another, a plain value, a builtin getter and one with no getter, `__slots__` members next to and in front of properties, an unset slot's message, an instance `__dict__` entry under a property's name, one read seeing a property, an instance attribute and a class attribute, and a base's property inherited, overridden and replaced |
| `vm_with_paths` | `with` statements whose manager's `__enter__` and `__exit__` the VM calls inline and those it leaves to the general code: the value `as` binds, a true value from `__exit__` with no exception, `return`, `break` and `continue` out of the body, exceptions from the body, `__enter__` and `__exit__`, suppressed ones, wrong signatures and defaults, staticmethod, classmethod, builtin, lambda and callable-object methods, methods set on the instance only, a missing `__exit__`, `__getattribute__`, `__enter__` replaced between statements, the frames and stack seen from `__enter__` and `__exit__`, nested and multi-item statements, `contextlib.contextmanager` and `suppress`, a generator paused inside `with`, recursion, and a traceback through `__exit__` |
| `vm_super_calls` | Method calls through `super()` that the VM runs inline and those it leaves to the general lookup: a diamond's MRO with positional calls, `super(C, self)`, `*args` and keywords, `__init__` chains three deep, a list subclass and `object` next in the MRO, a property, a plain value, a staticmethod and a classmethod through super, `__thisclass__`, `__self__` and `__self_class__`, a metaclass's and `__new__`'s super, `hasattr(super(), ...)` in a classmethod, the base's method replaced, deleted and made not callable between calls, a traceback through the base's method, generators and frames, and `__init_subclass__` |
| `vm_type_calls` | Calls of builtin types and functions the VM makes itself: `range` with one to three arguments (bools, `__index__`, big ints and their errors, a zero step, floats), loops over it (nested over one range, long, empty, `for`-`else`, in comprehensions and unpacking), `enumerate` with a start, `zip` of any number, `reversed` (a metaclass's `__reversed__`, the wrong number of arguments), `iter`, `bool`, `set`, `dict`, `list`, `tuple`, `str`, `int`, `float` and `object` with no arguments, `sorted`, `any` and `all` stopping early, and `range`, `enumerate` and `sorted` shadowed in an `exec` namespace or replaced on the builtins module |
| `vm_method_calls` | Builtin methods the VM calls itself or reaches by kind: the `is*` predicates of every ASCII character and of non-ASCII strs, `count` (overlaps, empty and missing needles, non-ASCII, start and end, errors), `encode` to each codec of an ASCII and a non-ASCII str, `round(x, n)` at ties and the edges of the int path, `list.reverse` and `list.sort` (stability, keys with `__lt__`, a comparison that raises or adds to the list, mixed types, long and sorted lists of ints and strs, equal big ints and strs kept in order), methods of ints, floats, tuples, sets and frozensets (arguments, keywords, attributes that are not methods, a subclass's own method), and unbound methods with no argument |
| `vm_slot_reads` | Reads of `__slots__` members through the VM's attribute read (`vmPropGetter`, `slotMemberFor`): set, unset and deleted members, a base class's, a subclass with `__dict__`, `__getattr__`, a property or plain class attribute over a member, a member under another name, a non-data descriptor, and a member of another class |
| `vm_tuple_fields` | namedtuple fields the VM reads from the tuple (`vmPropGetter`, `PyRuntime.tupleGetter`): a subclass with an instance dict, a field replaced by a property or a plain value, a field replaced and deleted on the class after reads, `_collections._tuplegetter` past the tuple's end, the descriptor's `__get__`, `__doc__` and refusals, and `match` by position |
| `vm_inst_calls` | Calls of instances whose class defines `__call__`, which the VM runs inline (`vmInstCallArrange`): positional, keyword, default, keyword-only, `*args` and `**kwargs` arguments, a subclass's and a base's `__call__`, `__call__` replaced, removed and added on the class, a base and through `__bases__` after calls, an instance attribute named `__call__` (not called), staticmethod, classmethod, builtin and callable-instance `__call__`, generators and recursion, the function's own argument errors, tracebacks and caller frames, builtin subclasses, and instances called by `map`, `sorted` and wrappers |
| `vm_ex_calls` | Calls with `*args` and `**mapping` (`CALL_EX`, `CALL_METHOD_EX`, `DM_SOLE`): an empty dict runs as a plain call, the callee's `**kwargs` is its own dict, mappings that are not plain dicts of str keys (an object with `keys`, dict subclasses, one with its own `keys`, `OrderedDict`, str subclass keys), the errors (no mapping, keys that are not str, unknown, repeated and missing keywords), methods (the class's function, the instance's own, static and class methods, a property, `__slots__`, `__getattr__`, `__getattribute__`, a builtin's) and `functools.partial` |
| `vm_gen_methods` | `send`, `close` and `throw` of generators and coroutines, which the VM calls itself (`vmGenFast`): sends before the start and after the end, `close()`'s value and a generator that yields on GeneratorExit, throw caught and not, before the start and after the end, of what is no exception (refused before the generator sees it), a generator that sends to itself, coroutines and `types.coroutine`, an async generator's missing methods, and the same names on other objects |
| `dict_small_index` | Dicts and sets on both sides of the size where the str and int index is made (`PyDictIdx`, `DICT_SMALL`): every key found again at each size, keys equal across kinds (`True`, `1`, `1.0`, objects hashing as an int, str subclasses with their own hash), deletes and re-adds, compactions and shrinking, `clear`, `copy`, `update`, `setdefault`, `pop`, sets and `**kwargs` |
| `vm_functools_calls` | `lru_cache` wrappers and `partial` objects, which the VM calls itself (`vmLruHit`, `vmPartialArrange`): hits of an int or a str, keys `_make_key` makes (bools, floats, big ints, subclasses, several or no arguments, keywords), a bounded cache's order, `typed`, `maxsize=0` and a cache of one, errors not cached, recursion, the wrapper's attributes; partials of functions, builtins, classes, callable instances, generator functions and partials, and the partials whose `__call__` runs: keywords, placeholders, subclasses |
| `native_reentry_calls` | Python functions that native code calls (dunders, `map`, `filter`, `sorted`, `min` and `max` keys, methods called by name), which get their arguments with no list (`PyRuntime.callFuncN`, `Interp.vmCallN`): dunders that are not plain functions or misbehave, every shape of function, calls inside such calls, user iterators and containers, the caller's frame, tracebacks through both frames, and tracing |
| `vm_class_reads` | `o.__class__`, which the VM reads itself (`vmInstClassAttr`): `__class__` assigned, a class-level `__class__` (a property, a value), a base that defines it put in and taken out after reads, an instance's own `__class__` in its dict, `__getattribute__`, builtin subclasses and dataclasses' `__eq__` |
| `vm_getattr_miss` | `getattr(o, name, default)` and `hasattr` of a missing name (`vmInstMiss`, and `typeDescrNames` on classes): the name given a value later in every way, `__getattr__` added and removed, `__getattribute__`, properties that raise, `__slots__` set and unset, replaced `__dict__`s, exceptions' fields, builtin subclasses, dunder names, and builtin types' descriptors on classes |
| `vm_subscr_fused` | `l[i]`, `t[i]` and `d[k]` of locals (`FUSED_SUBSCR`): negative and out-of-range indexes, missing keys, keys equal across kinds (`True`, `1.0`), a bool, a big int, a str and a float as an index, subclasses with their own `__getitem__`, an unbound local, and tracing |
| `vm_store_subscr_fused` | `l[i] = v` and `d[k] = v` of locals (`FUSED_STORE_SUBSCR`): negative and out-of-range indexes, frozendicts, tuples and strs refused, keys equal across kinds, a key whose `__eq__` raises (the traceback's line), subclasses with their own `__setitem__`, an unbound local, aliases, `globals()`, changes during a loop, and tracing |
| `vm_load_attr_fused` | `o.x` of a local (`FUSED_LOAD_ATTR`): an instance's own attribute, a class attribute, a method, a class's attribute, properties, data and non-data descriptors (also added to the class after the instance has the name), `__slots__`, namedtuple fields, `__getattribute__`, `__getattr__`, other types, errors, a class attribute that changes, and tracing |
| `vm_method_place` | Method calls with the place `PUSH_NULL` keeps for the method: plain, static and class methods through an instance and the class with up to three arguments, `super()`, functions called through their class, the builtin methods the VM calls itself, methods found other ways (an instance's own, `__getattr__`, a callable class attribute, a metaclass's), calls the stack unwinds through, `yield` in the arguments, recursion, tracing and `sys.monitoring` |
| `vm_aug_assign` | Augmented assignment to attributes and items, whose reads and stores the VM makes without copies or swaps (the `COPY` and `SWAP` arms): an instance's own attribute, class attributes (a list's `+=` extending the class's), classes, modules, properties, `__slots__`, `__setattr__` and `__getattribute__`, `__getattr__`, a property and a data descriptor given to the class later, missing attributes and unset slots, lists, dicts, `defaultdict`, `Counter`, nested containers, `__getitem__` and `__setitem__`, slices, out-of-range indexes, missing keys, tuples and frozendicts, the order of evaluation, values that raise, loops and tracing |
| `vm_class_attrs` | Class attribute reads the VM answers from a cache kept per site (`vmClassAttrCached`) and through a metaclass (`vmClassAttrFast`): a metaclass's own attributes, properties and values, one read site over several classes, rebinding, `__bases__` and `__class__` assigned, a metaclass given a property, `__getattribute__` or `__getattr__` later, instance values that are `Box` or getter objects, builtin subclasses, `Enum`, `Flag` and `IntEnum` members, `__dict__` misses on user and builtin classes, an MRO from a metaclass's `mro()` and a bad one, the class body's code object kept across runs, `__annotate__.__code__`, and a class `global` run twice |
| `vm_lru_keys` | `lru_cache` hits the VM answers itself with keys of several arguments (`vmLruFindSeq`): classes, instances, tuples, `None` and floats, `True`/`1`/`1.0` as one key, eviction order when bounded, a key with Python `__hash__` and `__eq__` (hashed once a call), classes of a metaclass with `__eq__`, typed and keyword calls, the identity of the cached result, and the typing caches (`Generic[T]`, `List[int]`, `Optional`, `Dict[str, T][int]`) |
| `vm_star_only` | Calls whose only arguments are `*x`, or `*x` and `**y`, which pass `x` as it is (`Compiler.cStarOnlyArgs`), and functions of plain parameters with `*args` and `**kwargs` called positionally (`vmStarOnly`): tuples, lists, ranges, generators, dicts, strs, sequences by `__getitem__`, subclasses with their own `__iter__`, sets; `x` checked after `**y` is evaluated (both lanes, as CPython), bad mappings and keys, an `__iter__` that raises, too many and too few arguments, a new `**kwargs` dict each call, closures and generators keeping it, constructors with and without `self`, `functools.wraps` wrappers, recursion with `**kw` |
| `vm_pct_repr` | `repr` of a str found printable ASCII by its bytes (`strRepr`) against those it escapes (quotes of both kinds, backslashes, control characters, DEL, non-ASCII, astral, zero-width), and `%` formats kept taken apart (`PctParts`) with one conversion (`pctSimpleOne`): text before, after, both and neither, each kind, ints and big ints, floats, `None`, bools, containers, a str subclass's `__repr__`, one format with values of other kinds in turn, 300 formats, and the argument-count errors |
| `vm_super_builtin` | `super()` reaching a builtin type: a dict or list subclass's `super().__setitem__`, `__getitem__`, `__delitem__`, `__len__`, `get`, `pop`, `append` and `extend`, called on the instance's builtin value (`vmSuperNative`, `vmNativeDunder`), and `super().__init__()` reaching object's (`vmSuperInitIsObject`), against what takes the general lookup: a class between that defines the name, a builtin's method assigned in one, `OrderedDict`, `defaultdict`'s `__missing__`, `Counter`, `UserDict`, sets and strs, a base's method assigned and deleted between calls, a mixin's `__init__`, a staticmethod `__init__`, `object.__init__` with arguments, exceptions and int subclasses, `__slots__`, a super kept and called later, `super(C, self)`, and `dict(a=1)` made from its keywords |
| `vm_str_loops` | `for` loops over a str of ASCII characters, which the VM reads by byte where the str is, as it reads a list (`GET_ITER`, `FOR_ITER`'s kept loop of kind 3, `VmStack.forStr`), against strs it iterates the general way (non-ASCII, astral, a subclass with its own `__iter__`): empty and long strs, comprehensions, `map`, `sorted`, `reversed`, nested loops over one str, `break`, `continue` and `else`, the str rebound in the loop, a generator suspended in one, loops of other kinds in between, recursion, an exception raised in one, `sys.settrace` line events, unpacking, `enumerate`; and `strip`, `lstrip` and `rstrip`, which find ASCII whitespace at the ends by bytes (`stripChars`): the separators `\x1c` to `\x1f`, Unicode whitespace at an end, ASCII ends around wider characters, the str itself returned, characters given, bytes, and a subclass |
| `vm_tuple_order` | Tuple comparisons whose items are two ints or two strs, ordered without the general comparison (`seqCompareInner`), against every other pair of items: equal prefixes, lengths, bools, floats, big ints, a NaN, non-ASCII and astral strs, nested tuples, objects with their own `__lt__` and `__eq__`, a str subclass with its own `__lt__` and an int subclass whose `__eq__` is always true, the errors, and sorting, `min` and `max` of tuples |
| `vm_sort_runs` | The general sort (`sortOrderValues`, for keys not all ints, strs or floats) as CPython's timsort runs it: the comparisons counted for inputs in order and reversed, which are n - 1 as CPython's, at sizes around minrun; stability with equal keys forwards and reversed; tuples, mixed numbers, keys, `list.sort`, inputs of runs of several shapes and lengths; and the `TypeError` of keys that do not compare |
| `vm_obj_keys` | Dict and set keys that are instances of classes keyed by identity, whose key is kept on the instance (`PyInstance.instKey`) while no class has changed since the class was found to key them so (`PyClass.idHashVer`), against classes that hash otherwise: lookups, deletes and re-adds, a graph walked with a set of visited nodes, `__hash__` given to the class later and deleted, given to a base, `__class__` assigned to a class with `__hash__` and back, a class with `__eq__` only, int, str and list subclasses, exceptions, functions, classes and modules as keys, dataclasses with `eq=False` and `frozen=True`, and 2000 instances in dicts and sets |
| `vm_hash_keys` | Dict and set keys with a Python `__hash__`, whose function is called with the instance and no argument list and whose result's key text is kept for the last hash of each of 256 buckets (`userHashKey`): hashes that share a bucket looked up in turn, `True`, `False`, negative, -1, big-int and int-subclass results, the number of `__hash__` calls, keys equal by `__eq__` and not, the same hash as an int key, a `__hash__` that raises or returns a str, a float or None, an inherited one, `int.__hash__` on another class, and a lambda assigned later and replaced |
| `vm_class_codes` | A class body's code object belongs to its statement (`ClassDef.codeIdx`): one for a statement run twice, another for each exec'd statement alike in name, line and file, and tracebacks through such bodies of different lengths formatted from their own positions |
| `vm_setattr_calls` | `setattr()` and `object.__setattr__` called by the VM itself (`vmSetattrCall`): plain stores at one call over several names and instances, an instance's `__dict__` taken first and replaced, and what goes the general way: a class's `__setattr__`, properties, data descriptors, `__slots__`, exceptions' fields, modules, classes with a metaclass, int and list subclasses, wrong arguments; a class changed between two runs of a call; frozen dataclasses; class methods called through a class whose method is replaced |
| `type_setattr` | `type.__setattr__` and `type.__delattr__`, which are type's own (`classSetAttrDefault`, `classDelAttrDefault`): called from a metaclass's hooks directly and through `super()`, past the hook, on what is no class and on builtin types; `object`'s refusing a class; a metaclass's property or other data descriptor taking stores and deletes (`metaDescrSet`, `metaDescrDel`) |
| `vm_shadow_names` | Instance reads and stores of a name whose class attribute could come first, after that attribute is deleted or replaced (`PyClass.shadow`, `unmarkProp`): properties deleted, added again and replaced by values, instances and descriptors; values hidden in the instance by a data descriptor added later; subclasses with and without their own descriptor, a diamond whose other side keeps one; a `__slots__` class; dataclass fields with a `default_factory`; class and static methods |
| `vm_meta_ctor` | Calls of classes whose metaclass has no `__call__` of its own and of classes with an empty `__abstractmethods__`, which run as a plain class's (`PyRuntime.ctorIsPlain`, `abstractNonEmpty`, `CALL_VER`): `abc.ABC` subclasses with positional and keyword arguments, `__abstractmethods__` set to empty and non-empty frozensets, tuples, lists and sets after calls, an abstract base's concrete subclass, a metaclass and a base of a metaclass given and losing a `__call__`, a metaclass `__call__` through `super()`, a class `__new__` under a metaclass, `__init__` returning a value, wrong arguments |
| `vm_obj_layout` | The objects kept within 128 bytes (loup-notes #48): a generator whose last pause is inside an `except` block, whose value stack goes back to the pool without the handled exception (`VmStack.withheldHs`); generator, coroutine and async generator state (`PyGen.genFlags`, `GenStep`); iterators over a list, a tuple, a dict and a set (`PyIter.itSrc`), their lengths, `__reduce__` and size-change errors; a dict compacted after many deletions; a set's and a frozendict's flags (`PyDict.dictFlags`) |
| `builtin_subclass_args` | Subclasses of complex and frozenset take their constructor arguments, an immutable base gets every argument, and isinstance follows a `__class__` property. |
| `c_module_shims` | `_warnings` and `_datetime`, which CPython's warnings, datetime and tests import: the default filters, warn, `catch_warnings`, `datetime_CAPI`; `_scproxy` under `urllib.request` on macOS. |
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
| `csv_module` | `_csv` (lib/_csv.py) and CPython's `csv` over it: the `Dialect` type's checks and messages for every parameter, dialects taken from names and objects, the registry, `field_size_limit`, reader and writer objects (read-only attributes, no direct construction or pickling, re-entry from the input's iterator), reading and writing in every quoting mode with escapes, `skipinitialspace`, `strict` and odd line endings, and `DictReader`, `DictWriter` and `Sniffer` |
| `xml_dom_sax` | The rest of the XML stack over pyexpat: `xml.dom.minidom` (parsing, namespaces, serializing, building), `xml.dom.pulldom` with `expandNode`, `xml.sax` (handlers, the locator, namespaces and prefixes, incremental parsing, errors, DTD handlers and entity resolution, `saxutils`' `XMLGenerator`, escapes and `XMLFilterBase`) and `plistlib` round trips and errors |
| `xml_etree` | `xml.etree.ElementTree` over pyexpat: `fromstring`, `XMLID`, `tostring` in every method and encoding, `canonicalize`, `indent`, `parse`, entities and the doctype, parse errors with codes and positions, `iterparse`, `XMLPullParser`, targets, `TreeBuilder`, and building trees |
| `xml_expat` | `pyexpat` (lib/pyexpat.py over `src/data/xmlparser.loup`): the module, `ParserCreate`'s checks, the parser's attributes and their errors, every handler with positions, `str` and chunked input, ordered and specified attributes, namespaces and triplets, errors, `buffer_text`, `intern`, the default handlers, handlers changed and raising inside a parse, handler results, `GetInputContext`, `ParseFile`, encodings, external entities and parameter entities (also in entity values), the foreign DTD, and the amplification and allocation limits |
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

## XML

`data.xmlparser` (src/data/xmlparser.loup) is pure Loup, meant for Loup's
standard library, and tested at two levels.

**Loup tests.** `tests/loup/run.sh` runs each `tests/loup/<name>_test.loup`
under `loup run` and diffs its output with `tests/loup/<name>_test.out`.
Loup resolves `data.*` only for a package's own sources, so each test runs
as the entry of a scratch package that holds a copy of `src/data/`.

```sh
tests/loup/run.sh --loup ~/.loup/bin/loup          # run them
tests/loup/run.sh --loup ~/.loup/bin/loup --regen  # record (read the diff first)
```

`xmlparser_test` prints the events of each of its documents fed whole, and
checks that feeding them 1, 2 and 3 bytes at a time gives the same events.
Its expected output was checked against CPython's pyexpat.

**XML fuzzing.** `tools/xml_fuzz.py` parses a corpus with CPython 3.15's
pyexpat and with loup-python's, logging every handler call with its
position, and prints a unified diff for each parse that differs. It must
run under CPython 3.15:

```sh
python3.15 tools/xml_fuzz.py                             # every set, on build/loup-python
python3.15 tools/xml_fuzz.py --sets ext --show 20        # one set, more diffs
python3.15 tools/xml_fuzz.py --sets mutations --seed 5 --mutations 40
```

- Sets: `docs` (hand-written documents), `cuts` (every truncation of the
  short ones), `mutations` (seeded mutations) and `ext` (external
  entities and parameter entities read by child parsers).
- Modes (`--modes`): every handler set, a default handler only,
  `DefaultHandlerExpand`, and a mix.
- Each document is fed whole and in pieces of a few sizes, also with a
  flush after each piece (deferral off, an empty `Parse`).

It exits 0 when every parse agrees. Run it after any change to
`src/data/xmlparser.loup`, `src/ext/loupxml.loup` or `lib/pyexpat.py`. When
it finds a difference, add the document to the corpus (and, if it shows
something new, to `tests/cases/xml_expat.py` or the Loup test).

**CSV fuzzing.** `tools/csv_fuzz.py` runs under CPython 3.15, loads
`lib/_csv.py` beside the C module `_csv`, and gives both the same random
cases: format parameters (valid or not), then lines to read under a random
field size limit, or rows to write. Records, line numbers, return values,
written text and errors must be the same.

```sh
python3.15 tools/csv_fuzz.py --seed 1 --count 60000
```

It exits 0 when they agree. Run it with a few seeds after any change to
`lib/_csv.py`, and add what a difference shows to
`tests/cases/csv_module.py`.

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
