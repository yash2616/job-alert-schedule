"""Build a public, read-only GitHub Pages view of hosted job alerts.

Only public job listing fields leave the private checker repository. Settings,
notification credentials, referral searches, and scan history stay private.
"""

import html
import json
import re
from datetime import datetime
from pathlib import Path
from string import Template
import sys
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo


def safe_text(value):
    return html.escape(str(value or ""), quote=True)


def public_url(value):
    parts = urlsplit(str(value or ""))
    if parts.scheme not in ("https", "http") or not parts.netloc:
        return None
    return parts.geturl()


def build(state_path, dismissed_path, output_dir):
    checker_dir = state_path.parent.parent
    sys.path.insert(0, str(checker_dir))
    import dismissals
    import job_alert

    state = json.loads(state_path.read_text(encoding="utf-8"))
    profile = json.loads((checker_dir / "data" / "config.json").read_text(encoding="utf-8"))["profile"]
    hidden = set(json.loads(dismissed_path.read_text(encoding="utf-8")))
    rows = []
    seen = set()
    for alert in reversed(state.get("alerts", [])):
        job = alert.get("job") or {}
        title = str(job.get("title") or "")
        if not job_alert.title_ok(title, profile):
            continue
        if re.search(r"\b(?:engineer in test|test engineer|sdet|quality assurance)\b", title, re.I):
            continue
        if profile.get("flutter_node_only"):
            if "stack_signal" in job and not job_alert.stack_ok(job):
                continue
            if job_alert.stack_signal(title) == "other":
                continue
        url = public_url(job.get("url"))
        if not url:
            continue
        url_key = dismissals.url_key(url)
        keys = {url_key}
        if job.get("posting_key"):
            keys.add(job["posting_key"])
        if keys & hidden or url_key in seen:
            continue
        seen.add(url_key)
        rows.append({
            "company": str(alert.get("company") or "Unknown company"),
            "title": str(job.get("title") or "Untitled role"),
            "location": str(job.get("location") or "Location not listed"),
            "when": str(alert.get("when") or ""),
            "url": url,
        })

    companies = sorted({row["company"] for row in rows}, key=str.casefold)
    updated = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%-d %b %Y, %-I:%M %p IST")
    cards = "\n".join(
        '<article class="job" data-company="{company}">'
        '<div class="job-top"><span class="company">{company}</span>'
        '<span class="date">Found {when}</span></div>'
        '<h2><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a></h2>'
        '<div class="job-bottom"><span>{location}</span>'
        '<a class="apply" href="{url}" target="_blank" rel="noopener noreferrer">Open job <span aria-hidden="true">↗</span></a></div>'
        '</article>'.format(**{key: safe_text(value) for key, value in row.items()})
        for row in rows
    )
    options = "\n".join(
        '<option value="{0}">{0}</option>'.format(safe_text(company))
        for company in companies
    )
    page = Template("""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <meta name="robots" content="noindex, nofollow">
  <title>Found jobs · Job Alert</title>
  <style>
    :root { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #1b2735; background: #f5f7fa; }
    * { box-sizing: border-box; }
    body { margin: 0; }
    main { width: min(900px, calc(100% - 32px)); margin: 0 auto; padding: 40px 0 80px; }
    .eyebrow { color: #49677e; font-size: 13px; font-weight: 700; letter-spacing: .09em; text-transform: uppercase; }
    h1 { font-size: clamp(30px, 5vw, 46px); letter-spacing: -.04em; margin: 8px 0 6px; }
    .intro { color: #586a7c; margin: 0 0 24px; line-height: 1.5; }
    .summary { display: flex; gap: 20px; flex-wrap: wrap; margin-bottom: 24px; color: #52677a; font-size: 14px; }
    .summary strong { color: #1b2735; font-size: 20px; margin-right: 5px; }
    .filters { display: flex; gap: 10px; margin-bottom: 18px; }
    input, select { border: 1px solid #cbd5df; border-radius: 10px; background: white; color: #1b2735; padding: 11px 13px; font: inherit; min-height: 44px; }
    input { flex: 1; min-width: 0; } select { max-width: 42%; }
    input:focus, select:focus, a:focus-visible { outline: 3px solid #81b8f7; outline-offset: 2px; }
    .job { background: #fff; border: 1px solid #dde5ed; border-radius: 14px; padding: 18px 20px; margin-bottom: 12px; box-shadow: 0 2px 8px #1b273509; }
    .job-top, .job-bottom { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
    .company { font-weight: 700; color: #245182; } .date, .job-bottom { color: #647586; font-size: 13px; }
    h2 { font-size: 19px; line-height: 1.35; margin: 12px 0 16px; }
    h2 a { color: #1b2735; text-decoration: none; } h2 a:hover { text-decoration: underline; }
    .apply { white-space: nowrap; color: #155eb1; font-weight: 700; text-decoration: none; }
    .apply:hover { text-decoration: underline; }
    .empty { padding: 30px; text-align: center; color: #647586; border: 1px dashed #cbd5df; border-radius: 14px; }
    footer { color: #697c8e; font-size: 13px; line-height: 1.5; margin-top: 28px; }
    footer a { color: #245182; }
    [hidden] { display: none !important; }
    @media (max-width: 600px) { main { padding-top: 28px; } .filters { flex-direction: column; } select { max-width: none; } .job-top { align-items: flex-start; flex-direction: column; gap: 4px; } }
  </style>
</head>
<body>
  <main>
    <div class="eyebrow">Job Alert</div>
    <h1>Found jobs</h1>
    <p class="intro">Opportunities discovered by the hosted checker. Deleted jobs and titles excluded by your current settings are hidden. Open a listing to confirm it is still available.</p>
    <div class="summary"><span><strong id="visible-count">$count</strong> jobs</span><span>$companies companies</span><span>Updated $updated</span></div>
    <div class="filters">
      <input id="search" type="search" placeholder="Search title, company, or location" aria-label="Search jobs">
      <select id="company" aria-label="Filter by company"><option value="">All companies</option>$options</select>
    </div>
    <section id="jobs" aria-label="Found jobs">$cards</section>
    <div id="empty" class="empty" hidden>No jobs match these filters.</div>
    <footer>These are saved alerts, not a live search. New matches appear after each scheduled check. <a href="https://github.com/yash2616/job-alert-schedule/actions">View check history</a>.</footer>
  </main>
  <script>
    const search = document.getElementById('search');
    const company = document.getElementById('company');
    const cards = [...document.querySelectorAll('.job')];
    function filterJobs() {
      const query = search.value.trim().toLocaleLowerCase();
      let visible = 0;
      for (const card of cards) {
        const match = (!company.value || card.dataset.company === company.value) &&
          (!query || card.textContent.toLocaleLowerCase().includes(query));
        card.hidden = !match;
        if (match) visible++;
      }
      document.getElementById('visible-count').textContent = visible;
      document.getElementById('empty').hidden = visible !== 0;
    }
    search.addEventListener('input', filterJobs);
    company.addEventListener('change', filterJobs);
    filterJobs();
  </script>
</body>
</html>
""").substitute(count=len(rows), companies=len(companies), updated=safe_text(updated), options=options, cards=cards)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "index.html").write_text(page, encoding="utf-8")
    print("Published {} visible jobs from {} companies".format(len(rows), len(companies)))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
