
class IntermediateCodeGenerator:
    def __init__(self, tokens):
        self.tokens = tokens
        self.intermediate_code = []
        self.temp_count = 1

    def new_temp(self):
        temp = f"t{self.temp_count}"
        self.temp_count += 1
        return temp

    def generate(self):
        i = 0

        while i < len(self.tokens):
            token = self.tokens[i]
            value = token["value"]

            # Skip class and method structure
            if value == "class":
                i += 2
                continue

            if value in ("public", "private", "protected", "static"):
                i += 1
                continue

            # Skip method declarations and their parameters
            if (
                value in (
                    "int", "float", "double", "char",
                    "bool", "void", "String"
                )
                and i + 2 < len(self.tokens)
                and self.tokens[i + 1]["type"] == "IDENTIFIER"
                and self.tokens[i + 2]["value"] == "("
            ):
                i += 3
                depth = 1

                while i < len(self.tokens) and depth > 0:
                    if self.tokens[i]["value"] == "(":
                        depth += 1
                    elif self.tokens[i]["value"] == ")":
                        depth -= 1
                    i += 1

                continue

            # Variable declarations
            if value in (
                "int", "float", "double", "char",
                "bool", "String"
            ):
                if i + 1 >= len(self.tokens):
                    break

                variable = self.tokens[i + 1]["value"]
                i += 2

                if i < len(self.tokens) and self.tokens[i]["value"] == "=":
                    i += 1
                    expression = []

                    while i < len(self.tokens) and self.tokens[i]["value"] != ";":
                        expression.append(self.tokens[i]["value"])
                        i += 1

                    temp = self.new_temp()

                    self.intermediate_code.append(
                        f"{temp} = {' '.join(expression)}"
                    )

                    self.intermediate_code.append(
                        f"{variable} = {temp}"
                    )

                continue

            # Variable assignments
            if (
                token["type"] == "IDENTIFIER"
                and i + 1 < len(self.tokens)
                and self.tokens[i + 1]["value"] == "="
            ):
                variable = value
                i += 2
                expression = []

                while i < len(self.tokens) and self.tokens[i]["value"] != ";":
                    expression.append(self.tokens[i]["value"])
                    i += 1

                temp = self.new_temp()

                self.intermediate_code.append(
                    f"{temp} = {' '.join(expression)}"
                )

                self.intermediate_code.append(
                    f"{variable} = {temp}"
                )

                continue

            i += 1

        return self.intermediate_code
