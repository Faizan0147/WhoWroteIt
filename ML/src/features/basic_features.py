
import ast


def calculate_basic_features(code):
    lines = code.splitlines()
    non_empty_lines = [
        line for line in lines if line.strip()
    ]

    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise ValueError("Input is not valid Python code.")

    function_count = sum(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        for node in ast.walk(tree)
    )

    if_count = sum(
        isinstance(node, ast.If)
        for node in ast.walk(tree)
    )

    for_count = sum(
        isinstance(node, ast.For)
        for node in ast.walk(tree)
    )

    while_count = sum(
        isinstance(node, ast.While)
        for node in ast.walk(tree)
    )

    comment_count = sum(
        line.lstrip().startswith("#")
        for line in lines
    )

    return {
        "total_lines": len(lines),
        "non_empty_lines": len(non_empty_lines),
        "character_count": len(code),
        "function_count": function_count,
        "if_count": if_count,
        "for_count": for_count,
        "while_count": while_count,
        "comment_count": comment_count,
    }


if __name__ == "__main__":
    sample_code = """
def calculate_total(items):
    # Add all items
    total = 0
    for item in items:
        if item > 0:
            total += item
    return total
"""

    features = calculate_basic_features(sample_code)
    print(features)
