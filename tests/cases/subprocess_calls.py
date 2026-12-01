# lanes: native
# subprocess over _posixsubprocess.fork_exec, and os.fork, the exec and
# spawn functions, waitpid, kill and os.system.
import os
import signal
import subprocess
import sys

r = subprocess.run(["echo", "hello", "world"], capture_output=True)
print(r)
r = subprocess.run("echo $((6 * 7)) | tr 4 X", shell=True, capture_output=True, text=True)
print(r.returncode, r.stdout)
print(subprocess.run(["cat"], input=b"piped data\n", capture_output=True).stdout)
print(subprocess.run(["sh", "-c", "echo out; echo err >&2"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                     text=True).stdout)
try:
    subprocess.run(["nonexistent-command-for-loup"])
except FileNotFoundError as e:
    print("FileNotFoundError", e)
try:
    subprocess.run(["ls"], cwd="/nonexistent/dir")
except FileNotFoundError as e:
    print("cwd", e)
try:
    subprocess.check_call(["sh", "-c", "exit 3"])
except subprocess.CalledProcessError as e:
    print("CalledProcessError", e)
print(subprocess.check_output(["sh", "-c", "printf %s ok"]))
os.environ["LOUP_SUBPROCESS_VAR"] = "inherited"
print(subprocess.run(["sh", "-c", "echo $LOUP_SUBPROCESS_VAR"], capture_output=True, text=True).stdout)
env = os.environ.copy()
env["LOUP_EXTRA"] = "extra"
print(subprocess.run(["sh", "-c", "echo $LOUP_EXTRA $LOUP_SUBPROCESS_VAR"], capture_output=True, text=True,
                     env=env).stdout)
print(subprocess.run(["sh", "-c", "pwd"], capture_output=True, text=True, cwd="/").stdout)
try:
    subprocess.run(["sleep", "3"], timeout=0.2)
except subprocess.TimeoutExpired as e:
    print("TimeoutExpired", e)
p = subprocess.Popen(["sleep", "5"])
p.terminate()
print("terminated", p.wait())
p = subprocess.Popen(["cat"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
out, _ = p.communicate(b"x" * 200000)
print("communicate", len(out), p.returncode)
print("preexec", subprocess.run(["true"], preexec_fn=lambda: None).returncode)
try:
    subprocess.run(["true"], preexec_fn=lambda: 1 / 0)
except subprocess.SubprocessError as e:
    print(type(e).__name__, e)
print("big input to true", subprocess.run(["true"], input=b"x" * 1000000).returncode)
print(subprocess.getoutput("echo $((1 + 2))"), subprocess.getstatusoutput("exit 5"))
with os.popen("echo popen") as f:
    print(f.read().strip())
print(os.system("exit 2"), os.waitstatus_to_exitcode(os.system("true")))
sys.stdout.flush()
pid = os.fork()
if pid == 0:
    os._exit(7)
print("child status", os.waitpid(pid, 0)[1] >> 8)
pid = os.fork()
if pid == 0:
    os.execv("/bin/sh", ["sh", "-c", "exit 9"])
_, status = os.waitpid(pid, 0)
print("exec status", os.WIFEXITED(status), os.WEXITSTATUS(status))
pid = os.fork()
if pid == 0:
    import time
    time.sleep(5)
    os._exit(0)
os.kill(pid, signal.SIGKILL)
_, status = os.waitpid(pid, 0)
print("killed", os.WIFSIGNALED(status), os.WTERMSIG(status), os.waitstatus_to_exitcode(status))
print(os.spawnv(os.P_WAIT, "/bin/sh", ["sh", "-c", "exit 4"]), os.spawnlp(os.P_WAIT, "true", "true"))
for label, call in [("waitpid", lambda: os.waitpid(-1, os.WNOHANG)), ("kill", lambda: os.kill(999999, 0)),
                    ("execv empty", lambda: os.execv("/bin/ls", [])), ("execv type", lambda: os.execv("/bin/ls", "x")),
                    ("execv missing", lambda: os.execv("/nonexistent", ["x"]))]:
    try:
        print(label, call())
    except Exception as e:
        print(label, type(e).__name__, e)
print(os.WIFEXITED(256), os.WEXITSTATUS(256), os.WIFSTOPPED(0x137f), os.WSTOPSIG(0x137f), os.WCOREDUMP(0x80),
      os.WIFCONTINUED(0x137f))
print(os.getpgrp() == os.getpgid(0), os.getsid(0) > 0)
got = []
signal.signal(signal.SIGUSR1, lambda n, f: got.append(n))
os.kill(os.getpid(), signal.SIGUSR1)
print("handler", got)
r, w = os.pipe()
os.close(r)
try:
    os.write(w, b"x")
except BrokenPipeError as e:
    print("BrokenPipeError", e)
