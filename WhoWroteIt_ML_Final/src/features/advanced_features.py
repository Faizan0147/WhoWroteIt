import ast
import io
import keyword
import re
import tokenize
import numpy as np

def safe_tokenize(code):
    """
    Safely tokenize Python source code.

    Invalid or incomplete code returns an empty token list.
    """

    try:
        return list(
            tokenize.generate_tokens(
                io.StringIO(code).readline
            )
        )

    except (
        tokenize.TokenError,
        IndentationError,
        SyntaxError,
    ):
        return []


# ============================================================
# 3. ADVANCED FEATURE EXTRACTION
# ============================================================

def extract_advanced_features(code):

    code = str(code)

    lines = code.splitlines()

    total_lines = len(lines)

    non_empty_lines = [
        line for line in lines if line.strip()
    ]

    blank_lines = [
        line for line in lines if not line.strip()
    ]

    non_empty_count = len(non_empty_lines)

    # --------------------------------------------------------
    # Initialize features
    # --------------------------------------------------------

    full_comment_lines = 0
    inline_comments = 0

    identifiers = []

    spaced_ops = 0
    compact_ops = 0

    tokens = safe_tokenize(code)

    # --------------------------------------------------------
    # Token-based features
    # --------------------------------------------------------

    for tok in tokens:

        if tok.type == tokenize.COMMENT:

            line_number = tok.start[0]
            column_number = tok.start[1]

            if 1 <= line_number <= len(lines):

                original_line = lines[line_number - 1]

                before_comment = original_line[
                    :column_number
                ]

                if before_comment.strip():
                    inline_comments += 1
                else:
                    full_comment_lines += 1

        # Identifier extraction
        if tok.type == tokenize.NAME:

            if not keyword.iskeyword(tok.string):

                identifiers.append(tok.string)

        # Operator spacing
        if tok.type == tokenize.OP:

            line_number = tok.start[0]
            start_column = tok.start[1]
            end_column = tok.end[1]

            if 1 <= line_number <= len(lines):

                original_line = lines[line_number - 1]

                before_operator = (
                    original_line[:start_column]
                )

                after_operator = (
                    original_line[end_column:]
                )

                left_spaced = (
                    bool(before_operator)
                    and before_operator[-1].isspace()
                )

                right_spaced = (
                    bool(after_operator)
                    and after_operator[0].isspace()
                )

                if left_spaced and right_spaced:
                    spaced_ops += 1

                elif not left_spaced and not right_spaced:
                    compact_ops += 1

    # --------------------------------------------------------
    # Identifier features
    # --------------------------------------------------------

    unique_identifiers = set(identifiers)

    long_names = sum(
        1
        for name in unique_identifiers
        if len(name) >= 8
    )

    snake_names = sum(
        1
        for name in unique_identifiers
        if re.fullmatch(
            r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+",
            name,
        )
    )

    single_char_names = sum(
        1
        for name in unique_identifiers
        if len(name) == 1
    )

    if identifiers:
        uniq_id_ratio = (
            len(unique_identifiers) / len(identifiers)
        )
    else:
        uniq_id_ratio = 0.0

    # --------------------------------------------------------
    # Line-based features
    # --------------------------------------------------------

    if non_empty_count:

        avg_line_len = float(
            np.mean([
                len(line)
                for line in non_empty_lines
            ])
        )

        max_line_len = max(
            len(line)
            for line in non_empty_lines
        )

    else:

        avg_line_len = 0.0
        max_line_len = 0

    comment_ratio = (
        full_comment_lines / non_empty_count
        if non_empty_count
        else 0.0
    )

    blank_ratio = (
        len(blank_lines) / total_lines
        if total_lines
        else 0.0
    )

    # Exactly four leading spaces
    indent4 = 0

    for line in lines:

        if line.strip():

            leading_spaces = (
                len(line) - len(line.lstrip(" "))
            )

            if (
                leading_spaces == 4
                and not line.startswith("\t")
            ):
                indent4 += 1

    # Trailing whitespace
    trailing_ws = sum(
        1
        for line in lines
        if line.rstrip(" \t") != line
    )

    # --------------------------------------------------------
    # AST-based features
    # --------------------------------------------------------

    return_count = 0
    list_comp = 0
    has_docstring = 0

    try:

        tree = ast.parse(code)

        return_count = sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.Return)
        )

        list_comp = sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.ListComp)
        )

        for node in ast.walk(tree):

            if isinstance(
                node,
                (
                    ast.Module,
                    ast.FunctionDef,
                    ast.AsyncFunctionDef,
                    ast.ClassDef,
                ),
            ):

                if ast.get_docstring(node):
                    has_docstring = 1
                    break

    except SyntaxError:

        pass

    # --------------------------------------------------------
    # Return all 17 features
    # --------------------------------------------------------

    return {

        "full_comment_lines": full_comment_lines,

        "inline_comments": inline_comments,

        "comment_ratio": comment_ratio,

        "blank_ratio": blank_ratio,

        "avg_line_len": avg_line_len,

        "max_line_len": max_line_len,

        "long_names": long_names,

        "snake_names": snake_names,

        "single_char_names": single_char_names,

        "uniq_id_ratio": uniq_id_ratio,

        "return_count": return_count,

        "list_comp": list_comp,

        "indent4": indent4,

        "trailing_ws": trailing_ws,

        "spaced_ops": spaced_ops,

        "compact_ops": compact_ops,

        "has_docstring": has_docstring,
    }
