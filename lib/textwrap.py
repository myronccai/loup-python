"""
    Text wrapping and filling, following CPython 3.12's textwrap module. The
    word splitting that CPython does with regular expressions is done by hand
    with the same rules.
"""

__all__ = ["TextWrapper", "wrap", "fill", "dedent", "indent", "shorten"]

_WHITESPACE = "\t\n\x0b\x0c\r "


def _is_letter(ch: str) -> bool:
    result = ch.isalpha()
    return result


def _is_word_char(ch: str) -> bool:
    result = ch.isalnum() or ch == "_"
    return result


def _is_word_punct(ch: str) -> bool:
    result = _is_word_char(ch=ch) or ch in "!\"'&.,?"
    return result


def _split_word(word: str) -> list:
    """
        Splits a run of non-whitespace at hyphens and em-dashes the way
        TextWrapper.wordsep_re does.

        :param word: The non-whitespace run.

        :returns: The pieces.
    """
    pieces = []
    n = len(word)
    start = 0
    i = 0
    while i < n:
        ch = word[i]
        if ch == "-" and i > start:
            dashes = i
            while dashes < n and word[dashes] == "-":
                dashes += 1
            if dashes - i >= 2:
                if _is_word_punct(ch=word[i - 1]) and dashes < n and _is_word_char(ch=word[dashes]):
                    pieces.append(word[start:i])
                    pieces.append(word[i:dashes])
                    start = dashes
                i = dashes
                continue
            before_ok = (i >= 2 and _is_letter(ch=word[i - 1]) and _is_letter(ch=word[i - 2])) or \
                        (i >= 3 and _is_letter(ch=word[i - 1]) and word[i - 2] == "-" and _is_letter(ch=word[i - 3]))
            after_ok = False
            if i + 1 < n and _is_letter(ch=word[i + 1]):
                if i + 2 < n and _is_letter(ch=word[i + 2]):
                    after_ok = True
                elif i + 3 < n and word[i + 2] == "-" and _is_letter(ch=word[i + 3]):
                    after_ok = True
            if before_ok and after_ok:
                pieces.append(word[start:i + 1])
                start = i + 1
        i += 1
    if start < n:
        pieces.append(word[start:])
    return pieces


