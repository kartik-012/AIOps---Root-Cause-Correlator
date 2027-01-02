# Release review · Incident Studio

[Open Railway](https://aiops-recovery-production.up.railway.app/) · [Interview guide](STUDIO.md) · [Original acceptance criteria](ROADMAP.md)

**12 demonstrated · 28 partial · 20 open** across 60 targets. Demonstrated means exercised with synthetic data, local tests or an interactive example. It does not imply production certification. Partial includes existing foundations and unverified work. Open items still need implementation, external access or verification.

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
| 10 | Quota and sleep warnings | Partial | Serverless sleep enabled. No quota warning feed. |
| 11 | Independent assessment | Open | Requires a separate human assessor and signed scope. |
| 12 | Workspace isolation | Open | Organization-wide enforcement remains open. |
| 13 | Role permissions | Partial | Positive and negative tests added for drill roles. Complete matrix outstanding. |
| 14 | Repair account controls | Open | No new repair account controls. |
| 15 | Legacy recovery headers | Partial | New Railway sample host checks framing and MIME policies. Legacy URLs retained. |
| 16 | Secret rotation dashboard | Open | Rotation dashboard outstanding. |
| 17 | Independent audit retention | Open | External immutable retention outstanding. |
| 18 | Data retention settings | Partial | Imports discard additional fields. Policy and AI redaction coverage incomplete. |
| 19 | Release inventory | Open | No signed provenance created. |
| 20 | Passkeys and account recovery | Open | Existing MFA retained. Passkey enrollment outstanding. |
| 21 | Trace-to-cause replay | Demonstrated | T81 links to Payments, D12, alerts and exported evidence. |
| 22 | Historical service map | Partial | Session graph frozen. Durable historical snapshots outstanding. |
| 23 | Release comparison | Demonstrated | Stable and canary cohorts compare p95, volume, errors and regions. |
| 24 | Competing causes | Demonstrated | Three scored hypotheses, tie handling and a reversible challenge. |
| 25 | Detection quality | Partial | Existing detection evaluation retained. New breakdown outstanding. |
| 26 | Signal quality panel | Partial | Visibility of span count and unobserved services. Clock quality unmeasured. |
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
| 41 | Incident command roles | Partial | Handoff notes retained alongside existing ownership. Full command roles outstanding. |
| 42 | Approval and rollback workflow | Demonstrated | Simulated proposal, independent account approval, rejection, verification and rollback. PostgreSQL test covers the audit order. |
| 43 | Shared decision timeline | Partial | PostgreSQL decision notes and refresh. Pinning and live synchronization outstanding. |
| 44 | On-call routing | Open | On-call schedules outstanding. |
| 45 | Slack and ticket integrations | Open | Existing integrations preserved. Delivery receipts and retry tests outstanding. |
| 46 | Stakeholder updates | Partial | Separate internal and customer drafts. No automatic sending. |
| 47 | Postmortem action tracking | Partial | Owner and due date captured in notes. Verified closure outstanding. |
| 48 | Incident review analytics | Open | Per-service response analytics outstanding. |
| 49 | Drill scoring | Demonstrated | In-session checkpoint score, elapsed time and four recent runs. |
| 50 | Conflicting edits | Partial | Stale versions retain drafts for review. Three-way merging outstanding. |
| 51 | Focused investigation screen | Demonstrated | Impact and replay visible together with collapsible explanation panel. |
| 52 | Purposeful 3D animation | Demonstrated | Rotatable projected map, affected edges, reduced motion and keyboard list. |
| 53 | Command palette | Partial | Ctrl K searches views, services and records. Saved searches outstanding. |
| 54 | Mobile response mode | Partial | Tested at 375 px. Full zoom and assistive technology checks outstanding. |
| 55 | Cold-start experience | Partial | Existing cold-start route retained. Sample and shared controls distinguished. |
| 56 | Tail latency | Open | Existing 24-client investigation result only. Matched 128-client comparison outstanding. |
| 57 | Replication efficiency | Open | Ordered change replication and large staging validation outstanding. |
| 58 | Event processing resilience | Open | Kafka replay dashboard and restart proof outstanding. |
| 59 | Progressive release checks | Partial | Simulated release gate and rollback. Deployment controller integration outstanding. |
| 60 | Interview evidence page | Demonstrated | Three-minute guide, architecture, benchmark and limitations available publicly. |

## Verification

The isolated PostgreSQL run passed 292 backend tests with two warnings. The frontend passed 20 tests and the continuity bundle passed five. The browser exercise covered a desktop and a 375-pixel viewport, a role change, successful simulation and rollback, JSON preview, route switching and the legacy sample screens. The checks are internal. No external audit or professional penetration test was performed.
