# Loup extension modules: calling Loup code from Python

Status: first version implemented, 2026-11-27. Part of milestone 1 of
[stdlib-plan.md](stdlib-plan.md). Section 10 lists what is not done yet.

## 1. Purpose

Python code running on loup-python can import a module written in Loup and
call it with ordinary Python syntax. This is the same model a Loup script
uses to call compiled Loup code:
- a `host.scripted` program imports a `host.native` or `host.dual` module with
  a plain `import`;
- it calls the module's functions directly;
- the runtime wraps objects that cross the boundary (Loup compilation volume,
  §3-2.5).

loup-python does the same for Python callers.

```python
import _loupext_api as api       # src/ext/loupext_api.loup: plain Loup

api.area(2.0, 3.5)               # 7.0
v = api.Vec(3, 4)                # a Loup class instance, seen as a Python object
v.x = 6
print(v.norm2(), type(v))        # 52.0 <class '_loupext_api.Vec'>
api.area("2", 3)                 # TypeError: must be real number, not str
```

One mechanism serves three users:
1. **loup-python's own native modules.** `math`, `sys`, `time`, `_random`,
   `_os`, `_io` and `_regex` are wired by hand today: names are registered
   as strings and dispatched through `if` chains. They move to this
   interface later (section 10).
2. **The C modules of the standard library.** There are about 65 of them
   (stdlib-plan.md). Each one becomes a Loup extension module, as each is a
   C extension module in CPython.
3. **Users,** who can write Python-callable modules in Loup, as CPython
   users write C extensions.

## 2. What Python code sees

- An extension module is a `module` object, with `__name__`, `__doc__`, its
  functions, its constants and its types. It is found before the script's
  directory and `sys.path` are searched, as CPython finds built-in modules.
- Its functions are builtin functions. They take positional and keyword
  arguments and raise CPython's errors for a bad call, worded as for a
  function defined in Python: a missing argument, too many arguments, an
  unexpected keyword, a positional-only argument passed by keyword, or the
  wrong type. They have CPython's `__name__`, `__qualname__` (`name`, or
  `Type.name` for a method), `__module__` (`None` for a method),
  `__self__` (the module, for a module function), `__doc__` and
  `__text_signature__`. A method called on its class with no instance
  raises `unbound method Type.name() needs an argument`.
- Its classes are Python classes:
  - calling one runs the Loup constructor;
  - writable attributes are properties with a setter, and read-only ones
    raise `AttributeError: property 'steps' of 'Counter' object has no
    setter`;
  - methods are methods, dunder methods included (`__repr__`);
  - `isinstance`, `type()`, `__module__`, `__doc__` and `id()` work.
- Errors raised in Loup arrive as Python exceptions (section 6).

## 3. Writing an extension

There are two layers. The generated layer is the natural one: plain typed
Loup that knows nothing about Python. The low-level layer is what the
generated code calls, and it is also available directly for modules that
need full control. Most of the standard library's C modules need it,
because they accept Python objects of any type.

### 3.1 Generated bindings

Write ordinary typed Loup. `src/ext/loupext_api.loup` is the example:

```loup
@mode(host.native)

## Area of a w-by-h rectangle.
pub func area(w: float, h: float): float {
    return w * h;
}

## A 2-D vector.
pub class Vec {
    pub var x: float = 0.0;
    pub var y: float = 0.0;
    pub let dims: int = 2;

    new(x: float, y: float) {
        this.x = x;
        this.y = y;
    }

    pub func scaled(k: float): Vec {
        return Vec(this.x * k, this.y * k);
    }

    pub modifier func shift(dx: float, dy: float = 0.0): void {
        this.x = this.x + dx;
        this.y = this.y + dy;
    }
}
```

List it in `src/ext/extensions.txt` with the `bindings` flag
(`_loupext_api ext.loupext_api bindings`), then run
`python3 tools/gen_extensions.py`. It calls `tools/gen_loup_bindings.py`,
which writes the glue module `src/ext/glue_loupext_api.loup`:
- `register` defines one closure per public function, constructor, method
  and field;
- each closure converts the arguments to the declared Loup types (raising
  `TypeError` when that fails), calls the Loup code, and converts the
  result back to a Python value;
- a holder class per bound class (`ExtHolderVec : ExtObject`) carries the
  Loup object behind each Python instance, so the bound class needs no
  marker (section 5).

