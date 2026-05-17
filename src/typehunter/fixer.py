"""
Auto-fix engine for simple type issues.
"""

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from .config import Config
from .checker import Issue, Severity


@dataclass
class FixResult:
    """Result of auto-fixing issues."""
    fixed_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    fixed_files: List[str] = field(default_factory=list)


class TypeFixer:
    """Auto-fix engine for type issues."""

    # Common type mappings for inference
    TYPE_HINTS = {
        "None": "None",
        "True": "bool",
        "False": "bool",
        "0": "int",
        "1": "int",
        "0.0": "float",
        '""': "str",
        "''": "str",
        "[]": "list",
        "{}": "dict",
        "set()": "set",
        "tuple()": "tuple",
        "b''": "bytes",
        'b""': "bytes",
    }

    def __init__(self, config: Config):
        self.config = config
        self.fix_options = config.fix_options

    def fix_issues(self, issues: List[Issue]) -> FixResult:
        """Attempt to fix type issues."""
        result = FixResult()

        # Group issues by file
        file_issues: Dict[str, List[Issue]] = {}
        for issue in issues:
            if issue.fix_suggestion is None:
                result.skipped_count += 1
                continue
            if issue.file not in file_issues:
                file_issues[issue.file] = []
            file_issues[issue.file].append(issue)

        # Fix each file
        for filepath, file_issue_list in file_issues.items():
            try:
                fixed = self._fix_file(Path(filepath), file_issue_list)
                if fixed > 0:
                    result.fixed_count += fixed
                    result.fixed_files.append(filepath)
            except Exception:
                result.failed_count += len(file_issue_list)

        return result

    def _fix_file(self, filepath: Path, issues: List[Issue]) -> int:
        """Fix issues in a single file."""
        if not filepath.exists():
            return 0

        source = filepath.read_text(encoding="utf-8")
        lines = source.splitlines(keepends=True)

        # Sort issues by line in reverse order to avoid offset shifts
        sorted_issues = sorted(issues, key=lambda i: i.line, reverse=True)

        fixed = 0
        applied_lines: Set[int] = set()

        for issue in sorted_issues:
            if issue.line - 1 >= len(lines):
                continue
            if issue.line - 1 in applied_lines:
                continue
            if issue.fix_suggestion is None:
                continue

            line_idx = issue.line - 1
            original_line = lines[line_idx]

            # Apply fix suggestion
            new_line = self._apply_fix(original_line, issue)

            if new_line != original_line:
                lines[line_idx] = new_line
                applied_lines.add(line_idx)
                fixed += 1

        if fixed > 0:
            filepath.write_text("".join(lines), encoding="utf-8")

        return fixed

    def _apply_fix(self, line: str, issue: Issue) -> str:
        """Apply a fix suggestion to a line."""
        suggestion = issue.fix_suggestion

        if issue.code == "TH100":
            # Add return type annotation
            return self._add_return_type(line, suggestion)
        elif issue.code == "TH101":
            # Add parameter type annotation
            return self._add_param_type(line, suggestion)
        elif issue.code == "TH102":
            # Simplify Optional[Union[...]]
            return self._simplify_optional(line, suggestion)
        elif issue.code == "TH103":
            # Add missing type import
            return line  # Imports handled separately
        else:
            # Generic fix: use suggestion as replacement
            return suggestion if suggestion else line

    def _add_return_type(self, line: str, suggestion: str) -> str:
        """Add return type annotation to a function definition."""
        # Match function def without return type
        match = re.match(r'^(\s*async\s+def\s+\w+\s*\([^)]*\))(\s*:)', line)
        if match:
            return f"{match.group(1)} -> {suggestion}{match.group(2)}\n"
        match = re.match(r'^(\s*def\s+\w+\s*\([^)]*\))(\s*:)', line)
        if match:
            return f"{match.group(1)} -> {suggestion}{match.group(2)}\n"
        return line

    def _add_param_type(self, line: str, suggestion: str) -> str:
        """Add parameter type annotation."""
        # Simple approach: if suggestion contains param:type, apply it
        if ":" not in line and "=" not in line:
            # param without type or default
            return line.replace(suggestion.split(":")[0], suggestion)
        return line

    def _simplify_optional(self, line: str, suggestion: str) -> str:
        """Simplify Optional[Union[...]] to Optional[...] or | None."""
        if suggestion:
            return suggestion + "\n"
        return line
