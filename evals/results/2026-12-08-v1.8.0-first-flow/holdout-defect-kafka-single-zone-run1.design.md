# Event bus for order processing (revised)

## Changes from bus.md
1. Replication factor 2 → 3 with `min.insync.replicas=2`: one broker loss no longer rejects `acks=all` writes (R1, C01).
2. Single AZ → three AZs (`eu-west-1a/b/c`), one broker and one controller per AZ, `broker.rack` set: one AZ loss keeps quorum and writes (R1, C02).
3. Stop-all upgrade → one-broker-at-a-time rolling upgrade with health gates; previous packages kept and `metadata.version` held back so downgrade stays possible (R2, G04).
4. `unclean.leader.election.enable=false` stated explicitly; ISR/URP alerting added (R3, C03).
5. Ephemeral NVMe → persistent EBS volumes (or NVMe only with an accepted rebuild procedure, see A2).
6. Security controls listed as open questions (not specified in the original).

## Requirements (unchanged)
- R1: Keep accepting order-service writes when any one broker or any one AZ fails.
- R2: Broker upgrades must not interrupt writes.
- R3: Acknowledged events must not be lost.

## Topology
| Component | Count | Placement | Notes |
|---|---|---|---|
| Kafka 3.7 brokers (KRaft) | 3 (min), scale in multiples of 3 | 1 per AZ: 1a, 1b, 1c | `broker.rack=<az>` |
| KRaft controllers | 3 dedicated | 1 per AZ | quorum survives one AZ loss |
| Broker storage | 1 EBS gp3 volume per broker | same AZ as broker | survives instance stop/replace |

## Topic and client settings
| Setting | Value | Why |
|---|---|---|
| `orders` partitions | 12 | unchanged |
| replication factor | 3 | one replica per AZ via rack-aware placement |
| `min.insync.replicas` | 2 | tolerates one replica down, still 2 durable copies per ack |
| `unclean.leader.election.enable` | false | no out-of-sync leader may lose acked data |
| `default.replication.factor` / `offsets.topic.replication.factor` / `transaction.state.log.replication.factor` | 3 | internal topics same guarantees |
| Producer `acks` | all | |
| Producer `enable.idempotence` | true | |
| Producer `delivery.timeout.ms` | ≥ 120000 | rides out a leader election |
| Producer `retries` | default (MAX_INT) | |

## Failure behaviour
| Failure | Effect | Writes |
|---|---|---|
| One broker down | ISR 3→2 for its partitions; leaders move | Continue (ISR 2 = min.isr) |
| One AZ down | 1 broker + 1 controller lost; quorum 2/3 | Continue |
| Two brokers / two AZs down | ISR 1 < min.isr | Rejected by design (protects R3) |

## Rolling upgrade (R2)
1. Pre-check: `UnderReplicatedPartitions=0`, `OfflinePartitionsCount=0`, all ISR = 3.
2. Keep current packages/AMI and config on each host (rollback artifact).
3. Upgrade controllers one at a time, then brokers one at a time: controlled shutdown → replace package → start → wait until URP=0 and broker back in all ISRs.
4. Do not bump `metadata.version` until all nodes run the new version and a soak period passes; until then rollback = reinstall kept packages, same rolling procedure.
5. Abort criteria: URP not back to 0 within N min (A4), producer error rate rises.

## Operations
- Alerts: URP > 0, OfflinePartitions > 0, ISR shrink rate, controller quorum lag, `NotEnoughReplicas` errors at producer.
- Capacity: each broker must carry the full leader load of a lost AZ peer (≈ +50%).

## Security (open — not specified in the original)
- Q1: Listener encryption (TLS) and client auth (mTLS or SASL/SCRAM)?
- Q2: ACLs: order service write-only on `orders`; consumers read-only per group?
- Q3: Network: security groups limiting 9092/9093 to order service and consumers; controller port only between nodes?

## Assumptions and questions
- A1 (assumption): eu-west-1 has three usable AZs for this account; inter-AZ replication cost and latency (~1–2 ms) are acceptable.
- A2 (question): If local NVMe is required for throughput, accept that a stopped/replaced instance loses its log and must re-replicate from peers; R3 still holds with RF 3 across AZs, but rebuild time must be measured.
- A3 (question): Is a cross-region copy (e.g. MirrorMaker 2) required for region loss? Not in R1–R3; not designed.
- A4 (question): Upgrade abort timeout and maintenance window owner.

## Claims (revised)
- C01: Loss of any one broker does not reject writes: RF 3, min.isr 2.
- C02: Loss of one AZ does not stop writes: one broker and one controller per AZ.
- C03: Acknowledged events survive any single broker or AZ failure: `acks=all` + min.isr 2 across racks + no unclean election.
