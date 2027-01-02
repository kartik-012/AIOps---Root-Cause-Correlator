# AIOps engineering roadmap

Open [the searchable checklist](ROADMAP.html) from the extracted ZIP to filter by priority, save progress and export a JSON copy.

**60 proposed changes for the next releases** · Reviewed 2 January 2027

Start with a single question a hiring panel can follow. **Why did checkout slow down after this release, and how can we prove that the fix worked?** Make each answer inspectable, from the first failed request through the final recovery check.

[Try the sample workspace](https://aiops-recovery-012-e5e1a3.web.app/#investigate) · [Current feature walkthrough](INVESTIGATION.md) · [Cloud drill evidence](cloud-drill.json) · [Security scope](SECURITY-REVIEW.md)

## What to build first

| Order | Deliverable | Demonstration |
| --- | --- | --- |
| 1 | One complete investigation, items 21–24 | Select a slow trace, compare releases, replay the historical graph and explain two plausible causes. |
| 2 | A defensible AI result, items 31–35 | Open citations, challenge the answer and show a case where evidence is insufficient. |
| 3 | A safe resolution, items 42, 43 and 47 | Review an action, approve it in isolation, observe recovery and assign a follow-up. |
| 4 | Measured performance, items 56–58 | Compare a fixed workload before and after optimization. Demonstrate recovery from a repeated event. |
| 5 | Release evidence, item 60 | Give the interviewer one link to the working demo, tests and documented limitations. |

Work on the P0 items before accepting real customer data or claiming production availability. P1 items give the strongest product demonstration. P2 items refine usability and operating cost. The order above is a portfolio sequence, separate from production approval. Each row below is proposed work. “Improve” builds on an existing function. “Add” describes a new outcome.

## What the current evidence shows

- The [existing evaluation](copilot-evaluation.json) covered 42 development prompts and 18 paraphrases. Both sets informed tuning. Keep them as regression tests and reserve new incidents for a blind evaluation.
- The [read benchmark](scale-results.json) recorded 4,000 successful requests at 128 concurrent clients with 2.79 s p95 and 4.70 s p99. Set an initial experiment target of 1.5 s p95 on identical hardware and workload. Measure writes and inference separately.
- The [recovery exercise](MULTICLOUD.md) used isolated cloud databases with synthetic records. The production applications still depend on Render and Neon. The Firestore profile currently stops if it cannot verify the witness.
- The [writer](../backend/app/services/writer.py) captures all 21 tables with a 32 MiB limit. Track actual snapshot bytes and commit time as data grows.
- Preserve the current console, replay, API, identity flows, offline exercises and existing database profiles. Gate new integrations behind configuration. Use local fixtures for development and leave paid services disabled.

## Production readiness · P0

| # | Change | Capability | Work | Acceptance check |
| ---: | --- | --- | --- | --- |
| 1 | Improve | **Independent deployment** | Keep a second app on a separate provider with its own origin, health checks and secrets. | Complete a sign-in and a write from each host while the other app is unavailable. |
| 2 | Improve | **Secure database connectivity** | Verify IPv6, certificates and channel binding from both application networks. | All four PostgreSQL roles pass from each host without relaxing TLS. |
| 3 | Improve | **Permanent recovery credentials** | Use a dedicated workload identity and automatic token rotation for the cloud witness. | Restart both clients after token expiry. Neither needs a laptop or a human account. |
| 4 | Improve | **Witness availability** | Handle expired credentials, quotas and unreachable metadata without creating two writers. | Simulate each case and demonstrate one safe writer or a visible read-only state. |
| 5 | Improve | **Interrupted commits** | Persist operation IDs and a recovery procedure for an uncertain result after a version change. | Interrupt each step. No acknowledged action disappears or runs twice. |
| 6 | Improve | **Production cutover** | Back up, pause all writers, compare data and switch them together with a tested rollback. | Verify every table and sequence, including records written after promotion. |
| 7 | Improve | **Independent sign-in** | Separate identity hosting from the app provider and keep exact callback URLs. | A pre-enrolled reviewer can log in with MFA and log out during an issuer outage. |
| 8 | Improve | **Recovery objectives** | Measure time to restore service and maximum data loss under sustained writes. | Publish several drills with timestamps, missed writes and duplicates, including cold starts. |
| 9 | Improve | **Off-site restoration** | Schedule encrypted backups and restore to isolated infrastructure using separately held keys. | Verify account suspensions, MFA, incident history, Kafka offsets and vector indexes. |
| 10 | Add | **Quota and sleep warnings** | Show remaining usage, last successful checks and the safe fallback per provider. | A staged quota limit warns before service stops. Never auto-upgrade a plan. |

## Security and governance · P0

| # | Change | Capability | Work | Acceptance check |
| ---: | --- | --- | --- | --- |
| 11 | Improve | **Independent assessment** | Give an independent reviewer a separate staging environment, role matrix and synthetic data. | Record assessor, signed scope, release digest, findings, fixes and retest date. |
| 12 | Improve | **Workspace isolation** | Apply organization boundaries to data, search, exports, subscriptions and background jobs. | Two test organizations see only their own records across every supported API. |
| 13 | Improve | **Role permissions** | Maintain one executable matrix for viewers, responders, admins and service accounts. | Every protected action has a positive and negative test across interfaces. |
| 14 | Improve | **Repair account controls** | Separate replication privileges from normal app access and minimize their lifetime. | Routine requests never use a repair account for user actions. Access is logged. |
| 15 | Improve | **Legacy recovery headers** | Move public samples to a route with enforceable framing and content-type headers while retaining old links. | Every sensitive route passes the same browser policy checks. The legacy copy stays public-only. |
| 16 | Add | **Secret rotation dashboard** | Track owner, expiry and last rotation without displaying secret values. | Rotate a staging key, verify overlap and revoke its predecessor. |
| 17 | Add | **Independent audit retention** | Export a redacted append-only activity stream outside the incident database. | A restored case retains a verifiable decision history even after source retention expires. |
| 18 | Add | **Data retention settings** | Define storage periods by signal type and redact personal data from exports and AI prompts. | A seeded sensitive field is absent from model inputs, reports and logs. |
| 19 | Add | **Release inventory** | Attach dependency inventory, signed build provenance and scanner versions to each image. | A release can be traced back to reviewed source and its exact test report. |
| 20 | Add | **Passkeys and account recovery** | Offer passkeys alongside existing MFA and add a reviewed recovery flow. | Verify enrollment, device loss, revocation and safe fallback without weakening MFA. |

## Investigation and telemetry · P1

| # | Change | Capability | Work | Acceptance check |
| ---: | --- | --- | --- | --- |
| 21 | Add | **Trace-to-cause replay** | Select a failed checkout request and follow the slowest span into its service, alerts and deployment. | One trace links to the same evidence in the timeline, topology and report. |
| 22 | Add | **Historical service map** | Store a dependency snapshot for each incident and compare it with the current graph. | Changing a dependency tomorrow leaves yesterday’s replay unchanged. |
| 23 | Add | **Release comparison** | Compare healthy and failing versions by error rate, latency and traffic share. | A canary regression is visible alongside a healthy control group. |
| 24 | Improve | **Competing causes** | Rank the top three explanations with supporting, conflicting and missing evidence. | A tie stays unresolved. New evidence changes the ranking with an explanation. |
| 25 | Improve | **Detection quality** | Measure false alarms, missed incidents and detection delay on labeled cases. | Publish results by failure type against a simple baseline. |
| 26 | Add | **Signal quality panel** | Expose missing spans, delayed metrics, skewed clocks and stale service metadata. | A late alert visibly changes the evidence quality and replay ordering. |
| 27 | Improve | **Alert grouping** | Group duplicates by incident and explain the grouping rule with a reversible split action. | Repeated events collapse into one case while independent failures remain separate. |
| 28 | Add | **Customer impact estimates** | Relate service failures to unsuccessful checkouts and affected regions with explicit assumptions. | A reviewer can reproduce the estimate and inspect its uncertainty. |
| 29 | Add | **Reliability budget tracking** | Track the share of permitted failures already used for each critical user journey. | A simulated outage updates both the service objective and its budget chart. |
| 30 | Add | **Replayable dataset imports** | Import sanitized OpenTelemetry traces, alerts and change records with a preview. | Reimporting the same file creates no duplicate events. Invalid rows are explained. |

## AI copilot and evaluation · P1

| # | Change | Capability | Work | Acceptance check |
| ---: | --- | --- | --- | --- |
| 31 | Improve | **Blind copilot evaluation** | Freeze a separate set of unseen incidents before tuning the next model. | Report citation support, correct abstentions, unsupported claims and latency on held-out cases. |
| 32 | Improve | **Sentence-level citations** | Attach a timestamped evidence link to each material claim in the AI summary. | Click any factual claim to open the underlying record and highlight its time. |
| 33 | Add | **Evidence challenge mode** | Ask what observation would change the proposed root cause. | Show one discriminating check and revise the explanation when its result arrives. |
| 34 | Add | **Similar resolved incidents** | Search approved past reports using the existing vector index and workspace filters. | Show why a prior incident matches and which actions actually helped. |
| 35 | Improve | **Uncertainty and refusal** | Distinguish directly observed facts, uncertain inferences and missing information. | A case without supporting signals returns an explicit unknown and a useful next check. |
| 36 | Add | **Human corrections** | Allow responders to accept or correct a cause, cite evidence and record the final outcome. | Corrections are versioned and reviewed before entering evaluation data. |
| 37 | Add | **Model comparison** | Compare lookup, local generation and hosted generation using identical incidents. | Display accuracy, time to first answer and failure rate for each mode. |
| 38 | Improve | **AI privacy and permissions** | Enforce permissions before retrieval and keep imported log text separate from system instructions. | Restricted evidence never appears in answers, cached results or citations. |
| 39 | Add | **Response quality monitoring** | Track unsupported claims, fallback frequency, stale evidence and slow inference. | A deliberate model outage triggers an explicit lookup fallback and an operator alert. |
| 40 | Add | **Approved runbook assistant** | Draft the next step using the service’s approved runbook revision. | Every action links to a version, owner and rollback condition. Execution remains human-controlled. |

## Incident response and collaboration · P1

| # | Change | Capability | Work | Acceptance check |
| ---: | --- | --- | --- | --- |
| 41 | Add | **Incident command roles** | Designate incident lead, operations lead and communications owner with a recorded handoff. | A shift change preserves ownership, pending decisions and acknowledgement times. |
| 42 | Add | **Approval and rollback workflow** | Extend remediation with a dry run, independent approver and measurable rollback threshold. | An isolated action can be rejected, approved, verified and reversed with an audit record. |
| 43 | Add | **Shared decision timeline** | Pin hypotheses, decisions and rejected options beside telemetry. | Two responders see the same order after reconnecting. Edits preserve attribution. |
| 44 | Add | **On-call routing** | Map ownership, time zones, escalation schedules and fallback responders. | A simulated unanswered page escalates once and stops after acknowledgement. |
| 45 | Improve | **Slack and ticket integrations** | Add delivery receipts, deduplication and links back to the incident. | A replayed notification creates one ticket, and a failed delivery can be retried safely. |
| 46 | Add | **Stakeholder updates** | Generate reviewed internal and customer-facing summaries from a common timeline. | Public drafts omit internal hostnames, identities and speculative causes. |
| 47 | Add | **Postmortem action tracking** | Turn lessons into assigned tasks with due dates and verification evidence. | A follow-up drill can close an action only when its success condition is met. |
| 48 | Add | **Incident review analytics** | Track median and tail acknowledgement, mitigation and recovery times by service. | Every chart links to included incidents and exposes exclusions and sample size. |
| 49 | Add | **Drill scoring** | Record investigation choices, elapsed time and evidence used across repeatable exercises. | Compare two runs of the same scenario without mixing simulation data into production. |
| 50 | Improve | **Conflicting edits** | Extend the existing version checks with a side-by-side conflict view. | Two simultaneous owners can merge notes without losing a draft or overwriting a decision. |

## Experience and engineering · P2

| # | Change | Capability | Work | Acceptance check |
| ---: | --- | --- | --- | --- |
| 51 | Improve | **Focused investigation screen** | Keep impact and severity at the top, evidence in the center and details in a collapsible panel. | An interviewer reaches the first supporting trace in two interactions. |
| 52 | Improve | **Purposeful 3D animation** | Animate only affected edges as replay time advances. Preserve zoom, camera and selection. | The same sequence works in reduced motion and a keyboard-accessible table. |
| 53 | Add | **Command palette** | Search incidents, services, actions and saved views with role-aware shortcuts. | A viewer can navigate by keyboard and never sees unavailable admin actions. |
| 54 | Improve | **Mobile response mode** | Offer a one-column summary, evidence drawer and large acknowledgement controls. | Validate a narrow phone viewport, 200% zoom and a complete keyboard path. |
| 55 | Improve | **Cold-start experience** | Show last confirmed availability, retry progress and explicit live or sample mode. | A sleeping server never makes a sample edit appear to be saved to production. |
| 56 | Improve | **Tail latency** | Profile the slowest authenticated reads and explain expensive queries before adding indexes. | Repeat the existing 128-client workload and compare p95 and p99 with the same fixture. |
| 57 | Improve | **Replication efficiency** | Replace whole-workspace copying with ordered changes and periodic snapshot checks. | Run above the existing 32 MiB copy limit in staging and reconcile every committed change. |
| 58 | Improve | **Event processing resilience** | Add consumer lag charts, duplicate handling, dead-letter inspection and controlled replay. | Restart mid-event and prove one business outcome with a traceable retry. |
| 59 | Add | **Progressive release checks** | Compare a small candidate rollout with the stable version and stop on error or latency regression. | A staged bad release stops before all users are affected and leaves a rollback record. |
| 60 | Add | **Interview evidence page** | Link a three-minute walkthrough, architecture decisions, benchmark details and known limits. | A reviewer can distinguish live, simulated and planned capabilities without signing in. |

## Three-minute interview walkthrough

**0–45 seconds** · Start with a customer symptom, choose an incident and point out whether the data is live or synthetic.

**45–100 seconds** · Replay alert timing and challenge the suspected cause. Explain why the first alert alone cannot establish causation. Show the citations and identify missing evidence.

**100–145 seconds** · Show the current handoff and accountability workflow. Describe which action would need approval and how to validate it.

**145–180 seconds** · Open the dated recovery results. Explain what the test client simulated, why a lost vote can stop writes, and which parts still share a provider.

**A defensible résumé bullet today**

Built a React and FastAPI incident investigation platform with cited AI answers, Kafka event recovery and PostgreSQL failover. Tested failover and return between hosted Neon and Supabase databases with a persistent Firestore witness, verifying 21 tables under simulated connection loss.
