"""One-off: bring task packages generated before the lint fixes in line with the current templates.

Changes only packaging metadata (task.toml, environment/Dockerfile); instructions, patches and tests are untouched.
Re-validate with harbor_check.py afterwards.

    python factory/apply_lint_fixes.py tasks
"""

import sys
from pathlib import Path

LINT = ('\n# The verifier must test the agent\'s edited repo in place (SWE-bench style), so it shares the agent sandbox.\n'
        '[metadata.harbor.lint]\nignore = ["shared-verifier"]\n')

for task in sorted(p for p in Path(sys.argv[1]).iterdir() if (p / "task.toml").exists()):
    toml = task / "task.toml"
    head, sep, rest = toml.read_text().partition("[metadata]\n")
    # Drop only the top-level base_commit (above [metadata]); the one inside [metadata] stays.
    text = "".join(l for l in head.splitlines(keepends=True) if not l.startswith("base_commit =")) + sep + rest
    if "[metadata.harbor.lint]" not in text:
        text = text.replace("\n[verifier]", LINT + "\n[verifier]", 1)
    toml.write_text(text, newline="\n")
    df = task / "environment/Dockerfile"
    df.write_text(df.read_text().replace('"pytest==8.4.*"', '"pytest==8.4.2"'), newline="\n")
    assert "[metadata]\n" in text and 'base_commit = "' in text  # metadata.base_commit stays
    print("fixed", task.name)
