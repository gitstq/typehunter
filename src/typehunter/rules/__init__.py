"""
Type checking rules registry and base classes.
"""

import ast
import re
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple


class Severity(Enum):
    """Issue severity levels."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    HINT = "hint"

    @property
    def level(self) -> int:
        return {"error": 0, "warning": 1, "info": 2, "hint": 3}[self.value]


class Issue:
    """A type checking issue."""
    __slots__ = ("code", "severity", "message", "file", "line", "column",
                 "end_line", "end_column", "fix_suggestion", "rule_name")

    def __init__(self, *, code, severity, message, file, line, column=0,
                 end_line=0, end_column=0, fix_suggestion=None, rule_name=""):
        self.code = code
        self.severity = severity if isinstance(severity, Severity) else Severity(severity)
        self.message = message
        self.file = file
        self.line = line
        self.column = column
        self.end_line = end_line
        self.end_column = end_column
        self.fix_suggestion = fix_suggestion
        self.rule_name = rule_name

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "endLine": self.end_line,
            "endColumn": self.end_column,
            "fixSuggestion": self.fix_suggestion,
            "rule": self.rule_name,
        }

class BaseRule(ABC):
    """Base class for all type checking rules."""

    code: str = ""
    name: str = ""
    description: str = ""
    severity: Severity = Severity.INFO

    @abstractmethod
    def check(
        self, tree: ast.AST, source: str, filepath: str
    ) -> List[Issue]:
        """Check the AST for type issues."""
        pass


class MissingReturnTypeRule(BaseRule):
    """TH100: Function missing return type annotation."""

    code = "TH100"
    name = "missing-return-type"
    description = "Function is missing return type annotation"
    severity = Severity.WARNING

    # Built-in decorators that don't need return types
    SKIP_DECORATORS = {
        "property", "setter", "deleter",
        "staticmethod", "classmethod",
        "abstractmethod", "abstractproperty",
        "cached_property", "lru_cache",
    }

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []
        lines = source.splitlines()

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            # Skip dunder methods
            if node.name.startswith("__") and node.name.endswith("__"):
                continue

            # Skip if has return type
            if node.returns is not None:
                continue

            # Skip if decorated with specific decorators
            skip = False
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Name) and decorator.id in self.SKIP_DECORATORS:
                    skip = True
                    break
                if isinstance(decorator, ast.Attribute):
                    if decorator.attr in self.SKIP_DECORATORS:
                        skip = True
                        break
            if skip:
                continue

            # Skip functions that only contain 'pass' or '...'
            if self._is_empty_body(node):
                continue

            # Infer return type from function body
            inferred = self._infer_return_type(node, source)
            fix = f"-> {inferred}" if inferred else "-> None"

            issues.append(Issue(
                code=self.code,
                severity=self.severity,
                message=f"Function '{node.name}' is missing return type annotation",
                file=filepath,
                line=node.lineno,
                column=node.col_offset,
                end_line=node.end_lineno or node.lineno,
                fix_suggestion=fix,
                rule_name=self.name,
            ))

        return issues

    def _is_empty_body(self, node: ast.FunctionDef) -> bool:
        """Check if function body is essentially empty."""
        if not node.body:
            return True
        if len(node.body) == 1:
            stmt = node.body[0]
            if isinstance(stmt, ast.Pass):
                return True
            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
                if stmt.value.value is Ellipsis:
                    return True
                if stmt.value.value is None:
                    return True
        return False

    def _infer_return_type(self, node: ast.FunctionDef, source: str) -> Optional[str]:
        """Try to infer return type from function body."""
        returns = []
        for child in ast.walk(node):
            if isinstance(child, ast.Return) and child.value is not None:
                returns.append(child.value)

        if not returns:
            return "None"

        types = set()
        for ret in returns:
            if isinstance(ret, ast.Constant):
                if ret.value is None:
                    types.add("None")
                elif isinstance(ret.value, bool):
                    types.add("bool")
                elif isinstance(ret.value, int):
                    types.add("int")
                elif isinstance(ret.value, float):
                    types.add("float")
                elif isinstance(ret.value, str):
                    types.add("str")
            elif isinstance(ret, ast.List):
                types.add("list")
            elif isinstance(ret, ast.Dict):
                types.add("dict")
            elif isinstance(ret, ast.Tuple):
                types.add("tuple")
            elif isinstance(ret, ast.Set):
                types.add("set")
            elif isinstance(ret, ast.Name):
                types.add(ret.id)
            elif isinstance(ret, ast.Call):
                if isinstance(ret.func, ast.Name):
                    types.add(ret.func.id)
            elif isinstance(ret, ast.Subscript):
                if isinstance(ret.value, ast.Name):
                    types.add(ret.value.id)

        types.discard("None")

        if not types:
            return "None"
        if len(types) == 1:
            return types.pop()
        return f"Union[{', '.join(sorted(types))}]"


class MissingParamTypeRule(BaseRule):
    """TH101: Function parameter missing type annotation."""

    code = "TH101"
    name = "missing-parameter-type"
    description = "Function parameter is missing type annotation"
    severity = Severity.INFO

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            # Skip dunder methods
            if node.name.startswith("__") and node.name.endswith("__"):
                continue

            all_args = node.args.args + node.args.posonlyargs + node.args.kwonlyargs

            # Determine if this is a method (has self/cls)
            is_method = False
            if all_args and all_args[0].arg in ("self", "cls"):
                is_method = True

            for arg in all_args:
                # Skip self/cls
                if arg.arg in ("self", "cls"):
                    continue

                if arg.annotation is None:
                    inferred = self._infer_param_type(arg, node, source)
                    fix = f"{arg.arg}: {inferred}" if inferred else f"{arg.arg}: Any"

                    issues.append(Issue(
                        code=self.code,
                        severity=self.severity,
                        message=f"Parameter '{arg.arg}' in function '{node.name}' is missing type annotation",
                        file=filepath,
                        line=node.lineno,
                        column=arg.col_offset,
                        fix_suggestion=fix,
                        rule_name=self.name,
                    ))

        return issues

    def _infer_param_type(self, arg, func_node, source) -> Optional[str]:
        """Try to infer parameter type from usage."""
        param_name = arg.arg
        lines = source.splitlines()

        # Simple heuristic: check for common patterns
        if param_name.startswith("is_") or param_name.startswith("has_") or param_name.startswith("should_"):
            return "bool"
        if param_name.endswith("_path") or param_name.endswith("_file") or param_name.endswith("_dir"):
            return "str"
        if param_name.endswith("_list") or param_name.endswith("_items"):
            return "list"
        if param_name.endswith("_dict") or param_name.endswith("_map"):
            return "dict"
        if param_name.endswith("_id"):
            return "int"
        if param_name in ("callback", "func", "handler", "fn"):
            return "Callable"
        if param_name in ("name", "text", "content", "message", "url", "path", "key", "value", "query"):
            return "str"
        if param_name in ("data", "config", "options", "settings"):
            return "dict"
        if param_name in ("count", "index", "size", "length", "num", "total"):
            return "int"
        if param_name in ("items", "elements", "results", "files"):
            return "list"
        if param_name in ("flag", "enabled", "debug", "verbose", "quiet"):
            return "bool"

        return None


class RedundantOptionalUnionRule(BaseRule):
    """TH102: Optional[Union[X, None]] can be simplified to Optional[X]."""

    code = "TH102"
    name = "redundant-optional-union"
    description = "Optional[Union[X, None]] should be Optional[X]"
    severity = Severity.HINT

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if not isinstance(node, ast.Subscript):
                continue

            # Check for Optional[Union[...]]
            if isinstance(node.value, ast.Name) and node.value.id == "Optional":
                if isinstance(node.slice, ast.Subscript):
                    inner = node.slice
                    if isinstance(inner.value, ast.Name) and inner.value.id == "Union":
                        # Check if None is in the Union
                        if isinstance(inner.slice, ast.Tuple):
                            has_none = any(
                                isinstance(elt, ast.Constant) and elt.value is None
                                or isinstance(elt, ast.NameConstant) and elt.value is None
                                or isinstance(elt, ast.Name) and elt.id == "None"
                                for elt in inner.slice.elts
                            )
                            if has_none:
                                # Build simplified suggestion
                                non_none_types = []
                                for elt in inner.slice.elts:
                                    if isinstance(elt, ast.Name) and elt.id == "None":
                                        continue
                                    if isinstance(elt, ast.Constant) and elt.value is None:
                                        continue
                                    non_none_types.append(ast.unparse(elt))

                                if len(non_none_types) == 1:
                                    suggestion = f"Optional[{non_none_types[0]}]"
                                else:
                                    suggestion = f"Optional[Union[{', '.join(non_none_types)}]]"

                                line = source.splitlines()[node.lineno - 1] if node.lineno <= len(source.splitlines()) else ""
                                issues.append(Issue(
                                    code=self.code,
                                    severity=self.severity,
                                    message=f"Optional[Union[..., None]] can be simplified to {suggestion}",
                                    file=filepath,
                                    line=node.lineno,
                                    column=node.col_offset,
                                    fix_suggestion=line.replace(
                                        ast.unparse(node), suggestion, 1
                                    ) if line else None,
                                    rule_name=self.name,
                                ))

        return issues


class AnyTypeUsageRule(BaseRule):
    """TH103: Usage of 'Any' type reduces type safety."""

    code = "TH103"
    name = "any-type-usage"
    description = "Usage of 'Any' type reduces type safety"
    severity = Severity.HINT

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "Any":
                # Check if it's used as a type annotation
                issues.append(Issue(
                    code=self.code,
                    severity=self.severity,
                    message="Usage of 'Any' type reduces type safety; consider using a more specific type",
                    file=filepath,
                    line=node.lineno,
                    column=node.col_offset,
                    rule_name=self.name,
                ))

        return issues


class MissingTypeCommentRule(BaseRule):
    """TH104: Complex function missing type comment for Python 3.7 compatibility."""

    code = "TH104"
    name = "missing-type-comment"
    description = "Complex function should have type comments for broader compatibility"
    severity = Severity.HINT

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            # Skip if already has annotations
            if node.returns and all(
                arg.annotation
                for arg in node.args.args + node.args.posonlyargs + node.args.kwonlyargs
                if arg.arg not in ("self", "cls")
            ):
                continue

            # Check for type comment
            func_lines = source.splitlines()
            if node.lineno <= len(func_lines):
                func_def_line = func_lines[node.lineno - 1]
                if "# type:" in func_def_line:
                    continue

            # Only flag functions with 3+ parameters or complex logic
            param_count = len([
                a for a in node.args.args + node.args.posonlyargs + node.args.kwonlyargs
                if a.arg not in ("self", "cls")
            ])
            if param_count >= 3:
                issues.append(Issue(
                    code=self.code,
                    severity=self.severity,
                    message=f"Function '{node.name}' with {param_count} parameters should have type annotations",
                    file=filepath,
                    line=node.lineno,
                    column=node.col_offset,
                    rule_name=self.name,
                ))

        return issues


class DynamicTypeUsageRule(BaseRule):
    """TH105: Potentially unsafe dynamic type operations."""

    code = "TH105"
    name = "dynamic-type-usage"
    description = "Dynamic type operations may hide type issues"
    severity = Severity.WARNING

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            # Check for type: ignore comments
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_lines = source.splitlines()
                for i in range(node.lineno - 1, min(node.end_lineno or node.lineno, len(func_lines))):
                    if "# type: ignore" in func_lines[i]:
                        issues.append(Issue(
                            code=self.code,
                            severity=self.severity,
                            message=f"Function '{node.name}' contains '# type: ignore' comment; consider fixing the type issue",
                            file=filepath,
                            line=i + 1,
                            column=0,
                            rule_name=self.name,
                        ))
                        break

        return issues


class InconsistentReturnTypeRule(BaseRule):
    """TH106: Function return statements have inconsistent types."""

    code = "TH106"
    name = "inconsistent-return-type"
    description = "Function return statements have inconsistent types"
    severity = Severity.WARNING

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            # Skip empty or pass-only functions
            if not node.body:
                continue

            # Collect return types
            return_types = set()
            has_none_return = False
            has_implicit_return = False

            for child in ast.walk(node):
                if isinstance(child, ast.Return):
                    if child.value is None:
                        has_none_return = True
                        return_types.add("None")
                    elif child.value is not None:
                        ret_type = self._get_return_type_name(child.value)
                        return_types.add(ret_type)

            # Check for implicit return (function can fall through without return)
            last_stmt = node.body[-1] if node.body else None
            if last_stmt and not isinstance(last_stmt, ast.Return):
                if not isinstance(last_stmt, ast.Raise):
                    has_implicit_return = True

            # If function has both value returns and implicit/None returns, flag it
            non_none_types = return_types - {"None"}
            if non_none_types and (has_none_return or has_implicit_return):
                type_list = ", ".join(sorted(non_none_types))
                issues.append(Issue(
                    code=self.code,
                    severity=self.severity,
                    message=f"Function '{node.name}' returns inconsistent types ({type_list}) and may implicitly return None",
                    file=filepath,
                    line=node.lineno,
                    column=node.col_offset,
                    rule_name=self.name,
                ))

        return issues

    def _get_return_type_name(self, node: ast.expr) -> str:
        """Get a simplified type name from an AST expression."""
        if isinstance(node, ast.Constant):
            if node.value is None:
                return "None"
            if isinstance(node.value, bool):
                return "bool"
            if isinstance(node.value, int):
                return "int"
            if isinstance(node.value, float):
                return "float"
            if isinstance(node.value, str):
                return "str"
        if isinstance(node, ast.List):
            return "list"
        if isinstance(node, ast.Dict):
            return "dict"
        if isinstance(node, ast.Tuple):
            return "tuple"
        if isinstance(node, ast.Set):
            return "set"
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                return node.func.id
        if isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Name):
                return node.value.id
        if isinstance(node, ast.IfExp):
            return "Union"
        return "unknown"


class MissingClassMethodTypesRule(BaseRule):
    """TH107: Class method missing type annotations."""

    code = "TH107"
    name = "missing-class-method-types"
    description = "Class method is missing type annotations"
    severity = Severity.INFO

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue

            for item in node.body:
                if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue

                # Skip dunder and private methods
                if item.name.startswith("__"):
                    continue

                # Check return type
                if item.returns is None:
                    issues.append(Issue(
                        code=self.code,
                        severity=self.severity,
                        message=f"Method '{item.name}' in class '{node.name}' is missing return type annotation",
                        file=filepath,
                        line=item.lineno,
                        column=item.col_offset,
                        fix_suggestion="-> None",
                        rule_name=self.name,
                    ))

        return issues


class TypeAliasSuggestionRule(BaseRule):
    """TH108: Complex repeated type could be a type alias."""

    code = "TH108"
    name = "type-alias-suggestion"
    description = "Repeated complex type should be defined as a type alias"
    severity = Severity.HINT

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []
        type_usage_count: Dict[str, List[int]] = {}

        for node in ast.walk(tree):
            if isinstance(node, ast.Subscript):
                try:
                    type_str = ast.unparse(node)
                    if len(type_str) > 30:  # Only flag complex types
                        if type_str not in type_usage_count:
                            type_usage_count[type_str] = []
                        type_usage_count[type_str].append(node.lineno)
                except Exception:
                    pass

        for type_str, lines in type_usage_count.items():
            if len(lines) >= 3:
                issues.append(Issue(
                    code=self.code,
                    severity=self.severity,
                    message=f"Complex type '{type_str[:50]}...' used {len(lines)} times; consider defining a type alias",
                    file=filepath,
                    line=lines[0],
                    column=0,
                    rule_name=self.name,
                ))

        return issues


class UntypedDecoratorsRule(BaseRule):
    """TH109: Decorator function missing type annotations."""

    code = "TH109"
    name = "untyped-decorator"
    description = "Decorator function should have proper type annotations"
    severity = Severity.INFO

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            # Check if this function is used as a decorator elsewhere
            is_decorator = False
            for child in ast.walk(tree):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for dec in child.decorator_list:
                        if isinstance(dec, ast.Name) and dec.id == node.name:
                            is_decorator = True
                            break
                    if is_decorator:
                        break

            if not is_decorator:
                continue

            # Check if decorator has proper signature
            if node.returns is None:
                issues.append(Issue(
                    code=self.code,
                    severity=self.severity,
                    message=f"Decorator function '{node.name}' is missing return type annotation",
                    file=filepath,
                    line=node.lineno,
                    column=node.col_offset,
                    fix_suggestion="-> Callable[[F], F]",
                    rule_name=self.name,
                ))

        return issues


class LiteralTypeSuggestionRule(BaseRule):
    """TH110: String/Int literal could use Literal type for precision."""

    code = "TH110"
    name = "literal-type-suggestion"
    description = "Consider using Literal type for fixed set of values"
    severity = Severity.HINT

    COMMON_LITERAL_PARAMS = {
        "mode", "level", "format", "encoding", "method", "action",
        "status", "state", "type", "kind", "style", "strategy",
    }

    def check(self, tree, source, filepath) -> List[Issue]:
        issues = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            for arg in node.args.args + node.args.kwonlyargs:
                if arg.arg in ("self", "cls"):
                    continue
                if arg.arg not in self.COMMON_LITERAL_PARAMS:
                    continue
                if arg.annotation is None:
                    continue

                # Check if the function body uses this param in comparisons
                for child in ast.walk(node):
                    if isinstance(child, ast.Compare):
                        for comparator in child.comparators:
                            if isinstance(comparator, ast.Constant) and isinstance(comparator.value, str):
                                issues.append(Issue(
                                    code=self.code,
                                    severity=self.severity,
                                    message=f"Parameter '{arg.arg}' compared with string literals; consider using Literal type",
                                    file=filepath,
                                    line=node.lineno,
                                    column=node.col_offset,
                                    rule_name=self.name,
                                ))
                                break
                        else:
                            continue
                        break

        return issues


def get_all_rules() -> List[BaseRule]:
    """Get all registered type checking rules."""
    return [
        MissingReturnTypeRule(),
        MissingParamTypeRule(),
        RedundantOptionalUnionRule(),
        AnyTypeUsageRule(),
        MissingTypeCommentRule(),
        DynamicTypeUsageRule(),
        InconsistentReturnTypeRule(),
        MissingClassMethodTypesRule(),
        TypeAliasSuggestionRule(),
        UntypedDecoratorsRule(),
        LiteralTypeSuggestionRule(),
    ]
