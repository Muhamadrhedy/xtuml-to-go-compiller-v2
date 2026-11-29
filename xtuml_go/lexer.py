
"""Small lexer used by the educational xtUML subset parser."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int
    column: int


SYMBOLS = set("{}():=,+-#~[]<>*/%!&|")

KEYWORDS = {
    "class", "abstract", "state_machine", "state", "initial",
    "transition", "action", "extends", "package", "as",
    "association", "if", "then", "else", "end", "while",
    "do", "return", "for", "returns", "guard", "entry", "exit",
}


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i, line, col = 0, 1, 1

    while i < len(source):
        ch = source[i]

        # Whitespace
        if ch in " \t\r":
            i += 1
            col += 1
            continue

        # Newline
        if ch == "\n":
            tokens.append(Token("NEWLINE", "\\n", line, col))
            i += 1
            line += 1
            col = 1
            continue

        # Comments: // and '
        if source.startswith("//", i) or ch == "'":
            while i < len(source) and source[i] != "\n":
                i += 1
                col += 1
            continue

        # Directives: @start, @state-machine, etc.
        if ch == "@":
            start, start_col = i, col
            i += 1
            col += 1

            while i < len(source) and (
                source[i].isascii()
                and (source[i].isalnum() or source[i] in "_-")
            ):
                i += 1
                col += 1

            if i == start + 1:
                raise SyntaxError(
                    f"Baris {line}, kolom {start_col}: "
                    "directive tidak boleh kosong."
                )

            tokens.append(
                Token("DIRECTIVE", source[start:i], line, start_col)
            )
            continue

        # Multi-character operators and relationships
        matched = next(
            (
                op for op in (
                    "->", "..", "==", "!=", "<=", ">=", "&&", "||"
                )
                if source.startswith(op, i)
            ),
            None,
        )

        if matched:
            kind = "REL" if matched in ("->", "..") else "OP"
            tokens.append(Token(kind, matched, line, col))
            i += len(matched)
            col += len(matched)
            continue

        # Numbers
        if ch.isdigit():
            start, start_col = i, col

            while i < len(source) and source[i].isascii() and source[i].isdigit():
                i += 1
                col += 1

            # Reject malformed identifiers such as 123abc
            if i < len(source) and (
                source[i].isascii()
                and (source[i].isalpha() or source[i] == "_")
            ):
                raise SyntaxError(
                    f"Baris {line}, kolom {i + 1}: "
                    "identifier tidak boleh diawali angka."
                )

            tokens.append(
                Token("NUMBER", source[start:i], line, start_col)
            )
            continue

        # Single-character symbols
        if ch in SYMBOLS:
            tokens.append(Token(ch, ch, line, col))
            i += 1
            col += 1
            continue

        # Identifiers: [A-Za-z_][A-Za-z0-9_]*
        if ch.isascii() and (ch.isalpha() or ch == "_"):
            start, start_col = i, col

            while i < len(source):
                current = source[i]

                if current.isascii() and (
                    current.isalnum() or current == "_"
                ):
                    i += 1
                    col += 1
                else:
                    break

            value = source[start:i]
            kind = value.upper() if value.lower() in KEYWORDS else "IDENT"

            tokens.append(Token(kind, value, line, start_col))
            continue

        # Reject unsupported characters
        raise SyntaxError(
            f"Baris {line}, kolom {col}: karakter tidak dikenal {ch!r}."
        )

    tokens.append(Token("EOF", "", line, col))
    return tokens
