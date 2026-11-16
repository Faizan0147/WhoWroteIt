from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions
from ML.src.plagiarism.detector import prepare_submission
from ML.src.plagiarism.batch import (
    compare_assignment, compare_new_submission, plagiarism_scores,
    select_for_storage, to_db_rows,
)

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


def sub(sid, code):
    r = parse_source(code)
    funcs = extract_functions(code, r.tree)
    return prepare_submission(sid, [(sid * 100 + i, f) for i, f in enumerate(funcs)])


def three():
    return [sub(1, TOTAL), sub(2, TOTAL_RENAMED), sub(3, LARGE)]


def test_all_pairs_are_compared():
    assert len(compare_assignment(three())) == 3        # 3 choose 2


def test_only_the_copy_pair_is_flagged():
    flagged = [r for r in compare_assignment(three()) if r.is_flagged]
    assert len(flagged) == 1
    assert (flagged[0].submission_id_a, flagged[0].submission_id_b) == (1, 2)


def test_plagiarism_scores_per_submission():
    subs = three()
    scores = plagiarism_scores(compare_assignment(subs), [s.submission_id for s in subs])
    assert scores[1] == 100.0 and scores[2] == 100.0
    assert scores[3] < 70.0


def test_single_submission_scores_zero():
    results = compare_assignment([sub(1, TOTAL)])
    assert results == []
    assert plagiarism_scores(results, [1]) == {1: 0.0}


def test_same_student_is_not_compared():
    subs = [sub(1, TOTAL), sub(2, TOTAL_RENAMED)]
    assert compare_assignment(subs, student_of={1: 7, 2: 7}) == []
    assert len(compare_assignment(subs, student_of={1: 7, 2: 8})) == 1


def test_new_submission_against_existing():
    existing = [sub(1, TOTAL), sub(3, LARGE)]
    results = compare_new_submission(sub(2, TOTAL_RENAMED), existing)
    assert len(results) == 2
    assert sum(r.is_flagged for r in results) == 1


def test_new_submission_skips_itself():
    new = sub(1, TOTAL)
    assert compare_new_submission(new, [new]) == []


def test_storage_selection_keeps_flagged_only_by_default():
    results = compare_assignment(three())
    assert len(select_for_storage(results)) == 1
    assert len(select_for_storage(results, store_all=True)) == 3


def test_db_rows_match_table_columns():
    flagged = select_for_storage(compare_assignment(three()))[0]
    row, matched = to_db_rows(flagged)
    assert set(row) == {"submission_id_a", "submission_id_b", "similarity_score", "is_flagged"}
    assert row["submission_id_a"] < row["submission_id_b"]
    assert len(matched) == 1
    assert set(matched[0]) == {"function_id_a", "function_id_b", "function_similarity"}