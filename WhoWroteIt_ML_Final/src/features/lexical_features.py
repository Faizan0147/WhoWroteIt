
import ast
import io
import keyword
import tokenize


def calculate_lexical_features(code):
    """
    Extract lexical style features from Python source code.
    """

    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise ValueError("Input is not valid Python code.")

    # Collect variable, function, class, and argument names
    identifiers = [
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
    ]

    identifiers.extend(
        node.name
        for node in ast.walk(tree)
        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef),
        )
    )

    identifiers.extend(
        node.arg
        for node in ast.walk(tree)
        if isinstance(node, ast.arg)
    )

    # Average length of identifiers
    average_identifier_length = (
        sum(len(name) for name in identifiers) / len(identifiers)
        if identifiers
        else 0.0
    )

    # Count Python keywords using the tokenizer
    keyword_count = 0
    operator_count = 0

    try:
        tokens = tokenize.generate_tokens(io.StringIO(code).readline)

        for token in tokens:
            if token.type == tokenize.NAME and keyword.iskeyword(token.string):
                keyword_count += 1

            elif token.type == tokenize.OP:
                operator_count += 1

    except (tokenize.TokenError, IndentationError):
        raise ValueError("Could not tokenize the Python code.")

    # Count whitespace characters
    whitespace_count = sum(char.isspace() for char in code)
    character_count = len(code)

    whitespace_ratio = (
        whitespace_count / character_count
        if character_count
        else 0.0
    )

    return {
        "identifier_count": len(identifiers),
        "average_identifier_length": average_identifier_length,
        "keyword_count": keyword_count,
        "operator_count": operator_count,
        "whitespace_ratio": whitespace_ratio,
    }


if __name__ == "__main__":
    sample_code = """
def calculate_total(items):
    total = 0
    for item in items:
        total += item
    return total
"""

    print(calculate_lexical_features(sample_code))
