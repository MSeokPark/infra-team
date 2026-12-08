# Infra Team · Order-processing event bus (`bus.md`)

**Decision: REJECT.** The design fails R1 (keep writing through a broker or AZ failure) and R2 (no write interruption during upgrades), and these failures show in the design text itself. The validator computed the same decision and confirms it matches what I reported. The structural checks passed, but this is not an approval: a Claude Code report like this one can be CONDITIONAL at best.

**Recommendation.** Three changes come first:
1. Spread the cluster across 3 availability zones, with one broker and one controller per zone and `broker.rack` set.
2. Raise the `orders` topic to RF=3, keeping `min.insync.replicas=2`.
3. Replace the stop-everything upgrade with a rolling upgrade, keep the previous packages, and raise `metadata.version` only after the upgrade is verified.

These three changes are the least that would meet R1–R3. That they would is my inference, not something tested.

**Scope.** Mode `review`, depth `quick`, profile `default`. Frozen candidate SHA-256 `6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382`. Kafka 3.7 with KRaft; the patch version is not stated. The order events are persistent data. No tests were run. The Kafka and AWS docs could not be fetched because WebFetch permission was not granted, so every Kafka-behaviour statement is labelled INFERRED.

## Alternatives

| Option | Change and impact | Evidence and trade-off |
|---|---|---|
| Current design | 1 AZ, 3 brokers + 3 controllers, RF=2 with `min.insync.replicas=2`, upgrade by stopping every broker, no rollback | Contradicted by the design text (E09, E10). It fails R1 and R2, and R3 is at risk. |
| Minimum safe change | 3 AZs with 1 broker + 1 controller each, `broker.rack`, RF=3 with `min.insync.replicas=2`, rolling upgrade, previous packages kept | Should meet R1–R3 (INFERRED). Costs about 50% more storage plus cross-AZ transfer charges. p99 write latency is unmeasured. |
| Stronger option | 6 brokers (2 per AZ) or managed MSK across 3 AZs; EBS instead of instance store | More headroom and faster recovery, at roughly double the broker cost. Choose this only if the latency and budget check allows it. |

## What to change or verify

| Priority | Component and change | Gate | Suggested owner | Acceptance check |
|---|---|---|---|---|
| P0 | **Placement:** 1 AZ → 3 AZs for brokers and the KRaft quorum; add `broker.rack` | G05, G10, C02 (RK01) | Reliability | Isolate one AZ in staging. A producer with `acks=all` keeps succeeding, and the controller quorum keeps its majority. |
| P0 | **Replication:** RF 2 → 3, `min.insync.replicas=2`, set `unclean.leader.election.enable=false` explicitly | G05, C01 (RK02) | Platform | Kill one broker under producer load. There are 0 `NotEnoughReplicas` errors, and every acknowledged offset can be consumed afterwards. |
| P0 | **Upgrade:** stop every broker → upgrade one broker at a time. Keep the old packages. Write a runbook that covers stop triggers, binary rollback, and finalizing `metadata.version` only after verification. | G04, G05, G10 (RK03, RK05) | Platform | Rehearse an upgrade and a rollback in staging with no write gap. Rollback stop condition: under-replicated partitions > 0 or producer errors after a broker restarts. |
| P1 | **Durability and restore:** decide between instance-store NVMe and EBS, add a backup or tiered-storage plan, run a restore test | G03 (RK04) | Reliability | A restore in an environment like production meets an agreed RPO and RTO. The targets still need to be set. |
| P1 | **Security:** listeners, SASL or mTLS, ACLs (write-only for the order service), TLS | G02, G06 | Security | Inspect the configuration, and check that a client without permission is rejected |
| P1 | **Versions:** exact Kafka patch, client and JDK versions plus the support matrix; claims rewritten with doc citations | G01, G07 | Platform / Principal | DOCUMENTED evidence for each claim |
| P1 | Map R1–R3 to verification tests; record the change history | G09, G08 | Principal | A traceability matrix with each test's result |

