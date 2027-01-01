# Security assessment brief

The deployment uses synthetic incidents. This evidence covers defensive configuration and functional checks. There is no independent penetration-test report or compliance certification.

## Evidence

| Area | Observed result |
| --- | --- |
| Browser security headers | [Hosted and local results](http-review.json) show all six hostnames passed 12 of 12 HTTP Observatory tests after remediation. The three app roots initially scored B+. Explicit deny-by-default policies on JSON and denial responses raised all three to A+ while maintaining 401 or 403 responses. |
| Application image | [Trivy report](image-review.json) on the locally built release. No findings for recognized packages or secrets. Remote image identity, native executables, model weights and the issuer image are outside that scan. |
| JavaScript dependencies | npm audit found no known advisories for the frontend and identity service. |
| Account permissions | Live viewer blocked from administrative writer status. Admin received status. Logout removed incident access. All three clients authenticated the viewer through both issuers with MFA. The alternate mapping is limited to the pre-enrolled viewer. |
| Database permissions | The secondary app role lacks audit deletion and SSO binding insertion. The original mirror role was fenced after promotion in the one-way drill. The new rejoin and mirror logins can replace application rows for repair and must be protected as privileged identities. |
| Reliability | [Writer drill](WRITER.md) includes interrupted commit and stale writer tests. |

## What the live checks establish

The hosted HTTP assessments were run against [entry](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-entry.onrender.com), [Singapore](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-investigation.onrender.com), [Oregon](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-operations-west.onrender.com), [archive](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-recovery-room.onrender.com), [primary identity](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-review-identity.onrender.com) and [alternate identity](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-review-west.onrender.com). The hosted scanner assessed HTTP configuration. It did not receive credentials. The additional local checks covered the sign-in pages, issuer metadata and protected roots.

The signed-in tests used synthetic records and dedicated reviewer accounts. They verified MFA, SSO session reuse across three exact callback origins, denied administrator access, incident reads, the logout destination and denial after logout. The original issuer test also verified four copilot questions on all three services. Unavailability was simulated at the routing client. No live instance was deliberately shut down. No source code or penetration assessment by an independent human has been performed.

## Items for independent review

The assessor should be independent of the implementation team. Confirm the scope and cloud provider rules in writing before any engagement. Give the assessor a separate environment with synthetic records, accounts for each role and redacted configuration. Keep real credentials, monitoring tokens and production databases out of the assessment package.

Review the session lifecycle, role separation, audit integrity, service identities, database recovery procedure, change management, CI dependency controls and model data boundaries. Pay particular attention to the repair logins, which can read sensitive account tables and replace stored records. Confirm the intended security boundary for administrative database access. The routing guard is a consistency control for cooperating application processes. It does not replace independent database administration, network isolation or backups.

Record affected versions, scope exclusions, evidence, impact, severity, owner, remediation date and retest status. Do not describe an Observatory grade, dependency audit or test count as an independent penetration test.
