"""Evaluation helpers: unbiased pass@k and pass^k, and a tiny trial runner."""
from __future__ import annotations

import shutil
import tempfile
from math import comb, sqrt
from pathlib import Path
from typing import Callable


# [start:passk]
def pass_at_k(n: int, c: int, k: int) -> float:
    """P(some of k trials pass); c of n passed."""
    return 1 - comb(n - c, k) / comb(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float:
    """P(all k trials succeed); c of n passed."""
    return comb(c, k) / comb(n, k)
# [end:passk]


def mean_and_se(values: list[float]) -> tuple[float, float]:
    m = sum(values) / len(values)
    if len(values) < 2:
        return m, float("nan")
    var = sum((v - m) ** 2 for v in values) / (len(values) - 1)
    return m, sqrt(var / len(values))


# [start:trials]
def run_trials(task_dir, agent, grade, n=5):
    """Run the agent n times on fresh copies of
    the task; grade the final state, not the
    transcript."""
    outcomes = []
    for _ in range(n):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(shutil.copytree(
                task_dir, Path(tmp) / "repo"))
            agent(work)
            outcomes.append(grade(work))
    return outcomes
# [end:trials]
