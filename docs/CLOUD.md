# Cloud deployment and recovery evidence

[Open the investigation console](https://aiops-investigation.onrender.com/demo#investigate) · [Deployment commit](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/commit/d219ce7a29f801186a00500218ad5290aff22a94)

## Live configuration

Render reported a live Free Docker web service on the dedicated branch `deploy/aiops-free`. Automatic deployment is off. The original service and main branch were left in place. The separate Neon Free project uses PostgreSQL 16 with pgvector and schema revision `cc712e0e621f`. The application, identity service and database are in Singapore. The training workspace has eight services, five synthetic incidents and 14 anomaly records generated from test fixtures. No local accounts or incident records were uploaded.

Use the private viewer credentials for a demonstration. Keep admin access private, change the initial admin password in the profile and enroll an authenticator in Security. Store credentials in a password manager and remove the initial local copy after rotation. Password sign-in is active with optional MFA. The demo runs in hybrid mode. Choose **Sign in with your organization** and use the separate reviewer account with an authenticator. The workspace grants this identity viewer access only. The identity service runs on a second free Render instance. It persists sessions and replay protection in a restricted database schema. Signing out revokes the app session. Choose **End SSO session** to sign out of the issuer as well. The browser test confirmed a new login was required afterwards. A separate live issuer deployment preserved the MFA session when the user had signed out of the workspace alone.

## Interview walkthrough

1. Select a saved investigation. Ask the copilot which service was the suspected origin, then open the cited evidence. Ask the replay why 19 seconds elapsed. This measures the difference between first and last alert in the replay.
2. [MiniLM-L3-v2](https://huggingface.co/sentence-transformers/paraphrase-MiniLM-L3-v2) runs on the app CPU with ONNX Runtime. It ranks evidence by semantic similarity. The server quotes cited records and can prioritize explicit topics. The UI distinguishes model selection from rule-based lookup. **AI draft** sends the selected incident note to a separately hosted [Qwen2.5-0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) generator. This small model can misinterpret evidence. Check the quoted source before using a draft. The app validates numbers, citations and some incident-specific claims. It keeps the original answer on busy, failed or rejected generation. **Exact evidence** skips generation. **Use lookup** retains the existing deterministic lookup. Existing Qwen, OpenAI and Groq options remain available separately.
3. As an operator or admin, publish a synthetic telemetry event and compare the telemetry counter in `GET /api/v1/kafka/status`. The verified live run published record 1, handled it once and restored it into a fresh Kafka instance on redeploy. The consumer skipped the previously handled record. Both consumers were running and no record was pending. Kafka native runs in single-node KRaft mode with a loopback listener. Read the persistence limits below before using this outside a demonstration.
4. Compare viewer and administrator access. The demo [identity service](../deploy/identity/server.mjs) uses authorization code flow with PKCE, RS256 and a password plus TOTP. The workspace matches the exact issuer and subject. Repeated SSO sign-in reused the identity session. Both viewer sessions received HTTP 403 from the admin user list. Use a company-managed provider for workforce accounts.

The deployment uses synthetic incidents. Fault injection stays off on the public instance.

[Render Free](https://render.com/docs/free) sleeps after 15 idle minutes and can take about a minute to wake. Free resources share workspace quotas. Keep both accounts on their free plans with no payment method. Avoid scheduled keep-alive traffic. Use [Neon's quota page](https://neon.com/pricing) before increasing traffic. Three web services share the workspace's 750 free hours per calendar month. Running all three continuously would exhaust the allowance. Each has one instance. Plan public demonstrations accordingly.

## Persistence and inference setup

- App producers commit each event to `kafka_records` in Neon before sending it to Apache Kafka. Each journal record carries an ID in Kafka headers. The next process replays the retained window into the empty broker and consumers skip completed IDs. Raw log segments, offsets, and in-memory detection windows are transient. The scheme provides at-least-once processing across restarts. A crash between side effects and recording completion can repeat work. There is no exactly-once guarantee or multi-node failover. A 503 can mean that an event is stored for recovery, so check status before retrying.
- The journal retains up to 1,500 records or around 8 MiB of payloads. New writes prune eligible completed history older than seven days and make room when near capacity. Unfinished events block eviction. Replay of pending events occurs at startup. Configure a single embedded broker with `KAFKA_JOURNAL=true`. Existing deployments should apply the kafka_records table and grants from [runtime-grants.sql](../deploy/runtime-grants.sql) as owner before switching this on. External Kafka remains supported with both embedded and journal flags off.
- Run the [generator Dockerfile](../deploy/generation/Dockerfile) as a separate free web service with health path `/health`. Configure an independent high-entropy bearer token of at least 40 characters in LLAMA_API_KEY. Store the same value only in the app's GENERATION_KEY and set GENERATION_URL to the HTTPS service origin. Use COPILOT_PROVIDER=semantic. The model uses a checksum-pinned [GGUF quantization](https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF). The public HTTPS inference endpoint requires authentication. Never place its token in browser code.
- Follow the [identity setup](../deploy/identity/README.md) for SSO. The issuer cannot read workspace users or Kafka records. The app cannot read the issuer's grant store. This installation has one mapped SSO reviewer and independent password accounts. A company directory has not been connected.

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

222 backend and 12 frontend tests passed. The release, Keycloak, role, migration, MFA and replica checks passed in isolation. Nine Kubernetes resources passed offline validation. The new free-profile check validated setup and authentication with a 512 MiB runtime memory limit. These are functional checks, separate from the earlier single-instance load report.

The previous Debian image had 53 high-severity package findings across 16 advisories. The new runtime copies application libraries into a digest-pinned Wolfi base with Python 3.12. The earlier OS packages stay outside the runtime. The final local scan and original advisory IDs are in [the comparison report](image-review.json). The scan covers recognized OS packages, Python dependencies and secrets. It does not attest the remote image, the embedded native binary, the model or the identity host. The issuer's npm audit returned zero known findings. Review dependencies again before using real data.

The exercise in `scripts/verify_free.py` runs against disposable PostgreSQL with verified TLS. It exercised database preparation, login, three model questions, a Kafka round trip and logout under 512 MiB. The restart drill also simulated a crash after committing an event and before publishing it. The new broker received the pending event. One completed record was skipped. The two local runs peaked at 242,475,008 and 240,529,408 bytes. This is a functional check on a local machine. Free services can sleep or exhaust their quotas.

## Repeat locally

Build with `docker build -f Dockerfile.release -t aiops-interview:release .`. Run these from the project root with Docker running. Each check creates a separate temporary network.

```sh
python scripts/verify_free.py
python scripts/verify_failover.py
python scripts/check_release.py
python scripts/verify_cluster.py
```

For a separate fresh deployment, create an empty dedicated database with an ordinary SQL-created login named `aiops_app` and a separate owner. With the backend dependencies installed, run `python scripts/prepare_cloud.py` locally. It takes both direct verified TLS URLs and a new admin password through hidden prompts. It rejects nonempty public schemas. Use [the single-service blueprint](../deploy/render-free.yaml) with only the runtime URL and a fresh Fernet MFA key. The provider injects the public origin. The blueprint omits training seeding. Keep the original two-service manifest for legacy deployments. For upgrades and backups use the ENTERPRISE.md runbook in the full source archive.
