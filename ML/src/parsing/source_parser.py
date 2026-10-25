"""Source parsing and syntax validation"""
import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

MAX_FILE_BYTES = 5 * 1024 * 1024  # default 5 MB (configurable by admin)


@dataclass
class ParseResult:
    is_valid: bool
    source: str = ""
    tree: Optional[ast.Module] = None
    error_message: Optional[str] = None
    error_line: Optional[int] = None
    error_column: Optional[int] = None


def parse_source(source: str, filename: str = "<submission>") -> ParseResult:
    """Parse Python source text into an AST and validate its syntax."""
    if not source or not source.strip():
        return ParseResult(False, source, error_message="File is empty")
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as e:
        return ParseResult(False, source, error_message=e.msg,
                           error_line=e.lineno, error_column=e.offset)
    except (ValueError, RecursionError, MemoryError) as e:
        return ParseResult(False, source, error_message=f"Cannot parse file: {e}")
    return ParseResult(True, source, tree)


def parse_file(path, max_bytes: int = MAX_FILE_BYTES) -> ParseResult:
    """Read a .py file from disk, validate it and parse it."""
    p = Path(path)
    if p.suffix.lower() != ".py":
        return ParseResult(False, error_message="Only .py files are supported")
    if p.stat().st_size > max_bytes:
        return ParseResult(False, error_message="File exceeds the maximum size")
    try:
        source = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return ParseResult(False, error_message="File is not valid UTF-8 text")
    return parse_source(source, filename=p.name)