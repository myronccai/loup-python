# lanes: native
# Synchronization between threads: Lock, RLock, Condition, Semaphore,
# Event, Barrier, a producer/consumer over queue.Queue, many threads
# contending a lock (an exact count), lock timeouts, and the GIL released
# while threads sleep or wait.
import queue
import threading
import time

# Many threads contending one lock: the count is exact.
counter = 0
counter_lock = threading.Lock()


def bump(n):
    global counter
    for _ in range(n):
        with counter_lock:
            counter += 1


ts = [threading.Thread(target=bump, args=(5000,)) for _ in range(8)]
for t in ts:
    t.start()
for t in ts:
    t.join()
print("counter", counter)

# Without a lock, read-modify-write on a shared list still loses nothing
# here: each append is atomic under the GIL.
shared = []


def appender(k):
    for i in range(1000):
        shared.append((k, i))


ts = [threading.Thread(target=appender, args=(k,)) for k in range(4)]
for t in ts:
    t.start()
for t in ts:
    t.join()
print("appends", len(shared), len(set(shared)))

# RLock: reentrant for its owner, exclusive between threads.
rlock = threading.RLock()
order = []


def nested(name):
    with rlock:
        with rlock:
            order.append(name + " in")
            time.sleep(0.01)
            order.append(name + " out")


ts = [threading.Thread(target=nested, args=(f"t{i}",)) for i in range(3)]
for t in ts:
    t.start()
for t in ts:
    t.join()
pairs = [(order[i].split()[0], order[i + 1].split()[0]) for i in range(0, len(order), 2)]
print("rlock never interleaves", all(a == b for a, b in pairs), len(order))
try:
    rlock.release()
except RuntimeError as e:
    print("rlock release:", e)

# Releasing a lock another thread holds is allowed for Lock.
handoff = threading.Lock()
handoff.acquire()
releaser = threading.Thread(target=handoff.release)
releaser.start()
releaser.join()
print("released by another thread", handoff.locked())

# Lock timeouts.
held = threading.Lock()
held.acquire()
start = time.monotonic()
got = held.acquire(timeout=0.1)
waited = time.monotonic() - start
print("timed acquire", got, 0.08 < waited < 0.5)
print("non-blocking acquire", held.acquire(False))
threading.Timer(0.05, held.release).start()
print("acquire released later", held.acquire(timeout=5))

# Condition: wait for a predicate, notify one, notify all.
cond = threading.Condition()
ready = []


def waiter(i):
    with cond:
        cond.wait_for(lambda: len(ready) > 0)
        ready.append(i)


ws = [threading.Thread(target=waiter, args=(i,)) for i in range(4)]
for w in ws:
    w.start()
time.sleep(0.05)
with cond:
    ready.append("go")
    cond.notify_all()
for w in ws:
    w.join()
print("condition", ready[0], sorted(ready[1:]))
with cond:
    print("condition wait timeout", cond.wait(0.02))

# Semaphore: at most two at a time.
sem = threading.Semaphore(2)
active = 0
peak = 0
peak_lock = threading.Lock()


def limited():
    global active, peak
    with sem:
        with peak_lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.02)
        with peak_lock:
            active -= 1


ts = [threading.Thread(target=limited) for _ in range(6)]
for t in ts:
    t.start()
for t in ts:
    t.join()
print("semaphore peak", peak)
bounded = threading.BoundedSemaphore(1)
try:
    bounded.release()
except ValueError as e:
    print("bounded:", e)

# Event.
event = threading.Event()
print("event wait timeout", event.wait(0.02), event.is_set())
setter = threading.Timer(0.02, event.set)
setter.start()
print("event set by another thread", event.wait(5))
setter.join()

# Barrier: every party gets a distinct index; the action runs once.
actions = []
barrier = threading.Barrier(3, action=lambda: actions.append("action"))
indexes = []


def party():
    indexes.append(barrier.wait())


ts = [threading.Thread(target=party) for _ in range(3)]
for t in ts:
    t.start()
for t in ts:
    t.join()
print("barrier", sorted(indexes), actions)
broken = threading.Barrier(2)
try:
    broken.wait(0.02)
except threading.BrokenBarrierError:
    print("barrier timed out, broken:", broken.broken)

# Producer/consumer with a bounded queue and task_done/join.
jobs = queue.Queue(maxsize=3)
results = queue.Queue()


def consumer():
    while True:
        item = jobs.get()
        if item is None:
            jobs.task_done()
            break
        results.put(item * 10)
        jobs.task_done()


consumers = [threading.Thread(target=consumer) for _ in range(2)]
for c in consumers:
    c.start()
for i in range(20):
    jobs.put(i)
jobs.put(None)
jobs.put(None)
jobs.join()
for c in consumers:
    c.join()
collected = []
while not results.empty():
    collected.append(results.get())
print("consumed", len(collected), sum(collected))
try:
    queue.Queue().get(timeout=0.02)
except queue.Empty:
    print("queue get timed out")

# Sleeping and waiting threads release the GIL: two threads sleeping 0.2 s
# finish in about 0.2 s, and so do two waiting on a lock with a timeout.
start = time.monotonic()
sleepers = [threading.Thread(target=time.sleep, args=(0.2,)) for _ in range(2)]
for s in sleepers:
    s.start()
for s in sleepers:
    s.join()
print("sleeps overlap", time.monotonic() - start < 0.35)
blocked = threading.Lock()
blocked.acquire()
start = time.monotonic()
waiters = [threading.Thread(target=blocked.acquire, kwargs={"timeout": 0.2}) for _ in range(2)]
for w in waiters:
    w.start()
for w in waiters:
    w.join()
print("lock waits overlap", time.monotonic() - start < 0.35)

# A busy thread does not starve the others: the GIL changes hands.
stop = threading.Event()
spins = [0]


def spin():
    while not stop.is_set():
        spins[0] += 1


spinner = threading.Thread(target=spin)
spinner.start()
start = time.monotonic()
time.sleep(0.05)
stop.set()
spinner.join()
print("busy thread shares the GIL", spins[0] > 0, time.monotonic() - start < 1.0)
