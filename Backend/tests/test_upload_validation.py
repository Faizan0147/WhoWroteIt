"""Upload checks without a database (SR-07). Each rejection has its own code and never quotes the code."""
import hashlib
import io

import pytest
from fastapi.testclient import TestClient

from app.core.errors import AppError
from app.core.upload_limit import HARD_LIMIT
from app.main import app
from app.services.submissions import (
    clean_filename,
    read_limited,
    student_state,
    validate,
)

GOOD = b"def add(a, b):\n    return a + b\n"


def _code(filename, data):
    with pytest.raises(AppError) as err:
        validate(filename, data)
    return err.value.status_code, err.value.code, err.value.message


def test_valid_file_is_accepted_and_hashed():
    v = validate("lab1.py", GOOD)
    assert v.filename == "lab1.py" and v.source == GOOD.decode()
    assert v.file_hash == hashlib.sha256(GOOD).hexdigest()


def test_utf8_bom_is_accepted_and_removed():
    v = validate("lab1.py", b"\xef\xbb\xbf" + GOOD)
    assert v.source == GOOD.decode()


def test_non_ascii_utf8_is_accepted():
    assert validate("lab1.py", "def f():\n    return 'café ✓'\n".encode()).source.endswith("✓'\n")


@pytest.mark.parametrize("name", ["lab1.txt", "lab1.py.exe", "lab1", "", None, ".py", "lab1.ipynb"])
def test_sr07_not_python_file(name):
    assert _code(name, GOOD)[:2] == (400, "NOT_PYTHON_FILE")


def test_extension_is_case_insensitive():
    assert validate("LAB1.PY", GOOD).filename == "LAB1.PY"


@pytest.mark.parametrize("data", [b"", b"   \n\t\n", b"\xef\xbb\xbf"])
def test_sr07_empty_file(data):
    assert _code("a.py", data)[:2] == (400, "EMPTY_FILE")


@pytest.mark.parametrize("data", ["x = 'é'\n".encode("latin-1"), b"\xff\xfe" + "x = 1\n".encode("utf-16-le"),
                                  b"x = 1\x00\n"])
def test_sr07_not_utf8_text(data):
    assert _code("a.py", data)[:2] == (400, "NOT_UTF8")


def test_sr07_syntax_error_names_the_line_without_quoting_code():
    status, code, message = _code("a.py", b"def ok():\n    return 1\n\ndef broken(:\n    secret_token = 1\n")
    assert (status, code) == (400, "SYNTAX_ERROR")
    assert "line 4" in message and "secret_token" not in message


def test_syntax_error_message_ends_with_one_punctuation_mark():
    *_, message = _code("py2.py", b"print 'hello'\n")
    assert message.endswith("?") and not message.endswith("?.")


@pytest.mark.parametrize("raw, clean", [
    (r"C:\Users\me\Desktop\lab1.py", "lab1.py"), ("../../etc/lab1.py", "lab1.py"),
    ("lab\x001.py", "lab1.py"), ("  lab1.py  ", "lab1.py"), ("a" * 300 + ".py", ("a" * 300 + ".py")[-255:]),
])
def test_filename_is_reduced_to_a_safe_base_name(raw, clean):
    assert clean_filename(raw) == clean


def test_read_limited_stops_at_the_limit():
    assert read_limited(io.BytesIO(b"x" * 1024), 1024) == b"x" * 1024
    with pytest.raises(AppError) as err:
        read_limited(io.BytesIO(b"x" * 1025), 1024)
    assert err.value.status_code == 413 and err.value.code == "FILE_TOO_LARGE"


def test_sr07_oversized_request_refused_before_the_body_is_read():
    r = TestClient(app).post("/api/v1/assignments/1/submissions",
                             files={"file": ("big.py", b"#" * HARD_LIMIT, "text/x-python")})
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_student_never_sees_the_result():
    assert student_state("Pending") == "Processing"
    assert {student_state(s) for s in ("Processed", "Needs_Review", "Reviewed")} == {"Complete"}
