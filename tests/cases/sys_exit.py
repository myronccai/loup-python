import sys


def cleanup() -> None:
    print("cleanup")
    return


try:
    sys.exit(2)
except SystemExit as e:
    print("caught SystemExit", e.code, repr(e))
try:
    raise SystemExit
except SystemExit as e:
    print("bare", e.code)
try:
    try:
        sys.exit("bye")
    finally:
        cleanup()
except SystemExit as e:
    print("message", e.code)
for value in [0, None, 7, "text"]:
    try:
        sys.exit(value)
    except BaseException as e:
        print(type(e).__name__, isinstance(e, Exception), e.code)
print("exiting")
sys.stdout.flush()
sys.exit(3)
