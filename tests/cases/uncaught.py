class ConfigError(Exception):
    pass


def load(key: str) -> str:
    table = {"a": "1"}
    try:
        value = table[key]
    except KeyError as e:
        raise ConfigError(f"no setting {key!r}") from e
    return value


def main() -> None:
    print("start")
    try:
        load(key="b")
    except ConfigError as e:
        print("caught:", e, type(e.__cause__).__name__, e.__cause__)
    print(load(key="a"))
    try:
        print("in try")
    finally:
        print("finally runs")
    load(key="zzz")
    print("not reached")
    return


main()
