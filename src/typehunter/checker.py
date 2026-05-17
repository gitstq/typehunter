"""
Core type checking engine based on Python AST analysis.
"""

import ast
import inspect
import textwrap
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import Config
from .rules import get_all_rules, BaseRule, Severity, Issue


@dataclass
class FileResult:
    """Type checking results for a single file."""
    file: str
    issues: List[Issue] = field(default_factory=list)
    lines_checked: int = 0
    functions_checked: int = 0
    classes_checked: int = 0
    annotations_found: int = 0
    parse_error: Optional[str] = None

    @property
    def has_errors(self) -> bool:
        return any(i.severity == Severity.ERROR for i in self.issues)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == Severity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for i in self.issues if i.severity in (Severity.INFO, Severity.HINT))


@dataclass
class CheckResults:
    """Aggregated type checking results."""
    files: List[FileResult] = field(default_factory=list)
    total_files: int = 0
    total_lines: int = 0
    total_functions: int = 0
    total_classes: int = 0
    total_annotations: int = 0

    @property
    def issues(self) -> List[Issue]:
        result = []
        for f in self.files:
            result.extend(f.issues)
        return result

    @property
    def total_issues(self) -> int:
        return len(self.issues)

    @property
    def error_count(self) -> int:
        return sum(f.error_count for f in self.files)

    @property
    def warning_count(self) -> int:
        return sum(f.warning_count for f in self.files)

    @property
    def info_count(self) -> int:
        return sum(f.info_count for f in self.files)

    def has_errors(self) -> bool:
        return self.error_count > 0

    def get_issues_by_severity(self) -> Dict[str, List[Issue]]:
        result: Dict[str, List[Issue]] = {}
        for issue in self.issues:
            sev = issue.severity.value
            if sev not in result:
                result[sev] = []
            result[sev].append(issue)
        return result


class TypeChecker:
    """Main type checking engine."""

    def __init__(self, config: Config):
        self.config = config
        self.rules = self._load_rules()
        self._type_cache: Dict[str, Set[str]] = {}

    def _load_rules(self) -> List[BaseRule]:
        """Load and filter rules based on configuration."""
        all_rules = get_all_rules()
        min_level = self.config.severity_level
        return [
            r for r in all_rules
            if r.severity.level <= min_level
        ]

    def check_files(self, files: List[Path]) -> CheckResults:
        """Check multiple files for type issues."""
        results = CheckResults(total_files=len(files))

        for filepath in files:
            file_result = self.check_file(filepath)
            results.files.append(file_result)
            results.total_lines += file_result.lines_checked
            results.total_functions += file_result.functions_checked
            results.total_classes += file_result.classes_checked
            results.total_annotations += file_result.annotations_found

        return results

    def check_file(self, filepath: Path) -> FileResult:
        """Check a single file for type issues."""
        result = FileResult(file=str(filepath))

        try:
            source = filepath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            result.parse_error = f"Cannot read file: {e}"
            return result

        try:
            tree = ast.parse(source, filename=str(filepath))
        except SyntaxError as e:
            result.parse_error = f"Syntax error at line {e.lineno}: {e.msg}"
            return result

        result.lines_checked = len(source.splitlines())

        # Count functions, classes, and annotations
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                result.functions_checked += 1
            elif isinstance(node, ast.ClassDef):
                result.classes_checked += 1

            # Count annotations
            if isinstance(node, ast.AnnAssign):
                result.annotations_found += 1
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.returns:
                    result.annotations_found += 1
                for arg in node.args.args + node.args.posonlyargs + node.args.kwonlyargs:
                    if arg.annotation:
                        result.annotations_found += 1

        # Run all rules
        for rule in self.rules:
            try:
                rule_issues = rule.check(tree, source, str(filepath))
                result.issues.extend(rule_issues)
            except Exception:
                # Rules should not crash the checker
                pass

        # Sort issues by line number
        result.issues.sort(key=lambda i: (i.line, i.column))

        return result
