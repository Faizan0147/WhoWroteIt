"""Structural features per function: AST depth, branching, nesting,
decision points, parameter count."""
import ast
from dataclasses import dataclass, asdict

# Statements that increase nesting depth. An `elif` is NOT counted as extra nesting.
NESTING_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try)


@dataclass
class StructuralFeatures:
    ast_depth_avg: float
    ast_depth_max: int
    branching_factor: float
    nesting_depth_max: int
    decision_points: int
    params_per_function: int

    def to_dict(self) -> dict:
        return asdict(self)


def _count_params(func) -> int:
    args = func.node.args
    names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]
    if args.vararg:
        names.append(args.vararg.arg)
    if args.kwarg:
        names.append(args.kwarg.arg)
    # self / cls is not a real parameter of the method
    if func.kind in ("method", "async_method") and names and names[0] in ("self", "cls"):
        names = names[1:]
    return len(names)


def _decision_weight(node) -> int:
    if isinstance(node, (ast.If, ast.IfExp, ast.For, ast.AsyncFor,
                         ast.While, ast.ExceptHandler)):
        return 1
    if isinstance(node, ast.BoolOp):          # a and b and c -> 2 decisions
        return len(node.values) - 1
    if isinstance(node, ast.comprehension):   # for + each `if` filter
        return 1 + len(node.ifs)
    return 0


def extract_structural_features(func) -> StructuralFeatures:
    """func is a FunctionInfo from ML.src.parsing.function_extractor."""
    depths = []
    internal_nodes = 0
    child_total = 0
    max_nest = 0
    decisions = 0

    stack = [(func.node, 0, 0)]  # (node, depth, nesting level on entry)
    while stack:
        node, depth, nest = stack.pop()
        depths.append(depth)
        decisions += _decision_weight(node)

        children = [c for c in ast.iter_child_nodes(node)
                    if not isinstance(c, ast.expr_context)]  # skip Load/Store noise
        if children:
            internal_nodes += 1
            child_total += len(children)

        level = nest + 1 if isinstance(node, NESTING_NODES) else nest
        max_nest = max(max_nest, level)

        for c in children:
            c_nest = level
            is_elif = (isinstance(node, ast.If) and len(node.orelse) == 1
                       and c is node.orelse[0] and isinstance(c, ast.If))
            if is_elif:
                c_nest = nest  # same level as the parent `if`
            stack.append((c, depth + 1, c_nest))

    return StructuralFeatures(
        ast_depth_avg=round(sum(depths) / len(depths), 4),
        ast_depth_max=max(depths),
        branching_factor=round(child_total / internal_nodes, 4) if internal_nodes else 0.0,
        nesting_depth_max=max_nest,
        decision_points=decisions,
        params_per_function=_count_params(func),
    )