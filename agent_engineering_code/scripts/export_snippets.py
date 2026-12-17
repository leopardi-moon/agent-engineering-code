"""Copy `# [start:NAME]` ... `# [end:NAME]` regions into snippets/NAME.py."""
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "snippets"
OUT.mkdir(exist_ok=True)
for src in sorted((ROOT / "miniagent").glob("*.py")):
    text = src.read_text()
    for m in re.finditer(r"# \[start:(\w+)\]\n(.*?)\n\s*# \[end:\1\]", text, re.S):
        body = textwrap.dedent(m.group(2)).rstrip() + "\n"
        (OUT / f"{m.group(1)}.py").write_text(body)
        print(f"{src.name}:{m.group(1)}")
