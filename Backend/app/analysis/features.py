"""The 12 SRS features of one function (SR-12), stored in feature_vectors for the explainability panel.

Structural features and the identifier length come from ML/. The other five lexical ones are not in ML/
yet, so they are computed here with the simple definitions below. The classifier does not use these
values; it extracts its own.
"""
import ast
import io
import re
import textwrap
import tokenize

from app.ml_bridge import (
    FunctionInfo,
    calculate_lexical_features,
    extract_structural_features,
)

SNAKE_CASE = re.compile(r"^_{0,2}[a-z][a-z0-9_]*_{0,2}$")
UPPER_CASE = re.compile(r"^_?[A-Z][A-Z0-9_]*$")  # constants
PASCAL_CASE = re.compile(r"^_?[A-Z][a-zA-Z0-9]*$")  # nested classes


def _defined_names(tree: ast.AST) -> list[tuple[str, bool]]:
    """Names the author chose: functions, classes, parameters, assigned variables. (name, is_class)."""
    names: list[tuple[str, bool]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.append((node.name, False))
        elif isinstance(node, ast.ClassDef):
            names.append((node.name, True))
        elif isinstance(node, ast.arg) and node.arg not in ("self", "cls"):
            names.append((node.arg, False))
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id != "_":
            names.append((node.id, False))
    return names


def naming_convention_ratio(tree: ast.AST) -> float:
    """Share of chosen names that follow PEP 8 (snake_case, UPPER_CASE constants, PascalCase classes).
    1.0 when the function defines no names."""
    names = _defined_names(tree)
    if not names:
        return 1.0
    ok = sum(1 for name, is_class in names
             if (PASCAL_CASE if is_class else SNAKE_CASE).match(name) or (not is_class and UPPER_CASE.match(name)))
    return ok / len(names)


def comment_density(code: str) -> float:
    """Lines containing a # comment, divided by non-empty lines."""
    non_empty = sum(1 for line in code.splitlines() if line.strip())
    if not non_empty:
        return 0.0
    try:
        comment_lines = {tok.start[0] for tok in tokenize.generate_tokens(io.StringIO(code).readline)
                         if tok.type == tokenize.COMMENT}
    except (tokenize.TokenError, IndentationError, SyntaxError):
        comment_lines = {i for i, line in enumerate(code.splitlines(), 1) if line.lstrip().startswith("#")}
    return min(1.0, len(comment_lines) / non_empty)


def avg_line_length(code: str) -> float:
    """Mean length of non-empty lines, in characters, after removing the method's indentation."""
    lines = [line.rstrip() for line in code.splitlines() if line.strip()]
    return sum(len(line) for line in lines) / len(lines) if lines else 0.0


def empty_line_ratio(code: str) -> float:
    lines = code.splitlines()
    return sum(1 for line in lines if not line.strip()) / len(lines) if lines else 0.0


def compute(func: FunctionInfo) -> dict:
    """Column name -> value for feature_vectors."""
    code = textwrap.dedent(func.snippet)
    tree = ast.parse(code)
    structural = extract_structural_features(func).to_dict()
    return {
        "identifier_avg_length": float(calculate_lexical_features(code)["average_identifier_length"]),
        "naming_convention_ratio": naming_convention_ratio(tree),
        "comment_density": comment_density(code),
        "docstring_present": func.docstring is not None,
        "avg_line_length": avg_line_length(code),
        "empty_line_ratio": empty_line_ratio(code),
        "ast_depth_avg": float(structural["ast_depth_avg"]),
        "ast_depth_max": int(structural["ast_depth_max"]),
        "branching_factor": float(structural["branching_factor"]),
        "nesting_depth_max": int(structural["nesting_depth_max"]),
        "decision_points": int(structural["decision_points"]),
        "params_per_function": int(structural["params_per_function"]),
    }
