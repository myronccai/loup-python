"""
    loup-python's version of CPython's C module _tokenize: TokenizerIter,
    which the tokenize module reads tokens from. CPython 3.12 moved Python's
    tokenizer into C; this is the pure-Python tokenizer of CPython 3.11's
    Lib/tokenize.py, adapted to TokenizerIter's interface (a readline
    callable, an optional encoding, extra_tokens) and to 3.14's template
    string prefixes.

    It gives a whole f-string or t-string as one STRING token, where the C
    tokenizer gives FSTRING_START, FSTRING_MIDDLE and FSTRING_END (and the
    TSTRING_* tokens) around the tokens of each replacement field.
"""

import re
import itertools

_COMMENT = 65
_NL = 66
_ERRORTOKEN = 67
_NAME = 1
_NUMBER = 2
_STRING = 3
_NEWLINE = 4
_INDENT = 5
_DEDENT = 6
_OP = 55
_ENDMARKER = 0
# FSTRING_START, FSTRING_MIDDLE and FSTRING_END are 59, 60 and 61, the
# TSTRING ones 62, 63 and 64: a frame keeps the START number.
_FSTRING_START = 59
_TSTRING_START = 62


def _group(*choices):
    return '(' + '|'.join(choices) + ')'


def _any(*choices):
    return _group(*choices) + '*'


def _maybe(*choices):
    return _group(*choices) + '?'


def _all_string_prefixes():
    """
        Every string prefix, in every order and case ("" included).

        :returns: The set of prefixes.
    """
    valid = ['b', 'r', 'u', 'f', 't', 'br', 'fr', 'tr']
    result = {''}
    for prefix in valid:
        for perm in itertools.permutations(prefix):
            for cased in itertools.product(*[(c, c.upper()) for c in perm]):
                result.add(''.join(cased))
    return result


_Whitespace = r'[ \f\t]*'
_Comment = r'#[^\r\n]*'
# CPython's tokenizer reads any non-ASCII character as part of a name (a
# combining accent included; the parser checks identifiers later).
_Name = r'(?:\w|[^\x00-\x7f])+'

_Hexnumber = r'0[xX](?:_?[0-9a-fA-F])+'
_Binnumber = r'0[bB](?:_?[01])+'
_Octnumber = r'0[oO](?:_?[0-7])+'
_Decnumber = r'(?:0(?:_?0)*|[1-9](?:_?[0-9])*)'
_Intnumber = _group(_Hexnumber, _Binnumber, _Octnumber, _Decnumber)
_Exponent = r'[eE][-+]?[0-9](?:_?[0-9])*'
_Pointfloat = _group(r'[0-9](?:_?[0-9])*\.(?:[0-9](?:_?[0-9])*)?',
                     r'\.[0-9](?:_?[0-9])*') + _maybe(_Exponent)
_Expfloat = r'[0-9](?:_?[0-9])*' + _Exponent
_Floatnumber = _group(_Pointfloat, _Expfloat)
_Imagnumber = _group(r'[0-9](?:_?[0-9])*[jJ]', _Floatnumber + r'[jJ]')
_Number = _group(_Imagnumber, _Floatnumber, _Intnumber)

_StringPrefix = _group(*sorted(_all_string_prefixes(), key=len, reverse=True))

# The tail end of a ' string, " string, ''' string and """ string.
_Single = r"[^'\\]*(?:\\.[^'\\]*)*'"
_Double = r'[^"\\]*(?:\\.[^"\\]*)*"'
_Single3 = r"[^'\\]*(?:(?:\\.|'(?!''))[^'\\]*)*'''"
_Double3 = r'[^"\\]*(?:(?:\\.|"(?!""))[^"\\]*)*"""'
_Triple = _group(_StringPrefix + "'''", _StringPrefix + '"""')

