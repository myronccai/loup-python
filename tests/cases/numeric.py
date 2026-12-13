import math

vals = [7.0, -7.0, 0.1, -0.1, 3.0, -0.0, 1e300, -2.5, math.inf, 5, -5]
for a in vals:
    row = []
    for b in vals:
        if b == 0:
            continue
        row.append(f"{a // b!r}/{a % b!r}")
    print(a, " ".join(row))
print(divmod(-7, 2), divmod(7, -2), -7 // 2, -7 % 2, 7 % -2, divmod(7.5, 2), 2 ** -1, (-8) ** (1 / 3) if False else 0)
big = math.factorial(30)
print(big, big // 7 ** 20, big % 10 ** 9, -big // 3, -big % 7, divmod(-big, 10 ** 12), big.bit_length(), (-big) >> 70, big & 0xFFFF)
print(2 ** 100, (2 ** 100) / 3, 10 ** 20 / 10 ** 18, int(1e20), int(-2.9), round(2.5), round(3.5), round(-0.5), round(1.2345, 2), round(1234, -2))
print(int("ff", 16), int("0b101", 0), int("  -42  "), int("1_000"), float("1e-5"), float("-inf"), float("nan") != float("nan"), hex(255), oct(-8), bin(5))
print(0.1 + 0.2, 1e16, 1e-7, 123456789.123, 1.5e300 * 1e10, -0.0, 2.0 ** 0.5, 10 / 4, 3 * 1.1, 1 / 3)
print(f"{math.pi:.3f} {1234567.891:,.2f} {0.000123:e} {42:08.3f} {255:#x} {12:b} {-3.5:+} {7:>5}| {1e21} {1.0e-4:g} {123456789:_}")
print(1 == 1.0, hash(1) == hash(1.0), 2 ** 63 > 1e18, 10 ** 30 == 1e30, int(10 ** 30 / 1), math.isqrt(10 ** 20), math.gcd(2 ** 64, 6 ** 30))
print(abs(-big), max(1, 2.5, big), min(-1.5, -2), sum([0.1] * 10), math.fsum([0.1] * 10), pow(3, 200, 1000), pow(2, -1, 7))
print((7).__floordiv__(2), (7.0).__mod__(-2), float.fromhex("0x1.8p1") if hasattr(float, "fromhex") else 3.0, (1.5).as_integer_ratio(), (0.25).is_integer(), (3.0).is_integer())
print(2 ** 63 - 1 == 9.223372036854776e18, 2 ** 63 == 9.223372036854776e18, 2 ** 53 + 1 > 9007199254740992.0, 10 ** 400 > 1e308, -10 ** 400 < -math.inf, 10 ** 30 < 1e30, 3 < 3.5, (2 ** 70 + 1) > float(2 ** 70))
print(sorted([2 ** 64, 1.8446744073709552e19, 2 ** 64 - 1, -2.5, -3]), 1e30 == 10 ** 30, float(2 ** 70) == 2 ** 70, hash(float(2 ** 70)) == hash(2 ** 70), math.nan == 10 ** 30)
print((0.1).hex(), float.fromhex("0x1.999999999999ap-4"), (-0.0).hex(), (2.5e-320).hex(), float.fromhex("0x1p-1075"))
print(2 ** 100 & 2 ** 100 - 1, (2 ** 100 | 5) - 2 ** 100, -(2 ** 80) & 0xFF, (-(2 ** 80)) ^ -1, ~(2 ** 90), (2 ** 70 - 1) & -(2 ** 64))
m = -2 ** 63
print(-m, abs(m), m * -1, m // -1, m % -1, -(m + 1), int(1e19), int(-9.3e18), round(1e19), 2 ** 63 - 1 + 1, m - 1, divmod(m, -1))
print(int("9223372036854775808"), int("-9223372036854775809"), float(2 ** 63), (2 ** 63 - 1) * 2, m << 1, m >> 1, (2 ** 62) << 1, 3 ** 40, (-3) ** 41, hash(-1), hash(m))
print(math.floor(1e19), math.ceil(-1e19), math.trunc(9.3e18), int(9.2e18), 9223372036854775807 + 9223372036854775807, sum([2 ** 62] * 4), max(m, -m))
print([hash(v) for v in [2 ** 61 - 1, 2 ** 61, -2 ** 63, 2 ** 70, 0.5, -1.5, 1e300, math.inf]], hash((1, 2)), hash((1, (2.5, -1))), hash(()))
# Left shifts at the edge of 64 bits (an int result shifts back to the
# value) and big ones (limbs times 2**30 up to 600 bits, then a power).
sh = []
for a in [1, -1, 3, -3, 2 ** 31 - 1, -2 ** 32, 2 ** 62 - 1, -2 ** 62, 2 ** 63 - 1, -2 ** 63, 10 ** 30, -(7 ** 40)]:
    for b in [0, 1, 29, 30, 31, 60, 61, 62, 63, 64, 65, 90, 300, 599, 600, 601, 1500]:
        v = a << b
        sh.append((v == a * 2 ** b, v >> b == a, type(v).__name__, v % 1000003))
print(len(sh), all(x[0] and x[1] for x in sh), sum(x[3] for x in sh) % 1000003, 1 << 62, -1 << 63, 1 << 63, 5 << 61, 0 << 1000)
for e in ("1 << -1", "(1 << 70) << -1", "0 << (1 << 70)", "1 << (1 << 70)", "(1 << 70) << (1 << 70)"):
    try:
        print(e, eval(e))
    except Exception as x:
        print(e, type(x).__name__, x)

# Constant expressions the compiler folds, and the ones it leaves to run
# time (a big int, a float, an error).
def consts():
    return (1 << 10, 60 * 60, 2 ** 32, 2 ** 62, 2 ** 63, 2 ** 64, 3 ** 39, 3 ** 40, (-3) ** 39, (-2) ** 63, 2 ** -1, 0 ** 0,
            (-1) ** 63, 1 << 62, 1 << 63, -1 << 63, 1 << 64, 7 >> 1, -7 >> 1, -7 >> 100, 0xff & 0x0f, 0xf0 | 0x0f, 0xff ^ 0x0f,
            3037000499 * 3037000499, 2147483648 * 2147483648, 9223372036854775807 + 1, -9223372036854775807 - 2,
            -(1 << 10), ~(1 << 4), +(2 * 3), -(-9223372036854775807 - 1), 'ab' + 'cd', 'a' + 'b' + 'c', 7 // 2, 10 / 4, 1.5 * 2)


print(consts(), len('y' * 100 + 'w' * 4000), len('v' * 4000 + 'u' * 97))
for e in ("1 << -1", "1 // 0", "2 ** -1", "'a' + 1", "1 + 'a'", "(1 << 40) * (1 << 40)", "-(1 << 63)"):
    try:
        print(e, eval(e))
    except Exception as x:
        print(e, type(x).__name__, x)