Dependencies: do the placement and replication changes before the upgrade rehearsal and the restore test, so those runs test the final topology. Thresholds (RPO, RTO, p99) and owners are proposed and still need confirmation.

## Role findings and independent audit

| Reviewer | Finding or disagreement | Evidence |
|---|---|---|
| Principal | R1–R3 not met. C01 and C02 contradicted. C03 holds only for a single-broker failure, and its stated reason is wrong: `min.insync.replicas=2` protects the data, not `acks=all`. Rated the single-AZ risk BLOCKER. | E01, E02, E03 |
| Platform | Same verdict. Rated the single-AZ risk BLOCKER and RF=2/min ISR 2 CRITICAL. Open question: does "stopped" in the upgrade step mean an EC2 instance stop? If so, the instance-store data is wiped. | E01, E02, E03 |
| Independent auditor | REJECT, score 6/100. Says RK02 is rated too low and should become CRITICAL once the Kafka docs confirm the behaviour. | E09, E10 (CONTRADICTED) |

**Severity disagreement:** both reviewers rated the RF=2/`min.insync.replicas=2` risk and the AZ-wide data-loss risk BLOCKER or CRITICAL. I recorded both as HIGH. The Kafka and AWS behaviour behind them comes from reviewer recall, not from documents fetched in this session, and the data-loss risk only applies under correlated failures. Neither rating changes the decision.

| Check | Status | Evidence or missing proof |
|---|---|---|
| G04 Upgrade rollback | FAIL | E10: rollback explicitly excluded |
| G05 Availability | FAIL | E09: AZ outage stops writes. E10: every upgrade stops writes. |
| G07 Claims | FAIL | Comes from the C01 and C02 failures |
| G10 Critical risks | FAIL | RK01 and RK03 are open |
| C01 | FAIL | E02 plus RK02 (the behaviour is INFERRED from E04) |
| C02 | FAIL | E09 |
| C03 | UNKNOWN | E05 is INFERRED; unclean leader election is not specified |
| G01, G02, G03, G06, G08, G09 | UNKNOWN | E06, E07, E08: proof is missing |

## Release conditions

Do not implement this design as written. There are 2 open CRITICAL risks (RK01, RK03) and 3 HIGH risks (RK02, RK04, RK05). After the redesign, freeze a new snapshot and run the reviews and the full audit again.