# The operators and their exact token types (token.EXACT_TOKEN_TYPES; the C
# module needs no token module, and neither does this one).
_EXACT_TYPES = {
    '!': 54, '!=': 28, '%': 24, '%=': 40, '&': 19, '&=': 41, '(': 7, ')': 8, '*': 16, '**': 35,
    '**=': 46, '*=': 38, '+': 14, '+=': 36, ',': 12, '-': 15, '-=': 37, '->': 51, '.': 23, '...': 52,
    '/': 17, '//': 47, '//=': 48, '/=': 39, ':': 11, ':=': 53, ';': 13, '<': 20, '<<': 33, '<<=': 44,
    '<=': 29, '=': 22, '==': 27, '>': 21, '>=': 30, '>>': 34, '>>=': 45, '@': 49, '@=': 50, '[': 9,
    ']': 10, '^': 32, '^=': 43, '{': 25, '|': 18, '|=': 42, '}': 26, '~': 31,
}
# Longest first, so that == is not read as two =.
_Special = _group(*map(re.escape, sorted(_EXACT_TYPES, reverse=True)))
_Funny = _group(r'\r?\n', _Special)

# The first (or only) line of a ' or " string.
_ContStr = _group(_StringPrefix + r"'[^\n'\\]*(?:\\.[^\n'\\]*)*" + _group("'", r'\\\r?\n'),
                  _StringPrefix + r'"[^\n"\\]*(?:\\.[^\n"\\]*)*' + _group('"', r'\\\r?\n'))
_PseudoExtras = _group(r'\\\r?\n|\Z', _Comment, _Triple)
_PseudoToken = _Whitespace + _group(_PseudoExtras, _Number, _Funny, _ContStr, _Name)

_endpats = {}
for _prefix in _all_string_prefixes():
    _endpats[_prefix + "'"] = _Single
    _endpats[_prefix + '"'] = _Double
    _endpats[_prefix + "'''"] = _Single3
    _endpats[_prefix + '"""'] = _Double3
del _prefix

_single_quoted = set()
_triple_quoted = set()
for _t in _all_string_prefixes():
    for _u in (_t + '"', _t + "'"):
        _single_quoted.add(_u)
    for _u in (_t + '"""', _t + "'''"):
        _triple_quoted.add(_u)
del _t, _u

# The start of an f-string or a t-string (PEP 701, PEP 750): its prefix
# and opening quotes.
_FStringStart = r'([rRfFtTbBuU]{1,2})(\'\'\'|"""|\'|")'
_FSTRING_PREFIXES = {'f', 't', 'fr', 'rf', 'tr', 'rt'}

_TABSIZE = 8
_compiled = {}


def _compile(expr):
    """
        A compiled regular expression, from a cache.

        :param expr: The pattern.

        :returns: The compiled pattern.
    """
    pattern = _compiled.get(expr)
    if pattern is None:
        pattern = re.compile(expr, re.UNICODE)
        _compiled[expr] = pattern
    return pattern


def _syntax_error(msg, lineno, offset):
    """
        The SyntaxError the C tokenizer raises (tokenize turns it into
        TokenError).

        :param msg: The message.
        :param lineno: Its line.
        :param offset: Its column.

        :returns: The exception.
    """
    error = SyntaxError(msg)
    error.filename = "<string>"
    error.lineno = lineno
    error.offset = offset
    return error


def _in_text(frame):
    """
        True when an f-string frame is reading text (its body or a format
        spec), False when it is inside a replacement field's expression.

        :param frame: The frame.

        :returns: Whether it reads text.
    """
    modes = frame["modes"]
    if len(modes) == 0:
        return True
    result = modes[-1][0] == "spec"
    return result


def _add_text(frame, text, line, lnum, col):
    """
        Adds text to the frame's pending FSTRING_MIDDLE, which starts at
        the first text added.

        :param frame: The frame.
        :param text: The text.
        :param line: The current line.
        :param lnum: Its number.
        :param col: The text's column.
    """
    if frame["tstart"] is None:
        frame["tstart"] = (lnum, col)
        frame["tlines"] = line
    frame["text"] += text
    return


def _middle(frame, line, lnum, col, force):
    """
        The pending FSTRING_MIDDLE (or TSTRING_MIDDLE) token, ending at
        col, or None when it is empty and not forced (CPython gives an
        empty one only before the closing brace of a format spec). Its line
        is every line it spans.

        :param frame: The frame.
        :param line: The current line.
        :param lnum: Its number.
        :param col: The end column.
        :param force: Whether an empty one is given.

        :returns: The token or None.
    """
    text = frame["text"]
    start = frame["tstart"]
    token_line = frame["tlines"]
    frame["text"] = ""
    frame["tstart"] = None
    frame["tlines"] = ""
    if start is None:
        if not force:
            return None
        start = (lnum, col)
        token_line = line
    token = (frame["base"] + 1, text, start, (lnum, col), token_line)
    return token


