"""
    Generates src/typedicts.loup: the names in each builtin type's __dict__
    in CPython 3.15, which loup-python's type.__dict__ and dir() show for
    its builtin classes (Runtime.classDictSnapshot, Builtins.dirOf).

    CPython's ABCs look methods up in these dicts (_collections_abc's
    _check_methods: list.__dict__['__hash__'] is None, so a list is not
    Hashable), and so do enum, inspect and pydoc. The names come from the
    running CPython, so the table matches it exactly.

    Usage: python3.15 tools/gen_typedicts.py   (or: uv run --python 3.15 ...)
"""

import builtins
import os
import sys
import types


HEADER = """@mode(host.native)

## The names in the __dict__ of each builtin type of CPython 3.15, the
## ones whose value is None (__hash__ of the unhashable types), and the
## getset and member descriptors (int.real, slice.start), and which types'
## instances have a __dict__ or take weak references. Generated
## by tools/gen_typedicts.py from CPython {version}; do not edit by hand.
##
## TYPE_DICT_NAMES is "key:name,name,...;" per type. The key is the name
## loup-python's Runtime.typeDictKey gives the class: its kind's name
## (src/runtime.loup kindName) or, for an exception, an await step or a
## class without one, the class's own name.
"""


def coroutine_wrapper_type() -> type:
    """
        The type of a coroutine's __await__() (loup-python's await_step).

        :returns: The type.
    """
    async def coro() -> None:
        return None

    c = coro()
    wrapper = c.__await__()
    result = type(wrapper)
    c.close()
    return result


def await_step_types() -> dict:
    """
        The awaitable helper types (loup-python's await steps), by name:
        coroutine_wrapper, async_generator_asend, async_generator_athrow and
        anext_awaitable.

        :returns: name -> type.
    """
    async def agen() -> object:
        yield None

    a = agen()
    asend = a.asend(None)
    athrow = a.athrow(ValueError)
    awaitable = anext(a, None)
    result = {"coroutine_wrapper": coroutine_wrapper_type(), "async_generator_asend": type(asend),
              "async_generator_athrow": type(athrow), "anext_awaitable": type(awaitable)}
    for step in [asend, athrow, awaitable]:
        step.close()
    return result


def generator_types() -> tuple:
    """
        The generator, coroutine and async generator types.

        :returns: The three types.
    """
    def gen() -> object:
        yield None

    async def coro() -> None:
        return None

    async def agen() -> object:
        yield None

    c = coro()
    result = (type(gen()), type(c), type(agen()))
    c.close()
    return result


def builtin_types() -> dict:
    """
        Each builtin type loup-python has, by the key loup-python looks it
        up with.

        :returns: key -> type.
    """
    gen_type, coro_type, agen_type = generator_types()
    by_key = {
        # Kinds (src/runtime.loup kindName).
        "int": int, "float": float, "str": str, "bool": bool, "list": list, "tuple": tuple, "dict": dict,
        "set": set, "frozenset": frozenset, "range": range, "iterator": type(iter([])), "generator": gen_type,
        "coroutine": coro_type, "async_generator": agen_type,
        "complex": complex, "bytes": bytes, "bytearray": bytearray, "frozendict": getattr(builtins, "frozendict", dict),
        "memoryview": memoryview, "slice": slice, "type": type, "NoneType": type(None),
        # Classes looked up by their own name.
        "dict_keys": type({}.keys()), "dict_values": type({}.values()), "dict_items": type({}.items()),
        "builtin_function_or_method": types.BuiltinFunctionType, "function": types.FunctionType,
        "method": types.MethodType, "property": property, "staticmethod": staticmethod,
        "classmethod": classmethod, "mappingproxy": types.MappingProxyType, "super": super,
        "enumerate": enumerate, "zip": zip, "map": map, "filter": filter, "reversed": reversed,
        "module": types.ModuleType, "code": types.CodeType, "cell": types.CellType,
        "NotImplementedType": type(NotImplemented), "ellipsis": type(...), "object": object,
    }
    by_key.update(await_step_types())
    for name in dir(builtins):
        value = getattr(builtins, name)
        if isinstance(value, type) and issubclass(value, BaseException):
            by_key[value.__name__] = value
    return by_key


def main() -> int:
    """
        Writes src/typedicts.loup.

        :returns: The exit status.
    """
    if sys.version_info[:2] != (3, 15):
        print("gen_typedicts: run with CPython 3.15", file=sys.stderr)
        return 1
    entries = []
    none_names = []
    descr_names = []
    layouts = []
    for key, tp in sorted(builtin_types().items()):
        if tp.__dictoffset__ != 0 or tp.__weakrefoffset__ != 0:
            flags = ("d" if tp.__dictoffset__ != 0 else "") + ("w" if tp.__weakrefoffset__ != 0 else "")
            layouts.append(f"{key}:{flags}")
        names = sorted(tp.__dict__)
        for n in names:
            value = tp.__dict__[n]
            if value is None:
                none_names.append(f"{key}.{n}")
            elif isinstance(value, types.MemberDescriptorType):
                descr_names.append(f"{key}.{n}:m")
            elif isinstance(value, types.GetSetDescriptorType):
                descr_names.append(f"{key}.{n}:g")
        entries.append(key + ":" + ",".join(names) + ";")
    version = sys.version.split()[0]
    lines = [HEADER.format(version=version)]
    lines.append("pub const TYPE_DICT_NAMES: string = \"" + "".join(entries) + "\";")
    lines.append("")
    lines.append("## \"key.name\" for each entry whose value is None, space-separated.")
    lines.append("pub const TYPE_DICT_NONE: string = \"" + " ".join(none_names) + "\";")
    lines.append("")
    lines.append("## \"key.name:m\" (member) or \"key.name:g\" (getset) for each entry that is")
    lines.append("## a data descriptor, space-separated.")
    lines.append("pub const TYPE_DICT_DESCR: string = \"" + " ".join(descr_names) + "\";")
    lines.append("")
    lines.append("## \"key:dw\" for the types whose instances have a __dict__ (d) or accept")
    lines.append("## weak references (w), space-separated; the others have neither.")
    lines.append("pub const TYPE_LAYOUT: string = \"" + " ".join(layouts) + "\";")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "src", "typedicts.loup")
    with open(path, "w") as out:
        out.write("\n".join(lines) + "\n")
    print(f"wrote {path}: {len(entries)} types")
    return 0


if __name__ == "__main__":
    sys.exit(main())
