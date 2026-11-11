from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions

CODE = '''
def add(a, b=2, *args, **kwargs):
    """Add numbers."""
    return a + b

async def fetch(url):
    return url

class Student:
    def grade(self):
        def helper():
            return 1
        return helper()

    @staticmethod
    def make():
        return Student()
'''


def _funcs():
    r = parse_source(CODE)
    return {f.qualified_name: f for f in extract_functions(CODE, r.tree)}


def test_top_level_and_methods_only():
    assert set(_funcs()) == {"add", "fetch", "Student.grade", "Student.make"}


def test_nested_function_stays_in_parent():
    assert "def helper" in _funcs()["Student.grade"].snippet


def test_kinds():
    f = _funcs()
    assert f["add"].kind == "function"
    assert f["fetch"].kind == "async_function"
    assert f["Student.grade"].kind == "method"


def test_parameters_and_docstring():
    f = _funcs()["add"]
    assert f.parameters == ["a", "b", "*args", "**kwargs"]
    assert f.docstring == "Add numbers."


def test_line_range_and_snippet():
    f = _funcs()["add"]
    assert f.start_line == 2 and f.end_line == 4
    assert f.snippet.startswith("def add")


def test_decorator_included():
    snippet = _funcs()["Student.make"].snippet
    assert snippet.lstrip().startswith("@staticmethod")

def test_no_functions():
    r = parse_source("x = 1\nprint(x)\n")
    assert extract_functions("x = 1\nprint(x)\n", r.tree) == []