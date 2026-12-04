"""
    Abstract base classes, following CPython 3.15's abc module with its
    pure-Python ABCMeta (_py_abc). The registry and caches are plain sets
    rather than WeakSets: loup-python has no weak references yet.
"""

__all__ = ["ABC", "ABCMeta", "abstractmethod", "abstractclassmethod",
           "abstractstaticmethod", "abstractproperty", "get_cache_token",
           "update_abstractmethods"]


def abstractmethod(funcobj: object) -> object:
    """
        Marks a method as abstract.

        :param funcobj: The function.

        :returns: The same function.
    """
    funcobj.__isabstractmethod__ = True
    return funcobj


class abstractclassmethod(classmethod):
    """
        A decorator indicating abstract classmethods (CPython's).

        Deprecated, use 'classmethod' with 'abstractmethod' instead.
    """

    __isabstractmethod__ = True

    def __init__(self, callable: object):
        callable.__isabstractmethod__ = True
        super().__init__(callable)


class abstractstaticmethod(staticmethod):
    """
        A decorator indicating abstract staticmethods (CPython's).

        Deprecated, use 'staticmethod' with 'abstractmethod' instead.
    """

    __isabstractmethod__ = True

    def __init__(self, callable: object):
        callable.__isabstractmethod__ = True
        super().__init__(callable)


class abstractproperty(property):
    """
        A decorator indicating abstract properties (CPython's).

        Deprecated, use 'property' with 'abstractmethod' instead.
    """

    __isabstractmethod__ = True


def _is_abstract(value: object) -> bool:
    """
        True when a class attribute is (or wraps) an abstract method.

        :param value: The attribute.

        :returns: Whether it is abstract.
    """
    if getattr(value, "__isabstractmethod__", False) is True:
        return True
    if not isinstance(value, (classmethod, staticmethod, property)):
        return False
    for inner_name in ("__func__", "fget", "fset", "fdel"):
        inner = getattr(value, inner_name, None)
        if inner is not None and getattr(inner, "__isabstractmethod__", False) is True:
            return True
    return False


def get_cache_token() -> int:
    """
        Token that changes whenever a virtual subclass is registered.

        :returns: The token.
    """
    token = ABCMeta._abc_invalidation_counter
    return token


class ABCMeta(type):
    """
        Metaclass for defining abstract base classes: abstract methods are
        enforced, and register(), __subclasshook__ and virtual subclasses
        work through isinstance() and issubclass().
    """

    # A global counter that is incremented each time a class is registered
    # as a virtual subclass of anything; it invalidates the negative caches.
    _abc_invalidation_counter = 0

    def __new__(mcls, name, bases, namespace, /, **kwargs):
        cls = super().__new__(mcls, name, bases, namespace, **kwargs)
        abstracts = {key for key, value in namespace.items() if _is_abstract(value=value)}
        for base in bases:
            for key in getattr(base, "__abstractmethods__", set()):
                value = getattr(cls, key, None)
                if _is_abstract(value=value):
                    abstracts.add(key)
        cls.__abstractmethods__ = frozenset(abstracts)
        cls._abc_registry = set()
        cls._abc_cache = set()
        cls._abc_negative_cache = set()
        cls._abc_negative_cache_version = ABCMeta._abc_invalidation_counter
        return cls

    def register(cls, subclass):
        """
            Registers a virtual subclass of an ABC.

            :param subclass: The class to register.

            :returns: subclass, so register can be used as a class decorator.
            :raises: TypeError, RuntimeError
        """
        if not isinstance(subclass, type):
            raise TypeError("Can only register classes")
        if issubclass(subclass, cls):
            return subclass
        if issubclass(cls, subclass):
            raise RuntimeError("Refusing to create an inheritance cycle")
        cls._abc_registry.add(subclass)
        ABCMeta._abc_invalidation_counter += 1
        return subclass

    def __instancecheck__(cls, instance):
        try:
            subclass = instance.__class__
        except AttributeError:
            # The type when the instance has no __class__, as the built-in
            # isinstance() does (CPython's gh-153772).
            subclass = type(instance)
        if subclass in cls._abc_cache:
            return True
        subtype = type(instance)
        if subtype is subclass:
            if (cls._abc_negative_cache_version == ABCMeta._abc_invalidation_counter
                    and subclass in cls._abc_negative_cache):
                return False
            result = cls.__subclasscheck__(subclass)
            return result
        result = any(cls.__subclasscheck__(c) for c in (subclass, subtype))
        return result

    def __subclasscheck__(cls, subclass):
        if not isinstance(subclass, type):
            raise TypeError("issubclass() arg 1 must be a class")
        if subclass in cls._abc_cache:
            return True
        if cls._abc_negative_cache_version < ABCMeta._abc_invalidation_counter:
            cls._abc_negative_cache = set()
            cls._abc_negative_cache_version = ABCMeta._abc_invalidation_counter
        elif subclass in cls._abc_negative_cache:
            return False
        ok = cls.__subclasshook__(subclass)
        if ok is not NotImplemented:
            if ok:
                cls._abc_cache.add(subclass)
            else:
                cls._abc_negative_cache.add(subclass)
            result = bool(ok)
            return result
        if cls in getattr(subclass, "__mro__", ()):
            cls._abc_cache.add(subclass)
            return True
        for rcls in cls._abc_registry:
            if issubclass(subclass, rcls):
                cls._abc_cache.add(subclass)
                return True
        for scls in cls.__subclasses__():
            if issubclass(subclass, scls):
                cls._abc_cache.add(subclass)
                return True
        cls._abc_negative_cache.add(subclass)
        return False

    def _abc_registry_clear(cls):
        cls._abc_registry.clear()
        return

    def _abc_caches_clear(cls):
        cls._abc_cache.clear()
        cls._abc_negative_cache.clear()
        return


def update_abstractmethods(cls: type) -> type:
    """
        Recalculates the abstract methods of a class whose methods changed
        after it was created.

        :param cls: The class.

        :returns: The class.
    """
    if not hasattr(cls, "__abstractmethods__"):
        return cls
    abstracts = set()
    for scls in cls.__bases__:
        for name in getattr(scls, "__abstractmethods__", ()):
            value = getattr(cls, name, None)
            if _is_abstract(value=value):
                abstracts.add(name)
    for name, value in cls.__dict__.items():
        if _is_abstract(value=value):
            abstracts.add(name)
    cls.__abstractmethods__ = frozenset(abstracts)
    return cls


class ABC(metaclass=ABCMeta):
    """
        Helper class that provides a standard way to create an ABC using
        inheritance.
    """

    __slots__ = ()
