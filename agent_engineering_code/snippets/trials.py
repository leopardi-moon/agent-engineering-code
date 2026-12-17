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
