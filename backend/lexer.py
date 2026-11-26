
import re

# Keywords used in our simplified C, C++, and Java compiler
KEYWORDS = {
    "int", "float", "double", "char", "void",
    "if", "else", "return", "while", "for",
    "break", "continue", "bool", "true", "false",
    "public", "private", "static", "class",
    "String", "new", "using", "namespace",
    "include", "const"
}

# Token patterns
TOKEN_SPECIFICATION = [
    ("PREPROCESSOR", r"[ \t]*\#[^\r\n]*"),
    ("COMMENT",     r"//[^\n]*|/\*[\s\S]*?\*/"),
    ("STRING",      r'"(?:\\.|[^"\\])*"'),
    ("CHAR",        r"'(?:\\.|[^'\\])*'"),
    ("NUMBER",      r"\d+(?:\.\d+)?"),
    ("IDENTIFIER",  r"[a-zA-Z_][a-zA-Z0-9_]*"),

    # Added << and >> for C++ cout and cin
    ("OPERATOR",    r"==|!=|<=|>=|<<|>>|\+\+|--|&&|\|\||\+=|-=|[+\-*/%=<>!]"),

    ("SYMBOL",      r"[(){}\[\];,.]"),
    ("WHITESPACE",  r"\s+"),
    ("UNKNOWN",     r".")
]

# Combine all patterns into one regular expression
TOKEN_REGEX = re.compile(
    "|".join(
        f"(?P<{name}>{pattern})"
        for name, pattern in TOKEN_SPECIFICATION
    )
)


def tokenize(source_code):

    tokens = []
    line = 1
    column = 1

    for match in TOKEN_REGEX.finditer(source_code):

        token_type = match.lastgroup
        token_value = match.group()

        token_line = line
        token_column = column

        # Update line and column positions
        line_breaks = token_value.count("\n")

        if line_breaks:
            line += line_breaks
            column = len(token_value) - token_value.rfind("\n")
        else:
            column += len(token_value)

        # Ignore spaces and comments
        if token_type in ("WHITESPACE", "COMMENT"):
            continue

        # Check for invalid characters
        if token_type == "UNKNOWN":
            raise ValueError(
                f"Invalid character '{token_value}' "
                f"at line {token_line}, column {token_column}"
            )

        # Identify keywords
        if token_type == "IDENTIFIER" and token_value in KEYWORDS:
            token_type = "KEYWORD"

        # Store recognized token
        tokens.append({
            "type": token_type,
            "value": token_value,
            "line": token_line,
            "column": token_column
        })

    return tokens
