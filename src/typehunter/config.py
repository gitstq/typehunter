"""
Configuration management for TypeHunter.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional


class Config:
    """TypeHunter configuration."""

    DEFAULT_SEVERITY = "info"
    DEFAULT_IGNORE = []
    DEFAULT_FIX_OPTIONS = {
        "add_return_type": True,
        "add_parameter_type": True,
        "simplify_optional": True,
        "add_missing_imports": False,
    }
    DEFAULT_COVERAGE = {
        "minimum_score": 60,
    }

    def __init__(
        self,
        severity: str = DEFAULT_SEVERITY,
        ignore_patterns: Optional[List[str]] = None,
        fix_options: Optional[Dict[str, bool]] = None,
        coverage: Optional[Dict[str, Any]] = None,
        config_path: Optional[str] = None,
    ):
        self.severity = severity
        self.ignore_patterns = ignore_patterns or self.DEFAULT_IGNORE.copy()
        self.fix_options = fix_options or self.DEFAULT_FIX_OPTIONS.copy()
        self.coverage = coverage or self.DEFAULT_COVERAGE.copy()
        self.config_path = config_path

    @classmethod
    def from_args(cls, args) -> "Config":
        """Create config from CLI arguments."""
        config = cls()

        # Load from config file if specified
        file_config = {}
        if hasattr(args, "config") and args.config:
            file_config = cls._load_config_file(args.config)
        else:
            # Auto-detect config file
            for name in [".typehunter.json", "pyproject.toml"]:
                if Path(name).exists():
                    file_config = cls._load_config_file(name)
                    break

        # CLI args override config file
        severity = getattr(args, "severity", config.severity)
        if file_config.get("severity"):
            severity = file_config["severity"]

        ignore = list(config.ignore_patterns)
        if file_config.get("ignore"):
            ignore.extend(file_config["ignore"])
        if getattr(args, "ignore", ""):
            ignore.extend(args.ignore.split(","))

        fix_options = {**config.fix_options}
        if file_config.get("fix"):
            fix_options.update(file_config["fix"])

        coverage = {**config.coverage}
        if file_config.get("coverage"):
            coverage.update(file_config["coverage"])

        return cls(
            severity=severity,
            ignore_patterns=list(set(ignore)),
            fix_options=fix_options,
            coverage=coverage,
        )

    @classmethod
    def _load_config_file(cls, path: str) -> Dict[str, Any]:
        """Load configuration from file."""
        filepath = Path(path)
        if not filepath.exists():
            return {}

        try:
            if filepath.suffix == ".json":
                with open(filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
            elif filepath.name == "pyproject.toml":
                return cls._parse_pyproject(filepath)
        except (json.JSONDecodeError, OSError) as e:
            # Silently ignore config errors
            pass

        return {}

    @classmethod
    def _parse_pyproject(cls, path: Path) -> Dict[str, Any]:
        """Parse TypeHunter section from pyproject.toml (simple parser)."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()

            # Simple TOML section parser (no external dependency)
            in_section = False
            section_content = []
            for line in content.split("\n"):
                stripped = line.strip()
                if stripped == "[tool.typehunter]":
                    in_section = True
                    continue
                if in_section:
                    if stripped.startswith("[") and not stripped.startswith("[["):
                        break
                    section_content.append(line)

            if not section_content:
                return {}

            # Parse simple key = value pairs
            result = {}
            for line in section_content:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if "=" not in stripped:
                    continue

                key, _, value = stripped.partition("=")
                key = key.strip().strip('"')
                value = value.strip()

                if value.startswith('"') and value.endswith('"'):
                    result[key] = value[1:-1]
                elif value.startswith("["):
                    # Simple list parsing
                    items = []
                    for item in value.strip("[]").split(","):
                        item = item.strip().strip('"')
                        if item:
                            items.append(item)
                    result[key] = items
                elif value.lower() == "true":
                    result[key] = True
                elif value.lower() == "false":
                    result[key] = False
                elif value.isdigit():
                    result[key] = int(value)

            return result
        except Exception:
            return {}

    @property
    def severity_level(self) -> int:
        """Get numeric severity level for filtering."""
        levels = {"error": 0, "warning": 1, "info": 2, "hint": 3}
        return levels.get(self.severity, 2)
