"""Combined features per function (#40)."""
import textwrap

from ML.src.parsing.source_parser import parse_source
from ML.src.parsing.function_extractor import extract_functions
from ML.src.features.basic_features import calculate_basic_features
from ML.src.features.lexical_features import calculate_lexical_features
from ML.src.features.structural_features import extract_structural_features


def extract_all_features(func) -> dict:
    code = textwrap.dedent(func.snippet)   # methods are indented
    features = calculate_basic_features(code)
    features.update(calculate_lexical_features(code))
    features.update(extract_structural_features(func).to_dict())
    return features


def extract_file_features(source: str) -> list:
    """One record per function. Empty list = no functions (SR-13)."""
    parsed = parse_source(source)
    if not parsed.is_valid:
        raise ValueError(parsed.error_message)
    return [
        {"function_name": f.qualified_name,
         "start_line": f.start_line,
         "end_line": f.end_line,
         "features": extract_all_features(f)}
        for f in extract_functions(source, parsed.tree)
    ]