"""Point a fork's public links and delete Worker at its GitHub owner.

Run once in a fresh fork: python3 prepare_fork.py YOUR_GITHUB_USERNAME
"""

from pathlib import Path
import re
import sys


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9-]{1,39}", sys.argv[1]):
        raise SystemExit("Usage: python3 prepare_fork.py YOUR_GITHUB_USERNAME")
    owner = sys.argv[1]
    for name in ("render_site.py", "worker/delete.js", "worker/README.md"):
        path = Path(__file__).parent / name
        value = path.read_text(encoding="utf-8")
        if "yash2616" in value:
            path.write_text(value.replace("yash2616", owner), encoding="utf-8")
            print("Updated", name)
    print("Review changes before pushing. Keep the repository name job-alert-schedule.")


if __name__ == "__main__":
    main()
