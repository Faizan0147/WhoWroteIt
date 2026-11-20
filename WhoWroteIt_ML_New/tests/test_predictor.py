"""Checks for predict_code().   Run all tests:  python -m pytest -q tests"""

import joblib
import pytest

from src import config
from src.predictor import DEFAULT_MODEL, predict_code

KEYS = {"prediction", "label", "ai_probability", "human_probability",
        "threshold", "model", "error"}

HUMAN_LIKE = (
    "def get_index_text(self, modname, name_cls):\n"
    "        if self.objtype.endswith('function'):\n"
    "            if not modname:\n"
    "                return _('%s() (built-in %s)') % \\\n"
    "                    (name_cls[0], self.chpl_type_name)\n"
    "            return _('%s() (in module %s)') % (name_cls[0], modname)\n"
    "        return ''"
)
AI_LIKE = (
    "import json\n\n"
    "def model_to_json(model):\n"
    '    """Return a JSON dictionary representing this model."""\n'
    "    # Convert the model attributes to a dictionary\n"
    "    data = {key: value for key, value in model.__dict__.items()}\n"
    "    return json.dumps(data)\n"
)
MULTILINE = (
    "class Stack:\n"
    "    def __init__(self):\n"
    "        self.items = []\n\n"
    "    def push(self, x):\n"
    "        self.items.append(x)\n\n"
    "    def pop(self):\n"
    "        return self.items.pop() if self.items else None\n"
)
VALID = [HUMAN_LIKE, AI_LIKE, MULTILINE, "x = 1", "def f(a,b):return a+b"]


def test_default_is_new_model_with_its_threshold():
    assert DEFAULT_MODEL == "new"
    result = predict_code(AI_LIKE)
    assert result["model"] == "new"
    assert result["threshold"] == 0.33
    assert result["threshold"] == joblib.load(config.NEW_MODEL_PATH)["threshold"]


def test_old_model_keeps_its_threshold():
    assert predict_code(AI_LIKE, model="old")["threshold"] == 0.52


@pytest.mark.parametrize("model", ["new", "old"])
@pytest.mark.parametrize("code", VALID)
def test_valid_code(model, code):
    r = predict_code(code, model=model)
    assert set(r) == KEYS and r["error"] is None
    assert r["label"] in (0, 1)
    assert r["prediction"] == ("AI-generated" if r["label"] else "Human-written")
    assert 0 <= r["ai_probability"] <= 1
    assert abs(r["ai_probability"] + r["human_probability"] - 1) < 1e-3
    assert (r["ai_probability"] >= r["threshold"]) == (r["label"] == 1)


@pytest.mark.parametrize("bad", [None, "", "   ", "\n\t\n", 123,
                                 "def broken(:\n    pass",
                                 "print 'python2 syntax'"])
def test_invalid_input(bad):
    r = predict_code(bad)
    assert set(r) == KEYS
    assert r["prediction"] == "Invalid input"
    assert r["label"] is None and r["ai_probability"] is None and r["error"]


def test_strict_mode_raises():
    with pytest.raises(ValueError):
        predict_code("def broken(:", strict=True)


def test_same_input_same_answer():
    assert predict_code(MULTILINE) == predict_code(MULTILINE)
