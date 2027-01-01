# AIOps recovery across hosting providers

[Start here](https://kartik-012.github.io/AIOps---Root-Cause-Correlator/) · [Open eight sample incidents immediately](https://kartik-012.github.io/AIOps---Root-Cause-Correlator/#investigate) · [Guided replay](https://kartik-012.github.io/AIOps---Root-Cause-Correlator/#preview) · [Original Render entry](https://aiops-entry.onrender.com/)

## What stays available

| Condition | Result |
| --- | --- |
| Normal | The GitHub entry checks Singapore and takes the browser to the live sign-in page. |
| Singapore application unavailable | The independent entry checks Oregon directly while retrying Singapore. Either application can use the current writer. |
| Neither application confirms readiness | The entry checks the read-only Oregon archive. Viewer SSO and a valid snapshot are required there. |
| No live service confirms readiness | The browser opens the eight synthetic cases. Timeline replay, evidence questions, tab-local notes and handoff export work from the static bundle. |
| GitHub unavailable | Use the Render entry or a direct [Singapore](https://aiops-investigation.onrender.com/demo#investigate) or [Oregon](https://aiops-operations-west.onrender.com/demo#investigate) link. |
| All providers unreachable | A previously installed browser cache may serve the exercises. The ZIP contains a separate local copy for a reliable offline presentation. |

Bookmark both entry links. A failed host cannot redirect a first visit if it never serves the page. An already loaded online application can transfer after two consecutive availability failures. The GitHub entry checks availability without sending a session, following redirects or carrying a return address. The Render entry also offers a direct link to samples. Neither entry checks that a specific user can sign in. Choose **Try live** to reconnect from an exercise. Active work in an exercise stays in the current tab until you choose to leave.

The public recovery page is for synthetic exercises only. Its evidence answers come from the selected record. It cannot sign in, retrieve live records, generate new model answers or send changes to the real services. Never enter sensitive information. Save a handoff before closing the tab. Keep downloaded files private.

## How to present it offline

Extract the ZIP. From the extracted project directory run the following command with Python 3.

```sh
python -m http.server 8099 --bind 127.0.0.1 --directory aiops-frontend/continuity/dist
```

Open [local exercises](http://127.0.0.1:8099/#investigate). Select **Ask copilot** and **Which service triggered first?**. In CASE-001 the Payment Service connection pool alert preceded Order Service and API Gateway alerts by 10 and 20 seconds. Open **Team** to record a practice note and **Handoff** to export it. Stop the local server with Ctrl+C. For the full local database and model follow docs/PRODUCTION.md in the downloadable ZIP.

## Release checks

The deployed application source is [27cce5b](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/commit/27cce5b04a60120b8712a7192195750e41686f1c). The static branch contains [31 files](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/tree/deploy/aiops-pages) including the empty .nojekyll marker. Publish only the contents of the dedicated continuity build. Never publish the repository root, user records or environment files as Pages assets.

```sh
npm --prefix aiops-frontend ci
npm --prefix aiops-frontend run build:continuity
node --test aiops-frontend/continuity/check.mjs
node scripts/check_multicloud.mjs
node scripts/check_routing.mjs
```

The local tests check route selection, cancellation, credentials, all eight exports and the production cache allowlist. The live check compares 30 published files by SHA-256, verifies public readiness and anonymous denials, then simulates loss in the client by masking successive results. Use --assets-only for the static comparison. These checks leave cloud services running. A browser check verified the live sign-in destination and the sample alert answer. Free instances returned some 502 and 503 responses before warming up. A fast failure can lead to samples while live services are still starting.

The current live verification used both identity services with MFA and the pre-enrolled viewer on Singapore, Oregon and the archive. All six sign-ins reached five incidents, denied administrative access and denied incident reads after logout. Both writable services also passed password and administrator checks. Both reported five Kafka records handled and zero pending. All 21 application tables matched at the final comparison.

Disposable PostgreSQL tests covered physical promotion, writer loss, a post-promotion write, rejection of a stale writer, quorum loss and automatic failback. See [database controls](WRITER.md) and [security evidence](SECURITY-REVIEW.md). The promotion drill in Docker took 2.047 seconds from stop to readiness in one run. That measurement applies only to the test fixture.

## What a provider outage can still interrupt

[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) serves static files. Both live applications, both issuers, the archive server and the model host share Render. Neon still supplies both writable data locations and the witness. [Free Render resources](https://render.com/docs/free) share quotas and can sleep. The independent route and sample workspace provide partial continuity. They cannot maintain live writes through a provider-wide failure.

Full writable continuity needs a separately hosted application and issuer, independent PostgreSQL storage, a quorum that survives either provider going offline and a tested restore path. Before routing users there, validate identity callbacks, isolation of signing secrets, data agreement, rejection of the old writer, post-failover writes and safe return to the preferred region. No second writable provider or billing account was provisioned.
