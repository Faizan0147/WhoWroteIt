"""The 12 stored features (SR-12). No database."""
import pytest

from app.analysis import features
from app.ml_bridge import extract_functions, parse_source

SOURCE = '''
MAX_ITEMS = 10


def average(values):
    """Return the mean."""
    # guard against empty input
    if not values:
        return 0

    total = 0
    for v in values:  # running sum
        total += v
    return total / len(values)


class Report:
    def addItem(self, NewItem):
        self.items.append(NewItem)
'''


def _functions():
    parsed = parse_source(SOURCE)
    return {f.qualified_name: f for f in extract_functions(SOURCE, parsed.tree)}


def test_all_twelve_columns_present_and_in_range():
    row = features.compute(_functions()["average"])
    assert set(row) == {
        "identifier_avg_length", "naming_convention_ratio", "comment_density", "docstring_present",
        "avg_line_length", "empty_line_ratio", "ast_depth_avg", "ast_depth_max", "branching_factor",
        "nesting_depth_max", "decision_points", "params_per_function"}
    for key in ("naming_convention_ratio", "comment_density", "empty_line_ratio"):
        assert 0 <= row[key] <= 1
    assert row["params_per_function"] == 1 and row["decision_points"] >= 2


def test_docstring_and_comments():
    row = features.compute(_functions()["average"])
    assert row["docstring_present"] is True
    assert row["comment_density"] == pytest.approx(2 / 9)   # 2 of 9 non-empty lines carry a comment
    assert row["empty_line_ratio"] == pytest.approx(1 / 10)


def test_method_is_measured_without_its_indentation():
    row = features.compute(_functions()["Report.addItem"])
    assert row["docstring_present"] is False and row["comment_density"] == 0
    assert row["avg_line_length"] == pytest.approx((len("def addItem(self, NewItem):")
                                                   + len("    self.items.append(NewItem)")) / 2)


def test_naming_convention_ratio_ignores_self_and_flags_camel_case():
    assert features.compute(_functions()["average"])["naming_convention_ratio"] == 1.0
    assert features.compute(_functions()["Report.addItem"])["naming_convention_ratio"] == 0.0  # addItem, NewItem


def test_function_with_no_names_counts_as_conforming():
    import ast
    assert features.naming_convention_ratio(ast.parse("print(1)")) == 1.0
