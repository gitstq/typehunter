"""
Type coverage analysis engine.
"""

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import Config


@dataclass
class FunctionCoverage:
    """Type coverage for a single function."""
    name: str
    line: int
    has_return_type: bool = False
    has_param_types: bool = False
    total_params: int = 0
    typed_params: int = 0
    is_method: bool = False

    @property
    def score(self) -> float:
        """Coverage score for this function (0-100)."""
        if self.total_params == 0 and not self.is_method:
            return 100.0 if self.has_return_type else 50.0

        param_score = (self.typed_params / max(self.total_params, 1)) * 50
        return_score = 50.0 if self.has_return_type else 0.0
        return param_score + return_score


@dataclass
class ClassCoverage:
    """Type coverage for a single class."""
    name: str
    line: int
    methods: List[FunctionCoverage] = field(default_factory=list)
    has_type_hints: bool = False

    @property
    def score(self) -> float:
        if not self.methods:
            return 100.0 if self.has_type_hints else 0.0
        return sum(m.score for m in self.methods) / len(self.methods)


@dataclass
class FileCoverage:
    """Type coverage for a single file."""
    file: str
    lines: int = 0
    functions: List[FunctionCoverage] = field(default_factory=list)
    classes: List[ClassCoverage] = field(default_factory=list)

    @property
    def score(self) -> float:
        all_funcs = list(self.functions)
        for cls in self.classes:
            all_funcs.extend(cls.methods)

        if not all_funcs:
            return 100.0  # No functions = perfect coverage

        return sum(f.score for f in all_funcs) / len(all_funcs)

    @property
    def total_functions(self) -> int:
        count = len(self.functions)
        for cls in self.classes:
            count += len(cls.methods)
        return count

    @property
    def typed_functions(self) -> int:
        count = sum(1 for f in self.functions if f.score >= 80)
        for cls in self.classes:
            count += sum(1 for m in cls.methods if m.score >= 80)
        return count


@dataclass
class CoverageResults:
    """Aggregated coverage results."""
    files: List[FileCoverage] = field(default_factory=list)
    total_files: int = 0
    total_functions: int = 0
    total_classes: int = 0

    @property
    def overall_score(self) -> float:
        if not self.files:
            return 100.0
        return sum(f.score for f in self.files) / len(self.files)

    @property
    def total_typed_functions(self) -> int:
        return sum(f.typed_functions for f in self.files)

    @property
    def coverage_by_file(self) -> Dict[str, float]:
        return {f.file: f.score for f in self.files}

    def get_grade(self) -> str:
        """Get letter grade for overall coverage."""
        score = self.overall_score
        if score >= 90:
            return "A+"
        elif score >= 80:
            return "A"
        elif score >= 70:
            return "B"
        elif score >= 60:
            return "C"
        elif score >= 40:
            return "D"
        else:
            return "F"


class CoverageAnalyzer:
    """Type coverage analysis engine."""

    def __init__(self, config: Config):
        self.config = config

    def analyze(self, files: List[Path]) -> CoverageResults:
        """Analyze type coverage for multiple files."""
        results = CoverageResults(total_files=len(files))

        for filepath in files:
            file_coverage = self._analyze_file(filepath)
            results.files.append(file_coverage)
            results.total_functions += file_coverage.total_functions
            results.total_classes += len(file_coverage.classes)

        return results

    def _analyze_file(self, filepath: Path) -> FileCoverage:
        """Analyze type coverage for a single file."""
        coverage = FileCoverage(file=str(filepath))

        try:
            source = filepath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return coverage

        coverage.lines = len(source.splitlines())

        try:
            tree = ast.parse(source, filename=str(filepath))
        except SyntaxError:
            return coverage

        # Analyze top-level functions
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_cov = self._analyze_function(node)
                coverage.functions.append(func_cov)
            elif isinstance(node, ast.ClassDef):
                class_cov = self._analyze_class(node)
                coverage.classes.append(class_cov)

        return coverage

    def _analyze_function(
        self, node: ast.FunctionDef, is_method: bool = False
    ) -> FunctionCoverage:
        """Analyze type coverage for a function."""
        func = FunctionCoverage(
            name=node.name,
            line=node.lineno,
            has_return_type=node.returns is not None,
            is_method=is_method,
        )

        # Count parameters (skip self/cls for methods)
        all_args = node.args.args + node.args.posonlyargs + node.args.kwonlyargs
        for arg in all_args:
            if is_method and arg.arg in ("self", "cls"):
                continue
            func.total_params += 1
            if arg.annotation:
                func.typed_params += 1

        return func

    def _analyze_class(self, node: ast.ClassDef) -> ClassCoverage:
        """Analyze type coverage for a class."""
        cls = ClassCoverage(name=node.name, line=node.lineno)

        # Check for class-level type hints
        for item in node.body:
            if isinstance(item, ast.AnnAssign):
                cls.has_type_hints = True
                break

        # Analyze methods
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_cov = self._analyze_function(item, is_method=True)
                cls.methods.append(method_cov)

        return cls
