# AIOps recovery across hosting providers

[Start here](https://aiops-recovery-012-e5e1a3.web.app/) · [Open eight sample incidents immediately](https://aiops-recovery-012-e5e1a3.web.app/#investigate) · [Guided replay](https://aiops-recovery-012-e5e1a3.web.app/#preview) · [Original Render entry](https://aiops-entry.onrender.com/)

## What stays available

| Condition | Result |
| --- | --- |
| Normal | The Firebase entry checks Singapore and takes the browser to the live sign-in page. |
| Singapore application unavailable | The independent entry checks Oregon directly while retrying Singapore. Either application can use the current writer. |
| Neither application confirms readiness | The entry checks the read-only Oregon archive. Viewer SSO and a valid snapshot are required there. |
| No live service confirms readiness | The browser opens the eight synthetic cases. Timeline replay, evidence questions, tab-local notes and handoff export work from the static bundle. |
| Firebase unavailable | Open the [GitHub backup](https://kartik-012.github.io/AIOps---Root-Cause-Correlator/) or the Render entry. |
| GitHub unavailable | Use the Render entry or a direct [Singapore](https://aiops-investigation.onrender.com/demo#investigate) or [Oregon](https://aiops-operations-west.onrender.com/demo#investigate) link. |
| All providers unreachable | A previously installed browser cache may serve the exercises. The ZIP contains a separate local copy for a reliable offline presentation. |

Bookmark the Firebase and Render entries. A failed host cannot redirect a first visit if it never serves the page. An already loaded online application can transfer after two consecutive availability failures. The Firebase entry checks availability without sending a session, following redirects or carrying a return address. The Render entry also offers a direct link to samples. No entry checks that a specific user can sign in. Choose **Try live** to reconnect from an exercise. Active work in an exercise stays in the current tab until you choose to leave.

The public recovery page is for synthetic exercises only. Its evidence answers come from the selected record. It cannot sign in, retrieve live records, generate new model answers or send changes to the real services. Never enter sensitive information. Save a handoff before closing the tab. Keep downloaded files private.

## How to present it offline

Extract the ZIP. From the extracted project directory run the following command with Python 3.

```sh
python -m http.server 8099 --bind 127.0.0.1 --directory aiops-frontend/continuity/dist
```

Open [local exercises](http://127.0.0.1:8099/#investigate). Select **Ask copilot** and **Which service triggered first?**. In CASE-001 the Payment Service connection pool alert preceded Order Service and API Gateway alerts by 10 and 20 seconds. Open **Team** to record a practice note and **Handoff** to export it. Stop the local server with Ctrl+C. For the full local database and model follow docs/PRODUCTION.md in the downloadable ZIP.

## Release checks

The deployed application source is [aaed895](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/commit/aaed895006c1197f9c6ab63c3245b5e7f6c18b4c). The static branch contains [31 files](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/tree/deploy/aiops-pages) including the empty .nojekyll marker. Publish only the contents of the dedicated continuity build. Never publish the repository root, user records or environment files as Pages assets.

```sh
npm --prefix aiops-frontend ci
npm --prefix aiops-frontend run build:continuity
node --test aiops-frontend/continuity/check.mjs
node scripts/check_multicloud.mjs
node scripts/check_multicloud.mjs --github
node scripts/check_routing.mjs
```

The local tests check route selection, cancellation, credentials, all eight exports and the production cache allowlist. The live check compares 30 published files by SHA-256, verifies public readiness and anonymous denials, then simulates loss in the client by masking successive results. Use --assets-only for the static comparison. These checks leave cloud services running. A browser check verified the live sign-in destination and the sample alert answer. Free instances returned some 502 and 503 responses before warming up. A fast failure can lead to samples while live services are still starting.

Earlier live verification used both identity services with MFA and the pre-enrolled viewer on Singapore, Oregon and the archive. All six sign-ins reached five incidents, denied administrative access and denied incident reads after logout. Both writable services also passed password and administrator checks. Both reported five Kafka records handled and zero pending. A fresh read-only comparison through Neon matched row counts and content fingerprints for all 21 application tables. This was a point-in-time check.

Disposable PostgreSQL tests covered physical promotion, writer loss, a post-promotion write, rejection of a stale writer, quorum loss and automatic failback. See [database controls](WRITER.md) and [security evidence](SECURITY-REVIEW.md). The promotion drill in Docker took 2.047 seconds from stop to readiness in one run. That measurement applies only to the test fixture.

## Three-provider database drill on 1 January 2027

[Recorded results](cloud-drill.json) · [Witness implementation](../backend/app/services/firestore_witness.py) · [Regression tests](../backend/tests/test_firestore_witness.py)

The later drill replaced the local witness with a persistent [Cloud Firestore](https://firebase.google.com/docs/firestore/quotas) document in the dedicated recovery project. Firestore reported free tier and the project reported billing disabled. The document holds an epoch and generation only. SQL records stayed in the isolated Neon and Supabase databases. A new client process read the same version after the drill ended. Anonymous access to the document returned HTTP 403.

| Final run | Observation | Seconds to commit |
| --- | --- | ---: |
| Baseline | Neon accepted the write | 4.66 |
| Neon connections withheld by the client | Supabase accepted the write | 3.41 |
| Neon and the witness withheld | Router refused the write | — |
| A fresh router with the witness accessible | Supabase accepted another write | 3.25 |
| Both databases accessible again | Neon was repaired and accepted the final write | 5.95 |

Each time includes connection setup for one client transaction. No provider was taken offline. The final pass added four synthetic audit rows for a cumulative 12 across three passes. The 21 tables matched, the three participants agreed at epoch 19 and both test logins were disabled with their passwords cleared. The witness remains stored. The test client has exited. The running web application continues using the earlier PostgreSQL witness.

### Optional Firestore profile

Keep the four direct PostgreSQL URLs with the existing role names and verified TLS. Set WITNESS_URL to `firestore://PROJECT_ID/GROUP` using a dedicated lowercase project identifier and unique group name. A credential broker must atomically refresh the short-lived Google OAuth token at WITNESS_TOKEN_FILE. Use workload credentials restricted to the necessary document operations. Keep operator tokens out of the release. No persistent production identity was issued for this exercise.

For a new isolated group, quiesce both writers and verify their full contents, roles and version stamps. Initialize the document once with FirestoreWitness.create using that identical positive epoch and generation, then run scripts/check_writer_sites.py with all three failure domains. Creation requires absence of the document. The runtime never creates a missing witness. Preserve the current PostgreSQL configuration on already running groups. Never switch a single participant to a different witness.

The router reads a revision and [conditions its write on that revision](https://firebase.google.com/docs/firestore/reference/rest/v1/Precondition). A conflict aborts the SQL work. The Firestore profile also checks the witness on reads. If a commit stops after metadata advances but before either database commits, the witness can be ahead. The router blocks transactions until the history is reconciled. Treat that case as an incident. Do not reset the version, retry the action blindly or discard the old database. Firestore errors, quota exhaustion and expired credentials can also block service. This mode requires further testing before production cutover.

### Current deployment constraints

The existing free Railway project now also hosts [Incident Studio](https://aiops-recovery-production.up.railway.app/) as a separate service. The original application remains unchanged. Studio runs only public exercises, with idle sleep and a readiness check. It shares the project's free allowance and may become unavailable if that allowance runs out. No production secrets, database roles or identity service were installed there. See the [release review](STUDIO-STATUS.md) for verification and exclusions.

[Render documents its IPv4 constraint](https://render.com/articles/how-to-connect-a-render-service-to-supabase-postgres). The free Supabase session pooler negotiated TLS with the project CA, but the client rejected the connection when channel binding was required. Keep that requirement. Each production app needs verified connectivity to both direct database endpoints. [Railway outbound IPv6](https://docs.railway.com/networking/outbound-networking) is a separate opt-in. An independent app, independent identity host, working direct connections, automatic credential renewal and a coordinated migration are still outstanding.

## Earlier hosted database drill on 1 January 2027

A client on the operator's computer ran the application's Failback router against an isolated Neon database in Singapore and an isolated Supabase Free database in Mumbai. The third vote came from a temporary PostgreSQL container listening on loopback. Only synthetic audit entries were written. To simulate an outage the client withheld connections to selected participants. The production sites stayed online.

| Step | Observed result | Seconds to commit |
| --- | --- | ---: |
| All participants reachable | Neon accepted the baseline record | 6.33 |
| Preferred site unavailable | Supabase accepted the next record | 3.81 |
| Preferred site and witness unavailable | The router refused the write | — |
| New client with witness restored | Supabase accepted a third record | 3.81 |
| Preferred site restored | The router repaired Neon and wrote a fourth record there | 6.25 |

The times include connection setup in a single run. They exclude cloud failure detection and application startup. All three participants agreed at epoch 7. The test compared every row across 21 tables and matched four audit records with no users or incidents. Both Supabase application passwords were cleared and their logins disabled. The local witness was removed. After this pass the two sites retained the synthetic drill records and must stay separate from the production voting group.

This tests the database router using real managed databases. Live web requests still go to Render and the original Neon group. An outage of Render or Neon can interrupt writes. No independent application, independent issuer or permanent third voting site was switched into service.

## Repeating the test safely in Docker

Use Python with the backend dependencies installed. The following exercises require no cloud credentials. The second profile uses the same standby schema, API roles and row security policies as the hosted test.

```sh
docker build -t aiops-interview:release -f Dockerfile.release .
python scripts/test_writer_sites.py
python scripts/verify_supabase.py
python scripts/verify_provider_loss.py --supabase
```

The [schema generator](../scripts/prepare_supabase.py) prints a password-free SQL transaction for a dedicated empty Supabase project. It refuses an occupied target, installs the application schema and creates two disabled logins. The [empty standby check](../deploy/check-empty-standby.sql) uses a zero-row statement to confirm the inactive guard. Use it only before bootstrap. A second installation and use of the empty check after initialization are expected to fail.

For a future isolated installation, turn off the Data API at creation. Verify [direct PostgreSQL connectivity](https://supabase.com/docs/guides/database/connecting-to-postgres) from each server before enabling roles. This project resolved to IPv6 only. The operator's computer established TLS 1.3 using the project CA from Database Settings. Local Docker had no IPv6 route to the hosted endpoint. Use sslmode=verify-full, channel_binding=require and a mounted sslrootcert for each applicable URL. The client must verify the hostname. [Neon terminates TLS at its proxy](https://neon.com/docs/connect/connect-securely). The deployment check inspects client encryption on all five connections and requires a server-side TLS indication for non-Neon servers. For a hosting change, verify the provider network separately.

## Writable recovery drill

Build the release image before either provider-loss test. Run from the project root with Docker in Linux container mode.

```sh
docker build -t aiops-interview:release -f Dockerfile.release .
python scripts/verify_provider_loss.py
```

The drill creates an internal Docker network with two application servers, two pgvector servers and a PostgreSQL witness. It creates synthetic credentials, uses verified TLS with channel binding and publishes no ports. The release serves HTTP on each container's loopback interface. The drill signs in and verifies service writes, access denial and logout. It stops the first application and database, confirms the alternate accepts a new service, then stops the witness to confirm readiness fails. After restoring the witness it adds another service. It then restores the original pair and verifies a fourth registration, the return of primary authority and all four rows at both sites. This isolated test excludes live identity providers, Kafka and the AI model.

The [read-only deployment check](../scripts/check_writer_sites.py) verifies writer settings, TLS, expected schemas and matching generation and epoch before and after recovery. It expects the application’s five protected writer URLs and PRIMARY_DOMAIN, SECONDARY_DOMAIN and WITNESS_DOMAIN identifying three different failure domains. The script rejects duplicate declarations and repeated known managed database suffixes. The declarations require separate infrastructure verification. It does not migrate, repair or promote data. The current all-Neon deployment does not pass the independence requirement.

## What a provider outage can still interrupt

[Firebase Hosting](https://firebase.google.com/docs/hosting/full-config) and [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) serve static files. Both live applications, both issuers, the archive server and the model host share Render. Neon still supplies both writable data locations and the witness. [Free Render resources](https://render.com/docs/free) share quotas and can sleep. The independent route and sample workspace provide partial continuity. They cannot maintain live writes through a provider-wide failure.

Full writable continuity needs a separately hosted application and issuer, independent PostgreSQL storage, a quorum that survives either provider going offline and a tested restore path. Before routing users there, validate identity callbacks, isolation of signing secrets, data agreement, rejection of the old writer, post-failover writes and safe return to the preferred region. The separate cloud databases below contain drill data only. No paid service was enabled.

## Staging an independent server

The [Railway build configuration](../deploy/railway.json) selects the existing release image and checks /ready. On 1 January 2027 Railway confirmed a Free workspace, then repeatedly declined new projects because deploys on free and trial plans were temporarily paused. No application was deployed there. When deployment resumes, use the repository root with /deploy/railway.json as the [configuration path](https://docs.railway.com/reference/config-as-code), target port 8001 and PORT=8001. Verify outbound PostgreSQL access, persistent storage terms and actual [free-plan limits](https://docs.railway.com/pricing/free-plan) first. A temporary trial cannot establish sustained availability.

Use a fresh staging data set with direct PostgreSQL connections, pgvector on both data servers, channel binding, full TLS verification and a separate metadata witness. Use the five roles and connection variables documented in [the writer guide](WRITER.md). Assign the new server its own HTTPS PUBLIC_ORIGIN and protected secrets. Register exact callback URLs at both issuers before testing hybrid login. Check the independent host's /ready response, authentication, Kafka journal, failback and the read-only consistency check before allowing automatic navigation. Only add the verified address to the fixed site list and content policy after those checks pass.

Do not split the running deployment across two sets of voters. A real cutover requires a verified backup and a coordinated write pause across every application and ingestion process. Compare every application table before and after switching. Keep the prior data set fenced until a rollback decision is made. A later rollback must include writes made on the new authority.
