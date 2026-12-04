# Repository visibility audit

On 2026-12-04, the owner authorized public visibility after a confidentiality
review. The repository was made public only after these checks:

- Reviewed all three commits through `df29a6ef3678144dd45e9b0e2f707a4ce043c805`,
  all branches/tags, commit messages, author metadata, and every historical file
  object: 42 distinct blobs totaling 167,674 bytes across 40 tracked paths.
- Inspected source, configuration, documentation and workflows, and scanned
  historical content for private keys, access tokens, embedded credentials,
  literal secrets, personal home paths and private network addresses. No sensitive
  content was found. Detection patterns were checked with synthetic examples.
- Confirmed commit authors use the owner's public GitHub handle and GitHub
  no-reply address. No private email, real name or personal filesystem path was
  committed. Upstream project URLs and license attribution are public information.
- Confirmed temporary research clones, downloaded tools, build products, local
  agent configuration and credential file types are excluded from Git tracking.
- Checked all five existing Actions runs (42 log files) and both diagnostic
  artifacts (90 files). No unmasked credentials or private data were found;
  diagnostics contain disposable hosted-runner paths and build information.
- Confirmed there were no installer releases or additional remote branches.

The existing token cannot enumerate repository variables/secrets. No repository
secrets or variables were created by this implementation; build workflows do not
consume account secrets. Authentication configuration was not changed. This audit
does not prove that software or dependencies are secure and does not complete the
independent security review required before installer publication.

`windows-11-arm` was assigned successfully in actual Actions runs. At the time of
the change, GitHub documents public standard ARM64 runners as 4 CPU / 16 GB RAM,
with free standard runner execution for public repositories. The private standard
runner is 2 CPU / 8 GB RAM and has a listed rate of $0.010/minute beyond included
usage. Account allowance could not be read with the existing token. No billing
settings or paid larger-runner configuration was changed.

Sources: [hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners),
[runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).
The lower-specification private run was cancelled and a fresh public build
started. `policy.releaseApproved` remains false. No installer release is authorized
until the independent review is complete and the owner explicitly approves it.
