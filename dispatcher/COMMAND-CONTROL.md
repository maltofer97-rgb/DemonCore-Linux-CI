# Autonomous command control

This change is inactive until an owner approves and merges the draft. Do not execute PR code with Go credentials.

After activation:
1. Verify Extra Usage is disabled in OpenCode Go. Set repository Actions variable GO_EXTRA_USAGE_DISABLED to true only while this remains true. Removing it disables all new agent runs in these workflows. This is an owner attestation, not a provider-side billing guarantee.
2. Create the dispatcher-control branch from the approved main revision. Keep its signal workflow identical to main and restrict writes to the owner. No Go secrets are used in the signal or router.
3. Push a single commit changing only dispatcher-command.json at the root of dispatcher-control, with the exact schema:

```json
{"version":1,"id":"0123456789abcdef0123456789abcdef","kind":"develop","created_at":"2026-12-10T08:00:00Z"}
```

Use a fresh 32-digit lowercase hex ID and current UTC timestamp. Allowed kinds: develop, audit, sentinel (negative synthetic protocol test only). Example timestamp above is illustrative and expires after an hour.

The unprivileged signal runs only for owner pushes to dispatcher-control. A workflow_run router uses the trusted default-branch SHA; it never checks out or executes the control branch. It validates repository, owner, workflow ID, event, run attempt, commit and bounded JSON. It permanently consumes the request in dispatcher-state before dispatching exactly one allowlisted main workflow. The target claims the request once under the existing shared Go concurrency group. Three on-demand commands per UTC day, no automatic retries, and a one-hour request age limit. Scheduled runs remain separately bounded by existing quotas and reservations. A state push conflict or uncertain dispatch fails closed; inspect logs and use a new ID only when safe.

No merging, no paid fallback, no generic shell parameters. Agent code still requires isolated compilation, independent Sentinel approval and draft-only publication. The live sentinel smoke is advisory and never authorizes a production task.

The signal branch and variable are intentionally not provisioned by this draft. The secretless isolated push proof is separate from this production router. CI exercises the router and state transitions using fixtures, not real inference.
