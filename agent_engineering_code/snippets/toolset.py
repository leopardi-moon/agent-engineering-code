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
