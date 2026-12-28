# GeneLens beta safeguards and review checklist

## Privacy and terms

This free research and education beta accepts public data you have permission to share. Do not upload patient, personal, unpublished or confidential data. Do not use results for clinical decisions, bypass limits or disrupt service. Access may change or stop. Check results independently.

The browser sends inputs to GeneLens for server processing. The application has no sequence database, analytics or accounts. It processes inputs in memory and returns the analysis to the browser. Reports contain raw inputs and can remain on your device. The server retains BLAST polling identifiers and times in memory for rate limiting, pruning on subsequent polls after 24 hours or losing them at restart. Job IDs are not account-bound. Treat them as private. Application access logs are disabled in Docker. Hosting and network providers may retain metadata, including paths and query strings. Never put private data in a URL.

With explicit search consent, the browser asks GeneLens to submit DNA to NCBI BLAST, query reference and ClinVar records using public identifiers and coordinates, and send derived candidate protein to RCSB. For 3D viewing, the browser downloads a public coordinate file from RCSB, which sees the browser IP address. Clearing consent stops pending browser requests. It cannot revoke submissions already received or processing already underway. NCBI and RCSB set their own retention policies. API clients calling public search endpoints directly share their queries with the corresponding providers.

## Controls and residual risks

- One application process shares rolling limits of 120 API calls per minute and six simultaneous requests. External routes share additional limits of 20 per minute and three simultaneous requests. Static files and health checks are exempt. Busy clients can still crowd out others. Counters reset on restart and are independent across replicas.
- The request body is capped at 100,000 bytes including multipart overhead, or 1,000,000 bytes for structure difference. A single ten-second deadline covers receipt of the whole body. Outbound socket timeouts are separate and do not bound the total duration of a multi-call search. A provider outage can make external results unavailable.
- The container runs as UID 10001. Python production wheels are hash pinned. The Python base image and CI tools still need regular review. The build verifies the 3Dmol.js 3.0.0 archive and extracts only the bundle and license. Browser integrity verification protects that bundle. All scripts are same-origin. Inline styling remains enabled for charts and 3D rendering.
- A sequence match is not a predicted fold. The browser checks the candidate, structure ID and chain and limits coordinate downloads to 12 MB. Display may fail if WebGL, usable coordinates or external services are unavailable.

## Before deployment

1. Run `python -m pytest -q`, `bandit -r genelens scripts/prepare_viewer.py`, `pip-audit -r requirements-render.txt --disable-pip --no-deps --strict` and `gitleaks git --redact --log-opts=--all .` in a full clone. Use a separate audit environment. Never publish logs containing inputs or credentials.
2. Build and test the image. With the service listening on 127.0.0.1 port 8113 and Playwright Chromium installed, run `python scripts/browser_privacy.py`. Only mock providers are used in this browser privacy check.
3. Confirm the intended commit and CI results in GitHub and match the commit to Render. A push-triggered live test may reach the previous build. Recheck the deployed homepage, health, API no-store policy, browser comparison and experimental viewer using public examples. Inspect the actual drawing and controls. A successful metadata lookup alone cannot verify rendering.
4. Render checks `/api/health`. The optional low-frequency GitHub availability check runs daily once its workflow is on the default branch. It does not keep the free service awake continuously. Review failed checks, including provider timeouts. If a deployment regresses, use the last independently verified build and retest. Keep public launch approval separate.

## Maintenance and reporting

Regenerate the lock on a clean CPython 3.12 Linux x86-64 environment after reviewing dependency changes. Install the project, freeze runtime packages excluding GeneLens, download matching binary wheels with `pip download --only-binary=:all: --no-deps`, then use `pip hash` on each wheel and verify a clean install with `--require-hashes`. Audit the exact lock again. Review 3Dmol release provenance and license before changing its version, verify the archive SHA-512, and update both the build and browser SHA-384 checks together.

Report possible security issues privately to the repository maintainer. Use GitHub private vulnerability reporting if enabled. Keep exploit details, DNA, identifiers, tokens and raw logs out of public issues. If a secret is exposed, revoke it promptly and review affected systems. A clean automated scan cannot exclude all vulnerabilities.

## Browser safeguards

A fresh, random page identifier lets the server apply a rolling budget of 30 requests per minute, including up to eight external requests. Identifiers are held in memory and expired on the next eligible request after a minute. The allowance discourages accidental bursts. Reloading creates a new identifier, so the shared process limits still apply independently to every API client.

The web form removes the FASTA description line in each field before sending bases. Direct multipart API clients still send file names and labels. Use public samples only. Clear inputs and results cancels outstanding browser work and clears both input fields, file selections, consent and results. It cannot delete downloaded files, undo completed submissions or guarantee erasure from device memory.

## Independent assessment brief

An independent reviewer should record the commit, image digest, test environment and date. Use a disposable local copy of the production image with synthetic fixtures and mocked providers. Production, real user records and provider systems are outside the test scope.

- Review all routes listed in the API schema for input validation, error privacy, request budgets, cancellation and logging.
- Check that the browser submits only intended fields, displays separate profiles and clears stale results. Verify the pinned script integrity, allowed origins and behavior when coordinates are missing.
- Inspect the container user, build inputs, CI permissions and dependency reports. Document any unreviewed components.
- Provide a private report with severity, affected component, evidence free of sensitive data, recommended fixes and retest results. Resolve high-impact issues before recommending broader access.

The owner should give written approval for the scope before any external engagement. This brief does not constitute an independent assessment.
