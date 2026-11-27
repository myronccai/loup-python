"""
    Iterator building blocks, following CPython 3.12's itertools module. The
    iterators are generators, so their type and repr differ from CPython's.
"""

__all__ = ["count", "cycle", "repeat", "accumulate", "batched", "chain",
           "compress", "dropwhile", "filterfalse", "groupby", "islice",
           "pairwise", "starmap", "takewhile", "tee", "zip_longest", "product",
           "permutations", "combinations", "combinations_with_replacement"]


def count(start: object = 0, step: object = 1):
    """
        Yields start, start + step, start + 2 * step, ...
    """
    n = start
    while True:
        yield n
        n += step


def cycle(iterable: object):
    """
        Yields the items of iterable over and over.
    """
    saved = []
    for element in iterable:
        yield element
        saved.append(element)
    if len(saved) == 0:
        return
    while True:
        for element in saved:
            yield element


def repeat(obj: object, times: object = None):
    """
        Yields obj forever, or times times.
    """
    if times is None:
        while True:
            yield obj
    else:
        for _ in range(times):
            yield obj


def accumulate(iterable: object, func: object = None, *, initial: object = None):
    """
        Yields running totals (or results of func).
    """
    it = iter(iterable)
    total = initial
    if initial is None:
        try:
            total = next(it)
        except StopIteration:
            return
    yield total
    for element in it:
        if func is None:
            total = total + element
        else:
            total = func(total, element)
        yield total


def batched(iterable: object, n: int):
    """
        Yields tuples of n items (the last one may be shorter).
    """
    if n < 1:
        raise ValueError("n must be at least one")
    it = iter(iterable)
    while True:
        batch = tuple(islice(it, n))
        if len(batch) == 0:
            return
        yield batch


def chain(*iterables: object):
    """
        Yields the items of each iterable in turn.
    """
    for it in iterables:
        for element in it:
            yield element


def _from_iterable(iterables: object):
    for it in iterables:
        for element in it:
            yield element


chain.from_iterable = _from_iterable


def compress(data: object, selectors: object):
    """
        Yields the items of data whose selector is true.
    """
    for d, s in zip(data, selectors):
        if s:
            yield d


def dropwhile(predicate: object, iterable: object):
    """
        Skips items while predicate is true, then yields the rest.
    """
    it = iter(iterable)
    for x in it:
        if not predicate(x):
            yield x
            break
    for x in it:
        yield x


def filterfalse(predicate: object, iterable: object):
    """
        Yields the items for which predicate is false.
    """
    if predicate is None:
        predicate = bool
    for x in iterable:
        if not predicate(x):
            yield x


def groupby(iterable: object, key: object = None):
    """
        Yields (key, group) pairs for runs of items with equal keys.
    """
    keyfunc = (lambda x: x) if key is None else key
    iterator = iter(iterable)
    exhausted = False
    curr_value = None
    curr_key = None

    def _grouper(target_key: object):
        nonlocal curr_value, curr_key, exhausted
        yield curr_value
        for curr_value in iterator:
            curr_key = keyfunc(curr_value)
            if curr_key != target_key:
                return
            yield curr_value
        exhausted = True

    try:
        curr_value = next(iterator)
    except StopIteration:
        return
    curr_key = keyfunc(curr_value)
    while not exhausted:
        target_key = curr_key
        curr_group = _grouper(target_key)
        yield (curr_key, curr_group)
        if curr_key == target_key:
            for _ in curr_group:
                pass


def islice(iterable: object, *args: object):
    """
        Yields selected items: islice(it, stop) or islice(it, start, stop[, step]).
    """
    s = slice(*args)
    start = 0 if s.start is None else s.start
    stop = s.stop
    step = 1 if s.step is None else s.step
    if start < 0 or (stop is not None and stop < 0) or step <= 0:
        raise ValueError("Indices for islice() must be None or an integer: 0 <= x <= sys.maxsize.")
    it = iter(iterable)
    index = 0
    next_index = start
    if stop is not None and start >= stop:
        for _ in zip(range(stop), it):
            pass
        return
    for element in it:
        if index == next_index:
            yield element
            next_index += step
            if stop is not None and next_index >= stop:
                return
        index += 1


