# Security assessment brief

The deployment uses synthetic incidents. This evidence covers defensive configuration and functional checks. There is no independent penetration-test report or compliance certification.

## Evidence

| Area | Observed result |
| --- | --- |
| Browser security headers | [HTTP Observatory results](http-review.json) for the entry page, both app pages and issuer discovery. All four returned A+ on the latest local CLI checks after wake-up. The independent hosted check covered the entry page only. |
| Application image | [Trivy report](image-review.json) on the locally built release. No findings for recognized packages or secrets. Remote image identity, native executables, model weights and the issuer image are outside that scan. |
| JavaScript dependencies | npm audit found no known advisories for the frontend and identity service. |
| Account permissions | Live viewer blocked from administrative writer status. Admin received status. Logout removed incident access. Both clients authenticated the mapped SSO viewer with MFA. |
| Database permissions | The secondary app role lacks audit deletion and SSO binding insertion. The separate mirror role cannot modify application tables after promotion in the isolated drill. |
| Reliability | [Writer drill](WRITER.md) includes interrupted commit and stale writer tests. |

## Items for independent review

The assessor should be independent of the implementation team. Confirm the scope and cloud provider rules in writing before any engagement. Give the assessor a separate environment with synthetic records, accounts for each role and redacted configuration. Keep real credentials, monitoring tokens and production databases out of the assessment package.

Review the session lifecycle, role separation, audit integrity, service identities, database recovery procedure, change management, CI dependency controls and model data boundaries. Pay particular attention to the mirror login, which can read sensitive account tables and change the unpromoted copy. Confirm the intended security boundary for administrative database access. The routing guard is a consistency control for cooperating application processes. It does not replace independent database administration, network isolation or backups.

Record affected versions, scope exclusions, evidence, impact, severity, owner, remediation date and retest status. Do not describe an Observatory grade, dependency audit or test count as an independent penetration test.
