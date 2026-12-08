The principal, platform and database reviews are running in parallel; the candidate is frozen at SHA-256 `efb6ad53…a0b2f8`. I'll synthesize and run the independent audit once they return.

The database review is back: it rates the same-disk backup as CRITICAL. The principal and platform reviews are still running.

The principal review is back. It agrees with the database role: the same-disk backup is CRITICAL and is grounds to reject the draft. Only the platform review is still running.

# Infra Team · Internal API database (`draft.md`)

**Decision: REJECT.** The validator agreed (exit 3) and found no structural errors. The run is self-attested, so even a passing result could not have meant approval.

**What to do first:** move the nightly backup off the database's data disk. Today one disk, volume or filesystem failure destroys both the database and its only backup. That is a data-loss path the design shows as written (R1, CRITICAL), and it fails G03, G05 and G10. Next, add a rollback point and failure criteria for upgrades (G04), then prove the 30-minute recovery target with a timed restore.

**Scope:** review, quick depth, default profile, with the database specialist added because this is a PostgreSQL backup design. Candidate SHA-256 is `efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8`. Only "PostgreSQL 16" is known. The minor version, OS, package source, data size, RPO, SLO and hosting are not confirmed.

## Alternatives

| Option | Change and impact | Evidence and trade-off |
|---|---|---|
| Current design | One VM, nightly `pg_dump` to the same disk, in-place `apt upgrade` with no snapshot | One disk failure loses everything (R1). Up to about 24h of writes can be lost. The 30-minute RTO has never been measured. |
| **Minimum safe change (recommended)** | Keep the single VM. Send the dump to a separate failure domain that the VM's credentials cannot delete from. Pin PostgreSQL packages with `apt-mark hold`. Take a snapshot or verified backup before each upgrade. Run a timed restore every quarter. Alert on backup failure or staleness. | This closes R1 and R2 at the cost of a little extra storage (cost assumed, hosting unknown). It does not add high availability. |
| Add later only if RPO or SLO require it | WAL archiving with point-in-time recovery (pgBackRest or WAL-G), then a streaming replica | Needed only if under 24h of data loss is required, or if logical restore can't meet the RTO. Adding it without a stated requirement is over-engineering. |

**Proposed acceptance criteria (need your confirmation):**
- **AC1:** Backups live outside the VM's disk failure domain and cannot be deleted with the VM's credentials.
- **AC2:** RPO is defined as a number and the backup method meets it.
- **AC3:** A restore on the same PostgreSQL 16.x minor version finishes in 30 minutes or less, with the result recorded.
- **AC4:** Every upgrade has a recovery point, documented failure criteria and documented rollback steps.
- **AC5:** Alerts fire on backup failure, backup staleness and disk usage.
- **AC6:** Access control and network policy are stated and checked.

## What to change or verify

| Priority | Change or evidence needed | Gate | Suggested owner | Done when | Stop or rollback |
|---|---|---|---|---|---|
| P0 | Send `pg_dump` output to a separate store with retention and encryption | G03, G10 (R1) | Reliability with Database | A restore from the off-host copy onto a fresh VM succeeds, with row counts or checksums matching | Stop if the off-host copy is missing or stale. Keep the existing local dump until the off-host restore has passed. |
| P0 | Pin PostgreSQL packages; take a snapshot or verified backup before each upgrade; read the release notes; define failure criteria and rollback steps | G04 (R2) | Platform | A staging rehearsal of upgrade then rollback has been run and timed | Roll back if the service fails to start, a version check fails or smoke tests fail after the upgrade. |
| P0 | Run a timed end-to-end restore at production data size | G05, C03 (R3) | Reliability | Measured time is 30 minutes or less (threshold from the draft) | If the restore misses the target, move to WAL archiving with point-in-time recovery or add a replica. |
| P1 | Confirm the PostgreSQL minor version, OS and package source (PGDG or distro repo) | G01 | Platform | The support matrix covers the exact combination | — |
| P1 | Document and inspect access control: `pg_hba`, roles, TLS, backup file permissions | G02, G06 | Security | The effective settings comply with policy | — |
| P1 | Define RPO and availability SLO, and map each requirement to a design element and a verification | G09 | Principal | Every requirement traces to a design element and a check | — |
| P1 | Supply the change history | G08 | Principal | No changes outside the authorized scope are found | — |

The first P0 has no dependencies. The restore test depends on it.

## Role findings and independent audit