How the generator reads the module:
- **Declarations and signatures** come from `loup doc <module> --format
  json`.
- **The rest comes from the source**: parameter defaults, constructors,
  whether a field is `var` (writable) or `let` (read-only), and doc
  comments. loup-doc 1.35.0 leaves out defaults and constructors, and it
  attaches the module's doc comment to the first function.
- **Names** are used as they are, so Python sees `firstOr`, not `first_or`.
- **Doc comments** (`##`) become the module's and each class's `__doc__`.
- **Errors.** A declaration whose types the generator cannot map is an
  error naming the declaration, so a module is never bound in part. So is
  a parameter with a verb such as `edits`, or a default that is not a
  literal.

### 3.2 The low-level registration interface

An extension module exports `register(m: ExtModule)`. Inside it, the module
defines its functions, constants and types with closures. Each
implementation receives an `ExtCall`, already bound against the parameter
spec. `src/ext/loupext_demo.loup` is the example, and every item of the
interface is in `src/extapi.loup`.

```loup
@mode(host.native)

from extapi import (ExtModule, ExtCall);
from values import (Value, ExtObject);

pub class Counter : ExtObject {
    pub var value: int = 0;
    new(start: int) {
        this.value = start;
    }
}

pub safe func register(m: ExtModule): void {
    let mm = m;
    mm.setDoc("Test extension module written in Loup.");
    mm.constant("ANSWER", Value.VInt(i_ = 42));
    mm.function("scale", ["x", "factor=2.0"], func(c: ExtCall): Value {
        return Value.VFloat(f_ = c.floatArg(0) * c.floatArg(1));
    });
    let ct = mm.newType("Counter", ["start=0"], func(c: ExtCall): ExtObject {
        return Counter(c.intArg(0));
    });
    let t = ct;
    t.attribute("value", func(c: ExtCall): Value {
        let k = c.obj() as Counter;
        return Value.VInt(i_ = k.value);
    }, func(c: ExtCall): Value {
        let k = c.obj() as Counter;
        k.value = c.intArg(0);
        return Value.VNone;
    });
}
```

**Registering:**
- `ExtModule`:
  - `setDoc(text)`;
  - `constant(name, value)`;
  - `instance(name, typeName, obj)`, a module attribute holding an
    instance of the module's type `typeName` around the Loup object `obj`
    (as `unicodedata.ucd_3_2_0`);
  - `function(name, spec, impl)`, which returns the `ExtFunc` (for
    `setDoc(text)` and `setTextSignature(sig)`);
  - `newType(name, spec, ctor)`, which returns the `ExtType`;
  - `exception(name, base, doc)`, a new exception class `module.name`
    deriving from the builtin exception `base` (as `binascii.Error` from
    `ValueError`), and `exc(name)`, which gives that class once the module
    is built.
- `ExtType`:
  - `setDoc(text)`;
  - `setHidden()`: the type is no module attribute, and Python code
    reaches it only through its instances (as CPython's
    `unicodedata.Segment`);
  - `method(name, spec, impl)`, which returns the `ExtFunc`;
  - `attribute(name, get, set)` for a read-write attribute, where the
    setter receives the value as argument 0;
  - `readonly(name, get)`.
- A constructor returns the Loup object as an `ExtObject`. Its class
  implements that marker interface from values.loup.

**Parameter specs** use CPython's notation:
- `"name"` is a required parameter;
- `"name=default"` takes a Python literal default: `None`, `True`,
  `False`, an int, a float, or a string in single or double quotes;
