from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions
from ML.src.plagiarism.detector import (
    prepare_submission, compare_submissions, submission_plagiarism_score,
)


def sub(sid, code, start_id=1):
    r = parse_source(code)
    funcs = extract_functions(code, r.tree)
    return prepare_submission(sid, [(start_id + i, f) for i, f in enumerate(funcs)])


TOTAL = '''
def total(nums):
    s = 0
    for n in nums:
        s += n
    return s
'''

TOTAL_RENAMED = '''
def add_all(items):
    acc = 100
    for i in items:
        acc += i
    return acc
'''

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

TINY = "def f(x):\n    return x\n"


def test_renamed_copy_is_flagged_with_match():
    r = compare_submissions(sub(1, TOTAL), sub(2, TOTAL_RENAMED, start_id=10))
    assert r.is_flagged and r.similarity_score == 100.0
    assert len(r.matched) == 1
    assert (r.matched[0].function_id_a, r.matched[0].function_id_b) == (1, 10)


def test_different_code_not_flagged():
    r = compare_submissions(sub(1, TOTAL), sub(2, LARGE, start_id=10))
    assert not r.is_flagged and r.matched == []


def test_partial_copy_is_flagged():
    a = sub(1, TOTAL + LARGE)
    b = sub(2, TOTAL_RENAMED, start_id=10)
    r = compare_submissions(a, b)
    assert r.is_flagged and len(r.matched) == 1


def test_tiny_functions_are_ignored():
    r = compare_submissions(sub(1, TINY), sub(2, TINY, start_id=10))
    assert r.similarity_score == 0.0 and not r.is_flagged


def test_nothing_to_compare_gives_zero():
    r = compare_submissions(sub(1, "x = 1\n"), sub(2, TOTAL, start_id=10))
    assert r.similarity_score == 0.0 and not r.is_flagged and r.matched == []


def test_ids_are_ordered_for_database_check():
    r = compare_submissions(sub(5, TOTAL), sub(2, TOTAL_RENAMED, start_id=10))
    assert r.submission_id_a < r.submission_id_b


def test_matching_is_one_to_one():
    a = sub(1, TOTAL + TOTAL_RENAMED)             # two copies in A
    b = sub(2, TOTAL, start_id=10)                # one in B
    r = compare_submissions(a, b)
    assert len(r.matched) == 1


def test_threshold_is_configurable():
    a, b = sub(1, TOTAL), sub(2, TOTAL_RENAMED, start_id=10)
    assert compare_submissions(a, b, threshold=101).is_flagged is False


def test_submission_score_is_highest_pair():
    r12 = compare_submissions(sub(1, TOTAL), sub(2, TOTAL_RENAMED, start_id=10))
    r13 = compare_submissions(sub(1, TOTAL), sub(3, LARGE, start_id=20))
    assert submission_plagiarism_score([r12, r13], 1) == 100.0
    assert submission_plagiarism_score([r12, r13], 3) == r13.similarity_score
    assert submission_plagiarism_score([], 1) == 0.0