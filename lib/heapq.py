"""
    Heap queue algorithm (a.k.a. priority queue), following CPython 3.12's
    pure-Python heapq so that heaps have the same layout.
"""

__all__ = ["heappush", "heappop", "heapify", "heapreplace", "merge",
           "nlargest", "nsmallest", "heappushpop"]


def heappush(heap: list, item: object) -> None:
    """
        Pushes item onto heap, maintaining the heap invariant.
    """
    heap.append(item)
    _siftdown(heap, 0, len(heap) - 1)
    return


def heappop(heap: list) -> object:
    """
        Pops the smallest item off the heap.

        :raises: IndexError
    """
    lastelt = heap.pop()
    if len(heap) > 0:
        returnitem = heap[0]
        heap[0] = lastelt
        _siftup(heap, 0)
        return returnitem
    return lastelt


def heapreplace(heap: list, item: object) -> object:
    """
        Pops the smallest item and pushes item, in one step.
    """
    returnitem = heap[0]
    heap[0] = item
    _siftup(heap, 0)
    return returnitem


def heappushpop(heap: list, item: object) -> object:
    """
        Pushes item and then pops the smallest item, in one step.
    """
    if len(heap) > 0 and heap[0] < item:
        item, heap[0] = heap[0], item
        _siftup(heap, 0)
    return item


def heapify(x: list) -> None:
    """
        Transforms a list into a heap, in place.
    """
    n = len(x)
    for i in reversed(range(n // 2)):
        _siftup(x, i)
    return


def _siftdown(heap: list, startpos: int, pos: int) -> None:
    newitem = heap[pos]
    while pos > startpos:
        parentpos = (pos - 1) >> 1
        parent = heap[parentpos]
        if newitem < parent:
            heap[pos] = parent
            pos = parentpos
            continue
        break
    heap[pos] = newitem
    return


def _siftup(heap: list, pos: int) -> None:
    endpos = len(heap)
    startpos = pos
    newitem = heap[pos]
    childpos = 2 * pos + 1
    while childpos < endpos:
        rightpos = childpos + 1
        if rightpos < endpos and not heap[childpos] < heap[rightpos]:
            childpos = rightpos
        heap[pos] = heap[childpos]
        pos = childpos
        childpos = 2 * pos + 1
    heap[pos] = newitem
    _siftdown(heap, startpos, pos)
    return


def merge(*iterables: object, key: object = None, reverse: bool = False):
    """
        Merges sorted inputs into a single sorted output.
    """
    items = []
    for it in iterables:
        items.extend(it)
    for x in sorted(items, key=key, reverse=reverse):
        yield x


def nsmallest(n: int, iterable: object, key: object = None) -> list:
    """
        The n smallest items.
    """
    result = sorted(iterable, key=key)[:n]
    return result


def nlargest(n: int, iterable: object, key: object = None) -> list:
    """
        The n largest items.
    """
    result = sorted(iterable, key=key, reverse=True)[:n]
    return result
