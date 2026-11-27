
DATA_TYPES = {
    "int", "float", "double", "char",
    "bool", "String", "string"
}

BUILT_IN_IDENTIFIERS = {
    "cout", "cin", "endl", "printf", "scanf",
    "System", "out", "print", "println",
    "main", "std"
}


class SemanticAnalyzer:
    def __init__(self, tokens):
        self.tokens = tokens
        self.symbol_table = {}

    def error(self, message, token):
        raise ValueError(
            f"Semantic Error: {message} at line {token['line']}"
        )

    def check_variable(self, token):
        name = token["value"]

        if name not in self.symbol_table:
            self.error(
                f"Variable '{name}' used before declaration",
                token
            )

    def check_expression(self, start, end):
        for token in self.tokens[start:end]:
            if token["type"] == "IDENTIFIER":
                if token["value"] not in BUILT_IN_IDENTIFIERS:
                    self.check_variable(token)

    def skip_method(self, position):
        position += 2
        depth = 1

        while position < len(self.tokens) and depth > 0:
            value = self.tokens[position]["value"]

            if value == "(":
                depth += 1
            elif value == ")":
                depth -= 1

            position += 1

        return position

    def analyze(self):
        i = 0

        while i < len(self.tokens):
            token = self.tokens[i]
            value = token["value"]

            # Skip preprocessor directives
            if token["type"] == "PREPROCESSOR":
                i += 1
                continue

            # Handle function declarations
            if (
                (value in DATA_TYPES or value == "void")
                and i + 2 < len(self.tokens)
                and self.tokens[i + 1]["type"] == "IDENTIFIER"
                and self.tokens[i + 2]["value"] == "("
            ):
                i = self.skip_method(i + 1)
                continue

            # Handle variable declarations
            if value in DATA_TYPES:

                if i + 1 >= len(self.tokens):
                    self.error("Missing variable name", token)

                variable = self.tokens[i + 1]

                if variable["type"] != "IDENTIFIER":
                    self.error("Invalid variable declaration", variable)

                name = variable["value"]

                if name in self.symbol_table:
                    self.error(
                        f"Variable '{name}' already declared",
                        variable
                    )

                self.symbol_table[name] = value
                i += 2

                # Check initialization expression
                if (
                    i < len(self.tokens)
                    and self.tokens[i]["value"] == "="
                ):
                    i += 1
                    start = i

                    while (
                        i < len(self.tokens)
                        and self.tokens[i]["value"] != ";"
                    ):
                        i += 1

                    self.check_expression(start, i)

                continue

            # Handle variable assignments
            if (
                token["type"] == "IDENTIFIER"
                and i + 1 < len(self.tokens)
                and self.tokens[i + 1]["value"] == "="
            ):
                if value not in BUILT_IN_IDENTIFIERS:
                    self.check_variable(token)

                i += 2
                start = i

                while (
                    i < len(self.tokens)
                    and self.tokens[i]["value"] != ";"
                ):
                    i += 1

                self.check_expression(start, i)
                continue

            # Handle print statements: cout, printf, System.out.print
            if value in {"cout", "printf", "print", "println"}:
                start = i + 1

                while (
                    i < len(self.tokens)
                    and self.tokens[i]["value"] != ";"
                ):
                    i += 1

                self.check_expression(start, i)
                i += 1
                continue

            # Handle if conditions
            if value == "if" and i + 1 < len(self.tokens):
                if self.tokens[i + 1]["value"] == "(":
                    start = i + 2
                    j = start
                    depth = 1

                    while j < len(self.tokens) and depth > 0:
                        current = self.tokens[j]["value"]

                        if current == "(":
                            depth += 1
                        elif current == ")":
                            depth -= 1

                        j += 1

                    self.check_expression(start, j - 1)
                    i = j
                    continue

            i += 1

        return "Semantic analysis successful!"
