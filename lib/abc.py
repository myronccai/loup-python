"""
    Abstract base classes, following CPython 3.12's abc module.

    Metaclasses are not supported, so ABC carries what ABCMeta does in
    CPython: abstract methods are enforced, and register(),
    __subclasshook__ and virtual subclasses work, for classes that inherit
    from ABC (metaclass=ABCMeta is accepted but ignored). isinstance() and
    issubclass() reach them through loup-python's __class_instancecheck__ and
    __class_subclasscheck__ class hooks.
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
    __isabstractmethod__ = True


class abstractstaticmethod(staticmethod):
    __isabstractmethod__ = True


class abstractproperty(property):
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


def _compute_abstracts(cls: type) -> frozenset:
    """
        Names of the abstract methods a class has not implemented, computed
        as CPython does: the abstract entries of the class's own namespace
        plus each base's abstract names that are still abstract on cls.

        :param cls: The class.

        :returns: The names.
    """
    names = set()
    namespace = cls.__dict__
    for name in namespace:
        value = namespace[name]
        if _is_abstract(value=value):
            names.add(name)
    for base in cls.__bases__:
        inherited = getattr(base, "__abstractmethods__", None)
        if inherited is None:
            continue
        for name in inherited:
            value = getattr(cls, name, None)
            if _is_abstract(value=value):
                names.add(name)
    result = frozenset(names)
    return result


def update_abstractmethods(cls: type) -> type:
    """
        Recomputes the abstract methods of a class.

        :param cls: The class.

        :returns: The class.
    """
    abstracts = _compute_abstracts(cls=cls)
    type.__setattr__(cls, "__abstractmethods__", abstracts)
    return cls


class ABCMeta(type):
    """
        Placeholder for the ABC metaclass (accepted, not applied).
    """

    def register(cls, subclass: type) -> type:
        return subclass


# Number of register() calls, for get_cache_token (a list so it can be
# updated without a global statement).
_registrations = [0]


def _abc_subclass_check(cls: type, subclass: type) -> bool:
    """
        ABCMeta.__subclasscheck__: the subclass hook, then real inheritance,
        then registered virtual subclasses, then the ABC's own subclasses.

        :param cls: The abstract base class.
        :param subclass: The class being tested.

        :returns: Whether subclass counts as a subclass of cls.
        :raises: TypeError
    """
    if not isinstance(subclass, type):
        raise TypeError("issubclass() arg 1 must be a class")
    hook_result = cls.__subclasshook__(subclass)
    if hook_result is not NotImplemented:
        result = bool(hook_result)
        return result
    if cls in subclass.__mro__:
        return True
    registry = cls.__dict__.get("_abc_registry")
    if registry is not None:
        for registered in registry:
            if issubclass(subclass, registered):
                return True
    children = cls.__dict__.get("_abc_children")
    if children is not None:
        for child in children:
            if issubclass(subclass, child):
                return True
    return False


class ABC:
    """
        Helper base class: subclasses with unimplemented abstract methods
        cannot be instantiated, and subclasses support register().
    """

    __slots__ = ()

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        update_abstractmethods(cls=cls)
        type.__setattr__(cls, "_abc_registry", [])
        type.__setattr__(cls, "_abc_children", [])
        for base in cls.__bases__:
            children = base.__dict__.get("_abc_children")
            if children is not None:
                children.append(cls)
        return

    def __new__(cls, *args: object, **kwargs: object) -> "ABC":
        abstracts = cls.__dict__.get("__abstractmethods__")
        if abstracts is None:
            abstracts = _compute_abstracts(cls=cls)
        if len(abstracts) > 0:
            names = sorted(abstracts)
            quoted = ", ".join(f"'{name}'" for name in names)
            plural = "s" if len(names) > 1 else ""
            err_msg = (f"Can't instantiate abstract class {cls.__name__} without an "
                       f"implementation for abstract method{plural} {quoted}")
            raise TypeError(err_msg)
        result = object.__new__(cls)
        return result

    @classmethod
    def register(cls, subclass: type) -> type:
        """
            Registers a virtual subclass.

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
        registry = cls.__dict__.get("_abc_registry")
        if registry is None:
            registry = []
            type.__setattr__(cls, "_abc_registry", registry)
        registry.append(subclass)
        _registrations[0] += 1
        return subclass

    @classmethod
    def __subclasshook__(cls, subclass: type) -> object:
        return NotImplemented

    @classmethod
    def __class_instancecheck__(cls, instance: object) -> bool:
        result = _abc_subclass_check(cls=cls, subclass=type(instance))
        return result

    @classmethod
    def __class_subclasscheck__(cls, subclass: type) -> bool:
        result = _abc_subclass_check(cls=cls, subclass=subclass)
        return result


def get_cache_token() -> int:
    """
        Token that changes whenever a virtual subclass is registered.

        :returns: The token.
    """
    token = _registrations[0]
    return token
