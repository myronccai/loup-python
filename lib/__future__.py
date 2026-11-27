"""
    Records of incompatible language changes. Importing a feature is accepted;
    annotations stay evaluated (PEP 563 is not implemented).
"""

all_feature_names = ["nested_scopes", "generators", "division", "absolute_import",
                     "with_statement", "print_function", "unicode_literals",
                     "barry_as_FLUFL", "generator_stop", "annotations"]

__all__ = ["all_feature_names"] + all_feature_names


class _Feature:
    def __init__(self, optional_release: tuple, mandatory_release: object, compiler_flag: int):
        self.optional = optional_release
        self.mandatory = mandatory_release
        self.compiler_flag = compiler_flag

    def getOptionalRelease(self) -> tuple:
        return self.optional

    def getMandatoryRelease(self) -> object:
        return self.mandatory

    def __repr__(self) -> str:
        text = "_Feature" + repr((self.optional, self.mandatory, self.compiler_flag))
        return text


nested_scopes = _Feature(optional_release=(2, 1, 0, "beta", 1), mandatory_release=(2, 2, 0, "alpha", 0), compiler_flag=0x10)
generators = _Feature(optional_release=(2, 2, 0, "alpha", 1), mandatory_release=(2, 3, 0, "final", 0), compiler_flag=0)
division = _Feature(optional_release=(2, 2, 0, "alpha", 2), mandatory_release=(3, 0, 0, "alpha", 0), compiler_flag=0x20000)
absolute_import = _Feature(optional_release=(2, 5, 0, "alpha", 1), mandatory_release=(3, 0, 0, "alpha", 0), compiler_flag=0x40000)
with_statement = _Feature(optional_release=(2, 5, 0, "alpha", 1), mandatory_release=(2, 6, 0, "alpha", 0), compiler_flag=0x80000)
print_function = _Feature(optional_release=(2, 6, 0, "alpha", 2), mandatory_release=(3, 0, 0, "alpha", 0), compiler_flag=0x100000)
unicode_literals = _Feature(optional_release=(2, 6, 0, "alpha", 2), mandatory_release=(3, 0, 0, "alpha", 0), compiler_flag=0x200000)
barry_as_FLUFL = _Feature(optional_release=(3, 1, 0, "alpha", 2), mandatory_release=(4, 0, 0, "alpha", 0), compiler_flag=0x400000)
generator_stop = _Feature(optional_release=(3, 5, 0, "beta", 1), mandatory_release=(3, 7, 0, "alpha", 0), compiler_flag=0x800000)
annotations = _Feature(optional_release=(3, 7, 0, "beta", 1), mandatory_release=None, compiler_flag=0x1000000)
