# Event bus for order processing (revised)

## Changes from bus.md (priority order)
1. Replication factor 2 → 3, keep `min.insync.replicas=2`: one broker loss no longer rejects writes (R1, C01 was false).
2. Brokers and controllers spread across three AZs with `broker.rack`: one AZ loss no longer stops writes or loses data (R1, R3, C02 was false).
3. Full-stop upgrade → rolling upgrade, one broker at a time, with `metadata.version` finalised only after soak and previous packages kept: writes continue and rollback is possible (R2).
4. Added `unclean.leader.election.enable=false`, broker-loss replacement procedure for instance-store disks, and alerting (R3).
5. Added baseline security (TLS, authentication, ACLs) — previously unspecified.
6. Claims rewritten to match the design.

## Requirements (unchanged)
- R1: Keep accepting writes from the order service when any one broker or any one AZ fails.
- R2: Broker upgrades must not interrupt writes.
- R3: Acknowledged events must not be lost.

## Design

### Topology
| Component | Count | Placement |
|---|---|---|
| Kafka brokers (KRaft, 3.7.x) | 3 (minimum; 6 if throughput needs it, 2 per AZ) | one per AZ: `eu-west-1a`, `eu-west-1b`, `eu-west-1c` |
| KRaft controllers (dedicated) | 3 | one per AZ |

- Each broker sets `broker.rack=<AZ id>` so replicas of each partition land in three different AZs.
- Controller quorum of 3 across 3 AZs tolerates one AZ loss (2 of 3 remain).

### Topic and durability settings
| Setting | Value | Why |
|---|---|---|
| `orders` partitions | 12 | unchanged |
| `replication.factor` | 3 | one replica per AZ |
| `min.insync.replicas` | 2 | one broker/AZ loss leaves 2 in-sync replicas, writes continue |
| `unclean.leader.election.enable` | false | an out-of-sync replica never becomes leader and drops acknowledged events |
| `default.replication.factor` / `min.insync.replicas` (broker defaults) | 3 / 2 | new topics inherit safe values |
| Producer | `acks=all`, `enable.idempotence=true`, `delivery.timeout.ms` ≥ expected failover time (assumption: 120 s) | ack only after 2+ AZs hold the event |

### Storage
- Logs stay on local NVMe instance disks (assumption: chosen for latency). Instance-store data is lost when the instance stops or is replaced, so durability rests on 3 cross-AZ replicas.
- Broker loss procedure: launch replacement in the same AZ with the same `node.id` and `broker.rack`, let it re-replicate; do not stop a second broker until under-replicated partitions = 0.
- Alternative if re-replication time is too long: EBS gp3 volumes (survive instance replacement). Open question Q2.

### Security (baseline, proposed)
- Listeners: TLS for client and inter-broker/controller traffic.
- Authentication: mTLS or SASL/SCRAM per client; no PLAINTEXT listener.
- Authorization: `StandardAuthorizer` with ACLs; order service has `WRITE`/`DESCRIBE` on `orders` only; consumers `READ` on `orders` and their group only.
- Security groups: 9092/9093 only from order-service and consumer subnets; controller port only between Kafka nodes.

### Operations and monitoring
- Alerts: `UnderMinIsrPartitionCount > 0` (page), `UnderReplicatedPartitions > 0` (warn), `OfflinePartitionsCount > 0` (page), controller quorum lag, disk usage > 70 %.
- Producer-side alert on `NotEnoughReplicas` errors and record error rate.

## Upgrades (rolling)
1. Pre-check: `UnderReplicatedPartitions = 0`, all controllers in quorum; keep previous package version on each node.
2. Upgrade controllers one at a time, then brokers one at a time: controlled shutdown → replace packages → start → wait until URP = 0 and the broker rejoins ISR.
3. Keep `metadata.version` at the old level during the soak period (assumption: 7 days).
4. Rollback before finalisation: reinstall the kept previous packages, rolling, the same way.
5. After soak: `kafka-features.sh upgrade --metadata <new>`; record that downgrade after this point may not be possible.
- With RF=3 / min.isr=2, one broker down at a time keeps writes accepted (R2).

## Claims (rewritten)
- C01: Loss of any one broker leaves at least 2 in-sync replicas per partition, so writes with `acks=all` continue (RF=3, min.isr=2).
- C02: Loss of one AZ leaves 2 brokers and 2 of 3 controllers, so the controller quorum and min.isr=2 hold and writes continue.
- C03: An acknowledged event is on at least 2 brokers in different AZs and only in-sync replicas can become leader, so a single broker or AZ failure does not lose it.

## Assumptions
- A1: Three AZs in `eu-west-1` are available to this account.
- A2: Throughput fits 3 brokers; per-broker sizing not given.
- A3: Producer `delivery.timeout.ms` 120 s covers leader failover.
- A4: Soak period 7 days before `metadata.version` finalisation.

## Questions only you can answer
- Q1: Is region loss in scope (would need MirrorMaker 2 or another region)?
- Q2: Instance-store NVMe vs EBS: acceptable re-replication time after a broker loss?
- Q3: Required authentication method (mTLS vs SASL/SCRAM) and existing PKI?
- Q4: Retention period and the cross-AZ data-transfer cost budget?
