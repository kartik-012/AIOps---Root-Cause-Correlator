# Writable recovery on the free deployment

## What runs where

| Region | Responsibility |
| --- | --- |
| Singapore | Preferred application, preferred writer, primary sign-in service |
| Sydney | Synchronous data copy and alternate writer, separate backup issuer schema |
| Oregon | Second writable application, independent read-only archive, primary issuer schema, metadata witness and second sign-in service |

The two application servers run separate local Kafka brokers and reach the same guarded database pair. Both can process requests. Only one database is selected for writes. The archive never becomes writable.

## How automatic failback works

The new profile uses [Failback](../backend/app/services/failback.py). A normal read checks the generation and epoch on both data stores. A disagreement or failed connection triggers reconciliation. The router locks reachable version rows in Singapore, Sydney and Oregon order. It requires at least two participants, an actual data copy at the highest observed epoch and agreement among all participants reporting that epoch. Oregon stores only an epoch and generation in its witness table.

Before commit, the router checks the original transaction version under lock. Stale changes are rejected. Normally it captures all 21 tables in one statement and installs the snapshot on Sydney with updated sequence positions, then commits witness metadata before the final local commit. A lost response can leave the outcome uncertain. Check audit history and Kafka status before resubmitting. The router does not replay SQL.

With Singapore unreachable, Sydney and Oregon can process writes together. On reconnection the next transaction locks the participants, copies the latest data to Singapore if necessary and changes the generation before serving it again. Singapore and Oregon can continue when Sydney is offline. Both data stores can continue together without Oregon. A witness ahead of the available data copy, a split version, a lock timeout or an interrupted two-site commit can block progress. Restore the missing participant and investigate conflicting copies before administrative intervention. Never force a promotion or reset the witness.

The split between data commits and metadata commits makes this a small-workspace recovery design. It provides no distributed atomic commit or consensus guarantee. Concurrent changes can return 503. Administrative SQL, database restores and credential misuse are outside the routing protocol. Keep owner access separate, drain writes before maintenance and retain independent backups.

There is a 32 MiB serialized state ceiling per synchronous transfer. Each change transfers the full application state and can consume significant free compute, storage and network allowances. Production-scale use requires a different replication design. The free host can sleep or suspend on quota exhaustion. No guarantee of continuous availability or a recovery time is made.

## Operating the deployment

- Check the admin-only `GET /api/v1/operations/database` response. The writer is `primary` for Singapore or `secondary` for Sydney. Public readiness returns only the readiness flag.
- Check connectivity and compare the epoch and generation in writer_guard.position, writer_guard.authority and writer_guard.witness. Restore the latest data site first. Confirm recent audit activity after reconciliation.
- Protect the Sydney database like production account storage. Unlike the Oregon archive, it holds password hashes, encrypted MFA data, session digests, incident records, audit history, SSO mappings and the Kafka journal.

## Installation on a fresh pair

1. Prepare two dedicated PostgreSQL 16 databases with vector, the same Alembic revision, and the normal runtime grants. Give each its own ordinary aiops_app role. On the preferred database give a dedicated aiops_routed login membership in aiops_app. On the secondary create an ordinary aiops_mirror login. Use separate randomly generated passwords.
2. Apply [the preferred guard](../deploy/writer-guard.sql) on the source and [the standby schema](../deploy/writer-standby.sql) on the **empty** secondary. The standby must be separate from the Oregon archive. Drain all legacy writers. Lock all application tables against concurrent writes while enabling the singleton in writer_guard.position. Keep the old application offline for the remainder of cutover.
3. Use the bootstrap function in [writer.py](../backend/app/services/writer.py) with the preferred routed engine and secondary mirror engine. It rejects an unfenced source and an initialized destination. Compare the complete data and generation before serving traffic.
4. Set DATABASE_URL to the preferred aiops_routed login, WRITER_URL to the Sydney aiops_app login and MIRROR_URL to the Sydney aiops_mirror login. Require direct verified TLS and channel binding on all three. Leave DATABASE_STANDBY_HOST empty. Disable automatic data seeding. Do not change the read-only archive credentials.
5. For automatic return, add ordinary login aiops_rejoin in Singapore and aiops_witness in the third project. Apply [primary upgrade](../deploy/writer-upgrade-primary.sql), [secondary upgrade](../deploy/writer-upgrade-secondary.sql) and [witness](../deploy/writer-witness.sql) in their respective databases. Set REJOIN_URL and WITNESS_URL using separate credentials, direct connections, verified TLS and channel binding. Start with both data copies synchronized and the secondary unpromoted. Maintain the upgraded router after activation. The old two-site mode remains available on unupgraded installations.
6. Run `python scripts/verify_writer.py --failback` against disposable Docker databases. The original command without the flag still verifies the one-way profile. The separate verify_failover.py drill covers self-managed physical replication.

## Evidence and boundaries

A test client connected to isolated databases in the three live regions. It simulated site loss by withholding individual connections. The first Sydney write took 6.64 seconds and the first write back on Singapore took 6.73 seconds, including client connection time. All six synthetic audit entries were present on both data nodes and all three participants reached epoch 10. These measurements do not describe a physical region failure or guarantee recovery times. Docker also covered stale transactions, single-participant denial and a failure after the peer commit.

### Earlier one-way profile

The live application accepted viewer and admin logins and correctly denied viewer database controls. SSO, MFA, both workspaces, five saved incidents and copilot evidence were checked. Both databases matched across all 21 tables after sign-in tests. Kafka restored and skipped three completed events, then published and handled a fourth synthetic event.

An isolated database in the live Sydney project was initialized with a synthetic audit row. The test client used a deliberately unavailable local preferred address. The deployed routing code selected Sydney and committed a new audit row in 8.046 seconds from the test client. A new router instance retained the promotion, committed another row and rejected a mirror write. This is a single cloud drill with a simulated source failure. The actual Singapore database was not taken offline or promoted away. Disposable tests also covered failure after the secondary decision, a stale in-flight transaction and reconnection of the old writer.

See [PostgreSQL failover considerations](https://www.postgresql.org/docs/current/warm-standby-failover.html), [Neon compute roadmap](https://neon.com/docs/introduction/roadmap) and [Neon plan limits](https://neon.com/docs/introduction/plans).
