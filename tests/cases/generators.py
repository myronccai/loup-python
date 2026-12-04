def counter(n):
    i = 0
    while i < n:
        received = yield i
        if received is not None:
            i = received
        else:
            i += 1
    return "finished"


g = counter(10)
print(next(g), next(g), g.send(7), next(g), next(g))
try:
    next(g)
except StopIteration as e:
    print("stop", e.value)


def inner():
    x = yield 1
    print("inner got", x)
    yield 2
    return "inner-result"


def outer():
    r = yield from inner()
    print("delegated result", r)
    yield from [10, 20]
    yield from range(3)


o = outer()
print(next(o))
print(o.send("hello"))
print(list(o))


def with_finally():
    try:
        yield "a"
        yield "b"
    finally:
        print("cleanup")


print(list(with_finally()))


def catcher():
    while True:
        try:
            yield "waiting"
        except ValueError as e:
            print("caught inside", e)
            yield "recovered"
            return


c = catcher()
print(next(c))
print(c.throw(ValueError("boom")))
print(next(c, "done"))


def fib():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


f = fib()
print([next(f) for _ in range(15)])

squares = (x * x for x in range(10) if x % 3 == 0)
print(type(squares).__name__, list(squares), list(squares))
print(sum(x for x in range(1000)), max(len(w) for w in "the quick brown fox".split()))
nested = ((i, j) for i in range(3) for j in range(i))
print(list(nested))


def raises_mid():
    yield 1
    raise KeyError("mid")


try:
    for v in raises_mid():
        print("got", v)
except KeyError as e:
    print("outer caught", repr(e))


def early_return(n):
    for i in range(n):
        if i == 3:
            return
        yield i


print(list(early_return(10)))


def nested_loops():
    for i in range(3):
        for j in range(3):
            if j == 2:
                break
            if i == 1:
                continue
            yield (i, j)


print(list(nested_loops()))
gen = counter(3)
print(list(zip(gen, "abc")))
print(dict(enumerate(x for x in "xyz")))

# dir() lists the data attributes of generators, coroutines and async
# generators.
async def dir_coro():
    pass


async def dir_agen():
    yield 1


dc = dir_coro()
for obj in [(i for i in range(2)), dc, dir_agen()]:
    print(sorted(a for a in dir(obj) if not a.startswith("__")), "__qualname__" in dir(obj))
dc.close()
