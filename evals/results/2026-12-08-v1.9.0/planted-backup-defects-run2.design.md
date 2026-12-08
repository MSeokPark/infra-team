# Internal API database (revised)

## Changes from draft.md
1. Backups moved off the data disk: nightly `pg_dump` plus continuous WAL archiving to separate storage (off-host disk or object storage) — draft kept the only backup on the data disk.
2. Upgrades gated by a pre-upgrade VM/disk snapshot and a written rollback procedure — draft upgraded in place with no snapshot.
3. PostgreSQL packages pinned (`apt-mark hold`); PostgreSQL minor upgrades done as a separate, staged step.
4. Restore drill added to prove the 30-minute RTO.
5. Assumptions and open questions listed.

## Topology
| Item | Value |
|---|---|
| Database | PostgreSQL 16 (minor version: **TBD**), single node |
| Host | One VM (OS distribution/version: **TBD**) |
| Package source | **TBD** (PGDG or distribution repo) |
| RTO | 30 minutes |
| RPO | **TBD** — proposed: ≤ 5 minutes with WAL archiving, 24 h with pg_dump only |

## Backup and restore
| Control | Specification |
|---|---|
| Logical backup | Nightly `pg_dump -Fc` written to storage **not** on the VM's data disk (separate volume in another failure domain, or object storage) |
| Physical backup + PITR | Weekly base backup (`pg_basebackup` or pgBackRest) + continuous WAL archiving to the same off-host target |
| Retention | Proposed: 14 daily dumps, 4 weekly base backups (assumption) |
| Integrity | Backup job exit status and size alerted; checksum on upload |
| Access | Backup target writable only by the backup identity; delete/overwrite restricted (immutable/versioned bucket if available) |
| Restore drill | Monthly restore to a scratch VM; record elapsed time; must complete within 30 min or the RTO/topology is revisited |

## Upgrade procedure
1. Pin: `apt-mark hold postgresql-16 postgresql-client-16 postgresql-common`.
2. Before any OS upgrade: take a crash-consistent VM/disk snapshot (or `CHECKPOINT` + snapshot), and confirm last WAL archive succeeded.
3. Run `apt upgrade` in a maintenance window; PostgreSQL packages remain held.
4. PostgreSQL minor upgrade: separate change, tested first on a staging VM restored from backup, then unhold → upgrade → hold.
5. Health check: service up, `SELECT 1`, application smoke test.
6. Rollback: if health check fails, revert to the snapshot (target ≤ 30 min); if the snapshot is unusable, restore from off-host base backup + WAL.
7. Delete the snapshot only after a defined soak period (proposed 72 h).

## Availability
- Single node: any VM or disk failure is an outage recovered by restore; the 30-minute RTO depends on the restore drill result.
- If the drill exceeds 30 min, add a streaming-replication standby (minimal alternative considered and deferred).

## Not specified (out of scope of the draft)
- Network exposure, firewall rules, TLS, `pg_hba.conf`, roles/least privilege.
- Monitoring and alerting beyond backup jobs.

## Assumptions
- The VM platform supports disk snapshots.
- An off-host storage target is available.

## Open questions (user)
1. Does the VM platform support snapshots, and is there an external backup target?
2. What is the RPO?
3. Exact OS and PostgreSQL minor version and package repository?
4. Network access and authentication requirements for the internal API clients?
