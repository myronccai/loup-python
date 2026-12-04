# lanes: native
# Thread-local data, concurrent.futures.ThreadPoolExecutor, asyncio's
# to_thread and run_in_executor, context variables in threads, a generator
# running in one thread that another tries to resume, and imports from
# several threads at once, and the sys state each thread has.
import asyncio
import contextvars
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, wait

# threading.local: each thread sees its own attributes.
data = threading.local()
data.name = "main"
seen = {}


def use_local(i):
    print_missing = hasattr(data, "name")
    data.name = f"worker-{i}"
    time.sleep(0.01)
    seen[i] = (print_missing, data.name)


ts = [threading.Thread(target=use_local, args=(i,)) for i in range(4)]
for t in ts:
    t.start()
for t in ts:
    t.join()
print("local", sorted(seen.items()), data.name)

# Threads that switch often (a tiny switch interval), each setting,
# reading and deleting its own attribute of a shared local object; also
# CPython's pure-Python _threading_local.local.
import _threading_local

old_interval = sys.getswitchinterval()
sys.setswitchinterval(1e-6)
for local_class in (threading.local, _threading_local.local):
    shared = local_class()
    bad = []

    def churn(i):
        for n in range(1500):
            shared.v = (i, n)
            if shared.v != (i, n):
                bad.append(i)
            del shared.v

    ts = [threading.Thread(target=churn, args=(i,)) for i in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("churn", local_class.__module__, bad, hasattr(shared, "v"))
sys.setswitchinterval(old_interval)


# A subclass's __init__ runs again in each thread, with the same arguments.
class Config(threading.local):
    def __init__(self, level, *, tag="x"):
        self.level = level
        self.tag = tag
        self.thread = threading.current_thread().name


cfg = Config(3, tag="t")
cfg.level = 9
views = []


def read_cfg():
    views.append((cfg.level, cfg.tag, cfg.thread))


reader = threading.Thread(target=read_cfg, name="reader")
reader.start()
reader.join()
print("local subclass", views, (cfg.level, cfg.thread))
try:
    threading.local(1)
except TypeError as e:
    print("local args:", e)

# ThreadPoolExecutor: map keeps order; submit, as_completed, wait;
# exceptions come back through the future.
with ThreadPoolExecutor(max_workers=4) as pool:
    print("map", list(pool.map(lambda x: x * x, range(10))))
    futures = [pool.submit(pow, 2, n) for n in range(5)]
    print("as_completed", sorted(f.result() for f in as_completed(futures)))
    done, pending = wait([pool.submit(time.sleep, 0.01) for _ in range(3)])
    print("wait", len(done), len(pending))
    failing = pool.submit(int, "nope")
    try:
        failing.result()
    except ValueError as e:
        print("future raised:", e)
    print("names", sorted({f.result() for f in [pool.submit(lambda: threading.current_thread().name[:18]) for _ in range(4)]}))


def slow_square(x):
    time.sleep(0.05)
    return x * x


start = time.monotonic()
with ThreadPoolExecutor(max_workers=4) as pool:
    print("parallel sleeps", list(pool.map(slow_square, range(4))), time.monotonic() - start < 0.18)

# asyncio: to_thread and run_in_executor run blocking calls in threads.


def blocking(x):
    time.sleep(0.02)
    return x + 1, threading.current_thread() is threading.main_thread()


async def main():
    print("to_thread", await asyncio.to_thread(blocking, 1))
    loop = asyncio.get_running_loop()
    print("run_in_executor", await asyncio.gather(*[loop.run_in_executor(None, blocking, i) for i in range(3)]))
    with ThreadPoolExecutor(max_workers=2) as pool:
        print("own executor", await loop.run_in_executor(pool, blocking, 10))


asyncio.run(main())

# Context variables: a thread starts with an empty context; Thread(context=)
# and copy_context().run give it one.
var = contextvars.ContextVar("var", default="default")
var.set("main value")
got = []
t = threading.Thread(target=lambda: got.append(var.get()))
t.start()
t.join()
ctx = contextvars.copy_context()
t = threading.Thread(target=lambda: got.append(var.get()), context=ctx)
t.start()
t.join()


def setter():
    var.set("thread value")
    got.append(var.get())


t = threading.Thread(target=setter)
t.start()
t.join()
print("contextvars", got, var.get())


# A generator running in one thread cannot be resumed by another.
def slow_gen():
    yield 1
    time.sleep(0.1)
    yield 2


g = slow_gen()
next(g)
errors = []


def resume():
    try:
        errors.append(next(g))
    except ValueError as e:
        errors.append(str(e))


first = threading.Thread(target=resume)
first.start()
time.sleep(0.03)
resume()
first.join()
print("generator", errors)

# Several threads importing the same module at once all see it whole.
imported = []


def importer():
    import json.decoder
    imported.append(hasattr(json.decoder, "JSONDecoder"))


ts = [threading.Thread(target=importer) for _ in range(4)]
for t in ts:
    t.start()
for t in ts:
    t.join()
print("imports", imported)

# asyncio's debug mode sets the coroutine origin tracking depth, which is
# each thread's own; sys._current_frames() has the running thread's frame.
async def debug_main():
    here = sys.get_coroutine_origin_tracking_depth()
    there = await asyncio.to_thread(sys.get_coroutine_origin_tracking_depth)
    return (here, there)


print("tracking", asyncio.run(debug_main(), debug=True), sys.get_coroutine_origin_tracking_depth())
frames = sys._current_frames()
print("current frames", threading.get_ident() in frames, frames[threading.get_ident()].f_code.co_name)
