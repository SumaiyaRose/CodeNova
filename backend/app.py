
from flask import Flask, send_from_directory, request, jsonify
from pathlib import Path

from lexer import tokenize
from parser import Parser
from semantic import SemanticAnalyzer
from intermediate import IntermediateCodeGenerator
from optimizer import CodeOptimizer
from code_generator import TargetCodeGenerator
from executor import execute_code


app = Flask(__name__)

FRONTEND_FOLDER = Path(__file__).resolve().parent.parent / "frontend"


@app.route("/")
def home():
    return send_from_directory(FRONTEND_FOLDER, "index.html")


@app.route("/<path:filename>")
def frontend_files(filename):
    return send_from_directory(FRONTEND_FOLDER, filename)


@app.route("/api/health")
def health():
    return {"status": "CodeNova backend is running!"}


@app.route("/api/compile", methods=["POST"])
def compile_code():

    data = request.get_json(silent=True) or {}

    code = data.get("code", "")
    language = data.get("language", "")

    if not code.strip():
        return jsonify({
            "success": False,
            "error": "Please enter some code."
        }), 400

    if language not in ("c", "cpp", "java"):
        return jsonify({
            "success": False,
            "error": "Unsupported language."
        }), 400

    phases = {}

    try:
        # Phase 1: Lexical Analysis
        tokens = tokenize(code)
        phases["Lexical Analysis"] = tokens

        # Phase 2: Syntax Analysis
        parser = Parser(tokens)
        phases["Syntax Analysis"] = parser.parse()

        # Phase 3: Semantic Analysis
        analyzer = SemanticAnalyzer(tokens)
        phases["Semantic Analysis"] = analyzer.analyze()

        # Phase 4: Intermediate Code Generation
        generator = IntermediateCodeGenerator(tokens)
        intermediate_code = generator.generate()
        phases["Intermediate Code Generation"] = intermediate_code

        # Phase 5: Code Optimization
        optimizer = CodeOptimizer()
        optimized_code = optimizer.optimize(intermediate_code)
        phases["Code Optimization"] = optimized_code

        # Phase 6: Target Code Generation
        target_generator = TargetCodeGenerator()
        target_code = target_generator.generate(optimized_code)
        phases["Target Code Generation"] = target_code

        # Program Compilation and Execution
        execution = execute_code(code, language)

        return jsonify({
            "success": execution["success"],
            "compiled": execution.get("compiled", False),
            "stage": execution.get("stage", ""),
            "blocked_by_policy": execution.get("blocked_by_policy", False),
            "execution_mode": execution.get("execution_mode", "none"),
            "fallback_used": execution.get("fallback_used", False),
            "returncode": execution.get("returncode"),
            "phases": phases,
            "output": execution["output"],
            "error": execution["error"]
        })

    except Exception as error:
        return jsonify({
            "success": False,
            "phases": phases,
            "error": str(error)
        }), 400


if __name__ == "__main__":
    app.run(debug=True)