class TextWrapper:
    """
        Formats paragraphs to a given width.
    """

    def __init__(self, width: int = 70, initial_indent: str = "", subsequent_indent: str = "",
                 expand_tabs: bool = True, replace_whitespace: bool = True,
                 fix_sentence_endings: bool = False, break_long_words: bool = True,
                 drop_whitespace: bool = True, break_on_hyphens: bool = True, tabsize: int = 8,
                 *, max_lines: object = None, placeholder: str = " [...]"):
        self.width = width
        self.initial_indent = initial_indent
        self.subsequent_indent = subsequent_indent
        self.expand_tabs = expand_tabs
        self.replace_whitespace = replace_whitespace
        self.fix_sentence_endings = fix_sentence_endings
        self.break_long_words = break_long_words
        self.drop_whitespace = drop_whitespace
        self.break_on_hyphens = break_on_hyphens
        self.tabsize = tabsize
        self.max_lines = max_lines
        self.placeholder = placeholder

    def _munge_whitespace(self, text: str) -> str:
        if self.expand_tabs:
            text = text.expandtabs(self.tabsize)
        if self.replace_whitespace:
            for ch in "\t\n\x0b\x0c\r":
                text = text.replace(ch, " ")
        return text

    def _split(self, text: str) -> list:
        """
            Splits text into whitespace runs and words (hyphenated words in
            pieces when break_on_hyphens is set).
        """
        chunks = []
        n = len(text)
        i = 0
        while i < n:
            j = i
            if text[i] in _WHITESPACE:
                while j < n and text[j] in _WHITESPACE:
                    j += 1
                chunks.append(text[i:j])
            else:
                while j < n and text[j] not in _WHITESPACE:
                    j += 1
                word = text[i:j]
                if self.break_on_hyphens:
                    chunks.extend(_split_word(word=word))
                else:
                    chunks.append(word)
            i = j
        return chunks

    def _fix_sentence_endings(self, chunks: list) -> None:
        i = 0
        while i < len(chunks) - 1:
            chunk = chunks[i]
            ends = False
            if chunks[i + 1] == " " and len(chunk) >= 2:
                tail = chunk
                if tail[-1] in "\"'":
                    tail = tail[:-1]
                ends = len(tail) >= 2 and tail[-1] in ".!?" and tail[-2].islower()
            if ends:
                chunks[i + 1] = "  "
                i += 2
            else:
                i += 1
        return

    def _handle_long_word(self, reversed_chunks: list, cur_line: list, cur_len: int, width: int) -> None:
        if width < 1:
            space_left = 1
        else:
            space_left = width - cur_len
        if self.break_long_words:
            end = space_left
            chunk = reversed_chunks[-1]
            if self.break_on_hyphens and len(chunk) > space_left:
                hyphen = chunk.rfind("-", 0, space_left)
                if hyphen > 0 and any(c != "-" for c in chunk[:hyphen]):
                    end = hyphen + 1
            cur_line.append(chunk[:end])
            reversed_chunks[-1] = chunk[end:]
        elif len(cur_line) == 0:
            cur_line.append(reversed_chunks.pop())
        return

    def _wrap_chunks(self, chunks: list) -> list:
        lines = []
        if self.width <= 0:
            err_msg = f"invalid width {self.width!r} (must be > 0)"
            raise ValueError(err_msg)
        if self.max_lines is not None:
            if self.max_lines > 1:
                indent_text = self.subsequent_indent
            else:
                indent_text = self.initial_indent
            if len(indent_text) + len(self.placeholder.lstrip()) > self.width:
                raise ValueError("placeholder too large for max width")
        chunks.reverse()
        while len(chunks) > 0:
            cur_line = []
            cur_len = 0
            indent_text = self.subsequent_indent if len(lines) > 0 else self.initial_indent
            width = self.width - len(indent_text)
            if self.drop_whitespace and chunks[-1].strip() == "" and len(lines) > 0:
                del chunks[-1]
            while len(chunks) > 0:
                length = len(chunks[-1])
                if cur_len + length <= width:
                    cur_line.append(chunks.pop())
                    cur_len += length
                else:
                    break
            if len(chunks) > 0 and len(chunks[-1]) > width:
                self._handle_long_word(reversed_chunks=chunks, cur_line=cur_line, cur_len=cur_len, width=width)
                cur_len = sum(len(c) for c in cur_line)
            if self.drop_whitespace and len(cur_line) > 0 and cur_line[-1].strip() == "":
                cur_len -= len(cur_line[-1])
                del cur_line[-1]
            if len(cur_line) == 0:
                continue
            fits = (self.max_lines is None or len(lines) + 1 < self.max_lines or
                    (len(chunks) == 0 or (self.drop_whitespace and len(chunks) == 1 and chunks[0].strip() == ""))
                    and cur_len <= width)
            if fits:
                lines.append(indent_text + "".join(cur_line))
                continue
            placed = False
            while len(cur_line) > 0:
                if cur_line[-1].strip() != "" and cur_len + len(self.placeholder) <= width:
                    cur_line.append(self.placeholder)
                    lines.append(indent_text + "".join(cur_line))
                    placed = True
                    break
                cur_len -= len(cur_line[-1])
                del cur_line[-1]
            if not placed:
                if len(lines) > 0:
                    prev_line = lines[-1].rstrip()
                    if len(prev_line) + len(self.placeholder) <= self.width:
                        lines[-1] = prev_line + self.placeholder
                        break
                lines.append(indent_text + self.placeholder.lstrip())
            break
        return lines

    def _split_chunks(self, text: str) -> list:
        text = self._munge_whitespace(text=text)
        result = self._split(text=text)
        return result

    def wrap(self, text: str) -> list:
        """
            Wraps text into a list of lines of at most width characters.
        """
        chunks = self._split_chunks(text=text)
        if self.fix_sentence_endings:
            self._fix_sentence_endings(chunks=chunks)
        result = self._wrap_chunks(chunks=chunks)
        return result

    def fill(self, text: str) -> str:
        """
            Wraps text and joins the lines with newlines.
        """
        lines = self.wrap(text=text)
        result = "\n".join(lines)
        return result


def wrap(text: str, width: int = 70, **kwargs: object) -> list:
    """
        Wraps one paragraph into lines of at most width characters.
    """
    wrapper = TextWrapper(width=width, **kwargs)
    result = wrapper.wrap(text=text)
    return result


def fill(text: str, width: int = 70, **kwargs: object) -> str:
    """
        Wraps one paragraph and returns it as a single string.
    """
    wrapper = TextWrapper(width=width, **kwargs)
    result = wrapper.fill(text=text)
    return result


def shorten(text: str, width: int, **kwargs: object) -> str:
    """
        Collapses whitespace and truncates text to fit width.
    """
    wrapper = TextWrapper(width=width, max_lines=1, **kwargs)
    collapsed = " ".join(text.strip().split())
    result = wrapper.fill(text=collapsed)
    return result


def _leading_ws(line: str) -> str:
    i = 0
    while i < len(line) and line[i] in " \t":
        i += 1
    result = line[:i]
    return result


def dedent(text: str) -> str:
    """
        Removes common leading whitespace from every line; whitespace-only
        lines are normalized to empty lines.
    """
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if line != "" and line.strip(" \t") == "":
            lines[index] = ""
    margin = None
    for line in lines:
        if line == "":
            continue
        lead = _leading_ws(line=line)
        if lead == line:
            continue
        if margin is None:
            margin = lead
        elif lead.startswith(margin):
            pass
        elif margin.startswith(lead):
            margin = lead
        else:
            common = 0
            for a, b in zip(margin, lead):
                if a != b:
                    break
                common += 1
            margin = margin[:common]
    if margin is not None and margin != "":
        lines = [line[len(margin):] if line.startswith(margin) else line for line in lines]
    result = "\n".join(lines)
    return result


def indent(text: str, prefix: str, predicate: object = None) -> str:
    """
        Adds prefix to the lines selected by predicate (default: lines that
        are not whitespace-only).
    """
    out = []
    for line in text.splitlines(True):
        if predicate is None:
            selected = line.strip() != ""
        else:
            selected = predicate(line)
        out.append(prefix + line if selected else line)
    result = "".join(out)
    return result
