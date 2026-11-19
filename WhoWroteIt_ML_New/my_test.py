"""
WhoWroteIt - a self-test you can run yourself.

HOW TO RUN
    1. Put this file in your WhoWroteIt_ML folder (next to run_pipeline.py).
    2. Open a terminal in that folder and type:

           python my_test.py

WHAT IT DOES
    PART 1  Checks that the module works.        Every line should say PASS.
    PART 2  Predicts 8 real code samples whose author is known
            (2 human, 2 ChatGPT, 2 DeepSeek, 2 Qwen) and shows if it was right.
    PART 3  Predicts YOUR code. Paste it into MY_CODE just below.

You can also add your own examples to EXAMPLES in PART 2:
    ("who wrote it", 0 for human or 1 for AI, r'''your code'''),
"""

# ======================================================================
# PART 3 - YOUR CODE: replace the code between the triple quotes
# ======================================================================
MY_CODE = r'''def greet(name):
    return "Hello, " + name
'''


import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from src.predictor import predict_code  # noqa: E402


# ======================================================================
# PART 1 - does the module work?
# ======================================================================
def part1_checks():
    print("PART 1 - Module checks")
    print("-" * 70)
    sample = "def add(a, b):\n    return a + b\n"
    result = predict_code(sample)
    checks = [
        ("The new model loads and is used by default",
         result["model"] == "new"),
        ("The new model uses threshold 0.33",
         result["threshold"] == 0.33),
        ("The old model loads and uses threshold 0.52",
         predict_code(sample, model="old")["threshold"] == 0.52),
        ("The answer has all 7 fields",
         set(result) == {"prediction", "label", "ai_probability",
                         "human_probability", "threshold", "model", "error"}),
        ("AI and human probabilities add up to 1",
         abs(result["ai_probability"] + result["human_probability"] - 1) < 0.001),
        ("The label follows the threshold",
         (result["ai_probability"] >= 0.33) == (result["label"] == 1)),
        ("The same code always gives the same answer",
         predict_code(sample) == predict_code(sample)),
        ("Empty text is rejected",
         predict_code("")["prediction"] == "Invalid input"),
        ("None is rejected",
         predict_code(None)["prediction"] == "Invalid input"),
        ("Only spaces is rejected",
         predict_code("   ")["prediction"] == "Invalid input"),
        ("Broken Python is rejected",
         predict_code("def broken(:")["prediction"] == "Invalid input"),
        ("A number instead of text is rejected",
         predict_code(123)["prediction"] == "Invalid input"),
    ]
    passed = 0
    for name, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
        passed += ok
    print(f"\n  {passed}/{len(checks)} checks passed\n")
    return passed, len(checks)


# ======================================================================
# PART 2 - real examples with a known author
#          (who wrote it, true label: 0 = Human, 1 = AI, the code)
# ======================================================================
EXAMPLES = [
    # gp162392::human  (from the held-out test set)
    ('Human (GitHub)', 0, r'''def trace_region_count(self):
        cmd = enums.JLinkTraceCommand.GET_NUM_REGIONS
        data = ctypes.c_uint32(0)
        res = self._dll.JLINKARM_TRACE_Control(cmd, ctypes.byref(data))
        if (res == 1):
            raise errors.JLinkException('Failed to get trace region count.')
        return data.value'''),
    # gp262917::human  (from the held-out test set)
    ('Human (GitHub)', 0, r'''def get_response_handler(self):
        assert self.response_handler is not None, \
            'Please define a response_handler ' \
            ' for Endpoint: %s' % self.__class__.__name__
        return self.response_handler(self, **self.get_response_handler_params())'''),
    # gp122617::chatgpt  (from the held-out test set)
    ('AI (ChatGPT)', 1, r'''import pygame

def measure_font(*args):
    pygame.init()
    font = pygame.font.Font(None, 24)
    lengths = []
    for arg in args:
        text = font.render(arg, True, (0, 0, 0))
        lengths.append(text.get_width())
    pygame.quit()
    return lengths
'''),
    # gp128514::chatgpt  (from the held-out test set)
    ('AI (ChatGPT)', 1, r'''import requests

def make_request(url, method="GET", params=None, data=None):
    if method == "GET":
        response = requests.get(url, params=params)
    elif method == "POST":
        response = requests.post(url, data=data)
    else:
        raise ValueError("Invalid method. Must be 'GET' or 'POST'.")

    return response
'''),
    # gp085577::deepseek_coder  (from the held-out test set)
    ('AI (DeepSeek-Coder)', 1, r'''import numpy as np

def mete_upscale_iterative_alt(S, N, doublings):
    result = np.zeros(doublings + 1)
    result[0] = S

    for i in range(1, doublings + 1):
        N *= 2
        result[i] = N * S

    return result'''),
    # gp250426::deepseek_coder  (from the held-out test set)
    ('AI (DeepSeek-Coder)', 1, r'''import os

def _create_symlink_cygwin(self, initial_path, final_path):
    """Use cygwin to generate symbolic link"""
    try:
        os.symlink(initial_path, final_path)
        print("Symbolic link created successfully")
    except Exception as e:
        print("Error while creating symbolic link: ", str(e))'''),
    # gp255203::qwen  (from the held-out test set)
    ('AI (Qwen)', 1, r'''def match(self, subject):
    for (pattern, substitution) in self.patterns:
        if re.match(pattern, subject):
            yield (pattern, substitution)'''),
    # gp123399::qwen  (from the held-out test set)
    ('AI (Qwen)', 1, r'''def apmRecent(self, maxMatches=c.RECENT_MATCHES, **criteria):
    recent_matches = []
    for match in self.match_history.get_recent_matches(maxMatches, **criteria):
        apm_data = match.get_apm_data()
        if apm_data:
            recent_matches.append(apm_data)
    if recent_matches:
        average_apm = sum(recent_matches) / len(recent_matches)
    else:
        average_apm = 0
    return average_apm'''),
]


def part2_examples():
    print("PART 2 - Real examples with a known author")
    print("-" * 70)
    print(f"  {'#':<3}{'Written by':<22}{'Model says':<16}{'AI probability':<16}Result")
    correct = 0
    for i, (author, true_label, code) in enumerate(EXAMPLES, start=1):
        r = predict_code(code)
        right = r["label"] == true_label
        correct += right
        prob = "-" if r["ai_probability"] is None else f"{r['ai_probability']:.4f}"
        print(f"  {i:<3}{author:<22}{r['prediction']:<16}{prob:<16}"
              f"{'correct' if right else 'WRONG'}")
    print(f"\n  {correct}/{len(EXAMPLES)} predicted correctly "
          f"(threshold 0.33: AI probability 0.33 or more = AI)\n")
    return correct, len(EXAMPLES)


# ======================================================================
# PART 3 - your code
# ======================================================================
def part3_your_code():
    print("PART 3 - Your code (MY_CODE at the top of this file)")
    print("-" * 70)
    for model in ["new", "old"]:
        r = predict_code(MY_CODE, model=model)
        if r["label"] is None:
            print(f"  {model} model: {r['prediction']} - {r['error']}")
        else:
            print(f"  {model} model: {r['prediction']}  "
                  f"(AI probability {r['ai_probability']:.4f}, "
                  f"threshold {r['threshold']})")
    print()


if __name__ == "__main__":
    print()
    checks_passed, checks_total = part1_checks()
    right, total = part2_examples()
    part3_your_code()
    print("=" * 70)
    print(f"SUMMARY: module checks {checks_passed}/{checks_total} passed, "
          f"examples {right}/{total} correct")
    print("=" * 70)
    sys.exit(0 if checks_passed == checks_total else 1)
