from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions
from ML.src.features.structural_features import extract_structural_features

CODE = '''
def simple(a, b):
    return a + b

def branching(x):
    if x > 0:
        for i in range(x):
            if i % 2 == 0 and i > 2:
                print(i)
    elif x < 0:
        return -1
    return 0

def elif_chain(x):
    if x == 1:
        return 1
    elif x == 2:
        return 2
    elif x == 3:
        return 3
    return 0

class A:
    def m(self, y, *args, **kw):
        return y
'''


def _feats():
    r = parse_source(CODE)
    funcs = {f.qualified_name: f for f in extract_functions(CODE, r.tree)}
    return {name: extract_structural_features(f) for name, f in funcs.items()}


def test_simple_function():
    f = _feats()["simple"]
    assert f.decision_points == 0
    assert f.nesting_depth_max == 0
    assert f.params_per_function == 2
    assert f.ast_depth_max == 3


def test_decision_points():
    # if, for, if, `and`, elif = 5
    assert _feats()["branching"].decision_points == 5


def test_nesting_depth():
    assert _feats()["branching"].nesting_depth_max == 3


def test_elif_is_not_extra_nesting():
    f = _feats()["elif_chain"]
    assert f.nesting_depth_max == 1
    assert f.decision_points == 3


def test_params_exclude_self():
    assert _feats()["A.m"].params_per_function == 3  # y, *args, **kw


def test_deeper_code_has_bigger_depth():
    f = _feats()
    assert f["branching"].ast_depth_max > f["simple"].ast_depth_max


def test_values_in_valid_range():
    for f in _feats().values():
        assert f.ast_depth_avg >= 0 and f.branching_factor >= 0
        assert f.ast_depth_max >= 0 and f.nesting_depth_max >= 0


def test_to_dict_matches_db_columns():
    keys = set(_feats()["simple"].to_dict())
    assert keys == {"ast_depth_avg", "ast_depth_max", "branching_factor",
                    "nesting_depth_max", "decision_points", "params_per_function"}