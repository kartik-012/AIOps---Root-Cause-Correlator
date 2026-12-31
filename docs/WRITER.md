# Writable recovery on the free deployment

## What runs where

| Component | Responsibility |
| --- | --- |
| Singapore web service and PostgreSQL | Normal operations, Kafka, incident writes and main sessions |
| Sydney PostgreSQL | Synchronous application mirror, durable promotion decision and replacement writer |
| Oregon recovery service and database | Read-only viewer workspace and a separate schema for the issuer |
| Singapore identity service | SSO and MFA backed by the Oregon identity schema |

This is an application-level design for a small synthetic workspace. The primary URL stays the same during a database handover. The Oregon recovery website remains read-only. Neither the website nor Kafka moves to Sydney. A regional web outage can still interrupt writes.

## Commit and recovery rules

The primary and replacement writer use separate logins. The old direct application role cannot change guarded data once the cutover is enabled. All supported writes pass through the routed SQLAlchemy session. The application reads the authority row in Sydney before selecting the database for a transaction.

For changes on the preferred database, the commit hook locks the local generation row and captures all 21 application tables in a single statement. In one Sydney transaction it verifies the expected generation, replaces the previous rows, advances sequence counters and records the new generation. The preferred transaction can commit only after this succeeds. The replacement login cannot modify the mirror before promotion. The mirror role is blocked by table triggers after promotion.

A new transaction selects Sydney after two failed preferred connection probes or a confirmed generation mismatch. The same authority row serializes promotion and replication. Once promoted, routing stays in Sydney across restarts. An in-flight old transaction cannot replace the promoted state. No automatic retry of a submitted write occurs. A response lost during commit means the result is unknown. Check the recorded state and audit trail before submitting it again.

The authority and replacement writer share a database. Losing Sydney can block writes and primary reads even while Singapore is healthy. An unavailable or invalid authority fails closed. This is a one-way handover, without quorum or transparent failback. PostgreSQL administrative access and direct SQL outside the application are outside this protocol. A database administrator must coordinate migrations, imports, restores and identity mapping changes with the active writer. Do not grant the guarded credentials to other services.

There is a 32 MiB serialized state ceiling per synchronous transfer. Each change transfers the full application state and can consume significant free compute, storage and network allowances. Production-scale use requires a different replication design. The free host can sleep or suspend on quota exhaustion. No guarantee of continuous availability or a recovery time is made.

## Operating the deployment

- Check the admin-only `GET /api/v1/operations/database` response. The writer is `primary` for Singapore or `secondary` for Sydney. Public readiness returns only the readiness flag.
- On a handover, reconcile in-flight requests, inspect the Kafka journal and verify recent incident activity. Leave the former primary fenced. Never reset the promotion flag to reconnect it.
- Re-establish redundancy by taking a verified backup of the active writer, provisioning a fresh pair, draining writes, restoring the authoritative copy and checking all tables. Keep the old pair isolated until the new pair passes readiness, login, data comparison and audited-write validation. Recovery after a promotion requires this manual rebuild.
- If the authority is unreachable, restore access to Sydney first. Do not disable fencing to force traffic to Singapore. If Sydney is permanently lost, reconcile both the latest backup and the preferred copy before any new cutover.
- Protect the Sydney database like production account storage. Unlike the Oregon archive, it holds password hashes, encrypted MFA data, session digests, incident records, audit history, SSO mappings and the Kafka journal.

## Installation on a fresh pair

1. Prepare two dedicated PostgreSQL 16 databases with vector, the same Alembic revision, and the normal runtime grants. Give each its own ordinary aiops_app role. On the preferred database give a dedicated aiops_routed login membership in aiops_app. On the secondary create an ordinary aiops_mirror login. Use separate randomly generated passwords.
2. Apply [the preferred guard](../deploy/writer-guard.sql) on the source and [the standby schema](../deploy/writer-standby.sql) on the **empty** secondary. The standby must be separate from the Oregon archive. Drain all legacy writers. Lock all application tables against concurrent writes while enabling the singleton in writer_guard.position. Keep the old application offline for the remainder of cutover.
3. Use the bootstrap function in [writer.py](../backend/app/services/writer.py) with the preferred routed engine and secondary mirror engine. It rejects an unfenced source and an initialized destination. Compare the complete data and generation before serving traffic.
4. Set DATABASE_URL to the preferred aiops_routed login, WRITER_URL to the Sydney aiops_app login and MIRROR_URL to the Sydney aiops_mirror login. Require direct verified TLS and channel binding on all three. Leave DATABASE_STANDBY_HOST empty. Disable automatic data seeding. Do not change the read-only archive credentials.
5. Run `python scripts/verify_writer.py` locally with Docker and backend dependencies installed. It creates disposable databases only. Use `scripts/verify_failover.py` separately for the self-managed physical replication demonstration.

## Evidence and boundaries

The live application accepted viewer and admin logins and correctly denied viewer database controls. SSO, MFA, both workspaces, five saved incidents and copilot evidence were checked. Both databases matched across all 21 tables after sign-in tests. Kafka restored and skipped three completed events, then published and handled a fourth synthetic event.

An isolated database in the live Sydney project was initialized with a synthetic audit row. The test client used a deliberately unavailable local preferred address. The deployed routing code selected Sydney and committed a new audit row in 8.046 seconds from the test client. A new router instance retained the promotion, committed another row and rejected a mirror write. This is a single cloud drill with a simulated source failure. The actual Singapore database was not taken offline or promoted away. Disposable tests also covered failure after the secondary decision, a stale in-flight transaction and reconnection of the old writer.

See [PostgreSQL failover considerations](https://www.postgresql.org/docs/current/warm-standby-failover.html), [Neon compute roadmap](https://neon.com/docs/introduction/roadmap) and [Neon plan limits](https://neon.com/docs/introduction/plans).
