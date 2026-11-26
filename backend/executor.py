import re
import subprocess
import tempfile
from pathlib import Path

from lexer import tokenize


class FallbackExecutionError(Exception):
    """Raised when the fallback interpreter encounters an unsupported or invalid construct."""


class _ReturnSignal(Exception):
    """Internal control-flow signal for return statements in main()."""

    def __init__(self, value=0):
        super().__init__()
        self.value = value


_NUMERIC_TYPES = {"int", "float", "double", "char", "bool"}
_UNSUPPORTED_KEYWORDS = {"while", "for", "do", "switch", "case", "break", "continue", "class", "struct"}
_PRINTF_SPEC_RE = re.compile(r"%(%|(?:\.(\d+))?(?:l)?([difucs]))")


def _unescape_literal(raw):
    """Decode standard C/C++ escape sequences inside string or char literals."""
    escapes = {
        "n": "\n",
        "t": "\t",
        "r": "\r",
        "\\": "\\",
        '"': '"',
        "'": "'",
        "0": "\0",
    }
    out = []
    i = 0
    while i < len(raw):
        if raw[i] == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            out.append(escapes.get(nxt, nxt))
            i += 2
        else:
            out.append(raw[i])
            i += 1
    return "".join(out)


def _to_number(value, line):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str) and len(value) == 1:
        return ord(value)
    raise FallbackExecutionError(f"Expected numeric value at line {line}.")


def _coerce_type(var_type, value, line):
    if var_type == "int":
        return int(_to_number(value, line))
    if var_type in ("float", "double"):
        return float(_to_number(value, line))
    if var_type == "bool":
        return bool(value)
    if var_type == "char":
        if isinstance(value, str) and len(value) == 1:
            return value
        return chr(int(_to_number(value, line)) % 256)
    return value


def _format_cout_value(value):
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


