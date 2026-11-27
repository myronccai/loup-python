def make_counter():
    count = 0

    def increment(step=1):
        nonlocal count
        count += step
        return count

    return increment


c1 = make_counter()
c2 = make_counter()
print(c1(), c1(), c1(5), c2())

total = 0


def add_global(n):
    global total
    total += n
    return total


add_global(5)
add_global(10)
print(total)


def make_multipliers():
    return [lambda x, i=i: x * i for i in range(4)]


print([m(10) for m in make_multipliers()])
late = [lambda: i for i in range(3)]
print([f() for f in late])


def decorator(func):
    def wrapper(*args, **kwargs):
        print(f"calling {func.__name__} with {args} {kwargs}")
        result = func(*args, **kwargs)
        print(f"{func.__name__} returned {result}")
        return result

    return wrapper


@decorator
def add(a, b=0):
    return a + b


add(1, b=2)


def repeat(times):
    def deco(func):
        def wrapper(*args):
            return [func(*args) for _ in range(times)]

        return wrapper

    return deco


@repeat(3)
def greet(name):
    return f"hi {name}"


print(greet("bob"))


def memoize(func):
    cache = {}

    def wrapper(n):
        if n not in cache:
            cache[n] = func(n)
        return cache[n]

    return wrapper


@memoize
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


print(fib(80))


def outer():
    x = "outer"

    def middle():
        def inner():
            return x

        return inner()

    return middle()


print(outer())


def defaults(a, b=[]):
    b.append(a)
    return b


print(defaults(1), defaults(2))


def varargs(*args, **kwargs):
    return args, sorted(kwargs.items())


print(varargs(), varargs(1, 2, x=3, y=4), varargs(*[1, 2], **{"k": "v"}))


def keyword_only(a, *, b=2, c):
    return (a, b, c)


print(keyword_only(1, c=3), keyword_only(a=0, b=1, c=2))


def positional(a, b, /, c):
    return a + b + c


print(positional(1, 2, c=3))

square = lambda x: x * x
compose = lambda f, g: lambda x: f(g(x))
print(square(5), compose(square, lambda x: x + 1)(3), (lambda: "no args")())
if (n := len("walrus")) > 3:
    print("walrus", n)
data = [1, 2, 3, 4]
print([y for x in data if (y := x * 2) > 4], y)


class Scope:
    x = 10
    y = [x * i for i in range(3)] if False else None

    def method(self):
        return x_global


x_global = "global seen"
print(Scope().method())


def gen_closure():
    items = []
    for i in range(3):
        def f(i=i):
            return i * 10
        items.append(f)
    return [f() for f in items]


print(gen_closure())


def counter_gen():
    n = 0

    def bump():
        nonlocal n
        n += 1

    for _ in range(3):
        bump()
        yield n


print(list(counter_gen()))
print(add.__name__, fib.__name__, keyword_only.__defaults__ if False else "ok")
