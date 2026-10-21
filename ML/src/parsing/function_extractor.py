"""Function identification :functions, async functions, methods."""
import ast
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class FunctionInfo:
    name: str
    qualified_name: str      # e.g. "Student.get_grade"
    kind: str                # function | async_function | method | async_method
    start_line: int          # includes decorators
    end_line: int
    parameters: List[str]
    docstring: Optional[str]
    snippet: str             # exact source text, nested functions included
    node: ast.AST = field(repr=False, default=None)


class _FunctionCollector(ast.NodeVisitor):
    def __init__(self, source: str):
        self.lines = source.splitlines()
        self.scope: List[str] = []
        self.in_class: List[bool] = []
        self.func_depth = 0
        self.functions: List[FunctionInfo] = []

    def visit_ClassDef(self, node):
        self.scope.append(node.name)
        self.in_class.append(True)
        self.generic_visit(node)
        self.in_class.pop()
        self.scope.pop()

    def _handle(self, node, is_async: bool):
        if self.func_depth == 0:  # nested functions belong to their parent
            is_method = bool(self.in_class) and self.in_class[-1]
            kind = ("async_" if is_async else "") + ("method" if is_method else "function")
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            end = node.end_lineno or node.lineno
            self.functions.append(FunctionInfo(
                name=node.name,
                qualified_name=".".join(self.scope + [node.name]),
                kind=kind,
                start_line=start,
                end_line=end,
                parameters=self._params(node.args),
                docstring=ast.get_docstring(node),
                snippet="\n".join(self.lines[start - 1:end]),
                node=node,
            ))
        self.func_depth += 1
        self.scope.append(node.name)
        self.in_class.append(False)
        self.generic_visit(node)
        self.in_class.pop()
        self.scope.pop()
        self.func_depth -= 1

    def visit_FunctionDef(self, node):
        self._handle(node, is_async=False)

    def visit_AsyncFunctionDef(self, node):
        self._handle(node, is_async=True)

    @staticmethod
    def _params(args: ast.arguments) -> List[str]:
        names = [a.arg for a in args.posonlyargs + args.args]
        if args.vararg:
            names.append("*" + args.vararg.arg)
        names += [a.arg for a in args.kwonlyargs]
        if args.kwarg:
            names.append("**" + args.kwarg.arg)
        return names


def extract_functions(source: str, tree: ast.Module) -> List[FunctionInfo]:
    """Return every top-level function and method with line range and snippet.
    An empty list means the file has no functions Needs_Review."""
    collector = _FunctionCollector(source)
    collector.visit(tree)
    return collector.functions