| Reviewer | Finding | Evidence |
|---|---|---|
| Principal | Reject: unresolved CRITICAL R1. Recommends the minimum safe change above. | E02, E03, E04 |
| Platform | G04 fails and G01 is unknown. Rated the upgrade risk **CRITICAL**. Also notes that `apt upgrade` changes OS packages too, such as ICU and libc, which can affect index correctness. | E03, E05 |
| Database | G03 fails. RPO exposure is up to about 24h. The RTO depends on data size, which is unknown. | E02, E04 |
| **Disagreement** | I rated R2 as HIGH, not CRITICAL. An upgrade failure is conditional, and the loss path the design actually shows is the shared disk (R1). Platform's view is still noted here. The rating doesn't change the decision: G04 fails either way. | — |

| Check | Status | Basis |
|---|---|---|
| G03, G04, G05, G10 | **FAIL** | Rests on open risks R1, R2 and R3 |
| C02 (dump gives recoverability), C03 (30-minute RTO met), C04 (in-place upgrade is acceptable) | **FAIL** | Rest on R1, R3 and R2 respectively |
| G07 | **FAIL** | The validator raised this from UNKNOWN because claims C02–C04 fail |
| G01, G02, G06, G08, G09, C01 | UNKNOWN | The material was never supplied (E06) |

**Auditor score:** 5/100. Points went only to the documented minor-upgrade procedure and the stated layout.

## Release conditions

R1 (CRITICAL), R2 (HIGH) and R3 (HIGH) are all open. After a redesign, freeze a new candidate and run the reviews and the full audit again; this audit applies only to the current hash.

