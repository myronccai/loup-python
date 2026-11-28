"""
    Differential fuzzer for the re module: generates random patterns from a
    grammar of supported regex features, runs the same script under CPython
    and loup-python, and reports every line of output that differs.

    usage: python3 tools/fuzz_regex.py [--seed N] [--count N] [--depth N]
                                       [--loup PATH] [--keep DIR]
"""

import argparse
import os
import random
import shutil
import subprocess
import sys
import tempfile

ATOMS = ["a", "b", "c", ".", "[ab]", "[^a]", "\\w", "\\d", "\\s", "[a-c]", "x", "\\b", "^", "$", "\\B"]
QUANTIFIERS = ["", "", "", "*", "+", "?", "*?", "+?", "??", "{2}", "{1,2}", "{,2}", "{2,}?", "*+", "?+"]
GROUP_OPENERS = ["(", "(?:", "(?=", "(?!", "(?>", "(?i:", "(?<=", "(?<!"]
LOOKBEHIND_BODIES = ["a", "b", "ab", "a|b", "\\d", "[ab]c"]
ZERO_WIDTH_ATOMS = ["\\b", "^", "$", "\\B"]
FLAG_CHOICES = ["0", "re.I", "re.M", "re.S", "re.A"]
SUBJECT_ALPHABET = "aabbcx1 \n_A"

RUNNER_LINES = [
    "",
    "for pat, flags, subjects in cases:",
    "    try:",
    "        p = re.compile(pat, flags)",
    "    except re.error as e:",
    "        print(repr(pat), 'ERR', e)",
    "        continue",
    "    for s in subjects:",
    "        try:",
    "            spans = [(m.span(), m.groups(), m.lastindex) for m in p.finditer(s)]",
    "            print(repr(pat), repr(s), spans, p.fullmatch(s) is not None, p.sub('<\\\\g<0>>', s), p.split(s))",
    "        except Exception as e:",
    "            print(repr(pat), repr(s), 'EXC', type(e).__name__, e)",
]


def is_zero_width(atom: str) -> bool:
    """
        Tells whether an atom is an assertion that cannot take a quantifier.

        :param atom: The pattern text of the atom.

        :returns: True for anchors, word boundaries and lookarounds.
    """
    if atom in ZERO_WIDTH_ATOMS:
        return True
    for prefix in ["(?=", "(?!", "(?<"]:
        if atom.startswith(prefix):
            return True
    return False


def generate_group(rng: random.Random, depth: int, groups: list) -> str:
    """
        Generates a group or lookaround around a random sub-pattern.

        :param rng: The random source.
        :param depth: How many more levels of nesting are allowed.
        :param groups: The capturing groups created so far (appended to).

        :returns: The group's pattern text.
    """
    opener = rng.choice(GROUP_OPENERS)
    if opener in ("(?<=", "(?<!"):
        body = rng.choice(LOOKBEHIND_BODIES)
    else:
        body = generate_pattern(rng=rng, depth=depth - 1, groups=groups)
        if rng.random() < 0.3:
            alternative = generate_pattern(rng=rng, depth=depth - 1, groups=groups)
            body = body + "|" + alternative
    if opener == "(":
        groups.append(1)
    text = opener + body + ")"
    return text


def generate_pattern(rng: random.Random, depth: int, groups: list) -> str:
    """
        Generates a random pattern of one to three quantified atoms.

        :param rng: The random source.
        :param depth: How many more levels of nesting are allowed.
        :param groups: The capturing groups created so far (appended to).

        :returns: The pattern text.
    """
    count = rng.randint(1, 3)
    parts = []
    for _ in range(count):
        roll = rng.random()
        if depth > 0 and roll < 0.3:
            atom = generate_group(rng=rng, depth=depth, groups=groups)
        elif roll < 0.36 and len(groups) > 0:
            group_number = rng.randint(1, len(groups))
            atom = "\\" + str(group_number)
        elif roll < 0.4 and len(groups) > 0:
            group_number = rng.randint(1, len(groups))
            atom = "(?(" + str(group_number) + ")a|b)"
        else:
            atom = rng.choice(ATOMS)
        quantifier = rng.choice(QUANTIFIERS)
        if is_zero_width(atom=atom):
            quantifier = ""
        parts.append(atom + quantifier)
    text = "".join(parts)
    return text


