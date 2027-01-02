# Incident Studio

[Open the public exercise](https://aiops-recovery-production.up.railway.app/) · [Readiness](https://aiops-recovery-production.up.railway.app/ready) · [All 60 goals](ROADMAP.md) · [Release review](STUDIO-STATUS.md)

## A three-minute walkthrough

1. Open **T81**. The synthetic checkout contains an 892 ms Payments span. **A18** returns to the last alert. The 19 seconds measure rollout to edge alert. The first alert occurs 7 seconds after rollout. These intervals do not measure detection latency.
2. Open **Causes**. Inspect the points, then simulate corroboration. A separate Ledger observation would change the leader. It is a what-if. The map projects a rotatable scene onto SVG. Use List for a keyboard alternative.
3. Open **Releases**. The control had 16 failures in 8,000 attempts. The canary had 180 in 2,000. Equal traffic mix implies 176 excess attempts. Retries make the customer count uncertain. Change the objective or simulate recovery.
4. Open **War room**. Propose, switch to Reviewer, approve, switch to Operator, run and verify. Try a failed run to force rollback. The exercise performs no infrastructure operations. In a signed-in workspace open a stored case and choose Incident Studio. PostgreSQL holds versioned notes. A different active responder must review a proposal. Refresh for changes. Returning to the case preserves the existing investigation tools.
5. Open **AI accuracy**. Filter misses and compare runs. Open Showcase to record five interaction checkpoints. Scores, imports and public notes stay in memory and reset on reload.

## What the AI result means

The rule-based investigator shows points and evidence. The existing authenticated Copilot uses a separate inference path. No model credentials or private incident records are in the public build.

The semantic release ran without network access against 17 synthetic cases with ten questions each. Each run used MiniLM plus evidence routing. The outcome is first source ID or refusal. Facts are constructed from fixtures and several answer templates repeat. The model itself was not retrained.

| Run | Correct | Interpretation |
|---|---:|---|
| Original wording | 102/170 | Baseline before routing changes |
| Alternate wording, baseline | 102/170 | Same cases, different wording |
| Alternate wording, revised routing | 153/170 | All 17 remaining errors assigned a refund question to the timeline |
| Both sets after refund guard | 170/170 each | Regression results on known questions |
| Earlier source suite | 42/42 | Backwards compatibility |

Use scripts/score_studio.py and scripts/score_followup.py in the release image with /fixtures mounted from backend/tests/fixtures and /checks from scripts, PYTHONPATH=/app:/opt/packages, ENVIRONMENT=development and networking disabled. Results are in aiops-frontend/src/studio. Case IDs, questions, expected and actual IDs, inference times and test digests are included. These are controlled routing tests. Generated claims, generalization, incident detection accuracy and human outcomes require separate evaluation.

## Architecture and limits

The free Railway service runs a small, non-root Node server from deploy/aiops-railway with public assets only. It serves an explicit file list, a readiness endpoint, security headers and a same-origin offline cache. The Live link opens the existing Firebase entry point. This service shares a project and usage allowance. It can sleep or exhaust that allowance. It has no writer role, private credentials or login form. Older public links remain available. Read [the recovery design](MULTICLOUD.md) for the separate database work.

Build with `npm --prefix aiops-frontend run build:continuity`. Copy the resulting continuity/dist to public beside deploy/railway/server.mjs and Dockerfile. Verify that release with `node scripts/check_multicloud.mjs --railway --assets-only`. For older hosts use AIOPS_BUNDLE_URL pointing to the original build directory as a file URL with a trailing slash. The signed-in build uses `npm --prefix aiops-frontend run build`. The release branch keeps the two builds separate. No schema migration is required for the drill.

The import limit is 150 KB and 300 normalized events. Only import sanitized service names and labels. Span attributes are discarded except for the service name. Durations preserve milliseconds and the replay clock bins starts by second. Imported traces do not infer service dependencies. Existing cases capture graph data when the view opens. Durable historical topology, third-party review and cross-provider production writes remain open.
## Extra drills

Open **Response** on the Railway checkout sample. Advance five minutes to test escalation, acknowledge the fallback page, transfer a command role and retry a failed ticket delivery. Assign a follow-up and verify a later War room run to close it. Sample on-call assignments use UTC hours and display each responder's time zone. Quota, key rotation and delivery controls operate on training data only.

Open **Compare current map** to inspect a routing change without rewriting the original. Under **Quality**, delay A14 by ten seconds, then inspect arrival order and restore the event clock. See the [latest test report](STUDIO-STATUS.md) for load, image inventory, detector false alarms and outstanding work.
