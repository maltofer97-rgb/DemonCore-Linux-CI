# OpenCode V2.5.0 OAuth design

Status: design only; authentication and inference remain disabled.

## Verified upstream behavior
- Official client: @opencode/cli@2.5.0.
- Integration ID: opencode; OAuth method: device.
- Command: opencode auth login opencode --method device.
- Owner must approve the correct Personal workspace in a trusted browser.
- V2 stores credentials in its server SQLite database and supports auth import/export.
- OAuth refresh may replace the refresh token.
- Sources: https://opencode.ai/docs/cli/providers/ and https://github.com/anomalyco/opencode/blob/v2.5.0/packages/core/src/plugin/provider/opencode.ts

## Deployment prerequisites
- Bootstrap only in an owner-controlled private terminal or trusted private execution environment.
- Never expose device authorization details, access tokens, refresh tokens or credential exports in public Actions logs, artifacts, caches, issues, commits or chat.
- Public hosted runners are ephemeral. A production OAuth design requires a trusted persistent credential store with atomic versioned updates and exclusive refresh ownership.
- Do not give the public repository broad secret-management privileges.
- If no approved persistent store is available, stop; use the already provisioned service account through a supported Go-only integration after independent validation instead.
- Before enabling any generation, independently verify workspace entitlement, Go-only routing, extra usage disabled, and quota telemetry. No paid fallback.
- Untrusted source code must not execute in the same environment as credentials. Draft PR only; owner approves merges.

## Acceptance criteria
1. Private bootstrap and explicit workspace approval.
2. Authentication restored on a fresh runner without publishing credentials.
3. Rotation safely persists across sequential runs; concurrent refresh is rejected.
4. Revoked or expired credentials fail closed.
5. No inference during authentication tests; no additional paid infrastructure.
6. No changes to Evolution Idle RPG or Steam Deck.

No bootstrap, token import/export, additional storage, permission escalation, or inference has been performed by this design.
