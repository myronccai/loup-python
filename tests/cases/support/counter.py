"""
    Counts module initializations to check that imports are cached.
"""

loads = {}


def bump(name: str) -> int:
    """
        Records one load of the named module.

        :param name: The module name.

        :returns: The number of loads so far.
    """
    count = loads.get(name, 0) + 1
    loads[name] = count
    return count
