# eval() and exec(): string literals in eval mode are not docstrings, leading
# blanks of eval's source, bytes source, eval/exec/globals called as values,
# IndentationError from compile().
print(repr(eval('" "')))
print(repr(eval("' a '")))
print(repr(eval('"  x"')))
print(repr(eval(' 1 ')))
print(repr(eval('"\\t"')))
print(repr(eval(" ' ' ")))
print(repr(eval(compile('" "', "<s>", "eval"))))
print(repr(eval('""" """')))
print(repr(eval("b' '")))
print(repr(eval("f' '")))
print(repr(eval("\t' '\n")))
import builtins
x = 5
g = builtins.eval
print(g("x"), list(map(eval, ["1+1", "x*2"])))
builtins.exec("w = 7")
print(w)
print(builtins.globals()["x"])
def f():
    return eval("x + 1")
print(f())
h = exec
h("v = 3", None)
print(v)
print(repr(eval(' \t1')), repr(eval(b'  2')))
try:
    eval("\n 1")
except SyntaxError as e:
    print("SE", type(e).__name__, e)
try:
    compile(" 1", "s", "eval")
except SyntaxError as e:
    print("SE", type(e).__name__, e.msg)
print(repr(eval(compile('" a "', "s", "eval"))))
exec('"  a  "')
def d():
    "  doc  "
print(repr(d.__doc__))
for f in (eval, exec):
    try: f(5)
    except TypeError as e: print(e)
