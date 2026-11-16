import random
import time

from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions
from ML.src.plagiarism.detector import prepare_submission
from ML.src.plagiarism.batch import compare_new_submission


def make_function(rng, name):
    #A random but valid function with loops, branches and calls
    lines = [f"def {name}(data, limit):", "    result = []"]
    indent = "    "
    for _ in range(rng.randint(2, 5)):
        kind = rng.choice(["for", "while", "if", "call", "assign"])
        if kind == "for":
            lines += [f"{indent}for x in data:",
                      f"{indent}    if x > {rng.randint(1, 50)}:",
                      f"{indent}        result.append(x * {rng.randint(2, 9)})"]
        elif kind == "while":
            lines += [f"{indent}i = 0",
                      f"{indent}while i < len(data):",
                      f"{indent}    result.append(data[i] + {rng.randint(1, 9)})",
                      f"{indent}    i += 1"]
        elif kind == "if":
            lines += [f"{indent}if limit > {rng.randint(1, 99)} and data:",
                      f"{indent}    result.append(limit)",
                      f"{indent}else:",
                      f"{indent}    result.append(0)"]
        elif kind == "call":
            lines.append(f"{indent}result = sorted(set(result))")
        else:
            lines.append(f"{indent}total = sum(result) // {rng.randint(1, 9)}")
    lines.append("    return result")
    return "\n".join(lines)


def make_submission(rng, sid, n_functions=8):
    code = "\n\n".join(make_function(rng, f"f{i}") for i in range(n_functions))
    tree = parse_source(code).tree
    funcs = extract_functions(code, tree)
    return prepare_submission(sid, [(sid * 100 + i, f) for i, f in enumerate(funcs)])


def test_new_upload_against_200_submissions_is_fast():
    rng = random.Random(42)
    existing = [make_submission(rng, sid) for sid in range(1, 201)]
    new = make_submission(rng, 999)

    start = time.perf_counter()
    results = compare_new_submission(new, existing)
    elapsed = time.perf_counter() - start

    print(f"\n200 submissions x 8 functions: {elapsed:.2f}s")
    assert len(results) == 200
    assert elapsed < 3.0, f"plagiarism check took {elapsed:.2f}s (budget 3s)"


def test_preparing_a_submission_is_fast():
    rng = random.Random(7)
    start = time.perf_counter()
    for sid in range(50):
        make_submission(rng, sid)
    assert time.perf_counter() - start < 5.0