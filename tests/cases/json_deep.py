# lanes: native
# _json on deeply nested documents and objects: RecursionError, never a
# crash. (CPython's message gives the stack it used, so only the type is
# printed.)
import json


def attempt(label, fn):
    try:
        result = fn()
        print(label, "ok", len(result) if isinstance(result, str) else type(result).__name__)
    except RecursionError:
        print(label, "RecursionError")


deep = 100000
attempt("array", lambda: json.loads("[" * deep + "]" * deep))
attempt("object", lambda: json.loads('{"a":' * deep + "1" + "}" * deep))
attempt("unclosed", lambda: json.loads("[" * deep))
nested_list = []
for _ in range(deep):
    nested_list = [nested_list]
attempt("dumps list", lambda: json.dumps(nested_list))
attempt("dumps list indent", lambda: json.dumps(nested_list, indent=1))
nested_dict = {}
for _ in range(deep):
    nested_dict = {"k": nested_dict}
attempt("dumps dict", lambda: json.dumps(nested_dict))
attempt("dumps dict sorted", lambda: json.dumps(nested_dict, sort_keys=True))


class Node:
    pass


def expand(o):
    result = [Node()]
    return result


attempt("default", lambda: json.dumps(Node(), default=expand))
attempt("moderate", lambda: json.loads("[" * 900 + "]" * 900))
attempt("moderate dumps", lambda: json.dumps(json.loads('{"a":' * 900 + "[]" + "}" * 900)))
print(json.loads("[[[[1]]]]"), json.dumps([[[[1]]]]))
