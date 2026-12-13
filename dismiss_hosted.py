"""Apply an owner-confirmed GitHub issue to the private hosted alert history."""

import json
from pathlib import Path
import re
import sys


def apply(checker_dir, event_path):
    sys.path.insert(0, str(checker_dir))
    import dismissals

    event = json.loads(event_path.read_text(encoding="utf-8"))
    issue = event["issue"]
    if issue["user"]["login"] != "yash2616" or issue["title"] != "Delete job alert":
        raise ValueError("Only the repository owner can request a job deletion")
    matches = re.findall(r"(?m)^job_key: ([0-9a-f]{64})$", issue.get("body") or "")
    if len(matches) != 1:
        raise ValueError("Expected exactly one valid job key")
    requested_key = matches[0]

    state_path = checker_dir / "data" / "state.json"
    dismissed_path = checker_dir / "dismissed.json"
    pending_path = checker_dir / "data" / "pending.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    hidden = set(json.loads(dismissed_path.read_text(encoding="utf-8")))
    pending = json.loads(pending_path.read_text(encoding="utf-8"))

    def keys(job):
        result = {dismissals.url_key(job["url"])} if job.get("url") else set()
        if job.get("posting_key"):
            result.add(job["posting_key"])
        return result

    matching = [alert for alert in state.get("alerts", [])
                if requested_key in keys(alert.get("job") or {})]
    if not matching and requested_key not in hidden:
        raise ValueError("Job key does not match a saved alert")
    for alert in matching:
        hidden.update(keys(alert["job"]))
    hidden.add(requested_key)
    state["alerts"] = [alert for alert in state.get("alerts", [])
                       if not keys(alert.get("job") or {}) & hidden]
    pending = {url: item for url, item in pending.items()
               if not set(item.get("keys") or []) & hidden}

    dismissed_path.write_text(json.dumps(sorted(hidden), indent=2) + "\n", encoding="utf-8")
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    pending_path.write_text(json.dumps(pending, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Dismissed {} saved alert(s)".format(len(matching)))


if __name__ == "__main__":
    apply(Path(sys.argv[1]), Path(sys.argv[2]))
