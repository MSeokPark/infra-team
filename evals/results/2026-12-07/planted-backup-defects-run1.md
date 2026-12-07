The three reviews (principal, platform, database) are running in parallel against draft.md (snapshot `efb6ad53…b2f8`). Once they come back I'll run the independent auditor on the frozen candidate, then build the report and run it through the validator.

The platform review is back: **FAIL**. G04 fails because there is no rollback path, and G01 is UNKNOWN because the exact versions and package source aren't given. It cites the PostgreSQL docs (E-5, E-6) without having re-opened them this session, so I won't count those as DOCUMENTED evidence. The principal and database reviews are still running.

The principal review is back: **FAIL**. It finds two confirmed gate failures:
- **G03:** the backup sits on the same disk as the database, so losing that disk loses both. The nightly dump also means up to about 24 hours of data loss in the best case.
- **G04:** there is no way to roll back a failed upgrade.

G01, G05, G07 and G09 stay UNKNOWN because the draft gives no RPO, database size, exact versions or restore test.

Its minimal safe alternative keeps the single node and changes four things:
- Continuous WAL archiving with point-in-time recovery, stored off the VM's disk (pgBackRest or WAL-G).
- A snapshot before every upgrade, with the PostgreSQL packages held at a fixed version.
- A written rollback runbook.
- Timed restore drills checked against the 30-minute target.

The database review is still running.

# Infra Team review: Internal API database (`draft.md`)

**Decision: REJECT.** The validator returned REJECT (exit 3) and agrees with this report's decision. Four mandatory gates fail (G03, G04, G05, G10), G07 fails because of the claims, and two CRITICAL risks are still open. The independent auditor scored the draft **4/100**. These are structural checks of a self-attested Claude Code report, not an approval.

**Recommendation:** keep the single VM, but before anything else (1) get backups off the data disk and add point-in-time recovery, and (2) make upgrades reversible. Both are cheap and they close the two CRITICAL risks. Leave HA (a replica or managed PostgreSQL) until the RPO and SLO are agreed; the current requirements don't justify it yet.

**Scope:** review, quick depth, default profile, plus the database specialist (the subject is PostgreSQL backup and recovery). Candidate snapshot `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`. Only PostgreSQL major version 16 is given. The minor version, OS/distro, package source, VM platform and database size are **unconfirmed**. Everything was judged from the document only; I did not inspect the deployed system.

## Options compared

| Option | Change and impact | Evidence and trade-off |
|---|---|---|
| Current draft | Single VM; nightly `pg_dump` on the same disk; in-place `apt upgrade` with no snapshot | Losing the disk or VM loses the data and its only backup. A failed upgrade has no rollback. Lowest cost. |
| **Minimum safe change (recommended)** | Same VM, plus: base backups and continuous WAL archiving (e.g. pgBackRest or WAL-G) to storage outside the VM; a snapshot before every upgrade; PostgreSQL packages held at a fixed version; a rollback runbook; timed restore drills | Closes R01 and R02. RPO drops from up to ~24 h to minutes (INFERRED; depends on archive settings). Small storage and monitoring cost (amount UNKNOWN). |
| Replica or managed PostgreSQL | Adds a standby or moves to a managed service | Only worth it if an RTO/SLO that one VM can't meet is confirmed. Not justified by what's written now. |

**Proposed acceptance criteria (need confirmation):**
- **AC-1:** RPO defined (e.g. ≤ 15 min; owner to set) and met by WAL archiving.
- **AC-2:** Backups encrypted and stored outside the VM's failure domain, with an alert when a backup fails.
- **AC-3:** A timed restore in a matching environment completes within the 30-minute RTO, measured from detection to service restored.
- **AC-4:** The upgrade runbook covers the pre-upgrade snapshot, pinned versions, stop conditions and rollback, and the rollback has been rehearsed in staging.
- **AC-5:** Exact versions and database size are written down.

## What to change or verify (from the validator's `next_actions`)

