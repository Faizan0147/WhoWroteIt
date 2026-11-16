import time
import pytest
from ML.src.features.feature_extractor import extract_file_features

SAMPLE = '''
def area(radius):
    """Circle area."""
    # use pi
    return 3.14 * radius ** 2

def classify(scores):
    result = []
    for s in scores:
        if s > 90 and s <= 100:
            result.append("A")
        elif s > 80:
            result.append("B")
        else:
            result.append("C")
    return result

class Student:
    def grade(self, marks):
        total = 0
        for m in marks:
            total += m
        return total / len(marks)
'''

BASIC = {"total_lines", "non_empty_lines", "character_count", "function_count",
         "if_count", "for_count", "while_count", "comment_count"}
LEXICAL = {"identifier_count", "average_identifier_length", "keyword_count",
           "operator_count", "whitespace_ratio"}
STRUCTURAL = {"ast_depth_avg", "ast_depth_max", "branching_factor",
              "nesting_depth_max", "decision_points", "params_per_function"}
ALL = BASIC | LEXICAL | STRUCTURAL


def _feats():
    return {r["function_name"]: r["features"] for r in extract_file_features(SAMPLE)}


def test_one_record_per_function():
    assert list(_feats()) == ["area", "classify", "Student.grade"]


def test_every_function_has_all_19_features():
    for f in _feats().values():
        assert set(f) == ALL


def test_values_are_valid_numbers():
    for f in _feats().values():
        for k, v in f.items():
            assert v >= 0, k


def test_known_values():
    f = _feats()
    assert f["area"]["comment_count"] == 1
    assert f["classify"]["decision_points"] == 4       # for, if, and, elif
    assert f["classify"]["for_count"] == 1
    assert f["Student.grade"]["params_per_function"] == 1


def test_syntax_error_raises():
    with pytest.raises(ValueError):
        extract_file_features("def f(:\n    pass\n")


def test_no_functions_returns_empty_list():
    assert extract_file_features("x = 1\nprint(x)\n") == []


def _big_source(n):
    one = '''
def func_{i}(items, limit=10):
    """Process items."""
    total = 0
    for item in items:
        if item > limit and item % 2 == 0:
            total += item
        else:
            total += 1
    return total
'''
    return "\n".join(one.format(i=i) for i in range(n))


def test_extraction_under_5_seconds_nfr03():
    source = _big_source(300)   # much bigger than a normal assignment
    start = time.perf_counter()
    records = extract_file_features(source)
    elapsed = time.perf_counter() - start
    assert len(records) == 300
    assert elapsed < 5.0, f"took {elapsed:.2f}s"