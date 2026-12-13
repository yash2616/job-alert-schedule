# Job Alert: hosted setup and results page

This **public** repository runs the Job Alert scheduler and GitHub Pages results site. It also contains a clean `checker-template/` for a **private** repository that stores your profile, company sources, alert history, and permanent deletions. You can fork this repository and run your own installation without copying the current user's private data.

[This installation's found jobs](https://yash2616.github.io/job-alert-schedule/) · [Actions history](https://github.com/yash2616/job-alert-schedule/actions)

## Architecture

| Part | Where it lives | What it does |
| --- | --- | --- |
| Checker | Your private `job-alert-checker` repo | Scans job boards; stores profile, state, and permanent dismissal keys |
| Scanner and publisher | [`check.yml`](.github/workflows/check.yml) in your public fork | Saves private state and deploys the results page |
| Timed trigger | [cron-job.org](https://cron-job.org/) | Dispatches `check.yml` every 30 minutes during chosen hours |
| Results page | GitHub Pages | Shows saved jobs, apply links, LinkedIn searches, and Delete buttons |
| Delete endpoint | [Cloudflare Worker](worker/delete.js) | Verifies the delete password and dispatches `dismiss.yml` |
| Phone alerts | [ntfy](https://ntfy.sh/) | Sends notifications for newly found jobs |

The first scan establishes a baseline. Jobs already on company boards may not create phone alerts. The results page displays saved alerts, so it may be empty until a later match. Each successful scan rebuilds it. This deployment uses cron-job.org because GitHub's scheduled event did not reliably run every 30 minutes.

## Requirements

- A GitHub account, Git, and Python 3.8+ on your computer. GitHub CLI (`gh`) is optional.
- A [cron-job.org](https://cron-job.org/) account for timed triggers.
- A [Cloudflare](https://dash.cloudflare.com/) account for password-protected Delete.
- The ntfy iPhone/Android app if you want phone alerts.

Use the repository names `job-alert-schedule` (public) and `job-alert-checker` (private) below. Replace `YOUR_GITHUB_USERNAME` and sample profile values. Keep credentials, ntfy topic, and private alert history out of this public repository and chat.

## 1. Fork and personalize this repository

Fork `yash2616/job-alert-schedule` into your own GitHub account, clone **your fork**, then run:

```sh
cd job-alert-schedule
python3 prepare_fork.py YOUR_GITHUB_USERNAME
git diff --check
git add render_site.py worker/delete.js worker/README.md
git commit -m "Point Job Alert at my GitHub account"
git push
```

The script updates the Pages origin, GitHub dispatch target, and check-history link. Review the diff before pushing. If you change the scheduler repository name, update those paths and the cron-job.org URL too.

## 2. Create your private checker

Copy the template to a separate folder **outside the public fork**:

```sh
cp -R checker-template ../job-alert-checker
cd ../job-alert-checker
export JOB_ALERT_HOME="$PWD/data"
python3 job_alert.py setup --role 1 --exp 3-6 --loc india \
  --college "Your college" --companies "Google, Amazon" \
  --background no --no-open
```

Change the role, experience, location, college, and companies. `--background no` prevents a second scheduler on your computer. Setup can take several minutes while resolving and checking company boards. For an unknown company, run `python3 job_alert.py find "Company"`, then `python3 job_alert.py add "Company" --url "https://..."` with a real careers-site job link.

The checker uses its local `companies.json`. It needs no third-party Python packages. It never scrapes LinkedIn; referral links only open people searches in your browser while signed in.

Create a **private** GitHub repository named `job-alert-checker` and push this folder. With `gh` signed in to your account:

```sh
git init
git add .
git commit -m "Set up my private checker"
gh repo create job-alert-checker --private --source=. --remote=origin --push
```

Alternatively, create an empty private repository on GitHub, add it as `origin`, and push `main`. Confirm `data/config.json`, `data/state.json`, `data/pending.json`, and `dismissed.json` are in that **private** repository. Do not copy private `data/` into the public fork.

## 3. Connect the public workflow to the private checker

Generate a dedicated SSH key pair **outside both repositories**:

```sh
ssh-keygen -t ed25519 -f "$HOME/.ssh/job_alert_checker_deploy" -N ""
```

In the private checker repo, open **Settings → Deploy keys → Add deploy key**. Paste the `.pub` file and enable **Allow write access**. The workflow must push scan and deletion state. [GitHub's deploy-key guide](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys) explains this permission.

In the public scheduler repo, open **Settings → Secrets and variables → Actions → Secrets** and add:

| Secret | Value |
| --- | --- |
| `CHECKER_REPO` | `YOUR_GITHUB_USERNAME/job-alert-checker` |
| `CHECKER_KEY` | Entire SSH **private** key, including BEGIN/END lines |
| `PHONE_TOPIC` | A long random ntfy topic name |

Never commit `CHECKER_KEY`. Subscribe to `PHONE_TOPIC` in the ntfy app, allow notifications, and choose a sound. Anyone who knows a public ntfy topic can subscribe, so use a hard-to-guess value. The hosted runner reads `PHONE_TOPIC`; it does not use the local `notify.ntfy_topic` setting.

## 4. Enable GitHub Pages and run the first check

In the public scheduler repo, choose **Settings → Pages → Build and deployment → GitHub Actions**. Ensure Actions are enabled. Under **Actions → Job check → Run workflow**, first run with `phone_test: true` to test ntfy. Then run with default inputs for the first scan and page publication:

```sh
gh workflow run check.yml -R YOUR_GITHUB_USERNAME/job-alert-schedule --ref main -f phone_test=true
gh workflow run check.yml -R YOUR_GITHUB_USERNAME/job-alert-schedule --ref main
```

The site URL is `https://YOUR_GITHUB_USERNAME.github.io/job-alert-schedule/`. Check each run in Actions. A healthy first run can still produce zero new jobs. `publish_only: true` refreshes the site without scanning. The private checker's `latest-check.log` records scanner output.

## 5. Configure cron-job.org

Create a cron job with an HTTPS **POST** request to:

```text
https://api.github.com/repos/YOUR_GITHUB_USERNAME/job-alert-schedule/actions/workflows/check.yml/dispatches
```

Body:

```json
{"ref":"main"}
```

Request headers:

```text
Accept: application/vnd.github+json
Content-Type: application/json
Authorization: Bearer YOUR_SCHEDULER_TOKEN
X-GitHub-Api-Version: 2022-11-28
```

Create `YOUR_SCHEDULER_TOKEN` as a **fine-grained GitHub personal access token** for only your public scheduler repo, with **Actions: Read and write**. Set an expiration and rotate before it expires. Enter it only in cron-job.org's header field, never in the URL or repository. [GitHub's workflow-dispatch reference](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) describes the endpoint and permission.

Set the schedule time zone to your chosen local zone. To match this installation's **08:00–23:30 Asia/Kolkata** window, select minutes **00 and 30** and hours **08 through 23**, every day. This leaves **00:00–07:59** off. Use cron-job.org's **Test run** and confirm a new `Job check` run appears in GitHub Actions. Do not check more often than every 30 minutes; Workday boards rate-limit frequent requests. See [cron-job.org's setup guide](https://docs.cron-job.org/creating-cron-jobs.html).

## 6. Deploy password-protected Delete

In Cloudflare **Workers & Pages → Create**, create a Worker named `job-alert-delete`. In its code editor, replace the starter code with your fork's `worker/delete.js` and deploy. The code points to your GitHub account after `prepare_fork.py`.

Under the Worker's **Settings → Runtime variables and secrets**, add these **encrypted Secrets** in Production:

| Secret | Value |
| --- | --- |
| `JOB_DELETE` | A strong, unique password that the results page prompts for |
| `GITHUB_DISPATCH_TOKEN` | A **separate** fine-grained GitHub token for only your public scheduler repo, with **Actions: Read and write** |

The name is `JOB_DELETE` because environment-variable names cannot contain spaces. Set an expiration for the token and replace it before expiry. Do not put either value in GitHub Pages, repository variables, or code. See [Cloudflare's secret guide](https://developers.cloudflare.com/workers/configuration/secrets/).

Copy the Worker's `https://...workers.dev/` URL. In the public scheduler repo, add an **Actions variable** named `DELETE_API_URL` with that URL. Run `Job check` with `publish_only: true` to rebuild the page. Delete buttons are disabled until this variable is set. A correct password causes `dismiss.yml` to remove matching saved and pending entries, record permanent dismissal keys, and republish the page. Later scans exclude that job. Test a wrong password first, then delete a job you actually want removed and verify it stays gone.

## Operations

| Problem | Check |
| --- | --- |
| No timed runs | cron-job.org execution history, time zone, hours, token expiry, then GitHub Actions |
| No jobs on first run | Expected baseline; wait for a newly posted matching role |
| No phone sound | ntfy subscription, phone notification permission, Focus mode, and ntfy sound |
| Delete says incorrect password | Cloudflare `JOB_DELETE` secret; it is separate from your GitHub password |
| Delete fails after password | `GITHUB_DISPATCH_TOKEN` expiry/permissions and `Delete job alert` workflow logs |
| Results page is stale | Last `Job check` and Pages deployment; try `publish_only` |
| LinkedIn links show sign-in | Sign in to LinkedIn in the browser that opened the search |

The cron-job.org and Worker tokens both trigger workflows. Rotate each before expiry. Keep the checker private; this public template contains no real alert history.
