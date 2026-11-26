
class TargetCodeGenerator:

    def generate(self, optimized_code):

        target_code = []

        for instruction in optimized_code:

            if "=" not in instruction:
                continue

            variable, value = instruction.split("=", 1)

            variable = variable.strip()
            value = value.strip()

            # Load a constant value
            if value.replace(".", "", 1).isdigit():
                target_code.append(f"LOAD_CONST {value}")

            # Load the value of another variable
            else:
                target_code.append(f"LOAD {value}")

            # Store the value in the destination variable
            target_code.append(f"STORE {variable}")

        return target_code
