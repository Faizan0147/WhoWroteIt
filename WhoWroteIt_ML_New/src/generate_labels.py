"""
Label generation: turns one raw record into four labelled samples.

    human_code   -> label 0 (Human-written)
    chatgpt_code -> label 1 (AI-generated)
    dsc_code     -> label 1 (AI-generated, DeepSeek-Coder)
    qwen_code    -> label 1 (AI-generated)

Every sample keeps its problem id (hm_index) so that all versions of the same
problem can be kept in the same split later. Used by clean_dataset.py.
"""

from src import config


def record_to_samples(record, line_number):
    """Return 4 sample dicts (code not yet checked) for one raw record."""
    problem_id = record.get("hm_index")
    samples = []
    for field, (source, label) in config.CODE_FIELDS.items():
        samples.append({
            "sample_id": f"{problem_id}::{source}",
            "problem_id": problem_id,
            "source": source,
            "source_field": field,
            "label": label,
            "raw_line": line_number,
            "code": record.get(field, None),
            "field_present": field in record,
        })
    return samples
