"""AST similarity between two functions score 0-100%."""
import difflib
import hashlib
from collections import Counter

from ML.src.plagiarism.ast_normalizer import (
    NormTree, normalize_function, to_tokens, node_count,
)

# Functions smaller than this look alike for everyone (e.g. "return a + b")
MIN_NODES = 12


def subtree_hashes(tree: NormTree) -> Counter:
    """Bag (multiset) of the hash of every subtree of the tree."""
    bag = Counter()

    def walk(node) -> str:
        label, children = node
        child_hashes = [walk(c) for c in children]
        h = hashlib.sha1(
            (label + "(" + ",".join(child_hashes) + ")").encode("utf-8")
        ).hexdigest()[:16]
        bag[h] += 1
        return h

    walk(tree)
    return bag


def dice(bag_a: Counter, bag_b: Counter) -> float:
    """Dice coefficient of two subtree-hash bags, 0.0 to 1.0."""
    total = sum(bag_a.values()) + sum(bag_b.values())
    if total == 0:
        return 1.0
    return 2 * sum((bag_a & bag_b).values()) / total


def sequence_ratio(tokens_a: list, tokens_b: list) -> float:
    """Similarity of two pre-order token lists, 0.0 to 1.0 (symmetric)"""
    if (len(tokens_a), tokens_a) > (len(tokens_b), tokens_b):
        tokens_a, tokens_b = tokens_b, tokens_a
    return difflib.SequenceMatcher(None, tokens_a, tokens_b, autojunk=False).ratio()


def hash_similarity(tree_a: NormTree, tree_b: NormTree) -> float:
    return dice(subtree_hashes(tree_a), subtree_hashes(tree_b))


def sequence_similarity(tree_a: NormTree, tree_b: NormTree) -> float:
    return sequence_ratio(to_tokens(tree_a), to_tokens(tree_b))


def similarity(tree_a: NormTree, tree_b: NormTree) -> float:
    """Similarity percentage (0.0-100.0) of two normalised trees"""
    score = 0.5 * hash_similarity(tree_a, tree_b) + 0.5 * sequence_similarity(tree_a, tree_b)
    return round(score * 100, 2)


def function_similarity(func_a, func_b) -> float:
    """Similarity percentage of two FunctionInfo objects"""
    return similarity(normalize_function(func_a), normalize_function(func_b))


def is_comparable(tree: NormTree) -> bool:
    """False for tiny functions that would give false matches"""
    return node_count(tree) >= MIN_NODES