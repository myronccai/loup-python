# lanes: native
# Trace and profile functions of threads: threading.settrace and
# threading.setprofile (the functions a new thread starts with), and
# threading.settrace_all_threads / setprofile_all_threads, which also reach
# a thread already running.
import sys
import threading


def square(n):
    return n * n


seen = []


def thread_tracer(frame, event, arg):
    if event == "call":
        seen.append(("trace", frame.f_code.co_name))
    return None


def thread_profiler(frame, event, arg):
    if event == "call":
        seen.append(("profile", frame.f_code.co_name))


def work():
    return square(2)


threading.settrace(thread_tracer)
t = threading.Thread(target=work)
t.start()
t.join()
threading.settrace(None)
print("settrace", ("trace", "work") in seen, ("trace", "square") in seen, threading.gettrace())

seen.clear()
threading.setprofile(thread_profiler)
t = threading.Thread(target=work)
t.start()
t.join()
threading.setprofile(None)
print("setprofile", ("profile", "work") in seen, ("profile", "square") in seen, threading.getprofile())

# A thread that is already running when *_all_threads is called.
go = threading.Event()
done = threading.Event()


def waiter():
    go.wait()
    square(3)
    done.set()


seen.clear()
t = threading.Thread(target=waiter)
t.start()
threading.settrace_all_threads(thread_tracer)
print("main sees", sys.gettrace() is thread_tracer)
go.set()
done.wait()
t.join()
threading.settrace_all_threads(None)
print("all threads", ("trace", "square") in seen, sys.gettrace(), threading.gettrace())

go.clear()
done.clear()
seen.clear()
t = threading.Thread(target=waiter)
t.start()
threading.setprofile_all_threads(thread_profiler)
go.set()
done.wait()
t.join()
threading.setprofile_all_threads(None)
print("all threads profile", ("profile", "square") in seen, sys.getprofile(), threading.getprofile())
