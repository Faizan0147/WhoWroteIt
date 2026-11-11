from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions
from ML.src.plagiarism.ast_normalizer import normalize_function
from ML.src.plagiarism.similarity import similarity, is_comparable


def tree(code):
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

ORDER_P = '''
def f(x, y):
    a = x + 1
    b = y * 2
    return a + b
'''

ORDER_Q = '''
def f(x, y):
    b = y * 2
    a = x + 1
    return a + b
'''

TINY = "def f(x):\n    return x\n"

LARGE = '''
def process(data, limit):
    result = []
    for row in data:
        if row > limit:
            for cell in row:
                if cell % 2 == 0 and cell > 10:
                    result.append(cell * 2)
                else:
                    result.append(cell - 1)
        elif row < 0:
            while row < 0:
                row += 1
                result.append(row)
        else:
            result.append(0)
    return result
'''


def test_identical_is_100():
    assert similarity(tree(A), tree(A)) == 100.0


def test_renamed_copy_is_100():
    assert similarity(tree(A), tree(RENAMED)) == 100.0


def test_reordered_statements_stay_high():
    score = similarity(tree(ORDER_P), tree(ORDER_Q))
    assert 70 < score < 100


def test_different_structure_scores_lower_than_copy():
    assert similarity(tree(A), tree(WHILE_LOOP)) < similarity(tree(A), tree(RENAMED))
    assert similarity(tree(A), tree(WHILE_LOOP)) < 100


def test_unrelated_code_is_low():
    assert similarity(tree(TINY), tree(LARGE)) < 40


def test_symmetric():
    assert similarity(tree(A), tree(WHILE_LOOP)) == similarity(tree(WHILE_LOOP), tree(A))


def test_score_in_range():
    for x in (A, RENAMED, WHILE_LOOP, ORDER_P, TINY, LARGE):
        for y in (A, WHILE_LOOP, LARGE):
            assert 0.0 <= similarity(tree(x), tree(y)) <= 100.0


def test_tiny_functions_not_comparable():
    assert not is_comparable(tree(TINY))
    assert is_comparable(tree(A))
    assert is_comparable(tree(LARGE))