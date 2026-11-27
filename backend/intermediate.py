
class IntermediateCodeGenerator:

    DATA_TYPES = {
        "int", "float", "double", "char",
        "bool", "String", "string", "void"
    }

    def __init__(self, tokens):
        self.tokens = tokens
        self.intermediate_code = []
        self.temp_count = 1
        self.label_count = 1
        self.position = 0

    def new_temp(self):
        temp = f"t{self.temp_count}"
        self.temp_count += 1
        return temp

    def new_label(self):
        label = f"L{self.label_count}"
        self.label_count += 1
        return label

    def current(self):
        if self.position < len(self.tokens):
            return self.tokens[self.position]["value"]
        return None

    def value(self, position=None):
        if position is None:
            position = self.position

        if 0 <= position < len(self.tokens):
            return self.tokens[position]["value"]

        return None

    def match(self, expected):
        if self.current() == expected:
            self.position += 1
            return True
        return False

    def read_group(self):
        if not self.match("("):
            return []

        result = []
        depth = 1

        while self.position < len(self.tokens) and depth > 0:
            token = self.tokens[self.position]["value"]
            self.position += 1

            if token == "(":
                depth += 1
            elif token == ")":
                depth -= 1

                if depth == 0:
                    break

            result.append(token)

        return result

    def read_until_semicolon(self):
        result = []
        depth = 0

        while self.position < len(self.tokens):
            token = self.current()

            if token == ";" and depth == 0:
                self.position += 1
                break

            if token == "(":
                depth += 1
            elif token == ")":
                depth -= 1

            result.append(token)
            self.position += 1

        return result

    def expression_text(self, tokens):
        return " ".join(tokens).strip()

    def make_assignment(self, variable, expression):
        expression = self.expression_text(expression)

        if not expression:
            return

        temp = self.new_temp()

        self.intermediate_code.append(
            f"{temp} = {expression}"
        )

        self.intermediate_code.append(
            f"{variable} = {temp}"
        )

    def parse_declaration(self):
        self.position += 1  # Skip data type

        if self.position >= len(self.tokens):
            return

        variable = self.current()

        if variable is None:
            return

        self.position += 1

        if self.match("="):
            expression = self.read_until_semicolon()
            self.make_assignment(variable, expression)

        else:
            self.read_until_semicolon()

    def parse_assignment(self):
        variable = self.current()
        self.position += 1

        if not self.match("="):
            return

        expression = self.read_until_semicolon()
        self.make_assignment(variable, expression)

    def parse_print(self):

        # C++ cout
        if self.current() == "cout":
            self.position += 1
            parts = []

            while self.current() == "<<":
                self.position += 1

                part = []

                while (
                    self.position < len(self.tokens)
                    and self.current() not in ("<<", ";")
                ):
                    part.append(self.current())
                    self.position += 1

                if part:
                    parts.append(part)

            self.match(";")

            for part in parts:
                text = self.expression_text(part)

                if text == "endl":
                    self.intermediate_code.append(
                        'PRINT "\\n"'
                    )
                else:
                    self.intermediate_code.append(
                        f"PRINT {text}"
                    )

            return

        # C printf
        if self.current() == "printf":
            self.position += 1
            arguments = self.read_group()
            self.match(";")

            self.intermediate_code.append(
                f"PRINT {self.expression_text(arguments)}"
            )
            return

        # Java System.out.print / println
        if self.current() == "System":
            self.position += 1

            # Skip .out.
            while self.position < len(self.tokens):
                if self.current() in ("print", "println"):
                    break
                self.position += 1

            print_type = self.current()

            if print_type in ("print", "println"):
                self.position += 1

                arguments = self.read_group()
                self.match(";")

                self.intermediate_code.append(
                    f"PRINT {self.expression_text(arguments)}"
                )

                if print_type == "println":
                    self.intermediate_code.append(
                        'PRINT "\\n"'
                    )

            return

    def parse_block(self):
        if not self.match("{"):
            return

        self.parse_sequence(stop_at_brace=True)
        self.match("}")

    def parse_if(self):
        self.position += 1

        condition = self.read_group()
        condition_text = self.expression_text(condition)

        false_label = self.new_label()
        end_label = self.new_label()

        self.intermediate_code.append(
            f"IF_FALSE {condition_text} GOTO {false_label}"
        )

        if self.current() == "{":
            self.parse_block()
        else:
            self.parse_sequence(stop_at_brace=False, single_statement=True)

        if self.match("else"):
            self.intermediate_code.append(
                f"GOTO {end_label}"
            )

            self.intermediate_code.append(
                f"{false_label}:"
            )

            if self.current() == "{":
                self.parse_block()
            else:
                self.parse_sequence(
                    stop_at_brace=False,
                    single_statement=True
                )

            self.intermediate_code.append(
                f"{end_label}:"
            )

        else:
            self.intermediate_code.append(
                f"{false_label}:"
            )

    def parse_function(self):
        # Skip return type and function name
        self.position += 2

        # Skip function parameters
        self.read_group()

        if self.current() == "{":
            self.parse_block()

    def skip_statement(self):
        self.read_until_semicolon()

    def parse_sequence(
        self,
        stop_at_brace=False,
        single_statement=False
    ):
        while self.position < len(self.tokens):

            token = self.current()

            if token is None:
                break

            if token == "}":
                if stop_at_brace:
                    break

                self.position += 1
                continue

            if token == ";":
                self.position += 1
                continue

            if token == "#":
                self.position += 1
                continue

            # Preprocessor directives
            if self.tokens[self.position].get("type") == "PREPROCESSOR":
                self.position += 1
                continue

            # C++ namespace
            if token == "using":
                self.skip_statement()

            # Class declaration
            elif token == "class":
                self.position += 1

                while (
                    self.position < len(self.tokens)
                    and self.current() != "{"
                ):
                    self.position += 1

                if self.current() == "{":
                    self.position += 1
                    self.parse_sequence(stop_at_brace=True)
                    self.match("}")

            # Conditional statement
            elif token == "if":
                self.parse_if()

            # Print statements
            elif token in ("cout", "printf", "System"):
                self.parse_print()

            # Return statement
            elif token == "return":
                self.skip_statement()

            # Opening block
            elif token == "{":
                self.parse_block()

            # Access modifiers and Java modifiers
            elif token in (
                "public", "private", "protected",
                "static", "final"
            ):
                self.position += 1

            # Variable declaration or function
            elif token in self.DATA_TYPES:

                if (
                    self.position + 2 < len(self.tokens)
                    and self.tokens[self.position + 2]["value"] == "("
                ):
                    self.parse_function()

                else:
                    self.parse_declaration()

            # Variable assignment
            elif (
                self.position + 1 < len(self.tokens)
                and self.tokens[self.position + 1]["value"] == "="
            ):
                self.parse_assignment()

            else:
                self.position += 1

            if single_statement:
                break

    def generate(self):
        self.position = 0
        self.intermediate_code = []
        self.temp_count = 1
        self.label_count = 1

        self.parse_sequence()

        return self.intermediate_code
