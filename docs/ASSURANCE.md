# Incident Studio release evidence

[Public exercise](https://aiops-recovery-production.up.railway.app/) · [Signed-in console](https://aiops-investigation.onrender.com/) · [60-item review](STUDIO-STATUS.md) · [Original acceptance criteria](ROADMAP.md)

## Release decision

Use synthetic data for interviews. **Hold enterprise approval.** Four targets remain open and 30 are partial. The corrected image exceeded the 1.5 s p95 objective in both local 128-client runs. Independent security assessment, end-to-end tenant isolation, an independent writable host and off-site recovery are still outstanding. No paid services were provisioned.

## What was deployed

| Host | Version | Observed checks |
| --- | --- | --- |
| [Railway training](https://aiops-recovery-production.up.railway.app/) | e949ea9, bundle 9cd61226ff2404c7 | 30 matching assets, HTTPS, readiness, browser exercise, header checks |
| [Render west](https://aiops-operations-west.onrender.com/) | 3d1b00a | Ready, MFA, viewer role, stored investigation, queue metadata, citations, refusals, logout |
| [Render main](https://aiops-investigation.onrender.com/) | 3d1b00a | Ready, shared sign-in from west, same viewer checks and queue metadata |
| [Render recovery](https://aiops-recovery-room.onrender.com/) | 3d1b00a | Ready, recovery mode, separate issuer MFA, viewer checks and Copilot |

The first west test used the wrong authenticator when the backup issuer responded. Sign-in succeeded with that issuer's enrolled authenticator. During the final check the recovery host used another issuer. The session from west did not transfer, so recovery was verified by signing in again. Each host denied anonymous incident reads and denied viewer access to user management. No production incident was edited or cloud database deliberately disconnected. Simulations never send tickets or change infrastructure.

The Railway project serves only the public experience. Credentials and authenticated data remain outside that service. Free services can sleep, have usage limits and share provider dependencies. Availability and future pricing are not guaranteed.

## Case history and review

* A multi-user correlation records the dependency edges for its service IDs. Older cases can record today's map explicitly. A later capture cannot reconstruct earlier topology.
* A responder can pin up to five decisions and propose a correction with an anomaly ID belonging to the incident. The author cannot accept their own correction. The history records reviewer and outcome. No automatic model training occurs.
* The same actor can safely retry the same case update with the same operation UUID for seven days. An altered request under that ID is rejected. A browser reload can lose an unsent draft and its operation ID.
* A stale note can be combined with more recent history into a new entry. The view returns the latest 50 events. Pins and the most recent correction have separate state. Polling runs while the shared War room is visible.
* The Quality panel reports observation freshness and Kafka pressure, unpublished records, pending consumers, duplicates and dead letters. A disposable PostgreSQL test replaced the broker with a recording fixture. It verified previously handled records were skipped on replay. Business effects and broker acknowledgement are separate operations.

## Copilot

[Initial evaluation](assurance-evaluation.json) · [Retest](assurance-retest.json)

Two new synthetic incidents supplied 20 labeled questions. Labels represented the expected first citation or refusal. The original encoder path scored **19/20**, including **8/9** refusals. It incorrectly selected recovery advice for a geographic impact question. The new guard recognizes location questions as unsupported by the current fact schema and suggests checking regional errors and request counts. The retest scored **20/20**, including **9/9** refusals. The forced encoder outage path scored **20/20** in both runs. The fixture hashes match. Once used for tuning these cases became regression tests. The older sets also passed 42/42 and 18/18.

Live reviewer checks requested source selection with generative rewriting disabled. The first alert cited source 2. Refund and region questions returned no citations. The regional refusal supplied a next check. These tests measure source selection on limited cases. They do not establish general accuracy or verify every generated claim. Claim details use the incident start for context. A text match alone cannot prove a claim answers the user's question.

## Latency

Each local run used one release worker, PostgreSQL over TLS, 10,000 cases, 30,000 anomalies, 100 services and 128 viewer sessions. After 100 warm-ups each run made 12,000 reads across four concurrency levels. The 128-client stage used 4,000 reads, 800 per endpoint. All four new runs completed without HTTP or response validation errors. The values below are milliseconds at 128 clients.

| Run | p95 | p99 |
| --- | ---: | ---: |
| [Previous Studio](studio-load.json) | 1,683.50 | 3,215.79 |
| [653c23f first](assurance-load.json) | 1,234.37 | 2,193.45 |
| [653c23f repeated](assurance-routes.json) | 1,387.06 | 2,840.34 |
| [3d1b00a first](assurance-final.json) | 2,515.07 | 4,421.98 |
| [3d1b00a repeated](assurance-repeat.json) | 1,523.45 | 2,370.72 |

The comparison tool flagged both final runs for review. [First decision](assurance-gate-first.json) · [Second decision](assurance-gate-repeat.json). The checks run outside the deployment controller. No live rollback was performed. A delayed read affected multiple endpoint families. Copilot inference is outside this workload. Differences between runs cannot be attributed to the regional guard.

[Sequential SQL profiling](assurance-sql.json) covered 100 saved investigations. The resolved-history vector query was the most expensive group at 2.788 ms p95. The fixture has no resolved rows. Probe again using a mix of resolved and active records. Measure request queue time, connection checkout and serialization under concurrency before choosing indexes or increasing connections.

## Recovery

[Three physical replication drills](recovery-objectives.json) used a disposable TLS primary and warm synchronous standby. Each loaded 36 MiB of logical payload and submitted 160 inserts including 32 retries. The drill removed the old primary before promotion and confirmed a new write after 1.914, 2.011 and 1.555 seconds. Each run reconciled all 128 distinct acknowledged writes, an update and a deletion, with no duplicates. Traffic paused before primary removal. These numbers exclude cold starts, application routing and live cloud networks. The application-level mirror still has its 32 MiB snapshot limit.

The separate application writer drill used two databases and a PostgreSQL witness. Both repair accounts denied ordinary writes after initial reconciliation. Epoch zero still allows legacy mirror bootstrap. The drill interrupted the final commit of a case note after the peer had accepted it. Retrying on the promoted reserve and again after failback yielded version one, one activity entry and one audit entry on both copies. This result is specific to the tested path.

The encrypted archive fixture restored 17 table fingerprints, one incident, a decision, a suspended user with a synthetic MFA marker, an audit record, a synthetic Kafka record, the vector index and two case records in 6.904 seconds. Sessions, sign-in flows and temporary approvals were excluded. The pseudonymous audit export detected modification and truncation and remained verifiable after the disposable source was cleared. Keep the last digest outside the archive and use a dedicated random pseudonym key. Use a single exporter. Off-site scheduling, separate administrative custody, retention compliance and restoration of external broker offsets are unverified.

## Checks and reproduction

The backend suite passed 305 tests with two warnings. The React tests passed 27 checks and continuity passed five. A component fixture covered conflicting edits, pinning, correction review and viewer controls. Browser checks exercised the synthetic workflow, seven panels at widths of 320 and 375 pixels, saved search removal, budget switching and the legacy routes.

The [local image inventory](assurance-inventory.json) lists the source commit, image ID, scanner version and 139 recognized packages. The offline scan recorded zero vulnerability or secret findings using the advisory database dated 31 December 2026. This covers the scanned local image only. [Independent review brief](SECURITY-REVIEW.md).

Run from the project root with Docker and the backend Python environment. The recovery and load exercises create disposable databases. Keep scripts/recovery.py and scripts/audit_archive.py separate from those drills because they use the local interview database directly.

```powershell
docker build -f Dockerfile.release -t aiops-interview:release .
python scripts/check_release.py
python scripts/verify_writer.py --failback
python scripts/verify_archive.py
python scripts/recovery_objectives.py
python scripts/profile_investigation.py
python scripts/scale_test.py
python scripts/test_release_gate.py
python scripts/release_gate.py docs/studio-load.json docs/scale-results.json
Get-Content -Raw scripts/evaluate_holdout.py | docker run --rm -i --network none aiops-interview:release python -
```

The benchmark and profile commands regenerate their named reports. Run from an extracted copy to preserve the supplied evidence. A hold returns a nonzero exit code. The gate checks workload shape, successful responses, monotonic percentiles, a 25% relative regression limit and a 1,500 ms p95 ceiling at 128 clients. These are local review thresholds.
