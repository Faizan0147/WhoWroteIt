"""The one place the backend imports the analysis code in ML/ (parsing, features, plagiarism).

ML/ lives at the repository root and imports itself as `ML.src...`, while the backend runs from Backend/.
This module puts the repository root on the import path once, so the rest of the backend imports from here
and never touches sys.path. The deployed backend must include the ML/ folder.
"""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from ML.src.parsing.source_parser import ParseResult, parse_source

__all__ = ["ParseResult", "parse_source"]