class SafeCFallbackInterpreter:
    """Safe, eval-free interpreter for CodeNova's simplified C/C++ subset."""

    def __init__(self, tokens, language):
        self.tokens = tokens
        self.language = language
        self.pos = 0
        self.scopes = [{}]
        self.output_parts = []

    def current(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def peek(self, offset=1):
        idx = self.pos + offset
        if 0 <= idx < len(self.tokens):
            return self.tokens[idx]
        return None

    def match(self, value):
        tok = self.current()
        if tok and tok["value"] == value:
            self.pos += 1
            return tok
        return None

    def expect(self, value, message=None):
        tok = self.current()
        if tok and tok["value"] == value:
            self.pos += 1
            return tok
        if tok:
            raise FallbackExecutionError(
                message or f"Expected '{value}' near '{tok['value']}' at line {tok['line']}."
            )
        raise FallbackExecutionError(message or f"Expected '{value}' at end of input.")

    def _lookup_scope(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope
        return None

    def _get_var(self, name, line):
        scope = self._lookup_scope(name)
        if scope is None:
            raise FallbackExecutionError(f"Variable '{name}' used before declaration at line {line}.")
        return scope[name]["value"]

    def _declare_var(self, var_type, name, value, line):
        current_scope = self.scopes[-1]
        if name in current_scope:
            raise FallbackExecutionError(f"Variable '{name}' already declared in this scope at line {line}.")
        current_scope[name] = {
            "type": var_type,
            "value": _coerce_type(var_type, value, line),
        }

    def _assign_var(self, name, op, rhs, line):
        scope = self._lookup_scope(name)
        if scope is None:
            raise FallbackExecutionError(f"Variable '{name}' used before declaration at line {line}.")
        entry = scope[name]
        if op == "=":
            new_val = rhs
        elif op == "+=":
            new_val = _to_number(entry["value"], line) + _to_number(rhs, line)
        elif op == "-=":
            new_val = _to_number(entry["value"], line) - _to_number(rhs, line)
        else:
            raise FallbackExecutionError(f"Unsupported assignment operator '{op}' at line {line}.")
        entry["value"] = _coerce_type(entry["type"], new_val, line)

    def run(self):
        """Parse top-level wrapper and execute main()."""
        main_found = False

        while self.current():
            tok = self.current()
            val = tok["value"]

            if tok["type"] == "PREPROCESSOR":
                if not val.lstrip().startswith("#include"):
                    raise FallbackExecutionError(
                        f"Unsupported preprocessor directive '{val.strip()}' at line {tok['line']}."
                    )
                self.pos += 1
                continue

            if val == "using":
                if self.language != "cpp":
                    raise FallbackExecutionError(f"'using' is only supported in C++ at line {tok['line']}.")
                self.pos += 1
                self.expect("namespace")
                ns = self.current()
                if not ns or ns["type"] != "IDENTIFIER":
                    raise FallbackExecutionError(f"Expected namespace name at line {tok['line']}.")
                self.pos += 1
                self.expect(";")
                continue

            if val in ("int", "void") and self.peek(1) and self.peek(1)["value"] == "main":
                if main_found:
                    raise FallbackExecutionError("Multiple 'main' definitions are not supported.")
                main_found = True
                self.pos += 2
                self.expect("(")
                if self.current() and self.current()["value"] == "void":
                    self.pos += 1
                self.expect(")", "Function parameters in 'main' are not supported by the fallback interpreter.")
                return_code = 0
                main_body_start = self.pos
                try:
                    self._exec_block()
                except _ReturnSignal as ret:
                    return_code = ret.value
                    self.pos = main_body_start
                    self.expect("{")
                    self._skip_balanced("{", "}")
                continue

            raise FallbackExecutionError(
                f"Unsupported top-level construct '{val}' at line {tok['line']}. "
                "Only '#include', 'using namespace std;', and 'main()' are supported."
            )

        if not main_found:
            raise FallbackExecutionError("No 'main()' entry point found.")

        return "".join(self.output_parts), return_code

    def _exec_block(self):
        self.expect("{")
        self.scopes.append({})
        try:
            while self.current() and self.current()["value"] != "}":
                self._exec_statement()
            self.expect("}")
        finally:
            self.scopes.pop()

    def _exec_statement_or_block(self):
        if self.current() and self.current()["value"] == "{":
            self._exec_block()
        else:
            self._exec_statement()

    def _exec_statement(self):
        tok = self.current()
        if not tok:
            raise FallbackExecutionError("Unexpected end of input.")

        val = tok["value"]

        if val == ";":
            self.pos += 1
            return

        if val == "{":
            self._exec_block()
            return

        if val in _UNSUPPORTED_KEYWORDS:
            raise FallbackExecutionError(
                f"Unsupported construct '{val}' at line {tok['line']}."
            )

        if val in _NUMERIC_TYPES:
            self._exec_declaration()
            return

        if val == "if":
            self._exec_if()
            return

        if val == "return":
            self.pos += 1
            ret_val = 0
            if not self.match(";"):
                expr_val = self._eval_expr()
                ret_val = int(_to_number(expr_val, tok["line"]))
                self.expect(";")
            raise _ReturnSignal(ret_val)

        if val == "cout":
            if self.language != "cpp":
                raise FallbackExecutionError(f"'cout' is only supported in C++ at line {tok['line']}.")
            self._exec_cout()
            return

        if val == "printf":
            self._exec_printf()
            return

        if tok["type"] == "IDENTIFIER":
            nxt = self.peek(1)
            if nxt and nxt["value"] in ("=", "+=", "-="):
                self.pos += 2
                rhs = self._eval_expr()
                self.expect(";")
                self._assign_var(val, nxt["value"], rhs, tok["line"])
                return
            if nxt and nxt["value"] == "(":
                raise FallbackExecutionError(
                    f"Unsupported function call '{val}(...)' at line {tok['line']}."
                )

        raise FallbackExecutionError(
            f"Unsupported statement near '{val}' at line {tok['line']}."
        )

    def _exec_declaration(self):
        type_tok = self.current()
        var_type = type_tok["value"]
        self.pos += 1

        while True:
            name_tok = self.current()
            if not name_tok or name_tok["type"] != "IDENTIFIER":
                line = name_tok["line"] if name_tok else type_tok["line"]
                raise FallbackExecutionError(f"Expected variable name at line {line}.")
            self.pos += 1

            if self.current() and self.current()["value"] == "[":
                raise FallbackExecutionError(
                    f"Arrays are not supported by the fallback interpreter (line {name_tok['line']})."
                )

            if self.match("="):
                val = self._eval_expr()
            else:
                default_values = {
                    "int": 0,
                    "float": 0.0,
                    "double": 0.0,
                    "bool": False,
                    "char": "\0",
                }
                val = default_values[var_type]

            self._declare_var(var_type, name_tok["value"], val, name_tok["line"])

            if not self.match(","):
                break

        self.expect(";")

    def _exec_if(self):
        self.expect("if")
        self.expect("(")
        condition = self._eval_expr()
        self.expect(")")

        if condition:
            self._exec_statement_or_block()
            # Skip any trailing else / else-if chain without executing it
            while self.match("else"):
                if self.current() and self.current()["value"] == "if":
                    self.pos += 1
                    self.expect("(")
                    self._skip_balanced("(", ")")
                    self._skip_statement_or_block()
                else:
                    self._skip_statement_or_block()
                    break
        else:
            self._skip_statement_or_block()
            if self.match("else"):
                if self.current() and self.current()["value"] == "if":
                    self._exec_if()
                else:
                    self._exec_statement_or_block()

    def _skip_balanced(self, open_sym, close_sym):
        depth = 1
        while self.current() and depth > 0:
            val = self.current()["value"]
            if val == open_sym:
                depth += 1
            elif val == close_sym:
                depth -= 1
            self.pos += 1
        if depth != 0:
            raise FallbackExecutionError(f"Unmatched '{open_sym}'.")

    def _skip_statement_or_block(self):
        tok = self.current()
        if not tok:
            raise FallbackExecutionError("Unexpected end of input in conditional branch.")
        if tok["value"] == "{":
            self.pos += 1
            self._skip_balanced("{", "}")
            return
        if tok["value"] == "if":
            self.pos += 1
            self.expect("(")
            self._skip_balanced("(", ")")
            self._skip_statement_or_block()
            if self.match("else"):
                self._skip_statement_or_block()
            return
        while self.current() and self.current()["value"] != ";":
            self.pos += 1
        self.expect(";")

    def _exec_cout(self):
        cout_tok = self.expect("cout")
        if not self.match("<<"):
            raise FallbackExecutionError(f"Expected '<<' after 'cout' at line {cout_tok['line']}.")

        while True:
            tok = self.current()
            if not tok:
                raise FallbackExecutionError(f"Expected ';' after 'cout' at line {cout_tok['line']}.")
            if tok["value"] == "endl" and self._lookup_scope("endl") is None:
                self.pos += 1
                self.output_parts.append("\n")
            else:
                val = self._eval_expr()
                self.output_parts.append(_format_cout_value(val))

            if self.match("<<"):
                continue
            self.expect(";")
            break

    def _exec_printf(self):
        printf_tok = self.expect("printf")
        self.expect("(")
        fmt_tok = self.current()
        if not fmt_tok or fmt_tok["type"] != "STRING":
            raise FallbackExecutionError(
                f"'printf' requires a format string literal as first argument at line {printf_tok['line']}."
            )
        self.pos += 1
        fmt_str = _unescape_literal(fmt_tok["value"][1:-1])

        args = []
        while self.match(","):
            args.append(self._eval_expr())
        self.expect(")")
        self.expect(";")

        self.output_parts.append(self._format_printf(fmt_str, args, printf_tok["line"]))

    def _format_printf(self, fmt_str, args, line):
        result = []
        last_end = 0
        arg_idx = 0

        for match in _PRINTF_SPEC_RE.finditer(fmt_str):
            if "%" in fmt_str[last_end:match.start()]:
                raise FallbackExecutionError(f"Unsupported printf format specifier at line {line}.")
            result.append(fmt_str[last_end:match.start()])
            last_end = match.end()

            full_spec = match.group(1)
            precision = match.group(2)
            conv = match.group(3)

            if full_spec == "%":
                result.append("%")
                continue

            if arg_idx >= len(args):
                raise FallbackExecutionError(f"Not enough arguments for printf format string at line {line}.")
            arg = args[arg_idx]
            arg_idx += 1

            if conv in ("d", "i", "u"):
                result.append(str(int(_to_number(arg, line))))
            elif conv == "f":
                num = float(_to_number(arg, line))
                if precision is not None:
                    result.append(f"{num:.{int(precision)}f}")
                else:
                    result.append(f"{num:.6f}")
            elif conv == "c":
                if isinstance(arg, str) and len(arg) == 1:
                    result.append(arg)
                else:
                    result.append(chr(int(_to_number(arg, line)) % 256))
            elif conv == "s":
                result.append(str(arg))

        if "%" in fmt_str[last_end:]:
            raise FallbackExecutionError(f"Unsupported printf format specifier at line {line}.")
        result.append(fmt_str[last_end:])

        if arg_idx != len(args):
            raise FallbackExecutionError(f"Too many arguments for printf format string at line {line}.")

        return "".join(result)

    # Recursive-descent expression evaluator (no Python eval/exec)
    def _eval_expr(self):
        return self._parse_or()

    def _parse_or(self):
        left = self._parse_and()
        while self.match("||"):
            right = self._parse_and()
            left = bool(left) or bool(right)
        return left

    def _parse_and(self):
        left = self._parse_equality()
        while self.match("&&"):
            right = self._parse_equality()
            left = bool(left) and bool(right)
        return left

    def _parse_equality(self):
        left = self._parse_comparison()
        while self.current() and self.current()["value"] in ("==", "!="):
            op = self.current()["value"]
            self.pos += 1
            right = self._parse_comparison()
            left = (left == right) if op == "==" else (left != right)
        return left

    def _parse_comparison(self):
        left = self._parse_additive()
        while self.current() and self.current()["value"] in ("<", "<=", ">", ">="):
            tok = self.current()
            op = tok["value"]
            self.pos += 1
            right = self._parse_additive()
            lnum = _to_number(left, tok["line"])
            rnum = _to_number(right, tok["line"])
            if op == "<":
                left = lnum < rnum
            elif op == "<=":
                left = lnum <= rnum
            elif op == ">":
                left = lnum > rnum
            else:
                left = lnum >= rnum
        return left

    def _parse_additive(self):
        left = self._parse_multiplicative()
        while self.current() and self.current()["value"] in ("+", "-"):
            tok = self.current()
            op = tok["value"]
            self.pos += 1
            right = self._parse_multiplicative()
            lnum = _to_number(left, tok["line"])
            rnum = _to_number(right, tok["line"])
            left = (lnum + rnum) if op == "+" else (lnum - rnum)
        return left

    def _parse_multiplicative(self):
        left = self._parse_unary()
        while self.current() and self.current()["value"] in ("*", "/", "%"):
            tok = self.current()
            op = tok["value"]
            self.pos += 1
            right = self._parse_unary()
            lnum = _to_number(left, tok["line"])
            rnum = _to_number(right, tok["line"])
            if op == "*":
                left = lnum * rnum
            elif op == "/":
                if rnum == 0:
                    raise FallbackExecutionError(f"Division by zero at line {tok['line']}.")
                if isinstance(left, (int, bool)) and isinstance(right, (int, bool)):
                    left = int(lnum / rnum)
                else:
                    left = lnum / rnum
            else:
                if rnum == 0:
                    raise FallbackExecutionError(f"Modulo by zero at line {tok['line']}.")
                if not isinstance(left, (int, bool)) or not isinstance(right, (int, bool)):
                    raise FallbackExecutionError(f"Modulo requires integer operands at line {tok['line']}.")
                left = lnum - int(lnum / rnum) * rnum
        return left

    def _parse_unary(self):
        tok = self.current()
        if tok and tok["value"] in ("+", "-", "!"):
            self.pos += 1
            val = self._parse_unary()
            if tok["value"] == "!":
                return not bool(val)
            num = _to_number(val, tok["line"])
            return num if tok["value"] == "+" else -num
        return self._parse_primary()

    def _parse_primary(self):
        tok = self.current()
        if not tok:
            raise FallbackExecutionError("Unexpected end of expression.")

        val = tok["value"]
        ttype = tok["type"]

        if val == "(":
            self.pos += 1
            inner = self._eval_expr()
            self.expect(")")
            return inner

        if ttype == "NUMBER":
            self.pos += 1
            return float(val) if "." in val else int(val)

        if ttype == "STRING":
            self.pos += 1
            return _unescape_literal(val[1:-1])

        if ttype == "CHAR":
            self.pos += 1
            decoded = _unescape_literal(val[1:-1])
            if len(decoded) != 1:
                raise FallbackExecutionError(f"Invalid character literal {val} at line {tok['line']}.")
            return decoded

        if ttype == "KEYWORD" and val in ("true", "false"):
            self.pos += 1
            return val == "true"

        if ttype == "IDENTIFIER":
            if self.peek(1) and self.peek(1)["value"] == "(":
                raise FallbackExecutionError(
                    f"Function call '{val}(...)' is not supported by the fallback interpreter (line {tok['line']})."
                )
            self.pos += 1
            return self._get_var(val, tok["line"])

        raise FallbackExecutionError(f"Unexpected token '{val}' in expression at line {tok['line']}.")


def _run_fallback_interpreter(code, language):
    """Execute supported simplified C/C++ code safely in Python when native .exe is blocked."""
    try:
        tokens = tokenize(code)
        interpreter = SafeCFallbackInterpreter(tokens, language)
        program_output, returncode = interpreter.run()
    except (FallbackExecutionError, ValueError) as err:
        return _result(
            success=False,
            compiled=True,
            stage="fallback_execution",
            blocked_by_policy=True,
            execution_mode="fallback_interpreter",
            fallback_used=True,
            error=(
                "Native execution was blocked by Windows Application Control "
                "(Smart App Control, WinError 4551), and the fallback interpreter "
                f"could not run this code: {err}"
            ),
        )

    notice = (
        "[Fallback Interpreter - Native .exe blocked by Windows Smart App Control (WinError 4551)]"
    )
    display_output = f"{notice}\n{program_output}" if program_output else f"{notice}\n(No program output.)"
    return _result(
        success=returncode == 0,
        compiled=True,
        stage="fallback_execution",
        blocked_by_policy=True,
        execution_mode="fallback_interpreter",
        fallback_used=True,
        output=display_output,
        error="" if returncode == 0 else f"Program exited with status code {returncode}.",
        returncode=returncode,
    )


def _result(
    *,
    success,
    compiled,
    stage,
    blocked_by_policy=False,
    execution_mode="none",
    fallback_used=False,
    output="",
    error="",
    returncode=None,
):
    return {
        "success": success,
        "compiled": compiled,
        "stage": stage,
        "blocked_by_policy": blocked_by_policy,
        "execution_mode": execution_mode,
        "fallback_used": fallback_used,
        "output": output,
        "error": error,
        "returncode": returncode,
    }


def execute_code(code, language):
    """Compile and execute C, C++, or Java code in an isolated temp folder."""
    project_root = Path(__file__).resolve().parent.parent
    base_temp_dir = project_root / "temp"
    base_temp_dir.mkdir(exist_ok=True)

    if language not in ("c", "cpp", "java"):
        return _result(
            success=False,
            compiled=False,
            stage="validation",
            error="Unsupported programming language.",
        )

    with tempfile.TemporaryDirectory(
        dir=base_temp_dir,
        prefix=f"{language}_",
        ignore_cleanup_errors=True,
    ) as temp_path:
        work_dir = Path(temp_path)

        if language == "c":
            source_file = work_dir / "main.c"
            executable = work_dir / "main.exe"
            compile_command = ["gcc", str(source_file), "-o", str(executable)]
            run_command = [str(executable)]
        elif language == "cpp":
            source_file = work_dir / "main.cpp"
            executable = work_dir / "main.exe"
            compile_command = ["g++", str(source_file), "-o", str(executable)]
            run_command = [str(executable)]
        else:
            source_file = work_dir / "Main.java"
            compile_command = ["javac", str(source_file)]
            run_command = ["java", "-cp", str(work_dir), "Main"]

        source_file.write_text(code, encoding="utf-8")

        # Stage 1: Compilation
        try:
            compilation = subprocess.run(
                compile_command,
                cwd=work_dir,
                capture_output=True,
                text=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            return _result(
                success=False,
                compiled=False,
                stage="compilation",
                error="Compilation timed out.",
            )
        except FileNotFoundError:
            return _result(
                success=False,
                compiled=False,
                stage="compilation",
                error=f"Compilation error: compiler '{compile_command[0]}' was not found.",
            )
        except OSError as error:
            return _result(
                success=False,
                compiled=False,
                stage="compilation",
                blocked_by_policy=getattr(error, "winerror", None) == 4551,
                error=f"Compilation error: {error}",
            )

        if compilation.returncode != 0:
            compile_error = (
                compilation.stderr
                or compilation.stdout
                or f"Compilation failed with exit code {compilation.returncode}."
            )
            return _result(
                success=False,
                compiled=False,
                stage="compilation",
                error=f"Compilation error:\n{compile_error}",
                returncode=compilation.returncode,
            )

        # Stage 2: Execution
        try:
            result = subprocess.run(
                run_command,
                cwd=work_dir,
                input="",
                capture_output=True,
                text=True,
                timeout=10,
            )
        except subprocess.TimeoutExpired:
            return _result(
                success=False,
                compiled=True,
                stage="execution",
                execution_mode="native",
                error="Program execution timed out.",
            )
        except FileNotFoundError:
            return _result(
                success=False,
                compiled=True,
                stage="execution",
                execution_mode="native",
                error=f"Execution error: runtime '{run_command[0]}' was not found.",
            )
        except OSError as error:
            if getattr(error, "winerror", None) == 4551:
                if language in ("c", "cpp"):
                    return _run_fallback_interpreter(code, language)
                return _result(
                    success=False,
                    compiled=True,
                    stage="execution",
                    blocked_by_policy=True,
                    error=(
                        "Compilation succeeded, but Windows Application Control "
                        "(Smart App Control) blocked running the compiled program "
                        "(WinError 4551)."
                    ),
                )
            return _result(
                success=False,
                compiled=True,
                stage="execution",
                execution_mode="native",
                error=f"Execution error: {error}",
            )

        if result.returncode != 0:
            runtime_error = (
                result.stderr
                or f"Program exited with non-zero status code {result.returncode}."
            )
            return _result(
                success=False,
                compiled=True,
                stage="execution",
                execution_mode="native",
                output=result.stdout,
                error=runtime_error,
                returncode=result.returncode,
            )

        return _result(
            success=True,
            compiled=True,
            stage="completed",
            execution_mode="native",
            output=result.stdout,
            error=result.stderr,
            returncode=result.returncode,
        )