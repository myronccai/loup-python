# lanes: native
# Threads and the process: signal handlers run in the main thread only,
# signal.signal() from another thread fails, _thread.interrupt_main(),
# fork() from a thread (only that thread lives on in the child), thread
# names for the system, and exit: non-daemon threads are joined before the
# atexit functions run, daemon threads are abandoned.
import _thread
import atexit
import os
import signal
import sys
import threading
import time
import warnings

# A signal sent from a thread is handled by the main thread.
handled = []


def on_usr1(signum, frame):
    handled.append((signum == signal.SIGUSR1, threading.current_thread() is threading.main_thread()))


signal.signal(signal.SIGUSR1, on_usr1)
sender = threading.Thread(target=os.kill, args=(os.getpid(), signal.SIGUSR1))
sender.start()
sender.join()
time.sleep(0.05)
print("handled in main", handled)


def install():
    try:
        signal.signal(signal.SIGUSR2, on_usr1)
    except ValueError as e:
        print("signal() in a thread:", e)
    try:
        signal.set_wakeup_fd(-1)
    except ValueError as e:
        print("set_wakeup_fd() in a thread:", e)
    print("getsignal in a thread", signal.getsignal(signal.SIGUSR1) is on_usr1)


t = threading.Thread(target=install)
t.start()
t.join()


# interrupt_main from a thread interrupts the main thread's sleep (and join).
def interrupter():
    time.sleep(0.05)
    _thread.interrupt_main()


t = threading.Thread(target=interrupter)
t.start()
try:
    time.sleep(5)
    print("not interrupted")
except KeyboardInterrupt:
    print("KeyboardInterrupt in the main thread")
t.join()
signal.signal(signal.SIGTERM, signal.SIG_IGN)
_thread.interrupt_main(signal.SIGTERM)
print("interrupt_main with an ignored signal does nothing")
try:
    _thread.interrupt_main(0)
except ValueError as e:
    print("interrupt_main(0):", e)

# Thread names for the operating system.
named = []


def name_me():
    _thread.set_name("worker-é")
    named.append(_thread._get_name())
    _thread.set_name("x" * 100)
    named.append(len(_thread._get_name()))


t = threading.Thread(target=name_me)
t.start()
t.join()
print("names", named)

# fork() from a thread: the child has only that thread, now its main one.
sys.stdout.flush()
r, w = os.pipe()
sleeper = threading.Thread(target=time.sleep, args=(0.3,))
sleeper.start()


def forker():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pid = os.fork()
    if pid == 0:
        os.close(r)
        me = threading.current_thread()
        lock = threading.Lock()
        lock.acquire()
        report = (f"{threading.active_count()} {me.name} {me is threading.main_thread()} "
                  f"{sleeper.is_alive()} {lock.locked()}")
        os.write(w, report.encode())
        os._exit(0)
    os.close(w)
    os.waitpid(pid, 0)
    with os.fdopen(r) as f:
        print("child:", f.read())
    print("fork warned", [str(c.message).split(")")[1] for c in caught])


f = threading.Thread(target=forker, name="Forker")
f.start()
f.join()
sleeper.join()


# _thread.interrupt_main() reaches a main thread that is retrying at the
# recursion limit (gh-102056), in a process where nothing imported signal.
import subprocess

RETRY = """
import _thread, threading, time

def f():
    try:
        f()
    except RecursionError:
        f()

def interrupt():
    time.sleep(0.5)
    _thread.interrupt_main()

threading.Thread(target=interrupt).start()
try:
    f()
except KeyboardInterrupt:
    print("KeyboardInterrupt at the recursion limit")
"""
proc = subprocess.run([sys.executable, "-c", RETRY], capture_output=True, text=True, timeout=60)
print(proc.returncode, proc.stdout.strip())


# At exit: a non-daemon thread still running is joined first, then the
# atexit functions run; a daemon thread is abandoned.
def at_exit():
    print("atexit runs after the join")


atexit.register(at_exit)


def late():
    time.sleep(0.1)
    print("non-daemon thread finished")


def forever():
    while True:
        time.sleep(0.01)


threading.Thread(target=late).start()
threading.Thread(target=forever, daemon=True).start()
print("main done")
