
DATA_TYPES = {
    "int", "float", "double", "char",
    "bool", "String"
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
                self.check_variable(token)

    def skip_method(self, position):
        # Skip method name and opening parenthesis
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

            # Handle function or method declarations
            if (
                value in DATA_TYPES or value == "void"
            ) and i + 2 < len(self.tokens):

                if (
                    self.tokens[i + 1]["type"] == "IDENTIFIER"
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

                # Check initialized variables
                if i < len(self.tokens) and self.tokens[i]["value"] == "=":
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

            i += 1

        return "Semantic analysis successful!"
