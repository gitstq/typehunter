"""
Git integration for checking only changed files.
"""

import subprocess
from pathlib import Path
from typing import List, Optional


class GitIntegration:
    """Git integration for TypeHunter."""

    def __init__(self, repo_path: Path):
        self.repo_path = repo_path

    def is_git_repo(self) -> bool:
        """Check if the path is inside a git repository."""
        try:
            result = subprocess.run(
                ["git", "rev-parse", "--is-inside-work-tree"],
                cwd=str(self.repo_path),
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result.returncode == 0 and result.stdout.strip() == "true"
        except (subprocess.SubprocessError, FileNotFoundError):
            return False

    def get_changed_files(self) -> List[Path]:
        """Get list of changed Python files (staged + unstaged + untracked)."""
        if not self.is_git_repo():
            return []

        files = set()

        # Get staged files
        staged = self._git_output(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"])
        files.update(staged)

        # Get unstaged modified files
        unstaged = self._git_output(["git", "diff", "--name-only", "--diff-filter=ACM"])
        files.update(unstaged)

        # Get untracked Python files
        untracked = self._git_output(["git", "ls-files", "--others", "--exclude-standard"])
        files.update(untracked)

        # Filter to Python files only
        python_files = []
        for f in files:
            if f.endswith(".py"):
                filepath = Path(f)
                if filepath.is_absolute():
                    python_files.append(filepath)
                else:
                    python_files.append(self.repo_path / f)

        return sorted(python_files)

    def get_staged_files(self) -> List[Path]:
        """Get list of staged Python files."""
        if not self.is_git_repo():
            return []

        staged = self._git_output(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"])
        python_files = []
        for f in staged:
            if f.endswith(".py"):
                python_files.append(self.repo_path / f)
        return sorted(python_files)

    def get_branch(self) -> Optional[str]:
        """Get current git branch name."""
        return self._git_output_first_line(["git", "rev-parse", "--abbrev-ref", "HEAD"])

    def _git_output(self, cmd: List[str]) -> List[str]:
        """Run a git command and return output lines."""
        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.repo_path),
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                return [line.strip() for line in result.stdout.strip().splitlines() if line.strip()]
        except (subprocess.SubprocessError, FileNotFoundError):
            pass
        return []

    def _git_output_first_line(self, cmd: List[str]) -> Optional[str]:
        """Run a git command and return first line of output."""
        lines = self._git_output(cmd)
        return lines[0] if lines else None
