# Password-protected deletion

The public GitHub Pages site sends a job key and the entered password to the
`job-alert-delete` Cloudflare Worker. The Worker checks the password and starts
the `dismiss.yml` workflow. That workflow removes the job from private saved
alerts, records all matching keys in `dismissed.json`, and republishes the page.
Future scans continue to exclude those keys.

The Worker needs two **encrypted Worker secrets** (never ordinary variables):

- `JOB_DELETE`: the password the site asks for. Use a unique, strong password.
- `GITHUB_DISPATCH_TOKEN`: a fine-grained GitHub personal access token for only
  `yash2616/job-alert-schedule`, with **Actions: Read and write** and no other
  optional repository permissions.

The scheduler repository variable `DELETE_API_URL` must contain the Worker's
HTTPS address. The page renderer leaves Delete disabled when this variable is
missing. Do not put either secret in GitHub Pages, repository variables, or
source control.

To redeploy code later, use Cloudflare's Worker editor or Wrangler from this
folder. If the GitHub token expires, replace the `GITHUB_DISPATCH_TOKEN` Worker
secret with a newly scoped token.
