
import ast
import operator


OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}


class CodeOptimizer:

    def evaluate_expression(self, node):

        if isinstance(node, ast.Constant):
            if type(node.value) in (int, float):
                return node.value
            return None

        if isinstance(node, ast.BinOp):
            operation = OPERATORS.get(type(node.op))

            if operation is None:
                return None

            left = self.evaluate_expression(node.left)
            right = self.evaluate_expression(node.right)

            if left is None or right is None:
                return None

            try:
                result = operation(left, right)

                if isinstance(result, float) and not result.is_integer():
                    return result

                return result

            except (ZeroDivisionError, OverflowError):
                return None

        return None

    def fold_constants(self, expression):

        try:
            tree = ast.parse(expression, mode="eval")
            result = self.evaluate_expression(tree.body)

            if result is not None:
                return str(result)

        except (SyntaxError, TypeError, ValueError):
            pass

        return expression

    def optimize(self, intermediate_code):

        optimized_code = []

        for instruction in intermediate_code:

            instruction = instruction.strip()

            # Preserve labels
            if instruction.endswith(":"):
                optimized_code.append(instruction)
                continue

            # Preserve conditional jumps
            if instruction.startswith("IF_FALSE "):
                optimized_code.append(instruction)
                continue

            # Preserve unconditional jumps
            if instruction.startswith("GOTO "):
                optimized_code.append(instruction)
                continue

            # Preserve print instructions
            if instruction.startswith("PRINT "):
                optimized_code.append(instruction)
                continue

            # Optimize assignments
            if "=" in instruction:
                variable, expression = instruction.split("=", 1)

                optimized_expression = self.fold_constants(
                    expression.strip()
                )

                optimized_code.append(
                    f"{variable.strip()} = {optimized_expression}"
                )

            else:
                optimized_code.append(instruction)

        return optimized_code
