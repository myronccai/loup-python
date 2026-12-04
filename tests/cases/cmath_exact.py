# lanes: native
# cmath's results bit for bit (float.hex), natively, where loup-python calls
# the same C library as CPython: the fused multiply-adds and the combined
# sine and cosine CPython's compiler uses must be reproduced exactly
# (src/ext/cmath.loup). cmath_module checks the rest.
import cmath

NAMES = ["sqrt", "exp", "log", "log10", "sin", "cos", "tan", "asin", "acos", "atan",
         "sinh", "cosh", "tanh", "asinh", "acosh", "atanh"]
state = 12345


def next_float():
    # A small linear congruential generator: the same inputs everywhere.
    global state
    state = (state * 6364136223846793005 + 1442695040888963407) % (1 << 64)
    mant = (state >> 11) / float(1 << 53) * 2.0 - 1.0
    kind = state % 7
    if kind < 4:
        return mant * 4.0
    if kind == 4:
        return mant * 1e-5
    if kind == 5:
        return mant * 1e5
    return mant * 1e300


def hx(r):
    if isinstance(r, complex):
        return r.real.hex() + "," + r.imag.hex()
    return r.hex()


for i in range(150):
    z = complex(next_float(), next_float())
    w = complex(next_float(), next_float())
    row = []
    for name in NAMES:
        try:
            row.append(hx(getattr(cmath, name)(z)))
        except (ValueError, OverflowError) as e:
            row.append(type(e).__name__)
    for f in (lambda: cmath.log(z, w), lambda: cmath.rect(z.real, z.imag), lambda: cmath.phase(z)):
        try:
            row.append(hx(f()))
        except (ValueError, OverflowError) as e:
            row.append(type(e).__name__)
    print(i, " ".join(row))
for z in [3.5 - 0.75j, 0.5 + 0.25j, 1e-320 + 1e-320j, 2.5 + 1e-8j, -0.75 + 3.25j]:
    print(" ".join(hx(getattr(cmath, name)(z)) for name in NAMES))
