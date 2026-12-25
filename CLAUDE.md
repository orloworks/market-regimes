## Agent skills

### Issue tracker

Issues and specs are GitHub issues in this repo, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root, created when first needed. See `docs/agents/domain.md`.

## Skill routing
<!-- autopilot: one owner per job; run /autopilot setup to regenerate -->
Use only the owner listed for a job:
- User flows and the feature map → flows
- Decisions, glossary, ADRs → grill-with-docs
- UX plan review → /plan-design-review · design system → /design-consultation · visual options → /design-shotgun or prototype
- Architecture → codebase-design, then /plan-eng-review
- Incoming issues and bug reports → triage
- Spec and tickets → to-spec, then to-tickets
- Build → implement-spec (implement for one ticket), with tdd
- Code review → code-review · bugs → diagnosing-bugs · visual polish → /design-review
- Testing the running app → /qa-only (report) or /qa (find and fix); not part of /autopilot build
- Proof → the repo's verify-* skill and /pstack:blast-radius · security → /security-review
- Ship (open or update a PR from a branch) → /ship, Claude Code's built-in: opens the PR, reviews it, watches it until merged, never merges. gstack's VERSION/CHANGELOG pipeline is /gstack-ship.
- Deploy (merge and release to production) → /land-and-deploy, which runs the repo's deploy script, then /canary
- Inside /autopilot build, PRs come from implement-spec and merge through the merge gate. /ship is not called there.
- Long unattended run (plan → build from goals) → /autopilot launch, which starts /autopilot run; fable-prompt-engine holds the prompting guidance
- Human only: /office-hours, /autoplan, /pstack:arena
- Not used here: /review, /investigate, /spec, /build-check (gstack's old /verify)