def pairwise(iterable: object):
    """
        Yields successive overlapping pairs.
    """
    it = iter(iterable)
    a = next(it, _SENTINEL)
    if a is _SENTINEL:
        return
    for b in it:
        yield (a, b)
        a = b


_SENTINEL = object()


def starmap(function: object, iterable: object):
    """
        Yields function(*args) for each args tuple.
    """
    for args in iterable:
        yield function(*args)


def takewhile(predicate: object, iterable: object):
    """
        Yields items while predicate is true.
    """
    for x in iterable:
        if predicate(x):
            yield x
        else:
            break


def _tee_gen(source: object, buffers: list, mine: list):
    while True:
        if len(mine) == 0:
            value = next(source, _SENTINEL)
            if value is _SENTINEL:
                return
            for buf in buffers:
                buf.append(value)
        yield mine.pop(0)


def tee(iterable: object, n: int = 2) -> tuple:
    """
        Returns n independent iterators over the same items.
    """
    if n < 0:
        raise ValueError("n must be >= 0")
    source = iter(iterable)
    buffers = [[] for _ in range(n)]
    result = tuple(_tee_gen(source, buffers, buf) for buf in buffers)
    return result


def zip_longest(*iterables: object, fillvalue: object = None):
    """
        Like zip() but runs until the longest iterable is exhausted.
    """
    iterators = [iter(it) for it in iterables]
    num_active = len(iterators)
    if num_active == 0:
        return
    while True:
        values = []
        for i, it in enumerate(iterators):
            value = next(it, _SENTINEL)
            if value is _SENTINEL:
                num_active -= 1
                if num_active == 0:
                    return
                iterators[i] = repeat(fillvalue)
                value = fillvalue
            values.append(value)
        yield tuple(values)


def product(*iterables: object, repeat: int = 1):
    """
        Cartesian product of the iterables.
    """
    pools = [tuple(pool) for pool in iterables] * repeat
    result = [[]]
    for pool in pools:
        result = [x + [y] for x in result for y in pool]
    for prod in result:
        yield tuple(prod)


def permutations(iterable: object, r: object = None):
    """
        Successive r-length permutations of the items.
    """
    pool = tuple(iterable)
    n = len(pool)
    r = n if r is None else r
    if r > n:
        return
    indices = list(range(n))
    cycles = list(range(n, n - r, -1))
    yield tuple(pool[i] for i in indices[:r])
    while n > 0:
        done = True
        for i in reversed(range(r)):
            cycles[i] -= 1
            if cycles[i] == 0:
                indices[i:] = indices[i + 1:] + indices[i:i + 1]
                cycles[i] = n - i
            else:
                j = cycles[i]
                indices[i], indices[-j] = indices[-j], indices[i]
                yield tuple(pool[i] for i in indices[:r])
                done = False
                break
        if done:
            return


def combinations(iterable: object, r: int):
    """
        r-length subsequences of the items, in order.
    """
    pool = tuple(iterable)
    n = len(pool)
    if r > n:
        return
    indices = list(range(r))
    yield tuple(pool[i] for i in indices)
    while True:
        found = -1
        for i in reversed(range(r)):
            if indices[i] != i + n - r:
                found = i
                break
        if found < 0:
            return
        indices[found] += 1
        for j in range(found + 1, r):
            indices[j] = indices[j - 1] + 1
        yield tuple(pool[i] for i in indices)


def combinations_with_replacement(iterable: object, r: int):
    """
        r-length subsequences allowing repeated items.
    """
    pool = tuple(iterable)
    n = len(pool)
    if n == 0 and r > 0:
        return
    indices = [0] * r
    yield tuple(pool[i] for i in indices)
    while True:
        found = -1
        for i in reversed(range(r)):
            if indices[i] != n - 1:
                found = i
                break
        if found < 0:
            return
        value = indices[found] + 1
        for j in range(found, r):
            indices[j] = value
        yield tuple(pool[i] for i in indices)