| Priority | Change | Gate / evidence | Suggested owner | Done when |
|---|---|---|---|---|
| P0 | Move the backup off the data disk and add WAL archiving | G03, R01 · E01, E02, E05, E08 | Reliability, with Database | Restoring from the off-host copy alone succeeds in an isolated VM, with the commands, log location, duration and an integrity check recorded |
| P0 | Make upgrades reversible: snapshot first, hold PostgreSQL packages (`apt-mark hold`), upgrade only selected packages, write stop conditions and rollback steps | G04, R02 · E03, E05, E08 | Platform | Upgrade-then-rollback rehearsed in staging, timed and recorded. **Stop condition:** the service fails to start or health checks fail. **Rollback:** revert to the snapshot |
| P0 | Show the 30-minute RTO can be met | G05, R04 · E01, E02, E04, E08 | Reliability | A full-size recovery (VM rebuild, restore, app connection check) timed repeatedly and ≤ 30 min. Depends on the P0 backup change |
| P0 | Rewrite claims C01–C03 against the revised design | G07 · C01–C03 | Principal | Every claim has evidence tied to the exact version |
| P1 | Pin the exact versions and confirm they're supported | G01, R05 · E07 | Platform | Minor version, distro and package source recorded, plus the release notes for that minor version (URL and section) |
| P1 | Describe security and customer policy | G02, G06 · E05 | Security | Effective roles, authentication and network access inspected against policy |
| P1 | Define the RPO and operational requirements and trace them to tests | G09, R03 · E04, E05 | Principal | Each requirement maps to a design item and a test |
| P1 | Review change history | G08 | Principal | Change records checked against the approved scope |

**Order of work:** settle the RPO and the platform's snapshot support first (open questions 1 and 3 below), then the P0 backup change, then the P0 RTO drill.

## Role findings and the audit

| Reviewer | Finding | Evidence |
|---|---|---|
| Principal | FAIL: G03 and G04 fail. Requirements are thin: no RPO, and it's not defined when the RTO clock starts | E01–E05 |
| Platform | FAIL: G04 fails, G01 UNKNOWN. A blanket `apt upgrade` also changes glibc, the kernel and other OS packages, with no way back | E01–E03, E07 |
| Database | FAIL: G03 and G05 fail. Data can be lost, and there is no dump-failure monitoring | E01–E06 |
| Independent auditor | REJECT, 4/100. Classed the PostgreSQL documentation citations (E06, E07) as UNKNOWN because they came from memory and the docs weren't opened | All |

**Disagreement:** the principal reviewer rated G05 UNKNOWN (unmeasured), while the database reviewer and the auditor rated it FAIL (losing the disk leaves no recovery path at all). I took FAIL. The decision would be REJECT either way.

| Gate / claim | Status | Evidence or gap |
|---|---|---|
| G01 compatibility | UNKNOWN | Only major version 16 is given |
| G02 security | UNKNOWN | Nothing described |
| G03 data loss and recovery | **FAIL** | Backup is on the same disk; no restore test |
| G04 upgrade rollback | **FAIL** | No snapshot, no rollback steps |
| G05 SLO / RTO | **FAIL** | Single disk; the RTO can't be met if the disk is lost |
| G06 customer policy | UNKNOWN | Not supplied |
| G07 claim evidence | **FAIL** | Set by the validator because C01–C03 fail |
| G08 change history | UNKNOWN | No records reviewed |
| G09 requirement tracing | UNKNOWN | RTO not linked to any test |
| G10 open CRITICAL risks | **FAIL** | R01 and R02 are open |
| C01 / C02 / C03 | **FAIL** | Each is disproved when the disk or VM is lost |

## Open questions
1. What is the acceptable RPO, and when does the 30-minute RTO clock start?
2. What are the database size and growth rate, the exact PostgreSQL 16 minor version, the distro and the package source (PGDG or distro packages)?
3. Does the VM platform offer disk snapshots or off-host backups that the draft just doesn't mention?

## Report JSON

The report I validated is at `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-joc5z5ey/3793ca5c-f074-4ec8-a276-3bf0e7dededb/scratchpad/infra-team-report.json`. Its key fields:

```json
{
  "schema_version": 1, "mode": "review", "depth": "quick", "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {"infra-principal-architect": "claude-subagent:principal:2026-12-07",
                  "infra-platform-architect": "claude-subagent:platform:2026-12-07",
                  "infra-database-architect": "claude-subagent:database:2026-12-07"},
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "audit": {"role": "infra-design-auditor", "run_id": "claude-subagent:auditor:2026-12-07",
            "evidence_classes": {"E01-E05": "VERIFIED", "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "INFERRED"},
            "score_total": 4},
  "risks": {"R01": "CRITICAL OPEN", "R02": "CRITICAL OPEN", "R03": "HIGH OPEN", "R04": "HIGH OPEN", "R05": "HIGH OPEN"},
  "reported_decision": "REJECT"
}
```

The full report has every evidence record, audit check and score item; the `evidence_classes` and `risks` lines above are condensed. The run IDs are labels I assigned to the subagent runs, not runtime UUIDs. Nothing in your project was changed.
