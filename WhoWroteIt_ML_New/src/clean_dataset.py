"""
Step 1 - Dataset cleaning.

    python -m src.clean_dataset

Reads the raw dataset straight out of data/raw/python_dataset.zip (the zip is
never changed), turns each record into 4 labelled samples
(src/generate_labels.py), and removes samples that cannot be used:

  * the line is not valid JSON, or the record has no problem id
  * the code is missing, empty or only whitespace
  * the code is not valid Python 3 (checked with ast.parse)

The code text is kept exactly as written: no reformatting, because spacing
is one of the things the model looks at.

Writes
  data/interim/valid_samples.parquet   samples that passed (temporary file)
  data/interim/problems.parquet        problem id -> docstring (temporary file)
  reports/cleaning_report.csv          how many samples were kept / removed, and why
"""

import ast
import hashlib
import io
import json
import time
import warnings
import zipfile
from collections import Counter
from multiprocessing import Pool

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src import config
from src.generate_labels import record_to_samples

VALID_SAMPLES_PATH = config.INTERIM_DIR / "valid_samples.parquet"
PROBLEMS_PATH = config.INTERIM_DIR / "problems.parquet"
REPORT_PATH = config.REPORTS_DIR / "cleaning_report.csv"

SCHEMA = pa.schema([
    ("sample_id", pa.string()), ("problem_id", pa.string()),
    ("source", pa.string()), ("source_field", pa.string()),
    ("label", pa.int8()), ("raw_line", pa.int32()), ("code", pa.string()),
    ("code_sha1", pa.string()), ("code_length", pa.int32()),
])


def iter_records():
    """Yield (line_number, record or None, error or None) from the zip."""
    with zipfile.ZipFile(config.RAW_ZIP) as archive:
        with archive.open(config.RAW_MEMBER) as handle:
            text = io.TextIOWrapper(handle, encoding="utf-8")
            for line_number, line in enumerate(text, start=1):
                if not line.strip():
                    yield line_number, None, "blank_line"
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    yield line_number, None, "malformed_json"
                    continue
                if not isinstance(record, dict):
                    yield line_number, None, "json_not_an_object"
                    continue
                yield line_number, record, None


def check_code(code):
    """Return 'valid' or the reason the code cannot be used."""
    if code is None:
        return "missing_null"
    if not isinstance(code, str):
        return "missing_non_string"
    if code == "":
        return "empty_string"
    if not code.strip():
        return "whitespace_only"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ast.parse(code)
    except SyntaxError:
        return "invalid_python_syntax"
    except (ValueError, RecursionError, MemoryError):
        return "invalid_python_unparseable"
    return "valid"


def _check_batch(codes):
    return [check_code(c) for c in codes]


def sha1(text):
    return hashlib.sha1(text.encode("utf-8", "surrogatepass")).hexdigest()


def main():
    start = time.time()
    config.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    record_counts = Counter()
    sample_counts = Counter()          # (source, status) -> count
    problems = []
    writer = pq.ParquetWriter(VALID_SAMPLES_PATH, SCHEMA, compression="zstd")

    def flush(batch, pool):
        chunks = [[s["code"] for s in batch[i:i + 500]]
                  for i in range(0, len(batch), 500)]
        statuses = [s for part in pool.map(_check_batch, chunks) for s in part]
        keep = []
        for sample, status in zip(batch, statuses):
            if not sample["field_present"]:
                status = "missing_field"
            sample_counts[(sample["source"], status)] += 1
            if status == "valid":
                sample["code_sha1"] = sha1(sample["code"])
                sample["code_length"] = len(sample["code"])
                keep.append({k: sample[k] for k in SCHEMA.names})
        if keep:
            writer.write_table(pa.Table.from_pylist(keep, schema=SCHEMA))

    with Pool(2) as pool:
        batch = []
        for line_number, record, error in iter_records():
            record_counts["raw lines"] += 1
            if error:
                record_counts[f"removed record: {error}"] += 1
                continue
            problem_id = record.get("hm_index")
            if not isinstance(problem_id, str) or not problem_id.strip():
                record_counts["removed record: missing hm_index"] += 1
                continue
            if any(f not in record for f in config.REQUIRED_FIELDS):
                record_counts["records with a missing field"] += 1
            record_counts["usable records"] += 1
            problems.append({"problem_id": problem_id,
                             "docstring": record.get("docstring"),
                             "raw_line": line_number})
            batch.extend(record_to_samples(record, line_number))
            if len(batch) >= 20000:
                flush(batch, pool)
                batch = []
        if batch:
            flush(batch, pool)
    writer.close()
    pd.DataFrame(problems).to_parquet(PROBLEMS_PATH, index=False,
                                      compression="zstd")

    rows = [{"step": "cleaning", "source": "all", "result": k, "count": v}
            for k, v in record_counts.items()]
    for (source, status), n in sorted(sample_counts.items()):
        rows.append({"step": "cleaning", "source": source,
                     "result": "kept" if status == "valid" else f"removed: {status}",
                     "count": n})
    kept = sum(n for (s, st), n in sample_counts.items() if st == "valid")
    rows.append({"step": "cleaning", "source": "all",
                 "result": "kept", "count": kept})
    report = pd.DataFrame(rows)
    report.to_csv(REPORT_PATH, index=False)
    print(report.to_string(index=False))
    print(f"done in {time.time() - start:.0f}s")


if __name__ == "__main__":
    main()