- `"/"` ends the positional-only parameters;
- `"*"` starts the keyword-only ones;
- `"*args"` and `"**kwargs"` collect the rest, available as
  `c.extraLen()` and `c.extraAt(i)`, `c.extraArgs()` (a tuple) and
  `c.extraKwargs()` (a dict);
  `c.kwCount` is the number of keyword arguments passed. A function that
  checks its arguments itself, with C-style messages ("takes no keyword
  arguments", "expected at most 2 arguments, got 3"), takes
  `["*args", "**kwargs"]`.

**`ExtCall`:**
- **Arguments:**
  - `arg(k)` gives the Python value unconverted;
  - `intArg`, `floatArg`, `strArg` and `boolArg` convert;
  - `intsArg`, `floatsArg`, `strsArg`, `boolsArg` and `listArg` take any
    iterable;
  - `isNone(k)`, and `has(k)` (passed by the caller, as opposed to
    defaulted).
- **Conversions of any value:** `toInt`, `toFloat`, `toStr`.
- **Objects:**
  - `obj()` gives the Loup object of the instance a method runs on;
  - `objArg(k, "module.Type")` gives the Loup object of an
    extension-type argument;
  - `wrap("module.Type", o)` gives a new Python instance holding `o`.
- **Results:** `intList`, `floatList`, `strList`, `boolList`.
- **Errors:** `raiseExc(cls, msg)` raises an instance of a class from
  `ExtModule.exc`.
- **The interpreter:** `c.rt` gives `PyRuntime`: `callValue` (callbacks
  into Python), `raiseErr`, `typeError`, `mkList`, `mkTuple`, `toList`,
  `truthy` and the rest.

## 4. Type mapping

| Loup type | A Python argument may be | A Loup result becomes |
|---|---|---|
| `int` | `int`, `bool`, an int subclass, or an object with `__index__` (`OverflowError` past 64 bits) | `int` |
| `float` | `float`, `int`, `bool`, or an object with `__float__` or `__index__` | `float` |
| `string` | `str` or a str subclass | `str` |
| `bool` | anything, by truth value (as CPython's `p` converter) | `bool` |
| `Option[T]` (T a scalar above) | `None` or a `T` | `None` or the `T` |
| `list[T]` (T a scalar above) | any iterable of `T` (copied) | a new `list` |
| `Value` | anything, unconverted | itself |
| a `pub class` of the module | an instance of its Python type | an instance of its Python type |

The messages are CPython's:
- `'str' object cannot be interpreted as an integer`;
- `must be real number, not str`;
- `f() argument 'name' must be str, not int`, or `argument 1` for a
  positional-only parameter.

Copies are what Loup's value semantics require anyway, since Loup lists
are values. A Loup function that must change a Python list in place takes
`Value` and uses the interpreter's list operations. `dict` parameters,
tuples, callbacks typed `fn(...)` and `bytes` are not in the generated
layer yet; the low-level layer handles them through `Value`.

## 5. Objects and identity

- **Storage.** The Loup object behind an extension type's instance lives in
  `PyInstance.ext`, an `Option[ExtBox]` whose box holds an `ExtObject`.
  - `Option[Any]` would be simpler, but every `Any` makes `loup run` print a
    warning (loup-notes #22).
  - An `Option` of an interface type leaks natively (#21).
- **Classes the binding layer wraps.** Generated bindings define a holder
  class per bound class, so plain Loup classes need no change. A
  low-level extension's own classes implement `ExtObject` directly.
- **Identity.**
  - An instance created from Python keeps its Loup object for its whole
    life.
  - A Loup object returned by a function or method (`v.scaled(2)`,
    `make_counter()`) gets a new Python instance each time it crosses.
    `v.scaled(2) is v.scaled(2)` is false, as in Python, but returning the
    same Loup object twice also gives two different Python objects. Open
    question 1 (section 11) covers keeping one wrapper per object.
- **Lifetimes.** Loup objects are reference counted. A Python instance
  keeps its Loup object alive, and a Loup object that stores Python values
  keeps them alive. Cycles that run through both sides are never freed,
  as Loup's specification says for ARC/GC cycles (§3-2.5).

## 6. Exceptions

- **Python exceptions.** Those raised with `c.rt.raiseErr(...)` and those
  coming back from a Python callback pass through Loup frames unchanged.
- **Loup exceptions** escaping an extension function become Python
  exceptions:

| Loup exception | Python exception |
|---|---|
| `IndexError` | `IndexError` |
| `KeyError` | `KeyError` |
| `ValueError` | `ValueError` |
| `TypeError` | `TypeError` |
| `NumericOverflowError` | `OverflowError` |
| `StackOverflowError` | `RecursionError` |
| `IoError` | `OSError` |
| `AssertionError` | `AssertionError` |
| `TimeoutError` | `TimeoutError` |
| `RuntimeError` | `RuntimeError` |
| anything else | `SystemError("Loup exception: <message>")` |

## 7. Threads

Python threads run under a global interpreter lock, as in CPython's
default build (usersguide/architecture.md, Threads). An extension function
is called with the GIL held, so it may call into the interpreter at any
time, and no other thread runs Python code until it returns or calls back
into Python code (which may let the GIL go at a check point). There is no
API yet for an extension to release the GIL around a blocking call: one
that blocks keeps every other thread waiting.

## 8. Building and loading

- **The list.** `src/ext/extensions.txt` lists the extension modules built
  into the binary. Each line is `<Python name> <Loup module> [bindings]`.
- **Generation.**
  - `python3 tools/gen_extensions.py` writes `src/ext/registry.loup`, with
    `extensionNames()` and `registerExtension(name, m)`, and the glue for
    `bindings` modules.
  - Run it after editing the list, or the public API of a `bindings`
    module, as `tools/embed_pylib.py` is run after editing `lib/`.
- **Lookup.** `Builtins.nativeModule` asks the registry first. On first
  import it calls `register`, then builds the module (`extModule`) and its
  classes (`extClass`).
- **Calls.** An extension function is a builtin whose owner kind is
  `OK_EXT`. `callExt` looks it up by qualified name in `extFuncs`, binds
  the call (`ExtCall.bind`), runs the closure and maps Loup exceptions.
- **User extensions** can live outside the repository:
  1. Put the module's directory on `LOUPPATH`.
  2. Add a line to `extensions.txt`.
  3. Run the generator and `tools/build_native.sh` with the same
     `LOUPPATH`.

  Loup finds imports on `LOUPPATH` both when building and under `loup run`.
- **Loaded at run time (later).** Two Loup features would let `import` load
  an extension without rebuilding loup-python. Neither works in Loup 1.35.0:
  - **`runtime.compile`.** Loup's runtime volume (§2-5.1) specifies it, but
    in 1.35.0 it is "type 'Runtime' has no method 'compile'". With it,
    `import geometry` could compile `geometry.loup` from `sys.path` on
    import. That is the direct analogue of a Loup script importing a
    compiled module.
  - **Hosted shared libraries.** `loup build --lib shared` would allow
    `geometry.so` files like CPython's extension modules. The self-hosted
    toolchain refuses it: "a hosted library build on the toolchain is not
    built yet".

  All three ways use the same `register` entry point, so an extension's
  source never changes with how it is loaded.

## 9. Tests

Two golden tests check extension modules against CPython. Each extension
has a pure-Python twin in `tests/cases/support/`. CPython imports the twin;
loup-python finds the Loup extension first, because extension modules are
searched before the script's directory. The expected output is therefore
CPython's, error messages included.

| Case | Extension | Checks |
|---|---|---|
| `loup_extensions` | `_loupext_demo`, low-level (`src/ext/loupext_demo.loup`) | Binding rules, every conversion, `*args` and `**kwargs`, defaults versus passed values, callbacks, exceptions both ways, an extension type with attributes, a read-only attribute, methods, `__repr__`, `wrap` and `objArg` |
| `loup_ext_bindings` | `_loupext_api`, generated (`src/ext/loupext_api.loup`) | Functions, defaults, `Option` and `list` parameters and results, a bound class with `var` and `let` fields, methods taking and returning the class, a `modifier` method |

`unicodedata` (`src/ext/unicodedata.loup`, low-level) is an extension module
too, checked against CPython itself by the `unicodedata_module` case, and so
is `_json` (`src/ext/json.loup`, low-level, by the `json_module` and
`json_deep` cases). An extension type whose module attribute differs from
its `__name__` sets it with `ExtType.setAttrName` (`_json.make_scanner` is
the type `_json.Scanner`).

## 10. Not done yet

- **Moving the existing native modules** (`math`, `sys`, `time`, `_os`,
  `_io`, `_regex`) onto this interface (`_random` has moved: it is
  src/ext/randommod.loup).
- **`__doc__` of extension functions.** It is recorded (`ExtFunc.doc`) but
  not exposed.
- **More in the generated layer:** `dict`, tuple, callback and `bytes`
  types, and an option to rename camelCase to snake_case.
- **One Python object per Loup object** (section 5).
- **Subclassing extension types in Python.** Python subclasses work, but
  only as far as an instance's `__init__` reaches the extension
  constructor.

## 11. Open questions

1. **Identity.** Keeping one Python wrapper per Loup object needs either an
   identity key for Loup class instances, or a back reference from the
   Loup object to its wrapper. A back reference needs a weak field to avoid
   a cycle.
2. **`bytes`.** The Loup representation of Python `bytes` is decided with
   the `bytes` type itself (plan milestone 1).
3. **Async.** Mapping Loup `async func` to Python coroutines needs
   `async`/`await` (plan milestone 1) and an event-loop design.
