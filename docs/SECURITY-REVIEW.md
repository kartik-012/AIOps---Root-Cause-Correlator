# Security assessment brief

The deployment uses synthetic incidents. This evidence covers defensive configuration and functional checks. There is no independent penetration-test report or compliance certification.

## Evidence

| Area | Observed result |
| --- | --- |
| Browser security headers | [Hosted and local results](http-review.json) show all six Render hostnames passed 12 of 12 HTTP Observatory tests after remediation. The three app roots initially scored B+. Explicit deny-by-default policies on JSON and denial responses raised all three to A+ while maintaining 401 or 403 responses. |
| Application image | [Trivy report](image-review.json) on the locally built release. No findings for recognized packages or secrets. Remote image identity, native executables, model weights and the issuer image are outside that scan. |
| JavaScript dependencies | npm audit found no known advisories for the frontend and identity service. |
| Account permissions | Live viewer blocked from administrative writer status. Admin received status. Logout removed incident access. All three clients authenticated the viewer through both issuers with MFA. The alternate mapping is limited to the pre-enrolled viewer. |
| Database permissions | The secondary app role lacks audit deletion and SSO binding insertion. The original mirror role was fenced after promotion in the one-way drill. The new rejoin and mirror logins can replace application rows for repair and must be protected as privileged identities. |
| Reliability | [Writer drill](WRITER.md) includes interrupted commit and stale writer tests. |

## What the live checks establish

The hosted HTTP assessments were run against [entry](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-entry.onrender.com), [Singapore](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-investigation.onrender.com), [Oregon](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-operations-west.onrender.com), [archive](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-recovery-room.onrender.com), [primary identity](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-review-identity.onrender.com) and [alternate identity](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-review-west.onrender.com). The hosted scanner assessed HTTP configuration. It did not receive credentials. The additional local checks covered the sign-in pages, issuer metadata and protected roots.

The signed-in tests used synthetic records and dedicated reviewer accounts. They verified MFA, SSO session reuse across three exact callback origins, denied administrator access, incident reads, the logout destination and denial after logout. The original issuer test also verified four copilot questions on all three services. Unavailability was simulated at the routing client. No live instance was deliberately shut down. No source code or penetration assessment by an independent human has been performed.

## Independent entry and public exercise scope

The preferred [Firebase entry](https://aiops-recovery-012-e5e1a3.web.app/) serves X-Frame-Options DENY, X-Content-Type-Options nosniff and a CSP frame-ancestors policy that forbids embedding. Both the [hosted Mozilla HTTP Observatory](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-recovery-012-e5e1a3.web.app) and local Observatory returned **A+, 135 points, 12 of 12**. All 30 public files plus the root returned the headers and matched the expected build. The [hosting configuration](../aiops-frontend/continuity/firebase.json) is versioned. A billing check on the dedicated project returned false after deployment.

The [legacy GitHub backup](https://kartik-012.github.io/AIOps---Root-Cause-Correlator/) received **B, 75 points, 10 of 12** in the local Mozilla HTTP Observatory check of this exact project path. Its response lacked X-Content-Type-Options and X-Frame-Options. The static HTML sets a content policy and suppresses referrers. The React application renders only in a top-level window. These measures leave the two response-header findings open. Before adding sensitive functionality, move this page behind a service that can enforce frame-ancestors and nosniff in HTTP responses.

The entry may read a single public readiness boolean at the three application hosts. Cross-origin readiness requests omit credentials, and the server strips the credentials permission from external readiness responses. A first live check found that middleware had included this header. The corrected release passed all three live checks. Browser origin permission covers each allowed origin, including the entire GitHub user origin, so only the public readiness endpoint is shared with it. No application session, data export or authorization callback is hosted on Pages.

The automated browser cache test covers only the explicit list of bundled files and verifies that other caches survive activation. The live comparison matched all 30 public assets. There was no induced live provider shutdown. Initial checks while services woke up included HTTP 502 and 503. The published HTTP grades reflect the successful warm checks. See [recovery scope and reproduction](MULTICLOUD.md).

## Hosted drill review on 1 January 2027

Mozilla's hosted service reported A+ and 12 passing tests on each of the seven hosts after warm-up. The [saved results](http-review.json) distinguish these from the earlier local path checks. The legacy Pages backup remains outside the seven.

The isolated Supabase project was created with the Data API off. Before the drill, 22 public tables and the authority table had row security enabled. A test statement hit the inactive writer guard. The SQL check counted 21 enabled writer triggers, 23 internal policies and zero table grants for anon, authenticated and service_role. After the drill the [Supabase Security Advisor](https://supabase.com/docs/guides/observability/advisors) reported zero errors, warnings or suggestions. This examines database configuration within its supported rules.

The client negotiated TLS 1.3 on all five connections and required channel binding. [Supabase SSL enforcement](https://supabase.com/docs/guides/platform/ssl-enforcement) was enabled after the first exercise. A direct TLS 1.3 connection verified the project certificate. The server refused a non-TLS connection without a password. Both temporary logins were disabled, both passwords removed and zero remaining sessions verified. The final run left twelve synthetic audit entries in each isolated test database, with no workspace users or incidents. No live user data was transferred. See [the hosted drill](MULTICLOUD.md#three-provider-database-drill-on-1-january-2027) for the limits of this exercise.

The [new build evidence](cloud-drill.json) covers the image with the optional Firestore witness. Trivy found zero known advisories in recognized packages and zero matching secrets using its 31 December 2026 advisory database. The scan ID matched the exported image configuration. The frontend and identity npm audits returned zero advisories. The backend suite passed 282 tests with two warnings. Supabase Security Advisor again reported zero errors, warnings and suggestions after the test roles were disabled. An unauthenticated read of the witness was refused with HTTP 403. These checks do not establish independent human review or cover all security controls.

## Items for independent review

The assessor should be independent of the implementation team. Confirm the scope and cloud provider rules in writing before any engagement. Give the assessor a separate environment with synthetic records, accounts for each role and redacted configuration. Keep real credentials, monitoring tokens and production databases out of the assessment package.

Review the session lifecycle, role separation, audit integrity, service identities, database recovery procedure, change management, CI dependency controls and model data boundaries. Pay particular attention to the repair logins, which can read sensitive account tables and replace stored records. Confirm the intended security boundary for administrative database access. The routing guard is a consistency control for cooperating application processes. It does not replace independent database administration, network isolation or backups.

Record affected versions, scope exclusions, evidence, impact, severity, owner, remediation date and retest status. Do not describe an Observatory grade, dependency audit or test count as an independent penetration test.
