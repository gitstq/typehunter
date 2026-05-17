"""
Report generation engine - terminal, JSON, SARIF, and HTML output.
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .checker import CheckResults, FileResult
from .rules import Issue, Severity
from .coverage import CoverageResults


class Reporter:
    """Report generation engine."""

    # Terminal colors
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"

    def __init__(self, config=None):
        self.config = config

    def print_terminal(
        self,
        results: CheckResults,
        coverage: CoverageResults,
        elapsed: float,
        files: List[Path],
    ):
        """Print results to terminal with colors."""
        # Summary header
        self._print_summary(results, coverage, elapsed, len(files))

        if not results.issues:
            print(f"\n{self.GREEN}{self.BOLD}✅ No type issues found!{self.RESET}")
            return

        # Group issues by file
        file_issues: Dict[str, List[Issue]] = {}
        for issue in results.issues:
            if issue.file not in file_issues:
                file_issues[issue.file] = []
            file_issues[issue.file].append(issue)

        # Print issues by file
        for filepath, issues in sorted(file_issues.items()):
            rel_path = self._rel_path(filepath)
            error_count = sum(1 for i in issues if i.severity == Severity.ERROR)
            warn_count = sum(1 for i in issues if i.severity == Severity.WARNING)

            if error_count > 0:
                badge = f"{self.RED}{self.BG_RED} {error_count} error(s) {self.RESET}"
            elif warn_count > 0:
                badge = f"{self.YELLOW} {warn_count} warning(s) {self.RESET}"
            else:
                badge = f"{self.BLUE} {len(issues)} info {self.RESET}"

            print(f"\n{self.BOLD}{rel_path}{self.RESET} {badge}")

            for issue in issues:
                self._print_issue(issue)

        # Coverage summary
        self._print_coverage(coverage)

    def _print_summary(
        self,
        results: CheckResults,
        coverage: CoverageResults,
        elapsed: float,
        file_count: int,
    ):
        """Print summary header."""
        score = coverage.overall_score
        grade = coverage.get_grade()

        if score >= 80:
            score_color = self.GREEN
        elif score >= 60:
            score_color = self.YELLOW
        else:
            score_color = self.RED

        print(f"\n{self.BOLD}📊 Type Check Summary{self.RESET}")
        print(f"  Files checked:  {self.CYAN}{file_count}{self.RESET}")
        print(f"  Lines scanned:  {self.CYAN}{results.total_lines:,}{self.RESET}")
        print(f"  Functions:      {self.CYAN}{results.total_functions}{self.RESET}")
        print(f"  Classes:        {self.CYAN}{results.total_classes}{self.RESET}")
        print(f"  Annotations:    {self.CYAN}{results.total_annotations}{self.RESET}")
        print(f"  Time elapsed:   {self.CYAN}{elapsed:.2f}s{self.RESET}")

        if results.total_issues > 0:
            print(f"  Issues found:   {self.RED}{results.total_issues}{self.RESET}")
            if results.error_count > 0:
                print(f"    {self.RED}✖ {results.error_count} error(s){self.RESET}")
            if results.warning_count > 0:
                print(f"    {self.YELLOW}⚠ {results.warning_count} warning(s){self.RESET}")
            if results.info_count > 0:
                print(f"    {self.BLUE}ℹ {results.info_count} info/hint(s){self.RESET}")
        else:
            print(f"  Issues found:   {self.GREEN}0{self.RESET}")

        print(f"\n  Coverage Score: {score_color}{self.BOLD}{score:.1f}%{self.RESET} ({self.BOLD}Grade: {grade}{self.RESET})")
        print(f"  Typed funcs:    {self.CYAN}{coverage.total_typed_functions}/{coverage.total_functions}{self.RESET}")

    def _print_issue(self, issue: Issue):
        """Print a single issue."""
        sev_icons = {
            Severity.ERROR: f"{self.RED}✖{self.RESET}",
            Severity.WARNING: f"{self.YELLOW}⚠{self.RESET}",
            Severity.INFO: f"{self.BLUE}ℹ{self.RESET}",
            Severity.HINT: f"{self.DIM}💡{self.RESET}",
        }

        icon = sev_icons.get(issue.severity, "•")
        loc = f"{self.DIM}{issue.line}:{issue.column}{self.RESET}"
        code = f"{self.DIM}[{issue.code}]{self.RESET}"

        print(f"  {icon} {loc} {code} {issue.message}")

        if issue.fix_suggestion:
            print(f"    {self.DIM}  💡 Fix: {issue.fix_suggestion}{self.RESET}")

    def _print_coverage(self, coverage: CoverageResults):
        """Print coverage breakdown."""
        print(f"\n{self.BOLD}📈 Coverage by File{self.RESET}")
        print(f"  {'File':<40} {'Score':>8} {'Grade':>6} {'Funcs':>8}")
        print(f"  {'─'*40} {'─'*8} {'─'*6} {'─'*8}")

        for fc in sorted(coverage.files, key=lambda f: f.score):
            rel = self._rel_path(fc.file)
            if len(rel) > 38:
                rel = "..." + rel[-35:]

            score = fc.score
            if score >= 80:
                color = self.GREEN
            elif score >= 60:
                color = self.YELLOW
            else:
                color = self.RED

            grade = self._get_file_grade(score)
            print(f"  {rel:<40} {color}{score:>7.1f}%{self.RESET} {grade:>6} {fc.typed_functions:>4}/{fc.total_functions:>4}")

    def _get_file_grade(self, score: float) -> str:
        if score >= 90:
            return f"{self.GREEN}A+{self.RESET}"
        elif score >= 80:
            return f"{self.GREEN}A{self.RESET}"
        elif score >= 70:
            return f"{self.YELLOW}B{self.RESET}"
        elif score >= 60:
            return f"{self.YELLOW}C{self.RESET}"
        elif score >= 40:
            return f"{self.RED}D{self.RESET}"
        else:
            return f"{self.RED}F{self.RESET}"

    def print_json(
        self,
        results: CheckResults,
        coverage: CoverageResults,
        elapsed: float,
    ):
        """Print results in JSON format."""
        output = {
            "tool": "typehunter",
            "version": "1.0.0",
            "timestamp": datetime.now().isoformat(),
            "elapsed": round(elapsed, 3),
            "summary": {
                "files_checked": results.total_files,
                "lines_scanned": results.total_lines,
                "functions": results.total_functions,
                "classes": results.total_classes,
                "annotations": results.total_annotations,
                "issues": {
                    "total": results.total_issues,
                    "errors": results.error_count,
                    "warnings": results.warning_count,
                    "info": results.info_count,
                },
                "coverage": {
                    "score": round(coverage.overall_score, 1),
                    "grade": coverage.get_grade(),
                    "typed_functions": coverage.total_typed_functions,
                    "total_functions": coverage.total_functions,
                },
            },
            "issues": [issue.to_dict() for issue in results.issues],
            "coverage_by_file": coverage.coverage_by_file,
        }

        print(json.dumps(output, indent=2, ensure_ascii=False))

    def print_sarif(self, results: CheckResults):
        """Print results in SARIF format for CI/CD."""
        sarif = {
            "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "TypeHunter",
                            "version": "1.0.0",
                            "informationUri": "https://github.com/gitstq/typehunter",
                            "rules": self._build_sarif_rules(results),
                        }
                    },
                    "results": self._build_sarif_results(results),
                }
            ],
        }

        print(json.dumps(sarif, indent=2, ensure_ascii=False))

    def _build_sarif_rules(self, results: CheckResults) -> List[Dict]:
        """Build SARIF rules from unique issue codes."""
        rules = {}
        for issue in results.issues:
            if issue.code not in rules:
                rules[issue.code] = {
                    "id": issue.code,
                    "shortDescription": {"text": issue.rule_name or issue.code},
                    "properties": {"category": issue.severity.value},
                }
        return list(rules.values())

    def _build_sarif_results(self, results: CheckResults) -> List[Dict]:
        """Build SARIF results from issues."""
        sarif_results = []
        for issue in results.issues:
            sarif_results.append({
                "ruleId": issue.code,
                "level": self._sarif_level(issue.severity),
                "message": {"text": issue.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": issue.file},
                            "region": {
                                "startLine": issue.line,
                                "startColumn": issue.column + 1,
                            },
                        }
                    }
                ],
            })
        return sarif_results

    def _sarif_level(self, severity: Severity) -> str:
        return {
            Severity.ERROR: "error",
            Severity.WARNING: "warning",
            Severity.INFO: "note",
            Severity.HINT: "note",
        }.get(severity, "note")

    def generate_html(
        self,
        results: CheckResults,
        coverage: CoverageResults,
        elapsed: float,
        output_path: str,
    ):
        """Generate HTML report."""
        score = coverage.overall_score
        grade = coverage.get_grade()

        if score >= 80:
            score_color = "#22c55e"
        elif score >= 60:
            score_color = "#eab308"
        else:
            score_color = "#ef4444"

        # Build file rows
        file_rows = ""
        for fc in sorted(coverage.files, key=lambda f: f.score):
            rel = self._rel_path(fc.file)
            s = fc.score
            if s >= 80:
                c = "#22c55e"
            elif s >= 60:
                c = "#eab308"
            else:
                c = "#ef4444"
            file_rows += f"""
            <tr>
                <td class="file-cell">{self._html_escape(rel)}</td>
                <td><span class="score-badge" style="background:{c}20;color:{c}">{s:.1f}%</span></td>
                <td>{fc.typed_functions}/{fc.total_functions}</td>
                <td>{fc.lines}</td>
            </tr>"""

        # Build issue rows
        issue_rows = ""
        for issue in results.issues[:200]:  # Limit to 200 for HTML
            sev_bg = {
                "error": "#ef4444",
                "warning": "#eab308",
                "info": "#3b82f6",
                "hint": "#6b7280",
            }.get(issue.severity.value, "#6b7280")

            issue_rows += f"""
            <tr>
                <td><span class="sev-badge" style="background:{sev_bg}">{issue.severity.value}</span></td>
                <td><code>{issue.code}</code></td>
                <td>{self._html_escape(issue.message)}</td>
                <td><code>{self._html_escape(self._rel_path(issue.file))}</code></td>
                <td>{issue.line}</td>
            </tr>"""

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TypeHunter Report</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #e2e8f0; padding: 2rem; }}
.container {{ max-width: 1200px; margin: 0 auto; }}
h1 {{ font-size: 2rem; margin-bottom: 0.5rem; }}
h1 span {{ color: #38bdf8; }}
.subtitle {{ color: #64748b; margin-bottom: 2rem; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-bottom: 2rem; }}
.card {{ background: #1e293b; border-radius: 12px; padding: 1.5rem; border: 1px solid #334155; }}
.card .label {{ color: #64748b; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.05em; }}
.card .value {{ font-size: 2rem; font-weight: 700; margin-top: 0.25rem; }}
.score-card .value {{ color: {score_color}; }}
.grade {{ display: inline-block; background: {score_color}20; color: {score_color}; padding: 0.25rem 0.75rem; border-radius: 9999px; font-weight: 600; margin-top: 0.5rem; }}
section {{ background: #1e293b; border-radius: 12px; padding: 1.5rem; border: 1px solid #334155; margin-bottom: 1.5rem; }}
h2 {{ font-size: 1.25rem; margin-bottom: 1rem; color: #f1f5f9; }}
table {{ width: 100%; border-collapse: collapse; }}
th {{ text-align: left; padding: 0.75rem; color: #64748b; font-size: 0.85rem; text-transform: uppercase; border-bottom: 1px solid #334155; }}
td {{ padding: 0.75rem; border-bottom: 1px solid #1e293b; font-size: 0.9rem; }}
tr:hover {{ background: #1e293b80; }}
.file-cell {{ font-family: monospace; font-size: 0.85rem; }}
.score-badge {{ display: inline-block; padding: 0.15rem 0.5rem; border-radius: 6px; font-size: 0.85rem; font-weight: 600; }}
.sev-badge {{ display: inline-block; padding: 0.15rem 0.5rem; border-radius: 6px; color: white; font-size: 0.75rem; font-weight: 600; text-transform: uppercase; }}
code {{ background: #334155; padding: 0.15rem 0.4rem; border-radius: 4px; font-size: 0.85rem; }}
.footer {{ text-align: center; color: #475569; margin-top: 2rem; font-size: 0.85rem; }}
</style>
</head>
<body>
<div class="container">
<h1>🔍 <span>TypeHunter</span> Report</h1>
<p class="subtitle">Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} • {elapsed:.2f}s</p>

<div class="cards">
    <div class="card score-card">
        <div class="label">Coverage Score</div>
        <div class="value">{score:.1f}%</div>
        <div class="grade">Grade {grade}</div>
    </div>
    <div class="card">
        <div class="label">Files Checked</div>
        <div class="value">{results.total_files}</div>
    </div>
    <div class="card">
        <div class="label">Total Issues</div>
        <div class="value" style="color:{'#ef4444' if results.total_issues > 0 else '#22c55e'}">{results.total_issues}</div>
    </div>
    <div class="card">
        <div class="label">Functions</div>
        <div class="value">{coverage.total_typed_functions}/{coverage.total_functions}</div>
    </div>
</div>

<section>
<h2>📊 Coverage by File</h2>
<table>
<tr><th>File</th><th>Score</th><th>Typed Funcs</th><th>Lines</th></tr>
{file_rows}
</table>
</section>

<section>
<h2>🔍 Issues ({results.total_issues})</h2>
<table>
<tr><th>Severity</th><th>Code</th><th>Message</th><th>File</th><th>Line</th></tr>
{issue_rows}
</table>
</section>

<div class="footer">
    TypeHunter v1.0.0 • Zero-dependency Python Type Hunter
</div>
</div>
</body>
</html>"""

        Path(output_path).write_text(html, encoding="utf-8")

    def _rel_path(self, filepath: str) -> str:
        """Get relative path from current directory."""
        try:
            return os.path.relpath(filepath)
        except ValueError:
            return filepath

    def _html_escape(self, text: str) -> str:
        """Escape HTML special characters."""
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )
