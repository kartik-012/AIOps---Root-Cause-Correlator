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

## Writable recovery drill

Run from the project root with Docker in Linux container mode.

```sh
docker build -t aiops-interview:release -f Dockerfile.release .
python scripts/verify_provider_loss.py
```

The drill creates an internal Docker network with two application servers, two pgvector servers and a PostgreSQL witness. It creates synthetic credentials, uses verified TLS with channel binding and publishes no ports. The release serves HTTP on each container's loopback interface. The drill signs in and verifies service writes, access denial and logout. It stops the first application and database, confirms the alternate accepts a new service, then stops the witness to confirm readiness fails. After restoring the witness it adds another service. It then restores the original pair and verifies a fourth registration, the return of primary authority and all four rows at both sites. This isolated test excludes live identity providers, Kafka and the AI model.

The [read-only deployment check](../scripts/check_writer_sites.py) verifies writer settings, TLS, expected schemas and matching generation and epoch before and after recovery. It expects the application’s five protected writer URLs and PRIMARY_DOMAIN, SECONDARY_DOMAIN and WITNESS_DOMAIN identifying three different failure domains. The script rejects duplicate declarations and repeated known managed database suffixes. The declarations require separate infrastructure verification. It does not migrate, repair or promote data. The current all-Neon deployment does not pass the independence requirement.

## What a provider outage can still interrupt

[Firebase Hosting](https://firebase.google.com/docs/hosting/full-config) and [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) serve static files. Both live applications, both issuers, the archive server and the model host share Render. Neon still supplies both writable data locations and the witness. [Free Render resources](https://render.com/docs/free) share quotas and can sleep. The independent route and sample workspace provide partial continuity. They cannot maintain live writes through a provider-wide failure.

Full writable continuity needs a separately hosted application and issuer, independent PostgreSQL storage, a quorum that survives either provider going offline and a tested restore path. Before routing users there, validate identity callbacks, isolation of signing secrets, data agreement, rejection of the old writer, post-failover writes and safe return to the preferred region. No second writable provider or billing account was provisioned.

## Staging an independent server

The [Railway build configuration](../deploy/railway.json) selects the existing release image and checks /ready. It is unprovisioned. When a verified no-payment workspace is available, use the repository root with /deploy/railway.json as the [configuration path](https://docs.railway.com/reference/config-as-code), target port 8001 and PORT=8001. Verify outbound PostgreSQL access, persistent storage terms and actual [free-plan limits](https://docs.railway.com/pricing/free-plan) first. A temporary trial cannot establish sustained availability.

Use a fresh staging data set with direct PostgreSQL connections, pgvector on both data servers, channel binding, full TLS verification and a separate metadata witness. Use the five roles and connection variables documented in [the writer guide](WRITER.md). Assign the new server its own HTTPS PUBLIC_ORIGIN and protected secrets. Register exact callback URLs at both issuers before testing hybrid login. Check the independent host's /ready response, authentication, Kafka journal, failback and the read-only consistency check before allowing automatic navigation. Only add the verified address to the fixed site list and content policy after those checks pass.

Do not split the running deployment across two sets of voters. A real cutover requires a verified backup and a coordinated write pause across every application and ingestion process. Compare every application table before and after switching. Keep the prior data set fenced until a rollback decision is made. A later rollback must include writes made on the new authority.