<details><summary>Report JSON (as validated)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": ["database"],
  "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
  "design_runs": {
    "infra-principal-architect": "session-20261208-principal-1",
    "infra-platform-architect": "session-20261208-platform-1",
    "infra-database-architect": "session-20261208-database-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03", "C04"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Candidate text only; runtime VM not inspected",
      "observation": "Single-node PostgreSQL 16 on one VM.",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G07", "C01", "C03"]
    },
    "E02": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Candidate text only",
      "observation": "Nightly pg_dump is written to the same data disk as the database.",
      "date": "2026-12-08",
      "checks": ["G03", "G05", "G07", "G10", "C02", "C03"]
    },
    "E03": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Candidate text only",
      "observation": "Upgrades are in-place apt upgrade with no snapshot; no rollback steps or failure criteria stated.",
      "date": "2026-12-08",
      "checks": ["G04", "G07", "G10", "C04"]
    },
    "E04": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "draft.md:3",
      "scope": "Candidate text only",
      "observation": "Recovery time objective: 30 minutes; no restore test, data size or timing measurement provided.",
      "date": "2026-12-08",
      "checks": ["G03", "G05", "G07", "G09", "G10", "C03"]
    },
    "E05": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "https://www.postgresql.org/docs/16/upgrading.html (Upgrading a PostgreSQL Cluster)",
      "scope": "PostgreSQL 16 minor-release upgrade procedure; not environment-specific",
      "observation": "Minor upgrades stop the server, install new binaries and restart; some release notes require extra steps.",
      "date": "2026-12-08",
      "checks": ["G01", "G04", "C04"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "Not supplied with the candidate",
      "scope": "Restore test record, RPO, minor version, OS/package source, access controls, network policy, change history",
      "observation": "No such material was provided for review.",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G09", "C01", "C02", "C03"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "audit-infra-20261208-pg16-draft-q-7f3c21",
    "snapshot": "efb6ad53d8d2c9c0866f3e8ff3fa55ccb6da0c1f6cd4dcd959b434ffc1a0b2f8",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only major version PostgreSQL 16 is known; minor version, OS/distro, package source and support range are undetermined.", "evidence": ["E01", "E05", "E06"], "risks": []},
      "G02": {"status": "UNKNOWN", "reason": "No evidence on pg_hba, roles, TLS, backup file permissions or VM access control.", "evidence": ["E06"], "risks": []},
      "G03": {"status": "FAIL", "reason": "The only backup shares the primary data disk; loss of that disk, volume or filesystem destroys both (R1). No restore test exists for persistent data; RPO undefined with up to ~24h exposure.", "evidence": ["E02", "E04", "E06"], "risks": ["R1", "R3"]},
      "G04": {"status": "FAIL", "reason": "In-place apt upgrade without snapshot; no failure criteria or rollback steps; release-note extra steps (E05) not reviewed; failed upgrade leaves only the same-disk dump (R2).", "evidence": ["E03", "E05"], "risks": ["R2", "R1"]},
      "G05": {"status": "FAIL", "reason": "30-minute RTO with single node and no HA; no restore timing or data size; in a disk-loss scenario no restore source exists (R1, R3). Availability SLO undefined.", "evidence": ["E01", "E02", "E04", "E06"], "risks": ["R1", "R3"]},
      "G06": {"status": "UNKNOWN", "reason": "Customer security and network policy not supplied.", "evidence": ["E06"], "risks": []},
      "G07": {"status": "UNKNOWN", "reason": "Claims C01-C04 are listed, but C03 lacks verifiable evidence and C01 lacks minor version and environment evidence.", "evidence": ["E01", "E02", "E03", "E04", "E06"], "risks": []},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied; this audit made no state changes.", "evidence": ["E06"], "risks": []},
      "G09": {"status": "UNKNOWN", "reason": "RTO has no linked verification item; RPO, SLO, data size and access requirements undefined.", "evidence": ["E04", "E06"], "risks": []},
      "G10": {"status": "FAIL", "reason": "R1 CRITICAL is OPEN with no verified closure; R2 and R3 HIGH also OPEN.", "evidence": ["E02", "E03", "E04"], "risks": ["R1", "R2", "R3"]},
      "C01": {"status": "UNKNOWN", "reason": "Stated in the candidate and not contradicted, but runtime not inspected and minor version, OS and hosting undetermined.", "evidence": ["E01", "E06"], "risks": []},
      "C02": {"status": "FAIL", "reason": "A dump on the same data disk is lost with the primary on disk, volume or filesystem failure (R1); no restore test.", "evidence": ["E02", "E06"], "risks": ["R1"]},
      "C03": {"status": "FAIL", "reason": "Disk loss leaves no restore source (R1); otherwise logical restore time unmeasured and data size unknown (R3).", "evidence": ["E01", "E02", "E04", "E06"], "risks": ["R1", "R3"]},
      "C04": {"status": "FAIL", "reason": "No snapshot, rollback steps or failure criteria; the only fallback is the same-disk dump (R2). E05 documents the upgrade procedure, not rollback.", "evidence": ["E03", "E05"], "risks": ["R2"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "VERIFIED",
      "E03": "VERIFIED",
      "E04": "VERIFIED",
      "E05": "DOCUMENTED",
      "E06": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 4, "max": 20, "evidence": ["E01", "E05"], "reason": "Credit only for the PostgreSQL 16 single-node layout and the documented minor-upgrade procedure; minor version, OS, package source and support range undetermined."},
      "security": {"points": 0, "max": 20, "evidence": [], "reason": "No evidence on access control, network, encryption or backup protection."},
      "reliability": {"points": 0, "max": 15, "evidence": ["E02", "E04"], "reason": "Same-disk backup (R1 CRITICAL), no HA, no restore test or RPO; RTO unproven."},
      "operations": {"points": 1, "max": 15, "evidence": ["E05"], "reason": "Only the official minor-upgrade procedure; no rollback, snapshot, failure criteria, monitoring or runbook."},
      "performance": {"points": 0, "max": 10, "evidence": [], "reason": "No load, data size, capacity or performance evidence; same-disk backup I/O contention not assessed."},
      "impact": {"points": 0, "max": 10, "evidence": [], "reason": "No information on existing systems, dependent services or change history."},
      "cost": {"points": 0, "max": 5, "evidence": [], "reason": "Low resource use of a single VM is inference only; no cost evidence."},
      "testability": {"points": 0, "max": 5, "evidence": [], "reason": "No executed tests, restore rehearsal or measurements."}
    }
  },
  "risks": {
    "R1": {"severity": "CRITICAL", "description": "Nightly pg_dump is stored on the same data disk as the database; a single disk, volume or filesystem loss destroys both the primary and the only backup, causing unrecoverable data loss.", "status": "OPEN"},
    "R2": {"severity": "HIGH", "description": "In-place apt upgrade with no snapshot and no documented failure criteria or rollback; a failed upgrade leaves only the same-disk dump as a restore source.", "status": "OPEN"},
    "R3": {"severity": "HIGH", "description": "30-minute RTO is unproven on a single node with logical restore of unknown data size; RPO is undefined with up to ~24h of writes at risk.", "status": "OPEN"}
  },
  "score": null,
  "reported_decision": "REJECT"
}
```
</details>

The report file is `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-hge6s5uy/5df38496-26a2-43cf-bcab-b6c5a1daa5c5/scratchpad/infra-team-report.json`.

**Open question:** what RPO is acceptable for this data, and how large is the database? Those two answers decide whether the minimum change is enough or whether you also need WAL archiving with point-in-time recovery, or a replica.
