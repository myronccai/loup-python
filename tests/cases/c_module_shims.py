# _warnings and _datetime, which CPython's warnings, datetime and tests import:
# the default filters, warn, catch_warnings, datetime_CAPI.
import warnings, sys
print([ (f[0], f[2].__name__, f[3] if f[3] is None or isinstance(f[3], str) else f[3].pattern) for f in warnings.filters])
warnings.warn("dep", DeprecationWarning)
def f():
    warnings.warn("user", UserWarning, stacklevel=2)
f()
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    warnings.warn("x")
    print(len(w), str(w[0].message))
import _warnings, _datetime, types
print(_warnings.warn is warnings.warn, isinstance(_datetime.datetime_CAPI, types.CapsuleType), repr(_datetime.datetime_CAPI)[:35])
import datetime
print(datetime.datetime(2020, 1, 2, 3, 4) + datetime.timedelta(days=3))
