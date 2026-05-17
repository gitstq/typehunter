"""
TypeHunter - Lightweight Python Type Hunter CLI Engine
轻量级Python类型猎手CLI引擎

Zero-dependency Python type checking, coverage analysis, and auto-fix tool.
"""

import argparse
import os
import sys
import time
import json
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

from . import __version__
from .checker import TypeChecker
from .fixer import TypeFixer
from .reporter import Reporter
from .coverage import CoverageAnalyzer
from .git_integration import GitIntegration
from .config import Config


# ─── Terminal Colors ───────────────────────────────────────────────
class Colors:
    """Terminal color codes for beautiful output."""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"

    @classmethod
    def disable(cls):
        """Disable colors for non-TTY environments."""
        for attr in dir(cls):
            if not attr.startswith("_") and attr.isupper():
                setattr(cls, attr, "")

    @classmethod
    def style(cls, text: str, *styles: str) -> str:
        """Apply multiple styles to text."""
        result = text
        for style in styles:
            result = getattr(cls, style, "") + result
        return result + cls.RESET


def is_tty() -> bool:
    """Check if stdout is a TTY."""
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def print_banner():
    """Print TypeHunter banner."""
    if not is_tty():
        return
    banner = f"""
{Colors.CYAN}{Colors.BOLD}  ╦ ╦┌─┐┌┐ ╔╦╗┬┬  ┌─┐
  ║║║├┤ ├┴┐ ║ ││  ├┤
  ╚╩╝└─┘└─┘ ╩ ┴┴─┘└─┘{Colors.RESET}
{Colors.DIM}  Lightweight Python Type Hunter v{__version__}{Colors.RESET}
{Colors.DIM}  Zero dependencies • AST-based • Instant results{Colors.RESET}
"""
    print(banner)


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="typehunter",
        description="🔍 TypeHunter - Lightweight Python Type Hunter CLI Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  typehunter .                    Check current directory
  typehunter src/ --json          Check src/ and output JSON report
  typehunter . --fix              Check and auto-fix type issues
  typehunter . --git              Check only git-changed files
  typehunter . --html report.html Generate HTML report
  typehunter . --score            Show type coverage score only
  typehunter . --sarif            Output SARIF format for CI
        """,
    )

    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Path to check (file or directory, default: current directory)",
    )
    parser.add_argument(
        "-v", "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Auto-fix simple type issues",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results in JSON format",
    )
    parser.add_argument(
        "--html",
        metavar="FILE",
        help="Generate HTML report to FILE",
    )
    parser.add_argument(
        "--sarif",
        action="store_true",
        help="Output SARIF format for CI/CD integration",
    )
    parser.add_argument(
        "--score",
        action="store_true",
        help="Show type coverage score only",
    )
    parser.add_argument(
        "--git",
        action="store_true",
        help="Check only git-changed Python files",
    )
    parser.add_argument(
        "--ignore",
        metavar="PATTERNS",
        default="",
        help="Comma-separated glob patterns to ignore (e.g., 'test_*,*_test.py')",
    )
    parser.add_argument(
        "--severity",
        choices=["error", "warning", "info", "hint"],
        default="info",
        help="Minimum severity level to report (default: info)",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored output",
    )
    parser.add_argument(
        "--config",
        metavar="FILE",
        help="Path to configuration file (pyproject.toml or .typehunter.json)",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Create a default configuration file",
    )
    parser.add_argument(
        "--rules",
        action="store_true",
        help="List all available rules",
    )

    return parser


def list_rules():
    """List all available type checking rules."""
    from .rules import get_all_rules

    rules = get_all_rules()
    print(f"\n{Colors.BOLD}📋 Available Type Checking Rules ({len(rules)} total){Colors.RESET}\n")
    print(f"{'Code':<10} {'Severity':<10} {'Name'}")
    print(f"{'─'*10} {'─'*10} {'─'*50}")

    for rule in sorted(rules, key=lambda r: r.code):
        sev_color = {
            "error": Colors.RED,
            "warning": Colors.YELLOW,
            "info": Colors.BLUE,
            "hint": Colors.DIM,
        }.get(rule.severity, "")
        print(f"{rule.code:<10} {sev_color}{rule.severity:<10}{Colors.RESET} {rule.name}")

    print(f"\n{Colors.DIM}Use --severity to filter by minimum severity level{Colors.RESET}\n")


def create_config(path: str = ".typehunter.json"):
    """Create a default configuration file."""
    config = {
        "severity": "info",
        "ignore": ["test_*", "*_test.py", "venv/*", ".venv/*", "build/*", "dist/*"],
        "fix": {
            "add_return_type": True,
            "add_parameter_type": True,
            "simplify_optional": True,
            "add_missing_imports": False,
        },
        "coverage": {
            "minimum_score": 60,
        },
        "git": {
            "check_staged": False,
            "check_unstaged": True,
        },
    }

    config_path = Path(path)
    if config_path.exists():
        print(f"{Colors.YELLOW}⚠ Configuration file already exists: {path}{Colors.RESET}")
        return

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

    print(f"{Colors.GREEN}✅ Created configuration file: {path}{Colors.RESET}")
    print(f"{Colors.DIM}   Edit it to customize TypeHunter behavior{Colors.RESET}")


def main(argv: Optional[List[str]] = None) -> int:
    """Main entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    # Disable colors if requested or non-TTY
    if args.no_color or not is_tty():
        Colors.disable()

    # Handle special commands
    if args.init:
        create_config()
        return 0

    if args.rules:
        list_rules()
        return 0

    # Print banner
    print_banner()

    # Load configuration
    config = Config.from_args(args)

    # Determine target files
    target_path = Path(args.path).resolve()
    if not target_path.exists():
        print(f"{Colors.RED}❌ Error: Path not found: {args.path}{Colors.RESET}")
        return 1

    # Collect Python files
    if args.git:
        git = GitIntegration(target_path)
        files = git.get_changed_files()
        if not files:
            print(f"{Colors.YELLOW}⚠ No changed Python files detected{Colors.RESET}")
            return 0
        print(f"{Colors.DIM}📁 Checking {len(files)} git-changed file(s)...{Colors.RESET}")
    else:
        files = collect_python_files(target_path, config.ignore_patterns)

    if not files:
        print(f"{Colors.YELLOW}⚠ No Python files found to check{Colors.RESET}")
        return 0

    print(f"{Colors.DIM}📁 Found {len(files)} Python file(s) to analyze{Colors.RESET}\n")

    # Run type checking
    start_time = time.time()
    checker = TypeChecker(config)
    results = checker.check_files(files)
    elapsed = time.time() - start_time

    # Auto-fix if requested
    if args.fix and results.issues:
        fixer = TypeFixer(config)
        fix_results = fixer.fix_issues(results.issues)
        if fix_results.fixed_count > 0:
            print(f"\n{Colors.GREEN}🔧 Fixed {fix_results.fixed_count} issue(s){Colors.RESET}")
            if fix_results.fixed_files:
                for f in fix_results.fixed_files:
                    print(f"{Colors.DIM}   ✏️  {f}{Colors.RESET}")

    # Analyze coverage
    coverage = CoverageAnalyzer(config)
    coverage_results = coverage.analyze(files)

    # Output results
    reporter = Reporter(config)

    if args.score:
        score = coverage_results.overall_score
        color = (
            Colors.GREEN if score >= 80
            else Colors.YELLOW if score >= 60
            else Colors.RED
        )
        print(f"{color}{score:.1f}%{Colors.RESET}")
        return 0 if score >= 60 else 1

    if args.json:
        reporter.print_json(results, coverage_results, elapsed)
    elif args.sarif:
        reporter.print_sarif(results)
    elif args.html:
        reporter.generate_html(results, coverage_results, elapsed, args.html)
        print(f"{Colors.GREEN}📊 HTML report generated: {args.html}{Colors.RESET}")
    else:
        reporter.print_terminal(results, coverage_results, elapsed, files)

    # Return exit code based on severity
    if results.has_errors():
        return 1
    return 0


def collect_python_files(
    path: Path,
    ignore_patterns: List[str],
) -> List[Path]:
    """Collect all Python files from path, respecting ignore patterns."""
    import fnmatch

    files = []
    ignore_set = set(ignore_patterns) if ignore_patterns else set()

    if path.is_file() and path.suffix == ".py":
        return [path]

    for root, dirs, filenames in os.walk(path):
        # Filter directories
        dirs[:] = [
            d for d in dirs
            if not d.startswith(".") and d not in ("__pycache__", "node_modules", "venv", ".venv", "build", "dist", ".git", ".tox", ".mypy_cache", ".pytest_cache")
        ]

        for filename in sorted(filenames):
            if not filename.endswith(".py"):
                continue

            filepath = Path(root) / filename

            # Check ignore patterns
            ignored = False
            for pattern in ignore_set:
                if fnmatch.fnmatch(filename, pattern) or fnmatch.fnmatch(str(filepath), pattern):
                    ignored = True
                    break

            if not ignored:
                files.append(filepath)

    return sorted(files)


if __name__ == "__main__":
    sys.exit(main())
