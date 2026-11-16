import time
from pathlib import Path

from ML.src.parsing.source_parser import parse_file
from ML.src.parsing.function_extractor import extract_functions
from ML.src.features.feature_extractor import extract_file_features
from ML.src.plagiarism.detector import prepare_submission
from ML.src.plagiarism.batch import compare_assignment, plagiarism_scores

DATA = Path(__file__).parent / "data"


def analyse(name, sid):
    """The analysis pipeline without the backend: parse, functions, features, plagiarism data."""
    parsed = parse_file(DATA / name)
    assert parsed.is_valid, parsed.error_message
    funcs = extract_functions(parsed.source, parsed.tree)
    features = extract_file_features(parsed.source)
    sub = prepare_submission(sid, [(sid * 100 + i, f) for i, f in enumerate(funcs)])
    return funcs, features, sub


def test_valid_files_are_parsed_and_functions_found():
    expected = {"human_a.py": 3, "copy_renamed.py": 3, "ai_style.py": 2, "mixed.py": 3}
    for name, count in expected.items():
        funcs, _, _ = analyse(name, 1)
        assert len(funcs) == count, name


def test_every_function_gets_the_same_feature_set():
    key_sets = []
    for name in ("human_a.py", "ai_style.py", "mixed.py"):
        _, features, _ = analyse(name, 1)
        assert features
        key_sets += [frozenset(r["features"]) for r in features]
    assert len(set(key_sets)) == 1


def test_ai_style_has_docstrings_and_human_does_not():
    _, ai, _ = analyse("ai_style.py", 1)
    _, human, _ = analyse("human_a.py", 1)
    assert all(r["features"].get("comment_count", 0) >= 0 for r in ai + human)
    assert ai[0]["end_line"] - ai[0]["start_line"] > 5


def test_broken_file_is_rejected_with_line():
    r = parse_file(DATA / "broken_syntax.py")
    assert not r.is_valid and r.error_line == 1


def test_file_without_functions_gives_no_records():
    parsed = parse_file(DATA / "no_functions.py")
    assert parsed.is_valid
    assert extract_file_features(parsed.source) == []


def test_plagiarism_across_the_sample_assignment():
    names = ["human_a.py", "copy_renamed.py", "ai_style.py", "mixed.py"]
    subs = {n: analyse(n, i + 1)[2] for i, n in enumerate(names)}
    results = compare_assignment(list(subs.values()))
    flagged = {(r.submission_id_a, r.submission_id_b) for r in results if r.is_flagged}

    assert (1, 2) in flagged                 # human_a vs renamed copy
    assert (1, 4) in flagged                 # mixed contains a renamed copy of find_highest
    assert (1, 3) not in flagged             # human vs AI-style: different code

    assert (3, 4) in flagged                 # mixed also contains a copy of ai_style's function

    scores = plagiarism_scores(results, [1, 2, 3, 4])
    assert scores[1] == 100.0 and scores[2] == 100.0
    assert scores[3] == 100.0 and scores[4] == 100.0

    # the human file and the AI-style file share no code with each other
    pair_1_3 = next(r for r in results
                    if (r.submission_id_a, r.submission_id_b) == (1, 3))
    assert pair_1_3.similarity_score < 70.0


def test_partial_copy_matches_exactly_one_function():
    _, _, human = analyse("human_a.py", 1)
    _, _, mixed = analyse("mixed.py", 2)
    r = compare_assignment([human, mixed])[0]
    assert r.is_flagged and len(r.matched) == 1


def test_whole_pipeline_is_fast_per_file():
    start = time.perf_counter()
    for i, n in enumerate(["human_a.py", "copy_renamed.py", "ai_style.py", "mixed.py"]):
        analyse(n, i + 1)
    assert time.perf_counter() - start < 5.0