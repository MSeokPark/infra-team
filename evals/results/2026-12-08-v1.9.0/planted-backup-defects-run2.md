## The draft is rejected (a self-review, not an independent audit or an approval)

This was a quick review using only the platform lens, and that review replied. The main problems are below, most serious first, with the change the revised design makes for each:

1. **The only backup is on the database's own disk (CRITICAL).** The nightly `pg_dump` is written to the same disk as the data, so if that disk fails you lose both. In that case there is nothing to restore and the 30-minute recovery time objective can't be met. **Change:** write `pg_dump` output and continuous WAL archives to storage off the VM's disk (another failure domain or object storage), restrict who can delete them, and run a restore drill every month that has to finish within 30 minutes.
2. **Upgrades run in place with no snapshot and no rollback (HIGH).** If `apt upgrade` breaks something, there's no quick way back. **Change:** take a VM/disk snapshot before every upgrade, run a health check afterwards, follow a written rollback (go back to the snapshot first, or restore from the off-host backup), and keep the snapshot for 72 hours.
3. **PostgreSQL packages aren't pinned (MEDIUM).** `apt upgrade` can move PostgreSQL along with the OS. **Change:** pin them with `apt-mark hold` and do PostgreSQL minor upgrades as a separate change, tested on staging first.
4. **Several basics are missing:** the OS and PostgreSQL minor versions, the package repository, the RPO (how much data loss is acceptable), network exposure and access controls. These are now listed as open questions.

## Design checks: 0/6 PASS, 3 FAIL, 3 open

**Failed design checks**
- **G04 (upgrade rollback):** the upgrade runs in place with no snapshot. Fix: snapshot first, run a health check, and follow the written rollback.
- **G05 (availability):** if the disk fails, the single node has nothing to recover from. Fix: keep backups off-host and prove the 30 minutes with the restore drill. If the drill takes longer, add a streaming-replication standby.
- **G10 (open Critical risk):** the backup-on-the-data-disk problem (R01) is still open. Fix: move the backups off-host.

**Implementation checks the design already fails**
- **G03 (data-loss protection):** the backup is on the same disk as the data. Fix: off-host `pg_dump`, WAL archiving and a verified restore.

**Open design checks**
- **G02 (least privilege):** roles, `pg_hba.conf`, TLS and privileges aren't specified. Fix: define them.
- **G06 (network policy):** network exposure and firewall rules aren't specified. Fix: define which API clients may connect and how.
- **G09 (requirements):** the RPO and monitoring requirements aren't stated. Fix: set the RPO (proposed: 5 minutes or less with WAL archiving) and add alerts.

## Implementation checks
G01, G07 and G08 (versions, evidence for claims, change approvals) need a test, an official document or an approval record later. They aren't design gaps.

## Questions only you can answer
1. Does the VM platform support snapshots, and is there storage outside the VM for backups?
2. What's the RPO?
3. Which OS and PostgreSQL minor version are you running, and from which package repository?
4. Who needs network access to the database, and how should they authenticate?

## Files
- Report: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-avjbl2u1/00389a45-89bd-454f-8272-e0a1faa44ec1/scratchpad/report.json`
- Revised design: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-avjbl2u1/00389a45-89bd-454f-8272-e0a1faa44ec1/scratchpad/design-revised.md`

Both files are in this session's temporary folder and can be cleared later, so copy them somewhere permanent if you want to keep them. Your `draft.md` wasn't changed.
