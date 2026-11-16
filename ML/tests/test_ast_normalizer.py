from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions
from ML.src.plagiarism.ast_normalizer import (
    normalize_function, to_tokens, fingerprint, node_count,
)


def norm(code):
    r = parse_source(code)
    return normalize_function(extract_functions(code, r.tree)[0])


A = '''
def total(nums):
    s = 0
    for n in nums:
        s += n
    return s
'''

RENAMED = '''
def add_all(items):
    acc = 100
    for i in items:
        acc += i
    return acc
'''

WHILE_LOOP = '''
def total(nums):
    s = 0
    i = 0
    while i < len(nums):
        s += nums[i]
        i += 1
    return s
'''

SUBTRACT = '''
def total(nums):
    s = 0
    for n in nums:
        s -= n
    return s
'''

WITH_DOCSTRING = '''
def total(nums):
    """Add all the numbers."""
    s = 0
    for n in nums:
        s += n
    return s
'''

WITH_COMMENTS = '''
def total(nums):
    # start at zero
    s = 0
    for n in nums:   # loop
        s += n
    return s
'''


def test_renamed_variables_and_constants_are_identical():
    assert norm(A) == norm(RENAMED)
    assert fingerprint(norm(A)) == fingerprint(norm(RENAMED))


def test_different_structure_is_different():
    assert norm(A) != norm(WHILE_LOOP)


def test_different_operator_is_different():
    assert norm(A) != norm(SUBTRACT)


def test_docstring_is_ignored():
    assert norm(A) == norm(WITH_DOCSTRING)


def test_comments_are_ignored():
    assert norm(A) == norm(WITH_COMMENTS)


def test_async_equals_sync():
    sync = "def f(x):\n    return x + 1\n"
    asyn = "async def g(y):\n    return y + 2\n"
    assert norm(sync) == norm(asyn)


def test_decorators_and_annotations_ignored():
    plain = "def f(x):\n    return x\n"
    fancy = "@cache\ndef g(y: int) -> int:\n    return y\n"
    assert norm(plain) == norm(fancy)


def test_tokens_and_size():
    tree = norm("def f():\n    return 1\n")
    tokens = to_tokens(tree)
    assert tokens[0] == "FunctionDef"
    assert "Return" in tokens and "Constant" in tokens
    assert node_count(tree) == len(tokens)


def test_names_are_not_in_tokens():
    tokens = to_tokens(norm(A))
    assert "total" not in tokens and "nums" not in tokens