
import ast
import operator


# Supported arithmetic operations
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

        # Check whether the value is a number
        if isinstance(node, ast.Constant):
            if type(node.value) in (int, float):
                return node.value
            return None

        # Handle arithmetic expressions
        if isinstance(node, ast.BinOp):
            operation = OPERATORS.get(type(node.op))

            if operation is None:
                return None

            left = self.evaluate_expression(node.left)
            right = self.evaluate_expression(node.right)

            if left is None or right is None:
                return None

            try:
                return operation(left, right)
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

            if "=" in instruction:
                variable, expression = instruction.split("=", 1)

                expression = expression.strip()

                optimized_expression = self.fold_constants(
                    expression
                )

                optimized_code.append(
                    f"{variable.strip()} = {optimized_expression}"
                )

            else:
                optimized_code.append(instruction)

        return optimized_code
