
import ast


class TargetCodeGenerator:

    def generate_expression(self, expression, target_code):
        try:
            tree = ast.parse(expression, mode="eval")
            return self.generate_node(tree.body, target_code)

        except (SyntaxError, ValueError):
            target_code.append(f"LOAD {expression}")
            return

    def generate_node(self, node, target_code):

        # Numeric or string constants
        if isinstance(node, ast.Constant):
            target_code.append(f"LOAD_CONST {node.value}")
            return

        # Variable names
        if isinstance(node, ast.Name):
            target_code.append(f"LOAD {node.id}")
            return

        # Arithmetic operations
        if isinstance(node, ast.BinOp):

            self.generate_node(node.left, target_code)
            self.generate_node(node.right, target_code)

            operators = {
                ast.Add: "ADD",
                ast.Sub: "SUB",
                ast.Mult: "MUL",
                ast.Div: "DIV",
                ast.Mod: "MOD"
            }

            operation = operators.get(type(node.op))

            if operation:
                target_code.append(operation)
            else:
                target_code.append("UNKNOWN_OPERATION")

            return

        # Negative numbers
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            self.generate_node(node.operand, target_code)
            target_code.append("NEG")
            return

        target_code.append("EVALUATE_EXPRESSION")

    def generate(self, intermediate_code):
        target_code = []

        for instruction in intermediate_code:
            instruction = instruction.strip()

            # Handle labels
            if instruction.endswith(":"):
                label = instruction[:-1]
                target_code.append(f"LABEL {label}")
                continue

            # Handle conditional jumps
            if instruction.startswith("IF_FALSE "):
                parts = instruction[len("IF_FALSE "):].split(" GOTO ", 1)

                if len(parts) == 2:
                    condition = parts[0].strip()
                    label = parts[1].strip()

                    target_code.append(f"EVAL_CONDITION {condition}")
                    target_code.append(f"JUMP_IF_FALSE {label}")

                continue

            # Handle unconditional jumps
            if instruction.startswith("GOTO "):
                label = instruction[len("GOTO "):].strip()
                target_code.append(f"JUMP {label}")
                continue

            # Handle print statements
            if instruction.startswith("PRINT "):
                value = instruction[len("PRINT "):].strip()
                target_code.append(f"PRINT {value}")
                continue

            # Handle assignments
            if "=" in instruction:
                variable, expression = instruction.split("=", 1)

                variable = variable.strip()
                expression = expression.strip()

                self.generate_expression(expression, target_code)

                target_code.append(f"STORE {variable}")

        return target_code
