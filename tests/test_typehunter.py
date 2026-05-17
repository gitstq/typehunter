"""Tests for TypeHunter type checking engine."""

import ast
import tempfile
import textwrap
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from typehunter.checker import TypeChecker, Issue, Severity
from typehunter.coverage import CoverageAnalyzer
from typehunter.config import Config
from typehunter.rules import (
    MissingReturnTypeRule,
    MissingParamTypeRule,
    InconsistentReturnTypeRule,
    get_all_rules,
)


class TestMissingReturnTypeRule:
    """Tests for TH100 - Missing return type."""

    def test_function_without_return_type(self):
        rule = MissingReturnTypeRule()
        source = textwrap.dedent("""
            def greet(name):
                return "Hello, " + name
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 1
        assert issues[0].code == "TH100"
        assert "greet" in issues[0].message

    def test_function_with_return_type(self):
        rule = MissingReturnTypeRule()
        source = textwrap.dedent("""
            def greet(name: str) -> str:
                return "Hello, " + name
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 0

    def test_skip_dunder_methods(self):
        rule = MissingReturnTypeRule()
        source = textwrap.dedent("""
            def __init__(self, value):
                self.value = value
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 0

    def test_skip_empty_body(self):
        rule = MissingReturnTypeRule()
        source = textwrap.dedent("""
            def todo():
                pass
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 0

    def test_skip_property(self):
        rule = MissingReturnTypeRule()
        source = textwrap.dedent("""
            @property
            def name(self):
                return self._name
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 0

    def test_infer_return_type_str(self):
        rule = MissingReturnTypeRule()
        source = textwrap.dedent("""
            def get_name():
                return "Alice"
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 1
        assert "-> str" in issues[0].fix_suggestion

    def test_infer_return_type_none(self):
        rule = MissingReturnTypeRule()
        source = textwrap.dedent("""
            def setup():
                print("Setting up...")
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 1
        assert "-> None" in issues[0].fix_suggestion


class TestMissingParamTypeRule:
    """Tests for TH101 - Missing parameter type."""

    def test_param_without_type(self):
        rule = MissingParamTypeRule()
        source = textwrap.dedent("""
            def greet(name):
                return "Hello, " + name
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 1
        assert issues[0].code == "TH101"
        assert "name" in issues[0].message

    def test_param_with_type(self):
        rule = MissingParamTypeRule()
        source = textwrap.dedent("""
            def greet(name: str) -> str:
                return "Hello, " + name
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 0

    def test_skip_self_param(self):
        rule = MissingParamTypeRule()
        source = textwrap.dedent("""
            class Foo:
                def bar(self, x):
                    return x + 1
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        # Should only flag 'x', not 'self'
        assert len(issues) == 1
        assert "x" in issues[0].message

    def test_infer_bool_param(self):
        rule = MissingParamTypeRule()
        source = textwrap.dedent("""
            def process(enabled):
                pass
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 1
        assert "bool" in issues[0].fix_suggestion


class TestInconsistentReturnTypeRule:
    """Tests for TH106 - Inconsistent return types."""

    def test_inconsistent_returns(self):
        rule = InconsistentReturnTypeRule()
        source = textwrap.dedent("""
            def maybe(value):
                if value:
                    return 42
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 1
        assert issues[0].code == "TH106"

    def test_consistent_returns(self):
        rule = InconsistentReturnTypeRule()
        source = textwrap.dedent("""
            def add(a, b):
                return a + b
        """).strip()
        tree = ast.parse(source)
        issues = rule.check(tree, source, "test.py")
        assert len(issues) == 0


class TestTypeChecker:
    """Integration tests for TypeChecker."""

    def test_check_file_with_issues(self):
        config = Config()
        checker = TypeChecker(config)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(textwrap.dedent("""
                def greet(name):
                    return "Hello, " + name

                def calculate(x, y):
                    return x + y

                class Calculator:
                    def add(self, a, b):
                        return a + b
            """).strip())
            f.flush()
            filepath = Path(f.name)

        try:
            results = checker.check_file(filepath)
            assert results.lines_checked > 0
            assert results.functions_checked == 3
            assert results.classes_checked == 1
            assert len(results.issues) > 0
        finally:
            filepath.unlink()

    def test_check_clean_file(self):
        config = Config()
        checker = TypeChecker(config)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(textwrap.dedent("""
                def greet(name: str) -> str:
                    return "Hello, " + name

                def calculate(x: int, y: int) -> int:
                    return x + y
            """).strip())
            f.flush()
            filepath = Path(f.name)

        try:
            results = checker.check_file(filepath)
            # Should have fewer issues (maybe hints but no errors)
            errors = [i for i in results.issues if i.severity == Severity.ERROR]
            assert len(errors) == 0
        finally:
            filepath.unlink()


class TestCoverageAnalyzer:
    """Tests for CoverageAnalyzer."""

    def test_full_coverage(self):
        config = Config()
        analyzer = CoverageAnalyzer(config)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(textwrap.dedent("""
                def greet(name: str) -> str:
                    return "Hello, " + name

                def add(a: int, b: int) -> int:
                    return a + b
            """).strip())
            f.flush()
            filepath = Path(f.name)

        try:
            results = analyzer.analyze([filepath])
            assert results.overall_score == 100.0
            assert results.get_grade() == "A+"
        finally:
            filepath.unlink()

    def test_no_coverage(self):
        config = Config()
        analyzer = CoverageAnalyzer(config)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(textwrap.dedent("""
                def greet(name):
                    return "Hello"

                def add(a, b):
                    return a + b
            """).strip())
            f.flush()
            filepath = Path(f.name)

        try:
            results = analyzer.analyze([filepath])
            assert results.overall_score < 100.0
        finally:
            filepath.unlink()


class TestRulesRegistry:
    """Tests for rules registry."""

    def test_all_rules_loaded(self):
        rules = get_all_rules()
        assert len(rules) >= 10

    def test_unique_codes(self):
        rules = get_all_rules()
        codes = [r.code for r in rules]
        assert len(codes) == len(set(codes)), "Rule codes must be unique"


if __name__ == "__main__":
    import unittest
    unittest.main()
