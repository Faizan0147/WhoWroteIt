"""Plagiarism flagging between submissions"""
from collections import Counter
from dataclasses import dataclass, field
from typing import List

from ML.src.plagiarism.ast_normalizer import (
    NormTree, normalize_function, fingerprint, node_count, to_tokens,
)
from ML.src.plagiarism.similarity import (
    MIN_NODES, subtree_hashes, dice, sequence_ratio,
)

PLAGIARISM_ALERT_THRESHOLD = 70.0   
MAX_SIZE_RATIO = 3.0                # skip pairs of very different size


@dataclass
class FunctionRef:
    function_id: int
    name: str
    tree: NormTree
    size: int
    fp: str
    tokens: list = field(default_factory=list)       # computed once
    bag: Counter = field(default_factory=Counter)    # computed once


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
                       node_count(tree), fingerprint(tree),
                       to_tokens(tree), subtree_hashes(tree))


def prepare_submission(submission_id: int, functions) -> SubmissionData:
    """functions: list of (function_id, FunctionInfo)"""
    return SubmissionData(submission_id,
                          [prepare_function(fid, f) for fid, f in functions])


def _function_score(a: FunctionRef, b: FunctionRef,
                    threshold: float = PLAGIARISM_ALERT_THRESHOLD) -> float:
    """Similarity (0-100) of two functions.
    Pairs that cannot reach the threshold return a lower bound, because
    score = 50*dice + 50*sequence and sequence <= 1"""
    if a.fp == b.fp:
        return 100.0
    if max(a.size, b.size) / min(a.size, b.size) > MAX_SIZE_RATIO:
        return 0.0
    d = dice(a.bag, b.bag)
    if 50 * d + 50 < threshold:
        return round(50 * d, 2)
    s = sequence_ratio(a.tokens, b.tokens)
    return round(100 * (0.5 * d + 0.5 * s), 2)


def compare_submissions(sub_a: SubmissionData, sub_b: SubmissionData,
                        threshold: float = PLAGIARISM_ALERT_THRESHOLD) -> PairResult:
    """Compare two submissions function by function."""
    if sub_a.submission_id > sub_b.submission_id:      # DB rule: a < b
        sub_a, sub_b = sub_b, sub_a

    funcs_a = [f for f in sub_a.functions if f.size >= MIN_NODES]
    funcs_b = [f for f in sub_b.functions if f.size >= MIN_NODES]

    scored = [(_function_score(fa, fb, threshold), fa, fb)
              for fa in funcs_a for fb in funcs_b]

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
    """Highest pair score involving this submission; 0 if none"""
    scores = [r.similarity_score for r in results
              if submission_id in (r.submission_id_a, r.submission_id_b)]
    return max(scores, default=0.0)