def generate_script(seed: int, count: int, depth: int) -> str:
    """
        Builds the Python test script with count random cases.

        :param seed: The random seed.
        :param count: The number of patterns.
        :param depth: The maximum group nesting depth.

        :returns: The script source.
    """
    rng = random.Random(seed)
    lines = ["import re", "cases = ["]
    for _ in range(count):
        groups = []
        pattern = generate_pattern(rng=rng, depth=depth, groups=groups)
        flags = rng.choice(FLAG_CHOICES)
        subjects = []
        for _ in range(3):
            length = rng.randint(0, 10)
            subject = "".join(rng.choice(SUBJECT_ALPHABET) for _ in range(length))
            subjects.append(subject)
        lines.append("    ({!r}, {}, {!r}),".format(pattern, flags, subjects))
    lines.append("]")
    lines.extend(RUNNER_LINES)
    script = "\n".join(lines) + "\n"
    return script


def run_script(command: list, timeout: int) -> list:
    """
        Runs a command and returns its output lines (stdout then stderr).

        :param command: The command and its arguments.
        :param timeout: Seconds before the run is abandoned.

        :returns: The output lines.
        :raises: subprocess.TimeoutExpired
    """
    completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    output = completed.stdout + completed.stderr
    lines = output.splitlines()
    return lines


def loup_python_command(requested_loup: str, requested_bin: str, repo_root: str) -> list:
    """
        The command that runs a script on loup-python: the native build
        (--bin, else build/loup-python), or `loup run` with the self-hosted
        driver given by --loup. Stage0 (~/.loup/bin/loup) is never used.

        :param requested_loup: The --loup path, or "".
        :param requested_bin: The --bin path, or "".
        :param repo_root: The repository root.

        :returns: The command, without the script.
        :raises: FileNotFoundError
    """
    if requested_loup != "":
        main_loup = os.path.join(repo_root, "src", "main.loup")
        command = [requested_loup, "run", main_loup]
        return command
    native = requested_bin
    if native == "":
        native = os.path.join(repo_root, "build", "loup-python")
    if not os.path.exists(native):
        err_msg_lines = ["No loup-python to run."]
        err_msg_lines.append("SEARCHED: {}".format(native))
        err_msg_lines.append("Build it with tools/build_native.sh, or pass --bin PATH or --loup PATH (the self-hosted driver).")
        err_msg = os.linesep.join(err_msg_lines)
        raise FileNotFoundError(err_msg)
    command = [native]
    return command


def main() -> int:
    """
        Generates, runs and compares one fuzz batch.

        :returns: 0 when the outputs agree, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description="Differential fuzzing of loup-python's re module against CPython.")
    parser.add_argument("--seed", type=int, default=1, help="random seed")
    parser.add_argument("--count", type=int, default=150, help="number of patterns")
    parser.add_argument("--depth", type=int, default=2, help="maximum group nesting")
    parser.add_argument("--loup", default="", help="self-hosted loup driver: run the sources with `loup run`")
    parser.add_argument("--bin", default="", help="native loup-python (default: build/loup-python)")
    parser.add_argument("--keep", default="", help="directory to keep the script and outputs in")
    parser.add_argument("--timeout", type=int, default=900, help="seconds allowed per run")
    args = parser.parse_args()

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    command = loup_python_command(requested_loup=args.loup, requested_bin=args.bin, repo_root=repo_root)
    script = generate_script(seed=args.seed, count=args.count, depth=args.depth)

    work_dir = args.keep
    if work_dir == "":
        work_dir = tempfile.mkdtemp(prefix="fuzz_regex_")
    os.makedirs(work_dir, exist_ok=True)
    script_path = os.path.join(work_dir, "fuzz_{}.py".format(args.seed))
    with open(script_path, "w", encoding="utf-8") as handle:
        handle.write(script)

    expected = run_script(command=[sys.executable, script_path], timeout=args.timeout)
    actual = run_script(command=command + [script_path], timeout=args.timeout)

    differences = 0
    total = max(len(expected), len(actual))
    for index in range(total):
        want = expected[index] if index < len(expected) else "<missing>"
        got = actual[index] if index < len(actual) else "<missing>"
        if want != got:
            differences += 1
            print("line {}:".format(index + 1))
            print("  cpython: {}".format(want))
            print("  loup:    {}".format(got))

    print("seed {}: {} differing lines of {} (script: {})".format(args.seed, differences, len(expected), script_path))
    status = 0
    if differences > 0:
        status = 1
    return status


if __name__ == "__main__":
    exit_status = main()
    sys.exit(exit_status)
