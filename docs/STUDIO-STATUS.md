# Release review · Incident Studio

[Release evidence](ASSURANCE.md) · [Open Railway](https://aiops-recovery-production.up.railway.app/) · [Interview guide](STUDIO.md) · [Original acceptance criteria](ROADMAP.md)

**26 demonstrated · 30 partial · 4 open** across 60 targets. Demonstrated means exercised with synthetic data, local tests or an interactive example. It does not imply production certification. Partial includes existing foundations and unverified work. Open items still need implementation, external access or verification.

| # | Capability | State | Evidence and remaining work |
|---:|---|---|---|
| 1 | Independent deployment | Partial | Public Railway service and health check. Signed-in writer independence remains open. |
| 2 | Secure database connectivity | Open | TLS fixtures passed. Direct Supabase connectivity with certificate and channel binding checks remains unverified from both live networks. |
| 3 | Permanent recovery credentials | Partial | A rotated token can be reloaded during a read. Permanent workload identity and unattended renewal still need provisioning. |
| 4 | Witness availability | Demonstrated | Mocked expiry, quota, missing credential file and response loss. A fresh token retries one read. Ambiguous votes stop without automatic resubmission. No live quota exhaustion. |
| 5 | Interrupted commits | Partial | A seven-day receipt survived an interrupted final commit, retry on the promoted reserve and retry after automatic failback. Both data copies contained one note and one audit event. Other mutations and every interruption point remain unverified. |
| 6 | Production cutover | Open | No live data migration. The [isolated drill](recovery-objectives.json) checks generated keys after promotion. |
| 7 | Independent sign-in | Partial | Both Render issuers accepted reviewer MFA. The west and main apps shared an issuer session. Both issuers still share a cloud provider. |
| 8 | Recovery objectives | Partial | Three [warm standby drills](recovery-objectives.json) check writes after promotion. No cold cloud run or traffic during promotion. |
| 9 | Off-site restoration | Partial | Encrypted local restore verified 17 tables, case records and the vector index. Off-site scheduling and external key custody remain open. |
| 10 | Quota and sleep warnings | Partial | Live queue pressure warns at 80%. Provider balances, freshness and quota alerts still need a source. |
| 11 | Independent assessment | Open | Requires a separate human assessor and signed scope. |
| 12 | Workspace isolation | Partial | Resolved-history queries exclude different tenants and environments. The deployment is still a single workspace. Isolation across all APIs, streams and jobs remains open. |
| 13 | Role permissions | Partial | Viewer denial, operator, admin, distinct reviewers, concurrent edits, GraphQL and session revocation covered. Service account and API coverage incomplete. |
| 14 | Repair account controls | Partial | After initial reconciliation the fixture rejected ordinary writes through both repair accounts. The epoch-zero upgrade path still permits legacy mirror operation. Short-lived credentials and independent access logging remain open. |
| 15 | Legacy recovery headers | Partial | New Railway sample host checks framing and MIME policies. Legacy URLs retained. |
| 16 | Secret rotation dashboard | Partial | Training dashboard models ownership, expiry, overlap and revocation. A real staging key has not been rotated. |
| 17 | Independent audit retention | Partial | A local pseudonymous archive was verified after source deletion in a disposable fixture. External immutable storage and checkpoint custody are still required. |
| 18 | Data retention settings | Partial | Prompt and report filters cover common credentials and personal fields. Retry receipts expire after seven days. Configurable per-signal retention and log coverage remain open. |
| 19 | Release inventory | Partial | [139 recognized packages](assurance-inventory.json), image ID, source commit, scanner version and date recorded. Hosted provenance remains unsigned. |
| 20 | Passkeys and account recovery | Open | Existing MFA retained. Passkey enrollment outstanding. |
| 21 | Trace-to-cause replay | Demonstrated | T81 links to Payments, D12, alerts and exported evidence. |
| 22 | Historical service map | Demonstrated | New multi-user correlations capture a fixed service graph. Older cases support dated manual capture. PostgreSQL tests remove an edge and verify the saved graph. |
| 23 | Release comparison | Demonstrated | Stable and canary cohorts compare p95, volume, errors and regions. |
| 24 | Competing causes | Demonstrated | Three scored hypotheses, tie handling and a reversible challenge. |
| 25 | Detection quality | Demonstrated | [Labeled detection breakdown](detection-breakdown.json) compares raw alerts with a fixed threshold, grouped by scenario type. |
| 26 | Signal quality panel | Partial | Sample delay changes ordering. Signed-in Quality shows missing, stale and future-dated dependencies. Live trace coverage and collector clock diagnostics are incomplete. |
| 27 | Alert grouping | Demonstrated | Identical alerts within three seconds group and split reversibly. |
| 28 | Customer impact estimates | Demonstrated | Reproducible excess attempts with explicit assumptions and customer bounds. |
| 29 | Reliability budget tracking | Demonstrated | Checkout, Sign-in and Search simulations use separate five-minute budgets, cohorts and recovery controls. |
| 30 | Replayable dataset imports | Demonstrated | Preview and deduplicate normalized events and OTLP JSON spans locally. |
| 31 | Blind copilot evaluation | Partial | [First run](assurance-evaluation.json) on two new synthetic cases and [retest](assurance-retest.json) after one fix. Independent labeling and generative review remain open. |
| 32 | Sentence-level citations | Partial | Claim links expand evidence with incident start time. Per-claim event highlighting and complete multi-source generated prose support remain open. |
| 33 | Evidence challenge mode | Demonstrated | Independent-client what-if reverses the lead without changing observed records. |
| 34 | Similar resolved incidents | Partial | Earlier resolved and unflagged cases in the same workspace context show similarity and a filtered action. Resolution does not establish that the action helped. |
| 35 | Uncertainty and refusal | Demonstrated | Absent geographic data yields a refusal and a next check. [Retest](assurance-retest.json) includes nine refusal cases. Generalization remains unmeasured. |
| 36 | Human corrections | Demonstrated | A correction requires a signal from the same case. A different responder accepts or declines. History preserves the outcome. No automatic training. |
| 37 | Model comparison | Partial | The same 20 questions ran through the local encoder and simulated encoder outage. Hosted and local generative model comparison remains open. |
| 38 | AI privacy and permissions | Partial | Policy filters run before provider dispatch. Sensitive text and fake citation markers are filtered from stored facts. Cross-organization enforcement remains unverified. |
| 39 | Response quality monitoring | Partial | Per-worker statistics show slow responses, refusals, encoder errors and fallback counts over up to 200 requests in the last hour. Central alerting remains open. |
| 40 | Approved runbook assistant | Demonstrated | RB-07 v1.1 shows prerequisites, step guidance, owner and rollback limits. This reviewed procedure is scoped to the training simulation. |
| 41 | Incident command roles | Demonstrated | Practice a handoff for each of three roles. The original owner remains responsible until acceptance. |
| 42 | Approval and rollback workflow | Demonstrated | Simulated proposal, independent account approval, rejection, verification and rollback. PostgreSQL test covers the audit order. |
| 43 | Shared decision timeline | Demonstrated | Five attributed pins, append-only notes, ordered versions, manual refresh and visible-tab polling every 15 seconds. Tests cover role changes and the shared log. |
| 44 | On-call routing | Demonstrated | Unanswered practice page escalates once at five minutes. Acknowledgement stops escalation. |
| 45 | Slack and ticket integrations | Partial | Local ticket simulator deduplicates deliveries and records retry receipts. External delivery verification outstanding. |
| 46 | Stakeholder updates | Demonstrated | Internal and customer drafts share a timeline revision. Customer text omits identities and case details. Review is local and tied to the current draft. No sending. |
| 47 | Postmortem action tracking | Demonstrated | Assign a dated task in Response. Only a later verified RB-07 run enables closure. A rollback blocks pending tasks. |
| 48 | Incident review analytics | Demonstrated | Select a service and a response metric. Inspect sample sizes, missing records, nearest-rank percentiles and individual cases. |
| 49 | Drill scoring | Demonstrated | In-session checkpoint score, elapsed time and four recent runs. |
| 50 | Conflicting edits | Demonstrated | A stale edit displays the original version, draft and incoming history. A browser fixture verified combining a new note while retaining the original entries. |
| 51 | Focused investigation screen | Demonstrated | Impact and replay visible together with collapsible explanation panel. |
| 52 | Purposeful 3D animation | Demonstrated | Rotatable projected map, affected edges, reduced motion and keyboard list. |
| 53 | Command palette | Partial | The palette now saves eight searches for the current view. Cross-case navigation and persistent user preferences remain open. |
| 54 | Mobile response mode | Partial | Seven panels passed horizontal overflow checks at 320 and 375 pixels. Full keyboard, zoom and assistive technology review is outstanding. |
| 55 | Cold-start experience | Partial | Signed-in history shows update or reconnect status. Sample mode stays separate. Provider-wide cold-start estimates remain open. |
| 56 | Tail latency | Partial | [Repeated authenticated workloads](ASSURANCE.md) include endpoint timings. High concurrency varied across runs. [SQL profile](assurance-sql.json) identified resolved vector lookup as the most expensive query group. Latency still varies. |
| 57 | Replication efficiency | Partial | [36 MiB synthetic stream](recovery-objectives.json) reconciled on PostgreSQL physical replication. The live application writer still uses bounded full copies. |
| 58 | Event processing resilience | Partial | Live queue counts include lag, dead letters and restored records. A simulated broker restart checks acknowledged deliveries. No exactly-once guarantee or live dead-letter replay. |
| 59 | Progressive release checks | Partial | Staged Render rollout and an offline [comparison tool](../scripts/release_gate.py) with regression fixtures. No automatic controller rollback. |
| 60 | Interview evidence page | Demonstrated | Three-minute guide, architecture, benchmark and limitations available publicly. |

## Verification

[Detailed checks, measurements and limitations](ASSURANCE.md) · [Earlier status before the upgrade](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/blob/3cdd70c0d45adc53bb95b6577d987248437f9ee8/docs/STUDIO-STATUS.md)

The first review listed 17 demonstrated, 29 partial and 14 open. Nine partial targets gained working demonstrations. Ten open targets now have partial evidence. The checklists describe the strongest evidence available for each outcome. A demo can use a disposable database or training data. Production acceptance remains separate.

The public Railway workspace runs synthetic examples. The Render applications provide authenticated access. A reviewer cannot change a saved incident. Use War room practice mode to show actions without changing the shared database. The recovery site remains read-only.

The four open targets are direct cross-provider database connections, production cutover, independent assessment and passkey enrollment. Thirty others still have limits. Keep this deployment on synthetic data until the live operational and security gaps are reviewed.
