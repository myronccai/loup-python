# lanes: native
# Signals from outside the process: handlers run at the interpreter's check
# points (in a loop, in time.sleep, in a blocking read), SIGINT from another
# process raises KeyboardInterrupt, an uncaught one ends the process as
# SIGINT does, alarm and setitimer, set_wakeup_fd, pthread_sigmask with
# sigpending and sigwait, siginterrupt, and the module's errors.
import os
import signal
import subprocess
import sys
import tempfile
import time


def attempt(label, fn):
    try:
        print(label, "->", repr(fn()))
    except Exception as e:
        print(label, "->", type(e).__name__, e)


got = []


def record(signum, frame):
    got.append(signal.Signals(signum).name)


# A signal sent to this process runs its handler before kill() returns.
signal.signal(signal.SIGUSR1, record)
os.kill(os.getpid(), signal.SIGUSR1)
print("kill:", got)
signal.raise_signal(signal.SIGUSR1)
print("raise_signal:", got)

# A timer's signal interrupts a busy loop.
got.clear()
signal.signal(signal.SIGALRM, record)
signal.setitimer(signal.ITIMER_REAL, 0.05)
start = time.monotonic()
spins = 0
while len(got) == 0 and time.monotonic() - start < 10:
    spins += 1
print("loop:", got, spins > 0)

# time.sleep goes on after a handler that returns (PEP 475) ...
got.clear()
signal.setitimer(signal.ITIMER_REAL, 0.05)
start = time.monotonic()
time.sleep(0.3)
print("sleep resumed:", got, time.monotonic() - start >= 0.29)


# ... and stops for one that raises.
class Timeout(Exception):
    pass


def give_up(signum, frame):
    raise Timeout(f"signal {signum}")


signal.signal(signal.SIGALRM, give_up)
signal.setitimer(signal.ITIMER_REAL, 0.05)
start = time.monotonic()
try:
    time.sleep(10)
except Timeout as e:
    print("sleep interrupted:", e, time.monotonic() - start < 5)

# A blocking read is interrupted the same way.
r, w = os.pipe()
signal.alarm(1)
try:
    os.read(r, 1)
except Timeout as e:
    print("read interrupted:", e)
os.close(r)
os.close(w)
print("alarm cleared:", signal.alarm(0))

# getitimer and setitimer report the old timer.
signal.signal(signal.SIGALRM, signal.SIG_IGN)
print("setitimer:", signal.setitimer(signal.ITIMER_REAL, 5, 1))
remaining, interval = signal.getitimer(signal.ITIMER_REAL)
print("getitimer:", 4 < remaining <= 5, interval)
print("cleared:", signal.setitimer(signal.ITIMER_REAL, 0)[1])

# SIGINT from another process raises KeyboardInterrupt here.
sender = ["sh", "-c", "sleep 0.2; kill -INT $PPID"]
proc = subprocess.Popen(sender)
try:
    while True:
        pass
except KeyboardInterrupt:
    print("KeyboardInterrupt in a loop")
proc.wait()
proc = subprocess.Popen(sender)
try:
    time.sleep(10)
except KeyboardInterrupt:
    print("KeyboardInterrupt in sleep")
proc.wait()


def run_python(code):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
    try:
        return subprocess.run([sys.executable, f.name], capture_output=True, text=True)
    finally:
        os.unlink(f.name)


# An uncaught KeyboardInterrupt ends the process as SIGINT does.
result = run_python("import os, signal\nos.kill(os.getpid(), signal.SIGINT)\n")
print("uncaught:", result.returncode, result.stderr.splitlines()[-1])
print("raised:", run_python("raise KeyboardInterrupt").returncode)
# A child that ignores SIGINT is not interrupted by it.
code = "import os, signal\nsignal.signal(2, signal.SIG_IGN)\nos.kill(os.getpid(), 2)\nprint('still here')\n"
print("ignored:", run_python(code).stdout.strip())
# A signal with the default action ends the process.
code = "import os, signal\nos.kill(os.getpid(), signal.SIGTERM)\nprint('not reached')\n"
print("SIGTERM:", run_python(code).returncode)

# The wakeup file descriptor gets a byte with each signal's number.
got.clear()
r, w = os.pipe()
os.set_blocking(w, False)
print("set_wakeup_fd:", signal.set_wakeup_fd(w))
os.kill(os.getpid(), signal.SIGUSR1)
print("wakeup bytes:", list(os.read(r, 10)), got)
print("reset:", signal.set_wakeup_fd(-1) == w)
try:
    signal.set_wakeup_fd(r)
except ValueError as e:
    print("blocking fd ->", str(e).replace(str(r), "<fd>"))
os.close(r)
os.close(w)

# Blocked signals wait in sigpending; sigwait takes one; unblocking runs
# the handler of one still pending.
got.clear()
signal.signal(signal.SIGUSR2, record)
old = signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGUSR2])
print("old mask:", sorted(old))
os.kill(os.getpid(), signal.SIGUSR2)
print("pending:", sorted(signal.sigpending()), got)
print("sigwait:", signal.Signals(signal.sigwait([signal.SIGUSR2])).name)
print("after sigwait:", sorted(signal.sigpending()))
os.kill(os.getpid(), signal.SIGUSR2)
print("still blocked:", got)
print("unblock:", sorted(signal.pthread_sigmask(signal.SIG_UNBLOCK, [signal.SIGUSR2])), got)
print("mask now:", sorted(signal.pthread_sigmask(signal.SIG_BLOCK, [])))

# Handlers, getsignal and the C dispositions.
print("SIGINT:", signal.getsignal(signal.SIGINT) is signal.default_int_handler)
print("SIGUSR1:", signal.getsignal(signal.SIGUSR1) is record)
print("restore:", signal.signal(signal.SIGUSR1, signal.SIG_DFL) is record, signal.getsignal(signal.SIGUSR1))
signal.siginterrupt(signal.SIGUSR2, False)
signal.siginterrupt(signal.SIGUSR2, True)
print("strsignal:", signal.strsignal(signal.SIGINT))

# Errors.
attempt("signal 0", lambda: signal.signal(0, signal.SIG_DFL))
attempt("SIGKILL", lambda: signal.signal(signal.SIGKILL, signal.SIG_IGN))
attempt("bad handler", lambda: signal.signal(signal.SIGUSR1, 5))
attempt("alarm float", lambda: signal.alarm(1.5))
attempt("setitimer which", lambda: signal.setitimer(99, 1))
attempt("setitimer str", lambda: signal.setitimer(signal.ITIMER_REAL, "x"))
attempt("ItimerError", lambda: issubclass(signal.ItimerError, OSError))
attempt("sigmask how", lambda: signal.pthread_sigmask(99, []))
attempt("sigset range", lambda: signal.pthread_sigmask(signal.SIG_BLOCK, [0]))
attempt("sigset type", lambda: signal.pthread_sigmask(signal.SIG_BLOCK, ["x"]))
attempt("sigwait range", lambda: signal.sigwait([99]))
attempt("pthread_kill", lambda: signal.pthread_kill(-1, 0))
attempt("bad wakeup fd", lambda: signal.set_wakeup_fd(1000))
