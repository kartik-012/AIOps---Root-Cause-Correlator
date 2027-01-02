# Release review · Incident Studio

[Open Railway](https://aiops-recovery-production.up.railway.app/) · [Interview guide](STUDIO.md) · [Original acceptance criteria](ROADMAP.md)

**17 demonstrated · 29 partial · 14 open** across 60 targets. Demonstrated means exercised with synthetic data, local tests or an interactive example. It does not imply production certification. Partial includes existing foundations and unverified work. Open items still need implementation, external access or verification.

| # | Capability | State | Evidence and remaining work |
|---:|---|---|---|
| 1 | Independent deployment | Partial | Public Railway service and health check. Signed-in writer independence remains open. |
| 2 | Secure database connectivity | Open | Direct database connectivity still needs verification from both application networks. |
| 3 | Permanent recovery credentials | Open | Persistent workload identity and unattended rotation remain open. |
| 4 | Witness availability | Partial | Existing witness failure tests need live expiry and quota drills. |
| 5 | Interrupted commits | Open | No new interrupted-commit guarantee. |
| 6 | Production cutover | Open | Production data was not cut over. |
| 7 | Independent sign-in | Open | Independent issuer outage test outstanding. |
| 8 | Recovery objectives | Open | Sustained-write recovery measurements outstanding. |
| 9 | Off-site restoration | Open | No new off-site backup schedule. |
| 10 | Quota and sleep warnings | Partial | Idle sleep enabled. Response warns at 80% in training. Provider balances are not connected. |
| 11 | Independent assessment | Open | Requires a separate human assessor and signed scope. |
| 12 | Workspace isolation | Open | Organization-wide enforcement remains open. |
| 13 | Role permissions | Partial | Positive and negative tests added for drill roles. Complete matrix outstanding. |
| 14 | Repair account controls | Open | No new repair account controls. |
| 15 | Legacy recovery headers | Partial | New Railway sample host checks framing and MIME policies. Legacy URLs retained. |
| 16 | Secret rotation dashboard | Partial | Training dashboard models ownership, expiry, overlap and revocation. A real staging key has not been rotated. |
| 17 | Independent audit retention | Open | External immutable retention outstanding. |
| 18 | Data retention settings | Partial | Imports discard additional fields. Policy and AI redaction coverage incomplete. |
| 19 | Release inventory | Partial | [Local release inventory](studio-inventory.json) includes image ID, commit, scanner and 139 packages. No signed build provenance. |
| 20 | Passkeys and account recovery | Open | Existing MFA retained. Passkey enrollment outstanding. |
| 21 | Trace-to-cause replay | Demonstrated | T81 links to Payments, D12, alerts and exported evidence. |
| 22 | Historical service map | Partial | Compare the frozen sample graph against a changed route. Saved cases still need durable historical graph storage. |
| 23 | Release comparison | Demonstrated | Stable and canary cohorts compare p95, volume, errors and regions. |
| 24 | Competing causes | Demonstrated | Three scored hypotheses, tie handling and a reversible challenge. |
| 25 | Detection quality | Demonstrated | [Labeled detection breakdown](detection-breakdown.json) compares raw alerts with a fixed threshold, grouped by scenario type. |
| 26 | Signal quality panel | Partial | Delay A14 to reorder arrivals. Span counts and sample clock status included. Live clock and metadata collection outstanding. |
| 27 | Alert grouping | Demonstrated | Identical alerts within three seconds group and split reversibly. |
| 28 | Customer impact estimates | Demonstrated | Reproducible excess attempts with explicit assumptions and customer bounds. |
| 29 | Reliability budget tracking | Partial | Interactive five-minute checkout budget. Other journeys outstanding. |
| 30 | Replayable dataset imports | Demonstrated | Preview and deduplicate normalized events and OTLP JSON spans locally. |
| 31 | Blind copilot evaluation | Partial | Two controlled question sets. Fresh independent cases and claim review outstanding. |
| 32 | Sentence-level citations | Partial | Rule explanations link to records. Generated prose citation coverage outstanding. |
| 33 | Evidence challenge mode | Demonstrated | Independent-client what-if reverses the lead without changing observed records. |
| 34 | Similar resolved incidents | Partial | Filtered vector matches in saved cases. Sample actions use synthetic history. |
| 35 | Uncertainty and refusal | Partial | Rule ranking abstains on ties and absent alerts. More unseen refusal tests needed. |
| 36 | Human corrections | Partial | Versioned correction notes. Formal review pipeline outstanding. |
| 37 | Model comparison | Partial | Compare routing runs. Cross-provider generation comparison outstanding. |
| 38 | AI privacy and permissions | Partial | Imported data stays in memory outside model calls. Full isolation review outstanding. |
| 39 | Response quality monitoring | Partial | Encoder outage warning and lookup fallback. Continuous monitoring outstanding. |
| 40 | Approved runbook assistant | Partial | RB-07 has an owner and rollback thresholds. Runbook registry outstanding. |
| 41 | Incident command roles | Demonstrated | Practice a handoff for each of three roles. The original owner remains responsible until acceptance. |
| 42 | Approval and rollback workflow | Demonstrated | Simulated proposal, independent account approval, rejection, verification and rollback. PostgreSQL test covers the audit order. |
| 43 | Shared decision timeline | Partial | PostgreSQL decision notes and refresh. Pinning and live synchronization outstanding. |
| 44 | On-call routing | Demonstrated | Unanswered practice page escalates once at five minutes. Acknowledgement stops escalation. |
| 45 | Slack and ticket integrations | Partial | Local ticket simulator deduplicates deliveries and records retry receipts. External delivery verification outstanding. |
| 46 | Stakeholder updates | Partial | Separate internal and customer drafts. No automatic sending. |
| 47 | Postmortem action tracking | Demonstrated | Assign a dated task in Response. Only a later verified RB-07 run enables closure. A rollback blocks pending tasks. |
| 48 | Incident review analytics | Demonstrated | Select a service and a response metric. Inspect sample sizes, missing records, nearest-rank percentiles and individual cases. |
| 49 | Drill scoring | Demonstrated | In-session checkpoint score, elapsed time and four recent runs. |
| 50 | Conflicting edits | Partial | Stale versions retain drafts for review. Three-way merging outstanding. |
| 51 | Focused investigation screen | Demonstrated | Impact and replay visible together with collapsible explanation panel. |
| 52 | Purposeful 3D animation | Demonstrated | Rotatable projected map, affected edges, reduced motion and keyboard list. |
| 53 | Command palette | Partial | Ctrl K searches views, services and records. Saved searches outstanding. |
| 54 | Mobile response mode | Partial | Tested at 375 px. Full zoom and assistive technology checks outstanding. |
| 55 | Cold-start experience | Partial | Existing cold-start route retained. Sample and shared controls distinguished. |
| 56 | Tail latency | Partial | [Comparable 128-client workload](studio-load.json) completed with zero errors. Query-level attribution and repeated runs outstanding. |
| 57 | Replication efficiency | Open | Ordered change replication and large staging validation outstanding. |
| 58 | Event processing resilience | Open | Kafka replay dashboard and restart proof outstanding. |
| 59 | Progressive release checks | Partial | Simulated release gate and rollback. Deployment controller integration outstanding. |
| 60 | Interview evidence page | Demonstrated | Three-minute guide, architecture, benchmark and limitations available publicly. |

## Verification

The isolated PostgreSQL run passed 292 backend tests with two warnings. The frontend passed 26 tests and the continuity bundle passed five. The browser exercise covered a desktop and a 375-pixel viewport, a role change, successful simulation and rollback, JSON preview, route switching and the legacy sample screens. The checks are internal. No external audit or professional penetration test was performed.
## Live boundary

The Railway exercise includes topology comparison, late-event replay and Response simulations. The signed-in Render sites run release c96383f. They include Studio for saved cases, the PostgreSQL drill and revised Copilot routing. All three passed a reviewer sign-in flow with shared MFA, read-only permissions, stored case retrieval, first-alert citation, refund refusal, logout and anonymous denial. No live production incident was edited during verification.

## Performance and detection

Compare [earlier results](scale-results.json) with [this release](studio-load.json). At 128 concurrent clients p95 was 2,791.68 ms in the earlier run and 1,683.50 ms in the new run. The respective p99 values were 4,699.32 and 3,215.79 ms. These two isolated runs used the same fixture and endpoint mix. Host load varies, so these differences do not establish the effect of any particular change. The current run completed 12,000 reads across four stages without HTTP or response validation errors.

The raw detector found all 26 labeled incidents but raised four false alarms in four benign scenarios. A fixed absolute z-score threshold of three found all 26 with two false alarms. This small test measures the detector before suppression. Median fixture delay was zero for both because the first injected observation already exceeded the threshold. The timing excludes collection, networking and processing.

## Release checks

The local image built from c96383f passed the existing identity, role, TLS, session, recovery-code and concurrent ownership checks. The offline Trivy 0.77.0 scan reported no package vulnerability or secret findings against the 31 December 2026 advisory database. This result only covers the locally built signed-in image and its recognized contents. The public deployment was separately checked over HTTPS for exact asset hashes and response headers.