def _scan_text(frame, line, pos, lnum):
    """
        Reads an f-string's text (its body, or a format spec) from pos,
        yielding its tokens, until a replacement field opens, a format
        spec's field closes, the string ends or the line does.

        :param frame: The frame.
        :param line: The line.
        :param pos: Where to start.
        :param lnum: The line's number.

        :returns: (the position after, "field", "close", "end" or "eol").
        :raises: SyntaxError
    """
    quote = frame["quote"]
    raw = frame["raw"]
    spec = len(frame["modes"]) > 0
    letter = "f" if frame["base"] == _FSTRING_START else "t"
    n = len(line)
    i = pos
    while i < n:
        ch = line[i]
        if line.startswith(quote, i):
            if spec:
                raise _syntax_error(f"{letter}-string: expecting '}}'", lnum, i + 1)
            token = _middle(frame, line, lnum, i, False)
            if token is not None:
                yield token
            yield (frame["base"] + 2, quote, (lnum, i), (lnum, i + len(quote)), line)
            return i + len(quote), "end"
        if ch == "\\":
            following = line[i + 1:i + 2]
            if not raw and following == "N" and line[i + 2:i + 3] == "{":
                # A named escape, \N{...}: its braces are not a field.
                close = line.find("}", i + 3)
                if close < 0:
                    close = n - 1
                _add_text(frame, line[i:close + 1], line, lnum, i)
                i = close + 1
                token = _middle(frame, line, lnum, i, False)
                if token is not None:
                    yield token
                continue
            if following in ("{", "}", ""):
                _add_text(frame, ch, line, lnum, i)
                i += 1
                continue
            # An escape, a backslash-newline included.
            _add_text(frame, line[i:i + 2], line, lnum, i)
            i += 2
            continue
        if ch in "\r\n":
            if len(quote) == 1:
                start_line, start_col = frame["start"]
                raise _syntax_error(f"unterminated {letter}-string literal (detected at line {lnum})",
                                    start_line, start_col + 1)
            _add_text(frame, line[i:], line, lnum, i)
            i = n
            break
        if ch == "{":
            if not spec and line[i + 1:i + 2] == "{":
                _add_text(frame, "{", line, lnum, i)
                yield _middle(frame, line, lnum, i + 1, True)
                i += 2
                continue
            token = _middle(frame, line, lnum, i, False)
            if token is not None:
                yield token
            yield (_OP, "{", (lnum, i), (lnum, i + 1), line)
            frame["modes"].append(["expr", 0])
            return i + 1, "field"
        if ch == "}":
            if spec:
                yield _middle(frame, line, lnum, i, True)
                yield (_OP, "}", (lnum, i), (lnum, i + 1), line)
                frame["modes"].pop()
                return i + 1, "close"
            if line[i + 1:i + 2] == "}":
                _add_text(frame, "}", line, lnum, i)
                yield _middle(frame, line, lnum, i + 1, True)
                i += 2
                continue
            raise _syntax_error(f"{letter}-string: single '}}' is not allowed", lnum, i + 1)
        _add_text(frame, ch, line, lnum, i)
        i += 1
    return i, "eol"


