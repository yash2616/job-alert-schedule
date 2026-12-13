"""Build the public GitHub Pages view of hosted job alerts."""

import html
import json
import os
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


def referral_links(people):
    links = []
    for entry in people:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            continue
        label, value = entry
        url = public_url(value)
        if url and urlsplit(url).hostname in ("linkedin.com", "www.linkedin.com"):
            links.append('<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>'.format(
                safe_text(url), safe_text(label)))
    return "".join(links)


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
        company = str(alert.get("company") or "Unknown company")
        rows.append({
            "company": company,
            "title": title or "Untitled role",
            "location": str(job.get("location") or "Location not listed"),
            "when": str(alert.get("when") or ""),
            "url": url,
            "job_key": url_key,
            "referrals": referral_links(alert.get("people") or []),
        })

    companies = sorted({row["company"] for row in rows}, key=str.casefold)
    updated = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%-d %b %Y, %-I:%M %p IST")
    delete_api = public_url(os.environ.get("DELETE_API_URL")) or ""
    cards = "\n".join(
        '<article class="job" data-company="{company}">'
        '<div class="job-top"><span class="company">{company}</span>'
        '<span class="date">Found {when}</span></div>'
        '<h2><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a></h2>'
        '<div class="job-bottom"><span>{location}</span><span class="actions">'
        '<a class="apply" href="{url}" target="_blank" rel="noopener noreferrer">Open job <span aria-hidden="true">↗</span></a>'
        '<button class="delete" type="button" data-job-key="{job_key}" {delete_disabled} title="Delete this job permanently">Delete</button>'
        '</span></div><div class="referrals"><span>Find a referral on LinkedIn:</span>{referrals}</div>'
        '</article>'.format(
            **{key: safe_text(value) for key, value in row.items() if key != "referrals"},
            delete_disabled="" if delete_api else "disabled",
            referrals=row["referrals"],
        )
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
    input:focus, select:focus, a:focus-visible, button:focus-visible { outline: 3px solid #81b8f7; outline-offset: 2px; }
    .job { background: #fff; border: 1px solid #dde5ed; border-radius: 14px; padding: 18px 20px; margin-bottom: 12px; box-shadow: 0 2px 8px #1b273509; }
    .job-top, .job-bottom { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
    .company { font-weight: 700; color: #245182; } .date, .job-bottom { color: #647586; font-size: 13px; }
    h2 { font-size: 19px; line-height: 1.35; margin: 12px 0 16px; }
    h2 a { color: #1b2735; text-decoration: none; } h2 a:hover { text-decoration: underline; }
    .actions { display: flex; align-items: center; gap: 12px; }
    .apply, .delete { white-space: nowrap; font-weight: 700; text-decoration: none; }
    .apply { color: #155eb1; } .delete { color: #9a4039; border: 1px solid #e8c9c5; border-radius: 7px; padding: 7px 10px; background: white; cursor: pointer; font: inherit; }
    .delete:disabled { opacity: .5; cursor: not-allowed; }
    .apply:hover, .delete:hover { text-decoration: underline; }
    .referrals { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 14px; border-top: 1px solid #edf0f3; margin-top: 16px; padding-top: 13px; font-size: 13px; color: #647586; }
    .referrals a { color: #245182; text-decoration: none; } .referrals a:hover { text-decoration: underline; }
    .overlay { position: fixed; inset: 0; z-index: 10; background: #13223899; display: grid; place-items: center; padding: 20px; }
    .dialog { width: min(420px, 100%); padding: 24px; background: white; border-radius: 14px; box-shadow: 0 12px 36px #13223844; }
    .dialog h2 { margin: 0 0 8px; } .dialog p { color: #52677a; line-height: 1.5; }
    .dialog input { width: 100%; margin: 8px 0 0; }
    .dialog-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; }
    .dialog-actions button { border: 1px solid #cbd5df; border-radius: 8px; padding: 10px 14px; background: white; font: inherit; cursor: pointer; }
    .dialog-actions button[type=submit] { border-color: #923b35; background: #923b35; color: white; font-weight: 700; }
    #delete-error { color: #9a4039; margin: 8px 0 0; }
    #status { margin-bottom: 16px; color: #245182; }
    .empty { padding: 30px; text-align: center; color: #647586; border: 1px dashed #cbd5df; border-radius: 14px; }
    footer { color: #697c8e; font-size: 13px; line-height: 1.5; margin-top: 28px; }
    footer a { color: #245182; }
    [hidden] { display: none !important; }
    @media (max-width: 600px) { main { padding-top: 28px; } .filters { flex-direction: column; } select { max-width: none; } .job-top, .job-bottom { align-items: flex-start; flex-direction: column; gap: 4px; } .actions { width: 100%; justify-content: space-between; margin-top: 8px; } }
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
    <p id="status" role="status" hidden></p>
    <section id="jobs" aria-label="Found jobs">$cards</section>
    <div id="empty" class="empty" hidden>No jobs match these filters.</div>
    <div id="delete-overlay" class="overlay" hidden>
      <form id="delete-form" class="dialog" role="dialog" aria-modal="true" aria-labelledby="delete-heading">
        <h2 id="delete-heading">Delete this job?</h2>
        <p>Enter your job delete password. This permanently removes the job from saved results and future scans.</p>
        <label for="delete-password">Password</label>
        <input id="delete-password" type="password" autocomplete="off" required>
        <p id="delete-error" role="alert" hidden></p>
        <div class="dialog-actions">
          <button id="delete-cancel" type="button">Cancel</button>
          <button id="delete-confirm" type="submit">Delete permanently</button>
        </div>
      </form>
    </div>
    <footer>These are saved alerts, not a live search. New matches appear after each scheduled check. <a href="https://github.com/yash2616/job-alert-schedule/actions">View check history</a>.</footer>
  </main>
  <script>
    const search = document.getElementById('search');
    const company = document.getElementById('company');
    const deleteApi = '$delete_api';
    const overlay = document.getElementById('delete-overlay');
    const password = document.getElementById('delete-password');
    const errorText = document.getElementById('delete-error');
    const confirmButton = document.getElementById('delete-confirm');
    const cancelButton = document.getElementById('delete-cancel');
    const status = document.getElementById('status');
    let selectedDelete = null;
    function filterJobs() {
      const query = search.value.trim().toLocaleLowerCase();
      let visible = 0;
      for (const card of document.querySelectorAll('.job')) {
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
    function closeDelete() {
      overlay.hidden = true;
      password.value = '';
      selectedDelete = null;
    }
    cancelButton.addEventListener('click', closeDelete);
    overlay.addEventListener('click', (event) => { if (event.target === overlay) closeDelete(); });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !overlay.hidden) closeDelete();
    });
    for (const link of document.querySelectorAll('.delete')) {
      link.addEventListener('click', () => {
        selectedDelete = link;
        status.hidden = true;
        errorText.hidden = true;
        password.value = '';
        overlay.hidden = false;
        password.focus();
      });
    }
    document.getElementById('delete-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      if (!selectedDelete || !password.value) return;
      const link = selectedDelete;
      const enteredPassword = password.value;
      password.value = '';
      confirmButton.disabled = true;
      cancelButton.disabled = true;
      errorText.hidden = true;
      try {
        const response = await fetch(deleteApi, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ job_key: link.dataset.jobKey, password: enteredPassword }),
          cache: 'no-store',
        });
        if (response.status === 401) throw new Error('Incorrect delete password.');
        if (!response.ok) throw new Error('Delete failed. Please try again.');
        link.closest('.job').remove();
        closeDelete();
        filterJobs();
        status.textContent = 'Deletion requested. This job will stay hidden after future scans.';
        status.hidden = false;
      } catch (error) {
        errorText.textContent = error.message;
        errorText.hidden = false;
        password.focus();
      } finally {
        confirmButton.disabled = false;
        cancelButton.disabled = false;
      }
    });
    filterJobs();
  </script>
</body>
</html>
""").substitute(count=len(rows), companies=len(companies), updated=safe_text(updated), options=options, cards=cards,
                delete_api=safe_text(delete_api))
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "index.html").write_text(page, encoding="utf-8")
    print("Published {} visible jobs from {} companies".format(len(rows), len(companies)))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
