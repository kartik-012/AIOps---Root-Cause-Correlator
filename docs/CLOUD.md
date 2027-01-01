# Cloud deployment and recovery evidence

[Independent entry](https://aiops-recovery-012-e5e1a3.web.app/) · [Recovery guide](MULTICLOUD.md) · [Render entry](https://aiops-entry.onrender.com/) · [Open the investigation console](https://aiops-investigation.onrender.com/demo#investigate) · [Deployment commit](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/commit/aaed895006c1197f9c6ab63c3245b5e7f6c18b4c)

## Live configuration

Render reported a live Free Docker web service on the dedicated branch `deploy/aiops-free`. Automatic deployment is off. The original service and main branch were left in place. The separate Neon Free project uses PostgreSQL 16 with pgvector and schema revision `cc712e0e621f`. The primary app, SSO server and primary database are in Singapore. Oregon has a separate Neon Free project for archive reads and identity storage. The training workspace has eight services, five synthetic incidents and 14 anomaly records generated from test fixtures. No local accounts or incident records were uploaded.

Use the private viewer credentials for a demonstration. Keep admin access private, change the initial admin password in the profile and enroll an authenticator in Security. Store credentials in a password manager and remove the initial local copy after rotation. Password sign-in is active with optional MFA. The demo runs in hybrid mode. Choose **Sign in with your organization** and use the separate reviewer account with an authenticator. The workspace grants this identity viewer access only. The identity service runs on a second free Render instance. It persists sessions and replay protection in a restricted database schema. Signing out revokes the app session. Choose **End SSO session** to sign out of the issuer as well. The browser test confirmed a new login was required afterwards. A separate live issuer deployment preserved the MFA session when the user had signed out of the workspace alone.

## Automatic writable database handover

Singapore and [Oregon](https://aiops-operations-west.onrender.com/demo#investigate) both serve the full workspace. Singapore PostgreSQL and Sydney PostgreSQL hold the application data. A separate metadata table in Oregon helps arbitrate recovery when either data store is unavailable. See [the operator guide](WRITER.md) for automatic failback, ambiguity and capacity limits.

## Live verification

The [application release](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/commit/aaed895006c1197f9c6ab63c3245b5e7f6c18b4c) is active on both writable servers. The archive runs that same version. The Render entry uses aaed895 and the identity services use 6fde0b01. The writable app and primary sign-in service run in Singapore with alternate services in Oregon. The archive is a third application. All web services added here use the free plan.

A live routing check selected Singapore, Oregon and then the archive when the test client simulated individual endpoint outages. Both issuers signed the mapped viewer into all three workspaces. Both writable services accepted local viewer and administrator logins and denied database administration to the viewer. Oregon published synthetic telemetry record 5. Singapore reported five retained and handled events and zero pending. A comparison after logout found matching data in all 21 application tables. The writer also passed a Docker test for a concurrent write during connection checkout. The guard rejects stale writes after user SQL starts.

The Oregon path has higher latency because the writer and mirror are in Asia. These are functional checks with a small synthetic workload. They do not establish capacity, uninterrupted failover or a recovery-time guarantee.

## Automatic recovery

Bookmark [the entry page](https://aiops-entry.onrender.com/). It gives Singapore a chance to wake, then checks the writable Oregon service via the archive's fixed /ready/west endpoint. The entry site permits browser connections only to Singapore and the archive. The proxy sends no browser credentials or request parameters to Oregon. If both writers fail readiness checks the router can still offer the archive. A visible online tab on either writable app transfers to the independent Firebase entry after two failed checks. If no live service is ready, the browser can open the [sample workspace](https://aiops-recovery-012-e5e1a3.web.app/#investigate). Keep [direct Oregon access](https://aiops-operations-west.onrender.com/demo#investigate) available in case the router or the archive probe is offline. Each origin uses separate cookies. A site switch requires sign-in again.

The [read-only archive](https://aiops-recovery-room.onrender.com/demo#investigate) requires viewer SSO. Read the snapshot time before using the incident data. The local evidence model works independently of Qwen. Reopen the entry page to return to Singapore. Confirm the result of any outstanding change before retrying it. No writes are replayed, forwarded or promoted. Unsubmitted edits can be lost on a redirect.

Each writable app publishes an atomic PostgreSQL snapshot on startup and after successful authenticated changes. Authenticated activity also requests a refresh when the previous refresh is over five minutes old. No idle timer keeps services awake. Background consumer changes are copied on a later refresh. The snapshot includes services, dependencies, incidents, activity, deployments, anomalies, affected services and eligible SSO viewer mappings. It excludes passwords, primary sessions, MFA material, Kafka journals and administrator privileges. Recovery logins also require a separately pre-enrolled mapping. Copies over 24 hours old fail closed. After a long idle period a writable service must wake and refresh before recovery becomes available. Access revocation can lag, so revoke the mapping directly in Oregon for urgent cases.

The Singapore issuer uses a dedicated Oregon schema. The independent Oregon issuer uses a Sydney schema and its own signing key, subject and authenticator. Both issuers support the existing viewer. Choose **Backup sign-in** for the second factor enrolled under AIOps West. A discovery timeout or server error also selects this path automatically. If an issuer fails mid-login, restart sign-in. An invalid token, missing MFA or rejected login does not trigger fallback. Password access remains available on either writable site.

The same Render workspace supplies the live backend services and the original router. Firebase serves the independent entry and sample incidents. [GitHub Pages](https://kartik-012.github.io/AIOps---Root-Cause-Correlator/) remains available as a static backup. The [free quota](https://render.com/docs/free) is shared. Provider outages, quota exhaustion, network partitions, service wake times and common software failures can still cause an outage. The hosted generator remains a single service with local evidence retrieval available without it. This deployment has no availability SLA.

### Deployment and checks

1. Provision a separate empty PostgreSQL 16 database, migrate to the same Alembic revision and create three distinct ordinary login roles without inherited administrative privileges. Apply [recovery grants](../deploy/recovery-grants.sql), [identity schema](../deploy/identity/schema.sql) and [archive grants](../deploy/standby.sql) as owner. The roles are aiops_recovery, aiops_issuer and aiops_sync respectively. Enroll only approved viewers with a disabled password and matching issuer, username and subject in the public user and identity tables.
2. Point the primary ARCHIVE_URL at aiops_sync on the direct archive host with sslmode=verify-full, channel_binding=require and a trusted sslrootcert. Publish the initial snapshot before switching recovery. The publisher limits each transfer to 8 MiB and 20,000 rows per table. Check last capture time after a schema change. Failed refreshes retain the prior snapshot.
3. Set ARCHIVE_VIEW=true on the [recovery client](../deploy/identity/README.md) and use its regional aiops_recovery URL. Configure the issuer to use the archive host with the aiops_issuer password. Preserve signing keys and throttle state. Migrating stores may require signing in again.
4. Publish only deploy/router as a static site. Use the exact site origin for ROUTER_ORIGIN in all three applications. Configure X-Frame-Options DENY and the HTML content policy plus frame-ancestors 'none' on all static responses. For other domains, update the URLs in the router, frontend continuity module and routing tests.
5. Run `node --test scripts/test_router.mjs` and `node scripts/check_routing.mjs`. The second test compares the deployed and local routing logic and simulates failure in a single client, with real reads from all three live sites.

## Copilot evaluation

The [per-question results](copilot-evaluation.json) compare the first cited source with a manually specified fact number. A zero means the assistant should decline to answer. The development score rose from 31/42 to 42/42. A second set of paraphrases initially scored 14/18 and reached 18/18 after correcting four misses. Both sets now serve as regression tests. They cover a synthetic replay and one saved-incident fixture. They cannot establish general accuracy or verify generated prose.

To reproduce, run these commands from the repository root after building the release image. The model is included in the image.

```sh
docker run --rm -v "$PWD/scripts:/checks:ro" -e PYTHONPATH=/app aiops-interview:release python /checks/evaluate_copilot.py
docker run --rm -v "$PWD/scripts:/checks:ro" -e PYTHONPATH=/app aiops-interview:release python /checks/evaluate_followups.py
```

## Interview walkthrough

1. Select a saved investigation. Ask the copilot which service was the suspected origin, then open the cited evidence. Ask the replay why 19 seconds elapsed. This measures the difference between first and last alert in the replay.
2. [MiniLM-L3-v2](https://huggingface.co/sentence-transformers/paraphrase-MiniLM-L3-v2) runs on the app CPU with ONNX Runtime. It ranks evidence by semantic similarity. The server quotes cited records and can prioritize explicit topics. The UI distinguishes model selection from rule-based lookup. **AI draft** sends the selected incident note to a separately hosted [Qwen2.5-0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) generator. This small model can misinterpret evidence. Check the quoted source before using a draft. The app validates numbers, citations and some incident-specific claims. It keeps the original answer on busy, failed or rejected generation. **Exact evidence** skips generation. **Use lookup** retains the existing deterministic lookup. Existing Qwen, OpenAI and Groq options remain available separately.
3. As an operator or admin, publish a synthetic telemetry event and compare the telemetry counter in `GET /api/v1/kafka/status`. The verified live run published record 1, handled it once and restored it into a fresh Kafka instance on redeploy. The consumer skipped the previously handled record. Both consumers were running and no record was pending. Kafka native runs in single-node KRaft mode with a loopback listener. Read the persistence limits below before using this outside a demonstration.
4. Compare viewer and administrator access. The demo [identity service](../deploy/identity/server.mjs) uses authorization code flow with PKCE, RS256 and a password plus TOTP. The workspace matches the exact issuer and subject. Repeated SSO sign-in reused the identity session. Both viewer sessions received HTTP 403 from the admin user list. Use a company-managed provider for workforce accounts.

The deployment uses synthetic incidents. Fault injection stays off on the public instance.

[Render Free](https://render.com/docs/free) sleeps after 15 idle minutes and can take about a minute to wake. Free resources share workspace quotas. Keep both accounts on their free plans with no payment method. Avoid scheduled keep-alive traffic. Use [Neon's quota page](https://neon.com/pricing) before increasing traffic. Running all web services continuously would exhaust the allowance. Each has one instance. Plan public demonstrations accordingly.

## Persistence and inference setup

- App producers commit each event to `kafka_records` in Neon before sending it to Apache Kafka. Each journal record carries an ID in Kafka headers. The next process replays the retained window into the empty broker and consumers skip completed IDs. Raw log segments, offsets, and in-memory detection windows are transient. The scheme provides at-least-once processing across restarts. A crash between side effects and recording completion can repeat work. Each process has a separate loopback broker. The two brokers share the event journal and use transaction locks around duplicate consumption. They do not form a Kafka cluster. No exactly-once guarantee applies. A 503 can mean that an event is stored for recovery, so check status before retrying.
- The journal retains up to 1,500 records or around 8 MiB of payloads. New writes prune eligible completed history older than seven days and make room when near capacity. Unfinished events block eviction. Replay of pending events occurs at startup. Configure one embedded broker per application process with `KAFKA_JOURNAL=true`. Existing deployments should apply the kafka_records table and grants from [runtime-grants.sql](../deploy/runtime-grants.sql) as owner before switching this on. External Kafka remains supported with both embedded and journal flags off.
- Run the [generator Dockerfile](../deploy/generation/Dockerfile) as a separate free web service with health path `/health`. Configure an independent high-entropy bearer token of at least 40 characters in LLAMA_API_KEY. Store the same value only in the app's GENERATION_KEY and set GENERATION_URL to the HTTPS service origin. Use COPILOT_PROVIDER=semantic. The model uses a checksum-pinned [GGUF quantization](https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF). The public HTTPS inference endpoint requires authentication. Never place its token in browser code.
- Follow the [identity setup](../deploy/identity/README.md) for SSO. The issuer cannot read workspace users or Kafka records. The app cannot read the issuer's grant store. This installation has one mapped SSO reviewer and independent password accounts. A company directory has not been connected.

## Live verification on the continuity release

- Signed into the primary using the reviewer and MFA. Reused that identity in Oregon without another password prompt. Both clients returned five incidents and the selected investigation. Both denied viewer access to user administration and rejected an oversized copilot request. Recovery denied password login and Kafka publishing. After logout, incident requests were denied and both session tables had zero active workspace sessions.
- Both services selected the trace for the connection wait, the simulation for 165 requests per second and no source for the on-call identity. The primary returned Qwen drafts with citations for the replay timeline, the saved suspected cause and the checkout trace. These are functional smoke tests.
- On redeploy Kafka restored two records, skipped two previously completed events and started with no pending events. A new synthetic latency event was published and handled. The database then held three handled events.
- The latest restart restored three records and skipped all three completed records. The archive timestamp advanced from 04:22:00 to 04:27:40 UTC after authenticated traffic. A client restricted to the issuer and recovery host completed fresh MFA, five incident reads, detailed investigation, copilot checks and logout. The primary stayed available to other users.
- In an earlier separate local synchronous replication test, the application returned to writable readiness 3.125 seconds after the disposable primary stopped and 1.141 seconds after promotion was requested, with zero app restarts. These times do not measure the live archive.

## Database and access checks

- The first deployment failed readiness with the pooled address. Switching to the direct writer endpoint with verified TLS and required channel binding passed. Only the restricted SQL login was supplied to the service. Checks confirmed incident reads are allowed, audit deletion and identity inserts denied.
- Verified the rendered sign-in page, two frontend assets, HTTPS headers, anonymous denial, separate viewer and administrator logins, protected cookies, viewer restrictions, five investigation details, authenticated GraphQL and WebSocket acknowledgement, and logout. No test sessions remained.
- During a controlled Neon restart, the provider reported successful replica prewarming and promotion. All 21 sampled incident reads returned 200 with the same five IDs and session. Logout succeeded. Sampling cannot establish uninterrupted availability between requests. This was a planned operation on a single managed endpoint.
- Separately, three local PostgreSQL drills used streaming replication over verified TLS and synchronous remote apply. A disposable primary was killed and confirmed removed before promotion. A read-only replica could not pass readiness. Recovery preserved an approval and session, allowed an audited change and revoked the session at logout. No app restarts were required.

| Drill | Primary stop to readiness | Promotion request to readiness |
| --- | ---: | ---: |
| 1 | 3.844 s | 1.735 s |
| 2 | 3.875 s | 1.687 s |
| 3 | 3.578 s | 1.296 s |

For a self-managed pair set `DATABASE_STANDBY_HOST` to the second DNS hostname on the same port. Set `DATABASE_URL` to the primary with sslmode=verify-full and a trusted CA for both hosts. Allow egress to both server IPs. The driver selects a writable endpoint on new connections. Always isolate the old writer before promoting a standby, then rebuild replication. Never automatically replay a write with an unknown outcome. See [PostgreSQL failover](https://www.postgresql.org/docs/16/warm-standby-failover.html) and [synchronous replication](https://www.postgresql.org/docs/16/warm-standby.html). Promotion in the local drill is orchestrated by the test. No independent production failover controller or multizone SLA is provided.

## Security review

[Mozilla's hosted HTTP Observatory](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-entry.onrender.com) reported A+ with 12/12 checks on the entry page. The locally run Observatory CLI also checked the three /demo pages and both issuer discovery URLs. The [new recovery site](https://developer.mozilla.org/en-US/observatory/analyze?host=aiops-recovery-012-e5e1a3.web.app) received A+ with both header fixes. The older GitHub Pages backup scored B with 10/12 checks. See [the results and scope](http-review.json). The checks cover HTTP configuration. No human assessor or penetration test was engaged. See [the security assessment brief](SECURITY-REVIEW.md) for scope and limitations.

The primary uses `HARDEN_LOGIN=true`. Eight denied sign-in or MFA checks in the last five minutes pause password access for the account, including across restarts. Excessive attempts can temporarily lock out a legitimate user. Newly issued admin sessions last one hour and recovery sessions last 15 minutes. The hardened OIDC client requires issuer-hosted endpoints. The request body limit for sign-in and copilot requests is 8 KiB. The issuer uses separate confidential clients and exact callback origins.

272 backend, 14 frontend, seven router and five offline workspace tests passed. The release, Keycloak, role, migration, MFA and replica checks passed in isolation. Nine Kubernetes resources passed offline validation. The new free-profile check validated setup and authentication with a 512 MiB runtime memory limit. These are functional checks, separate from the earlier single-instance load report.

The previous Debian image had 53 high-severity package findings across 16 advisories. The new runtime copies application libraries into a digest-pinned Wolfi base with Python 3.12. The earlier OS packages stay outside the runtime. The final local scan and original advisory IDs are in [the comparison report](image-review.json). The scan covers recognized OS packages, Python dependencies and secrets. It does not attest the remote image, the embedded native binary, the model or the identity host. The issuer's npm audit returned zero known findings. Review dependencies again before using real data.

The exercise in `scripts/verify_free.py` runs against disposable PostgreSQL with verified TLS. It exercised database preparation, login, three model questions, a Kafka round trip and logout under 512 MiB. The restart drill also simulated a crash after committing an event and before publishing it. The new broker received the pending event. One completed record was skipped. The two local runs peaked at 287,051,776 and 252,620,800 bytes. This is a functional check on a local machine. Free services can sleep or exhaust their quotas.

## Repeat locally

Build with `docker build -f Dockerfile.release -t aiops-interview:release .`. Run these from the project root with Docker running. Each check creates a separate temporary network.

```sh
python scripts/verify_free.py
python scripts/verify_failover.py
python scripts/check_release.py
python scripts/verify_cluster.py
```

For a separate fresh deployment, create an empty dedicated database with an ordinary SQL-created login named `aiops_app` and a separate owner. With the backend dependencies installed, run `python scripts/prepare_cloud.py` locally. It takes both direct verified TLS URLs and a new admin password through hidden prompts. It rejects nonempty public schemas. Use [the single-service blueprint](../deploy/render-free.yaml) with only the runtime URL and a fresh Fernet MFA key. The provider injects the public origin. The blueprint omits training seeding. Keep the original two-service manifest for legacy deployments. For upgrades and backups use the ENTERPRISE.md runbook in the full source archive.
