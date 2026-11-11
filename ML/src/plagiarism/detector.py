"""Plagiarism flagging between submissions """
from dataclasses import dataclass, field
from typing import List

from ML.src.plagiarism.ast_normalizer import (
    NormTree, normalize_function, fingerprint, node_count,
)
from ML.src.plagiarism.similarity import similarity, MIN_NODES

PLAGIARISM_ALERT_THRESHOLD = 70.0   # configurable by the admin 
MAX_SIZE_RATIO = 3.0                # skip pairs of very different size


@dataclass
class FunctionRef:
    function_id: int
    name: str
    tree: NormTree
    size: int
    fp: str


@dataclass
class SubmissionData:
    submission_id: int
    functions: List[FunctionRef] = field(default_factory=list)


@dataclass
class MatchedPair:
    function_id_a: int
    function_id_b: int
    function_similarity: float


@dataclass
class PairResult:
    submission_id_a: int            # always smaller than submission_id_b
    submission_id_b: int
    similarity_score: float         # 0-100
    is_flagged: bool
    matched: List[MatchedPair] = field(default_factory=list)


def prepare_function(function_id: int, func) -> FunctionRef:
    """Normalise a FunctionInfo once, so it can be compared many times."""
    tree = normalize_function(func)
    return FunctionRef(function_id, func.qualified_name, tree,
                       node_count(tree), fingerprint(tree))


def prepare_submission(submission_id: int, functions) -> SubmissionData:
    """functions: list of (function_id, FunctionInfo)."""
    return SubmissionData(submission_id,
                          [prepare_function(fid, f) for fid, f in functions])


def _function_score(a: FunctionRef, b: FunctionRef) -> float:
    if a.fp == b.fp:
        return 100.0
    if max(a.size, b.size) / min(a.size, b.size) > MAX_SIZE_RATIO:
        return 0.0
    return similarity(a.tree, b.tree)


def compare_submissions(sub_a: SubmissionData, sub_b: SubmissionData,
                        threshold: float = PLAGIARISM_ALERT_THRESHOLD) -> PairResult:
    """Compare two submissions function by function."""
    if sub_a.submission_id > sub_b.submission_id:      # DB rule: a < b
        sub_a, sub_b = sub_b, sub_a

    funcs_a = [f for f in sub_a.functions if f.size >= MIN_NODES]
    funcs_b = [f for f in sub_b.functions if f.size >= MIN_NODES]

    scored = []
    for fa in funcs_a:
        for fb in funcs_b:
            scored.append((_function_score(fa, fb), fa, fb))

    best = max((s for s, _, _ in scored), default=0.0)

    # one-to-one matching of the pairs at or above the threshold
    matched, used_a, used_b = [], set(), set()
    for score, fa, fb in sorted((t for t in scored if t[0] >= threshold),
                                key=lambda t: -t[0]):
        if fa.function_id in used_a or fb.function_id in used_b:
            continue
        used_a.add(fa.function_id)
        used_b.add(fb.function_id)
        matched.append(MatchedPair(fa.function_id, fb.function_id, score))

    return PairResult(sub_a.submission_id, sub_b.submission_id,
                      round(best, 2), best >= threshold, matched)


def submission_plagiarism_score(results: List[PairResult], submission_id: int) -> float:
    """Highest pair score involving this submission; 0 if none (SR-15)."""
    scores = [r.similarity_score for r in results
              if submission_id in (r.submission_id_a, r.submission_id_b)]
    return max(scores, default=0.0)