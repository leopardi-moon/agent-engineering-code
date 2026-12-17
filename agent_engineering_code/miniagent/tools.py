"""Coding tools bound to one workspace directory (the agent's 'environment')."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from .core import Tool


class Workspace:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    # [start:resolve]
    def resolve(self, rel: str) -> Path:
        path = (self.root / rel).resolve()
        if not path.is_relative_to(self.root):
            raise PermissionError(
                f"{rel!r} is outside the workspace")
        return path
    # [end:resolve]

    def list_files(self) -> str:
        files = sorted(str(p.relative_to(self.root))
                       for p in self.root.rglob("*")
                       if p.is_file() and "__pycache__" not in p.parts)
        return "\n".join(files) or "(empty)"

    def read_file(self, path: str) -> str:
        lines = self.resolve(path).read_text().splitlines()
        return "\n".join(f"{i:4d}  {line}" for i, line in enumerate(lines, 1))

    def search(self, pattern: str) -> str:
        rx, hits = re.compile(pattern), []
        for p in sorted(self.root.rglob("*.py")):
            relative = p.relative_to(self.root)
            try:
                path = self.resolve(str(relative))
            except PermissionError:
                continue
            for i, line in enumerate(path.read_text().splitlines(), 1):
                if rx.search(line):
                    hits.append(f"{relative}:{i}: {line.strip()}")
        return "\n".join(hits[:50]) or "no matches"

    # [start:edit]
    def edit_file(self, path, old, new) -> str:
        target = self.resolve(path)
        text = target.read_text()
        n = text.count(old)
        if n != 1:  # an error the model can act on
            raise ValueError(
                f"'old' must occur exactly once; "
                f"found {n}. Include more context.")
        target.write_text(text.replace(old, new))
        return f"edited {path}"
    # [end:edit]

    def run_tests(self) -> str:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-q"],
            cwd=self.root, capture_output=True, text=True, timeout=60)
        status = "PASSED" if proc.returncode == 0 else "FAILED"
        return f"{status}\n{proc.stderr[-3000:]}"

    # [start:toolset]
    def tools(self) -> list[Tool]:
        s = {"type": "string"}
        return [
          Tool("list_files",
               "List all files in the repository.",
               {}, self.list_files),
          Tool("read_file",
               "Read a file; lines are numbered.",
               {"path": s}, self.read_file),
          Tool("search",
               "Regex search over *.py files. "
               "Returns 'file:line: text' per match.",
               {"pattern": s}, self.search),
          Tool("edit_file",
               "Replace the unique occurrence of "
               "'old' by 'new' in a file. Fails if "
               "'old' is missing or not unique.",
               {"path": s, "old": s, "new": s},
               self.edit_file, effect="write"),
          Tool("run_tests",
               "Run the unit tests. Returns PASSED, "
               "or FAILED with the failure report.",
               {}, self.run_tests, effect="execute"),
        ]
    # [end:toolset]