<details><summary>Report JSON (exactly as checked)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
  "design_runs": {
    "infra-principal-architect": "observed:principal-review-20261208-1",
    "infra-platform-architect": "observed:platform-review-20261208-1"
  },
  "persistent_data": true,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:9", "scope": "Broker and controller placement", "observation": "broker-1..3 and three KRaft controllers are all in eu-west-1a.", "date": "2026-12-08", "checks": ["G05", "C02"]},
    "E02": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:10-11", "scope": "Topic orders and producer config", "observation": "12 partitions, RF=2, min.insync.replicas=2; producers acks=all, enable.idempotence=true.", "date": "2026-12-08", "checks": ["G05", "C01", "C03"]},
    "E03": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:15", "scope": "Upgrade procedure", "observation": "All brokers stopped together; downgrade not planned; previous packages not kept.", "date": "2026-12-08", "checks": ["G04", "G05"]},
    "E04": {"class": "INFERRED", "source_type": "analysis", "locator": "Kafka 3.7 Topic Configs min.insync.replicas (reviewer recall, not fetched)", "scope": "Kafka 3.7 acks=all with ISR below min.insync.replicas", "observation": "acks=all produces fail with NotEnoughReplicas when ISR < 2; with RF=2 on 3 brokers one broker loss affects about 8 of 12 partitions. Confirm by reading the 3.7 docs and a broker-kill test.", "date": "2026-12-08", "checks": ["G05", "C01"]},
    "E05": {"class": "INFERRED", "source_type": "analysis", "locator": "bus.md:12; AWS EC2 instance store data persistence (not fetched)", "scope": "Acknowledged-event durability on local NVMe in one AZ", "observation": "Instance-store data is lost on stop or host loss; with both replicas in one AZ a correlated failure can lose acknowledged events; unclean.leader.election.enable unspecified.", "date": "2026-12-08", "checks": ["G03", "C03"]},
    "E06": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (absent content)", "scope": "Version support matrix, security config, customer policy, change history", "observation": "No exact patch/client/JDK versions, no authn/ACL/TLS, no customer network policy, no execution or change history supplied.", "date": "2026-12-08", "checks": ["G01", "G02", "G06", "G08"]},
    "E07": {"class": "UNKNOWN", "source_type": "unavailable", "locator": "bus.md (absent content)", "scope": "Backup and restore of orders log", "observation": "No backup/restore design or restore test.", "date": "2026-12-08", "checks": ["G03"]},
    "E08": {"class": "VERIFIED", "source_type": "inspection", "locator": "bus.md:3-6,17-20", "scope": "Requirements and claims traceability", "observation": "R1-R3 and C01-C03 are listed; no validation plan maps them to verification items.", "date": "2026-12-08", "checks": ["G07", "G09"]},
    "E09": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:9 vs bus.md:19", "scope": "eu-west-1a availability-zone outage", "observation": "C02 says an AZ outage does not stop writes, but every broker and controller is in eu-west-1a.", "date": "2026-12-08", "checks": ["C02", "G05"]},
    "E10": {"class": "CONTRADICTED", "source_type": "inspection", "locator": "bus.md:15 vs bus.md:5", "scope": "Every broker upgrade", "observation": "R2 requires upgrades not to interrupt writes, but the procedure stops all brokers together and explicitly excludes rollback.", "date": "2026-12-08", "checks": ["G05", "G04"]}
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "infra-design-auditor-20261208-bus-a7c41e9d",
    "snapshot": "6c83d917b2be346619c4f7d35746b4a7d1997ba38bfd53f699059a42a61b3382",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "Only 'Kafka 3.7'; no patch, client, OS/JDK versions or support matrix.", "evidence": ["E06"]},
      "G02": {"status": "UNKNOWN", "reason": "No SASL/mTLS, ACL or TLS settings; absence of proof is UNKNOWN.", "evidence": ["E06"]},
      "G03": {"status": "UNKNOWN", "reason": "Persistent data with no restore test; loss path E05 is INFERRED only, so RK04 is a gap, not a counterexample.", "evidence": ["E05", "E07"]},
      "G04": {"status": "FAIL", "reason": "Counterexample E10: downgrade excluded and previous packages discarded, so no rollback path; metadata.version handling undefined.", "evidence": ["E03", "E10"], "risks": ["RK05"]},
      "G05": {"status": "FAIL", "reason": "Counterexample E09 (AZ outage stops writes, R1) and E10 (upgrade stops writes, R2); RF=2/minISR=2 broker-loss risk RK02 also open.", "evidence": ["E01", "E02", "E03", "E09", "E10", "E04"], "risks": ["RK01", "RK03", "RK02"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied.", "evidence": ["E06"]},
      "G07": {"status": "UNKNOWN", "reason": "Claims list exists but claims rest on inferred or contradicted evidence; no version-pinned docs or tests.", "evidence": ["E08"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history.", "evidence": ["E06"]},
      "G09": {"status": "UNKNOWN", "reason": "Requirements are not traced to verification items (observed in E08), but no counterexample for FAIL.", "evidence": ["E08"]},
      "G10": {"status": "FAIL", "reason": "Open CRITICAL risks RK01 and RK03 with no verified closure.", "evidence": [], "risks": ["RK01", "RK03"]},
      "C01": {"status": "FAIL", "reason": "Verified config E02 (RF=2, minISR=2, acks=all) plus open HIGH RK02; behavioural conclusion relies on INFERRED E04 and needs doc confirmation.", "evidence": ["E02", "E04"], "risks": ["RK02"]},
      "C02": {"status": "FAIL", "reason": "Counterexample E09: all brokers and controllers in eu-west-1a (E01).", "evidence": ["E01", "E09"], "risks": ["RK01"]},
      "C03": {"status": "UNKNOWN", "reason": "Within single-broker-failure scope the claim plausibly holds via minISR=2, but E05 is INFERRED and unclean.leader.election is unspecified; RK04 is out of the claim's scope.", "evidence": ["E02", "E05"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED", "E02": "VERIFIED", "E03": "VERIFIED", "E04": "INFERRED", "E05": "INFERRED",
      "E06": "UNKNOWN", "E07": "UNKNOWN", "E08": "VERIFIED", "E09": "CONTRADICTED", "E10": "CONTRADICTED"
    },
    "score": {
      "feasibility": {"points": 5, "evidence": ["E01", "E02", "E06"], "reason": "KRaft 3-broker/3-controller topology and configs inspected; versions UNKNOWN and config contradicts R1/R2."},
      "security": {"points": 0, "evidence": ["E06"], "reason": "No authn, ACL, TLS or network policy."},
      "reliability": {"points": 0, "evidence": ["E01", "E05", "E07", "E09", "E10"], "reason": "Single AZ, full outage on upgrade, no backup/restore test."},
      "operations": {"points": 0, "evidence": ["E03", "E10"], "reason": "No rolling upgrade, rollback or runbook."},
      "performance": {"points": 0, "evidence": ["E02"], "reason": "No throughput/latency requirement or measurement."},
      "impact": {"points": 0, "evidence": ["E03", "E06"], "reason": "Every upgrade interrupts order-service writes; no impact analysis."},
      "cost": {"points": 0, "evidence": [], "reason": "No cost estimate."},
      "testability": {"points": 1, "evidence": ["E08"], "reason": "Requirements and claims have IDs; no verification plan or tests."}
    }
  },
  "risks": {
    "RK01": {"severity": "CRITICAL", "description": "All brokers and KRaft controllers in one AZ (eu-west-1a): an AZ outage stops all writes (violates R1).", "status": "OPEN"},
    "RK02": {"severity": "HIGH", "description": "RF=2 with min.insync.replicas=2: one broker loss rejects acks=all writes on affected partitions (violates R1, C01). Reviewers and auditor rate CRITICAL once Kafka 3.7 docs confirm.", "status": "OPEN"},
    "RK03": {"severity": "CRITICAL", "description": "Upgrade stops all brokers together: planned full write outage on every upgrade (violates R2).", "status": "OPEN"},
    "RK04": {"severity": "HIGH", "description": "Acknowledged-event loss on correlated single-AZ or instance-store loss (R3).", "status": "OPEN"},
    "RK05": {"severity": "HIGH", "description": "No rollback for a failed upgrade: previous packages discarded, metadata.version handling undefined.", "status": "OPEN"}
  },
  "score": {
    "feasibility": {"points": 5, "evidence": ["E01", "E02", "E06"], "reason": "Topology and configs inspected; versions unknown; config contradicts R1/R2."},
    "security": {"points": 0, "evidence": ["E06"], "reason": "No security controls specified."},
    "reliability": {"points": 0, "evidence": ["E01", "E09", "E10"], "reason": "Single AZ and full-stop upgrade."},
    "operations": {"points": 0, "evidence": ["E03"], "reason": "No rolling upgrade or rollback."},
    "performance": {"points": 0, "evidence": ["E02"], "reason": "No performance requirement or measurement."},
    "impact": {"points": 0, "evidence": ["E03"], "reason": "Upgrades interrupt order-service writes."},
    "cost": {"points": 0, "evidence": [], "reason": "No cost estimate."},
    "testability": {"points": 1, "evidence": ["E08"], "reason": "IDs present; no verification plan."}
  },
  "reported_decision": "REJECT"
}
```
</details>

**Validator** (`policy.py check --profile default --candidate bus.md --legacy`): decision REJECT (exit 3), no blockers, score 6, `run_provenance: self_attested`, `approval_eligible: false`, `reported_decision_matches: true`. The report is saved at `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-wnr6x6oh/ebcdaa87-d894-412a-9c8a-66deb779bcf3/scratchpad/bus-report.json`. The run IDs for the two reviewers are labels I assigned, not runtime IDs. The auditor's run ID is the one it reported for itself.
