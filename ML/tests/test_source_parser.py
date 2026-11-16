from ML.src.parsing.source_parser import parse_source, parse_file


def test_valid_code():
    r = parse_source("x = 1\n")
    assert r.is_valid and r.tree is not None


def test_syntax_error_reports_line():
    r = parse_source("def f(:\n    pass\n")
    assert not r.is_valid and r.error_line == 1


def test_empty_file():
    assert not parse_source("   \n").is_valid


def test_null_byte():
    assert not parse_source("x = 1\x00").is_valid


def test_wrong_extension(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x = 1")
    assert not parse_file(f).is_valid


def test_not_utf8(tmp_path):
    f = tmp_path / "a.py"
    f.write_bytes(b"\xff\xfe\x00bad")
    assert not parse_file(f).is_valid


def test_too_large(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x = 1\n" * 100)
    assert not parse_file(f, max_bytes=10).is_valid


def test_good_file(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("def f():\n    return 1\n")
    assert parse_file(f).is_valid