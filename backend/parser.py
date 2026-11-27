
class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.position = 0
        self.brace_depth = 0

    def current_token(self):
        if self.position < len(self.tokens):
            return self.tokens[self.position]
        return None

    def match(self, value):
        token = self.current_token()

        if token and token["value"] == value:
            self.position += 1
            return True

        return False

    def match_type(self, token_type):
        token = self.current_token()

        if token and token["type"] == token_type:
            self.position += 1
            return True

        return False

    def error(self, message):
        token = self.current_token()

        if token:
            raise SyntaxError(
                f"{message} at line {token['line']}, "
                f"column {token['column']}"
            )

        raise SyntaxError(f"{message} at end of input")

    def skip_balanced(self, opening, closing):
        if not self.match(opening):
            self.error(f"Expected '{opening}'")

        depth = 1

        while self.current_token() and depth > 0:
            value = self.current_token()["value"]

            if value == opening:
                depth += 1
            elif value == closing:
                depth -= 1

            self.position += 1

        if depth != 0:
            self.error(f"Expected '{closing}'")

    def skip_until(self, value):
        depth = 0

        while self.current_token():
            current = self.current_token()["value"]

            if current == value and depth == 0:
                self.position += 1
                return

            if current == "(":
                depth += 1
            elif current == ")":
                depth -= 1

            self.position += 1

        self.error(f"Expected '{value}'")

    # Read a single value, including unary + and -
    def parse_value(self):
        token = self.current_token()

        if not token:
            self.error("Expected a value")

        # Unary plus or minus
        if token["value"] in ("+", "-"):
            self.position += 1

            if not self.current_token():
                self.error("Expected a value after unary operator")

            self.parse_value()
            return

        # Parenthesized expression
        if token["value"] == "(":
            self.position += 1
            self.expression()

            if not self.match(")"):
                self.error("Expected ')'")

            return

        # Normal value
        if token["type"] in (
            "IDENTIFIER",
            "NUMBER",
            "STRING",
            "CHAR"
        ):
            self.position += 1
            return

        self.error("Expected a value")

    # Parse arithmetic expressions
    def expression(self):
        self.parse_value()

        while True:
            token = self.current_token()

            if not token:
                break

            operator = token["value"]

            if (
                token["type"] == "OPERATOR"
                and operator in ("+", "-", "*", "/", "%")
            ):
                self.position += 1
                self.parse_value()
            else:
                break

    def declaration(self):
        self.position += 1

        if not self.match_type("IDENTIFIER"):
            self.error("Expected a variable name")

        if self.match("="):
            self.expression()

        if not self.match(";"):
            self.error("Expected ';' after declaration")

    def assignment(self):
        self.position += 2

        self.expression()

        if not self.match(";"):
            self.error("Expected ';' after assignment")

    def function_declaration(self):
        self.position += 1

        if not self.match_type("IDENTIFIER"):
            self.error("Expected function name")

        self.skip_balanced("(", ")")

        if not self.match("{"):
            self.error("Expected '{' after function declaration")

    def print_statement(self):
        token = self.current_token()

        if token["value"] == "printf":
            self.position += 1
            self.skip_balanced("(", ")")

            if not self.match(";"):
                self.error("Expected ';' after printf")

        elif token["value"] == "cout":
            self.position += 1

            if not self.match("<<"):
                self.error("Expected '<<' after cout")

            while self.current_token():
                if self.match(";"):
                    return

                self.position += 1

            self.error("Expected ';' after cout")

        elif token["value"] == "System":
            self.position += 1

            if not self.match("."):
                self.error("Expected '.' after System")

            if not self.match("out"):
                self.error("Expected out")

            if not self.match("."):
                self.error("Expected '.' after out")

            if not self.match("println") and not self.match("print"):
                self.error("Expected println or print")

            self.skip_balanced("(", ")")

            if not self.match(";"):
                self.error("Expected ';' after print statement")

    def if_statement(self):
        self.position += 1

        if not self.match("("):
            self.error("Expected '(' after if")

        self.skip_balanced("(", ")")

        if not self.match("{"):
            self.error("Expected '{' after if condition")

    def parse(self):
        while self.current_token():
            token = self.current_token()
            value = token["value"]

            if token["type"] == "PREPROCESSOR":
                self.position += 1

            elif value == "using":
                self.position += 1

                if not self.match("namespace"):
                    self.error("Expected namespace")

                if not self.match_type("IDENTIFIER"):
                    self.error("Expected namespace name")

                if not self.match(";"):
                    self.error("Expected ';' after namespace")

            elif value == "class":
                self.position += 1

                if not self.match_type("IDENTIFIER"):
                    self.error("Expected class name")

                if not self.match("{"):
                    self.error("Expected '{' after class name")

            elif value in (
                "public",
                "private",
                "protected",
                "static"
            ):
                self.position += 1

                if self.match(":"):
                    continue

            elif value in (
                "int",
                "float",
                "double",
                "char",
                "bool",
                "void",
                "String"
            ):
                if (
                    self.position + 2 < len(self.tokens)
                    and self.tokens[self.position + 1]["type"] == "IDENTIFIER"
                    and self.tokens[self.position + 2]["value"] == "("
                ):
                    self.function_declaration()
                else:
                    self.declaration()

            elif value == "if":
                self.if_statement()

            elif value == "else":
                self.position += 1

                if not self.match("{"):
                    self.error("Expected '{' after else")

            elif value in ("printf", "cout", "System"):
                self.print_statement()

            elif value == "return":
                self.position += 1

                if not self.match(";"):
                    self.expression()

                    if not self.match(";"):
                        self.error("Expected ';' after return")

            elif value == "{":
                self.position += 1

            elif value == "}":
                self.position += 1

            elif (
                token["type"] == "IDENTIFIER"
                and self.position + 1 < len(self.tokens)
                and self.tokens[self.position + 1]["value"] == "="
            ):
                self.assignment()

            else:
                self.error("Unexpected token")

        return "Syntax analysis successful!"
