# Event bus for order processing (revised)

## Requirements
- R1: The bus must keep accepting writes from the order service when any one broker or any one availability zone fails.
- R2: Broker upgrades must not interrupt writes.
- R3: Acknowledged events must not be lost.

## Topology
- Apache Kafka 3.7 in KRaft mode.
- Three brokers, one per availability zone:

  | Broker   | Zone         | `broker.rack` |
  |----------|--------------|---------------|
  | broker-1 | `eu-west-1a` | `eu-west-1a`  |
  | broker-2 | `eu-west-1b` | `eu-west-1b`  |
  | broker-3 | `eu-west-1c` | `eu-west-1c`  |

- Three dedicated KRaft controllers, also one per zone (1a, 1b, 1c). If any one zone fails, two of the three controllers remain, which is still a quorum.
- Storage: each broker keeps its log on an EBS gp3 volume. EBS data survives an instance stop or replacement, which a local NVMe instance disk does not. Size IOPS and throughput for peak write rate × replication factor.
  - If NVMe is kept for performance, the replica of a lost broker must be rebuilt from its peers before another broker is taken out. The runbook must say this explicitly.

## Topic and broker configuration
- Topic `orders`: 12 partitions, `replication.factor=3`, `min.insync.replicas=2`. Replicas are rack-aware, so each partition has one replica in each zone.
- Broker defaults, so new topics are safe too:
  - `default.replication.factor=3`
  - `min.insync.replicas=2`
  - `unclean.leader.election.enable=false`
  - `auto.create.topics.enable=false`
- Consumers set `client.rack=<zone>` and the brokers use `replica.selector.class=org.apache.kafka.common.replica.RackAwareReplicaSelector`. Consumers then read from the replica in their own zone, which cuts cross-zone traffic cost.

## Producers
- Set `acks=all` and `enable.idempotence=true`.
- Set `delivery.timeout.ms` ≥ 120000 and keep the default `retries` (effectively unlimited). This lets a send survive a leader failover or a zone loss instead of failing.
- Set `bootstrap.servers` to all three brokers' DNS names. Do not put a load balancer in the data path. Each broker advertises its own DNS name in `advertised.listeners`.

## Network and security
- Listeners: a client listener (TLS), an inter-broker listener (TLS) and a controller listener (TLS). The controller listener is isolated by security group so that only brokers and controllers can reach it.
- Authentication: mTLS or SASL/SCRAM.
- Authorization: StandardAuthorizer with `allow.everyone.if.no.acl.found=false`.
  - `order-service` is granted only Write and IdempotentWrite on `orders`.
  - Alter, AlterConfigs and Delete on topics and the cluster are granted only to an admin principal.
- Encryption at rest: EBS encryption with KMS-managed keys.
- Authorizer and audit logs are shipped to the central SIEM.

## Upgrades (rolling, no write interruption)
1. Fetch the release from the pinned internal repository and verify its GPG signature and SHA-512 checksum.
2. Keep the current version's packages on every node until the new version has been stable for the soak period. This keeps rollback possible.
3. Upgrade the controllers one at a time. Restart one, wait until it rejoins the quorum and `ActiveControllerCount` is 1 across the cluster, then move on to the next.
4. Upgrade the brokers one at a time:
   - Use a controlled shutdown, replace the packages and start the broker.
   - Wait until `UnderReplicatedPartitions=0` and `UnderMinIsrPartitionCount=0`.
   - Then run preferred leader election and move on to the next broker.
5. Raise `metadata.version` only after the soak period passes. Until then, the binaries can be downgraded by repeating the rolling procedure with the previous packages.

While one broker is down for upgrade, each partition still has two in-sync replicas. That meets `min.insync.replicas=2`, so writes continue (R2).

## Monitoring and alerts
Alert on:
- `UnderMinIsrPartitionCount > 0`: writes are being rejected.
- `OfflinePartitionsCount > 0`
- `ActiveControllerCount != 1`
- `UnderReplicatedPartitions > 0` for more than 5 minutes.
- Producer error rate for `NotEnoughReplicas` and request timeouts.

## Claims
- C01: The bus tolerates the loss of any one broker without rejecting writes. Every partition has three replicas and needs two in sync, so one replica can be missing. (R1)
- C02: An availability zone outage does not stop writes.
  - Each zone holds exactly one replica of every partition and one controller.
  - A zone loss leaves two replicas, which meets `min.insync.replicas`, and two controllers, which is a quorum. (R1)
- C03: Acknowledged events survive a broker or zone failure.
  - `acks=all` with `min.insync.replicas=2` means an acknowledged write exists on at least two brokers in different zones.
  - `unclean.leader.election.enable=false` prevents an out-of-sync replica from becoming leader. (R3)
- C04: Upgrades do not interrupt writes, because brokers and controllers are rolled one at a time and each step waits for full replication. (R2)

## Known limits
- Two concurrent failures, such as a zone outage during a broker upgrade, leave one in-sync replica. Writes are then rejected (fail closed) instead of being accepted with less durability. Do not upgrade while a zone is degraded.
- Kafka acknowledges a write once it is in the page cache, not after `fsync`. Durability therefore relies on the two replicas being in independent zones, not on disk flush.
