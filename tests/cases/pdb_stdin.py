# pdb driven through stdin: where, step, next, list, up/down, return, p/pp,
# breakpoints, continue and display, with Pdb(stdin=..., stdout=...).
import io
import os
import pdb
import re


def helper(n):
    total = 0
    for i in range(n):
        total += i
    return total


def main():
    x = 3
    y = helper(x)
    z = [x, y]
    print("result", z)
    return z


commands = """\
where
step
step
p x
next
next
step
list
up
p x
down
return
p total
break 20
continue
display x
pp z
continue
"""
out = io.StringIO()
debugger = pdb.Pdb(stdin=io.StringIO(commands), stdout=out, nosigint=True, readrc=False)
debugger.use_rawinput = False
debugger.runcall(main)
text = re.sub(r"0x[0-9a-f]+", "0xADDR", out.getvalue())
text = re.sub(r"\S*bdb\.py\(\d+\)", "bdb.py(N)", text)
text = text.replace(__file__, "FILE")
print(text)

# bdb's breakpoints table
import bdb
print([(os.path.basename(f), n) for f, n in sorted(bdb.Breakpoint.bplist.keys())])
