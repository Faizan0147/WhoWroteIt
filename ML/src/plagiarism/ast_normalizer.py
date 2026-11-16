"""Normalise function ASTs for plagiarism comparison.

Identifiers, constants, type annotations, decorators and docstrings are removed,
so only the structure (node types and nesting) remains. A normalised tree is a
nested tuple: (node_type, (child, child, ...)).
"""
import ast
import hashlib
from typing import List, Tuple

NormTree = Tuple[str, tuple]

# Fields that carry no structural information for comparison
SKIP_FIELDS = {"ctx", "annotation", "returns", "type_comment", "type_params",
               "kind", "decorator_list"}

# Async and sync forms are treated as the same structure
LABEL_MAP = {
    "AsyncFunctionDef": "FunctionDef",
    "AsyncFor": "For",
    "AsyncWith": "With",
}


def _is_docstring(stmt: ast.AST) -> bool:
    return (isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str))


def _children(node: ast.AST) -> List[ast.AST]:
    result = []
    for field, value in ast.iter_fields(node):
        if field in SKIP_FIELDS:
            continue
        items = value if isinstance(value, list) else [value]
        for item in items:
            if isinstance(item, ast.AST):
                # drop a leading docstring from function/class bodies
                if (field == "body"
                        and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                        and item is value[0] and _is_docstring(item)):
                    continue
                result.append(item)
    return result


def normalize(node: ast.AST) -> NormTree:
    """Return the normalised structural tree of an AST node."""
    label = LABEL_MAP.get(type(node).__name__, type(node).__name__)
    return (label, tuple(normalize(c) for c in _children(node)))


def normalize_function(func) -> NormTree:
    """func is a FunctionInfo from ML.src.parsing.function_extractor."""
    return normalize(func.node)


def to_tokens(tree: NormTree) -> List[str]:
    """Pre-order list of node labels (input for similarity measures)."""
    tokens = [tree[0]]
    for child in tree[1]:
        tokens.extend(to_tokens(child))
    return tokens


def node_count(tree: NormTree) -> int:
    return len(to_tokens(tree))


def fingerprint(tree: NormTree) -> str:
    """Hash of the whole tree. Equal fingerprint = identical structure."""
    return hashlib.sha256(repr(tree).encode("utf-8")).hexdigest()