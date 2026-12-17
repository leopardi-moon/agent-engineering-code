SCRIPT = [
    call("run_tests", 0),
    call("read_file", 1, path="stats.py"),
    call("edit_file", 2, path="stats.py",
         old="window = xs[i:i + w]",
         new="window = xs[max(0, i-w+1):i+1]"),
    call("run_tests", 3),
    Reply("Fixed: the window looked forward "
          "(xs[i:i+w]); it now ends at i. "
          "Both tests pass."),
]