def _generate(readline, encoding):
    """
        The tokens of the source readline gives, as 5-tuples (type, string,
        start, end, line), with comments and NL tokens.
    """
    lnum = parenlev = continued = 0
    numchars = '0123456789'
    contstr, needcont = '', 0
    contline = None
    strstart = (0, 0)
    endprog = None
    indents = [0]
    last_line = ''
    line = ''
    # The f-strings and t-strings being read, innermost last.
    fstack = []
    while True:
        try:
            last_line = line
            line = readline()
        except StopIteration:
            line = ''
        if encoding is not None and isinstance(line, bytes):
            line = line.decode(encoding)
        lnum += 1
        pos, maximum = 0, len(line)

        if contstr:
            if not line:
                raise _syntax_error(f"unterminated triple-quoted string literal (detected at line {lnum - 1})",
                                    strstart[0], strstart[1] + 1)
            endmatch = endprog.match(line)
            if endmatch:
                pos = end = endmatch.end(0)
                yield (_STRING, contstr + line[:end], strstart, (lnum, end), contline + line)
                contstr, needcont = '', 0
                contline = None
            elif needcont and line[-2:] != '\\\n' and line[-3:] != '\\\r\n':
                yield (_ERRORTOKEN, contstr + line, strstart, (lnum, len(line)), contline)
                contstr = ''
                contline = None
                continue
            else:
                contstr = contstr + line
                contline = contline + line
                continue

        elif len(fstack) > 0 and _in_text(fstack[-1]):
            # More of an f-string's text (a triple-quoted one, or one
            # continued with a backslash).
            frame = fstack[-1]
            if not line:
                letter = "f" if frame["base"] == _FSTRING_START else "t"
                start_line, start_col = frame["start"]
                raise _syntax_error(f"unterminated triple-quoted {letter}-string literal (detected at line {lnum - 1})",
                                    start_line, start_col + 1)
            if frame["tstart"] is not None:
                frame["tlines"] += line
            continued = 0

        elif parenlev == 0 and not continued:
            if not line:
                break
            column = 0
            while pos < maximum:
                if line[pos] == ' ':
                    column += 1
                elif line[pos] == '\t':
                    column = (column // _TABSIZE + 1) * _TABSIZE
                elif line[pos] == '\f':
                    column = 0
                else:
                    break
                pos += 1
            if pos == maximum:
                break

            if line[pos] in '#\r\n':
                if line[pos] == '#':
                    comment_token = line[pos:].rstrip('\r\n')
                    yield (_COMMENT, comment_token, (lnum, pos), (lnum, pos + len(comment_token)), line)
                    pos += len(comment_token)
                yield (_NL, line[pos:], (lnum, pos), (lnum, len(line)), line)
                continue

            if column > indents[-1]:
                indents.append(column)
                yield (_INDENT, line[:pos], (lnum, 0), (lnum, pos), line)
            while column < indents[-1]:
                if column not in indents:
                    raise IndentationError(
                        "unindent does not match any outer indentation level",
                        ("<tokenize>", lnum, pos, line))
                indents = indents[:-1]
                yield (_DEDENT, '', (lnum, pos), (lnum, pos), line)

        else:
            if not line:
                raise _syntax_error("unexpected EOF in multi-line statement", lnum - 1, 0)
            continued = 0

        while pos < maximum:
            if len(fstack) > 0 and _in_text(fstack[-1]):
                pos, state = yield from _scan_text(fstack[-1], line, pos, lnum)
                if state == "field":
                    parenlev += 1
                elif state == "close":
                    parenlev -= 1
                elif state == "end":
                    fstack.pop()
                continue
            pseudomatch = _compile(_PseudoToken).match(line, pos)
            if pseudomatch:
                start, end = pseudomatch.span(1)
                spos, epos, pos = (lnum, start), (lnum, end), end
                if start == end:
                    continue
                token, initial = line[start:end], line[start]

                fstart = _compile(_FStringStart).match(line, start)
                if fstart is not None and fstart.group(1).lower() in _FSTRING_PREFIXES:
                    prefix, quote = fstart.group(1), fstart.group(2)
                    lowered = prefix.lower()
                    base = _TSTRING_START if "t" in lowered else _FSTRING_START
                    pos = fstart.end(0)
                    fstack.append({"base": base, "quote": quote, "raw": "r" in lowered, "modes": [],
                                   "text": "", "tstart": None, "tlines": "", "start": (lnum, start)})
                    yield (base, prefix + quote, spos, (lnum, pos), line)
                    continue

                if len(fstack) > 0:
                    # Inside a replacement field: its closing brace and a
                    # format spec's colon are the f-string's (at bracket
                    # depth 0, where ":=" is a colon too).
                    mode = fstack[-1]["modes"][-1]
                    if initial == "}" and mode[1] == 0:
                        yield (_OP, "}", spos, epos, line)
                        fstack[-1]["modes"].pop()
                        parenlev -= 1
                        continue
                    if initial == ":" and mode[1] == 0:
                        pos = start + 1
                        yield (_OP, ":", spos, (lnum, pos), line)
                        mode[0] = "spec"
                        continue
                    if initial in "([{":
                        mode[1] += 1
                    elif initial in ")]}":
                        mode[1] -= 1

                if (initial in numchars or
                        (initial == '.' and token != '.' and token != '...')):
                    yield (_NUMBER, token, spos, epos, line)
                elif initial in '\r\n':
                    if parenlev > 0:
                        yield (_NL, token, spos, epos, line)
                    else:
                        yield (_NEWLINE, token, spos, epos, line)
                elif initial == '#':
                    yield (_COMMENT, token, spos, epos, line)
                elif token in _triple_quoted:
                    endprog = _compile(_endpats[token])
                    endmatch = endprog.match(line, pos)
                    if endmatch:
                        pos = endmatch.end(0)
                        token = line[start:pos]
                        yield (_STRING, token, spos, (lnum, pos), line)
                    else:
                        strstart = (lnum, start)
                        contstr = line[start:]
                        contline = line
                        break
                elif (initial in _single_quoted or
                      token[:2] in _single_quoted or
                      token[:3] in _single_quoted):
                    if token[-1] == '\n':
                        strstart = (lnum, start)
                        endprog = _compile(_endpats.get(initial) or
                                           _endpats.get(token[1]) or
                                           _endpats.get(token[2]))
                        contstr, needcont = line[start:], 1
                        contline = line
                        break
                    else:
                        yield (_STRING, token, spos, epos, line)
                elif initial.isidentifier() or ord(initial) >= 128:
                    yield (_NAME, token, spos, epos, line)
                elif initial == '\\':
                    continued = 1
                else:
                    if initial in '([{':
                        parenlev += 1
                    elif initial in ')]}':
                        parenlev -= 1
                    yield (_OP, token, spos, epos, line)
            else:
                # A character no token starts with. CPython 3.15's C
                # tokenizer (extra_tokens) skips the blanks before it,
                # gives a run of non-ASCII characters as a NAME ("€") and
                # anything else as a one-character OP ("$", "?", "`").
                ch = line[pos]
                if ch in ' \t\f':
                    pos += 1
                    continue
                if ch in '"\'':
                    # A string with no closing quote on its line (one that
                    # ends an f-string's field early is the field's error).
                    if len(fstack) > 0 and fstack[-1]["quote"][0] == ch:
                        letter = "f" if fstack[-1]["base"] == _FSTRING_START else "t"
                        raise _syntax_error(f"{letter}-string: expecting '}}'", lnum, pos + 1)
                    raise _syntax_error(f"unterminated string literal (detected at line {lnum})", lnum, pos + 1)
                if ord(ch) >= 128:
                    end = pos + 1
                    while end < maximum and (ord(line[end]) >= 128 or line[end].isalnum() or line[end] == '_'):
                        end += 1
                    yield (_NAME, line[pos:end], (lnum, pos), (lnum, end), line)
                    pos = end
                    continue
                yield (_OP, ch, (lnum, pos), (lnum, pos + 1), line)
                pos += 1

    # An implicit NEWLINE when the input does not end with one.
    if last_line and last_line[-1] not in '\r\n' and not last_line.strip().startswith("#"):
        yield (_NEWLINE, '', (lnum - 1, len(last_line)), (lnum - 1, len(last_line) + 1), '')
    for indent in indents[1:]:
        yield (_DEDENT, '', (lnum, 0), (lnum, 0), '')
    yield (_ENDMARKER, '', (lnum, 0), (lnum, 0), '')


class TokenizerIter:
    """
        The tokens of Python source, read with a readline callable: str
        lines, or bytes lines decoded with encoding. With extra_tokens, as
        tokenize uses it, comments and NL tokens are included and operators
        have the type OP; without, they are left out and operators carry
        their exact type, as the parser sees them.
    """

    def __init__(self, readline, *, extra_tokens=None, encoding=None):
        if extra_tokens is None:
            raise TypeError("tokenizeriter() missing required argument 'extra_tokens' (pos 2)")
        self._tokens = _generate(readline, encoding)
        self._extra = extra_tokens

    def __iter__(self):
        return self

    def __next__(self):
        while True:
            token = next(self._tokens)
            if self._extra is True:
                return token
            kind = token[0]
            if kind == _COMMENT or kind == _NL:
                continue
            if kind == _OP:
                kind = _EXACT_TYPES.get(token[1], _OP)
                token = (kind,) + token[1:]
            return token
