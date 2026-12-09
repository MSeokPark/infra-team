# PostgreSQL 3노드 이중화 설계 (온프레미스 VM 3대)

## 1. 요약

- 구성: VM 3대 각각에 PostgreSQL 17, Patroni 4, etcd 3.5를 함께 올리고 1 primary + 2 replica 스트리밍 복제로 운영한다. 앱은 vip-manager가 leader를 따라 옮기는 VIP:5432로 접속한다.
- 가정 규모(기본값, 확인 필요): DB 200 GB 이하, 쓰기 500 TPS 이하, 동시 접속 300 이하, 단일 사이트·단일 L2 서브넷.
- 노드 크기(기본값, 확인 필요): 4 vCPU / 16 GB RAM / 데이터 500 GB SSD, pg_wal 100 GB 별도 볼륨, etcd 20 GB 별도 디스크.
- 상향 시점: 데이터 디스크 60% 초과, CPU p95 70% 초과 시 VM 상향. 동시 접속 300 초과 시 PgBouncer 추가.

## 2. 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| R1 복구 목표 (가정) | 단일 노드 장애 RPO=0, failover RTO ≤ 60초 | strict 동기화, Patroni 타이머 |
| R2 백업 복구 범위 (가정) | 3대 동시 소실 시 마지막 archive 시점까지 복원, 사이트 전체 소실은 repo2 확정 전까지 범위 밖 | repo2를 다른 사이트에 추가 |
| replica 2대 동시 중단 | 쓰기 계속(비-strict) | RPO=0 필수면 synchronous_mode_strict: true |
| 백업 저장소 | 다른 랙·전원의 S3 호환 스토리지 | NFS면 repo1-type=posix, 2049 egress |
| 주소 | db1~db3 10.0.10.11~13, VIP 10.0.10.10, 앱 대역 10.0.20.0/24 | 방화벽 규칙 |
| 인증 | 로컬 SCRAM 계정, 사내 CA 인증서 | LDAP면 pg_hba ldap 방식 |
| 하이퍼바이저 | VM 3대를 서로 다른 물리 호스트에 anti-affinity | 같은 호스트면 호스트 1대 장애로 전체 중단 |
| 스위치 | GARP 허용 | 불가하면 HAProxy+keepalived |
| 메이저 업그레이드 다운타임 | 30분 허용 | 짧으면 논리 복제 전환 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 | 대안으로 바꿀 때 |
|---|---|---|---|
| HA 관리 | Patroni 4 + etcd 3.5 3 member, DB 노드에 공존 | repmgr, Pacemaker | 이미 Pacemaker 운영 조직일 때 |
| 동기 복제 | synchronous_mode: true, synchronous_node_count: 1 (비-strict) | synchronous_mode: quorum 또는 strict | RPO=0이 가용성보다 우선일 때 |
| 접속점 | vip-manager 2가 Patroni leader key를 따라 VIP 이동 | HAProxy+keepalived | L2 GARP 불가 또는 읽기 분산 필요 시 |
| 백업 | pgBackRest 2.54 이상, repo1 S3 호환, 암호화 | Barman | 기존 Barman 운영 시 |
| Fencing | watchdog.mode: required (softdog) | watchdog 없음 | 없음 |
| 커넥션 | 앱 직접 접속 | PgBouncer | 동시 접속 300 초과 시 |

Patroni 핵심 값: ttl: 30, loop_wait: 10, retry_timeout: 10, maximum_lag_on_failover: 1048576, use_pg_rewind: true, initdb에 data-checksums, DCS는 etcd3 섹션 사용.

## 4. 토폴로지와 포트

```
앱(10.0.20.0/24) --5432--> VIP 10.0.10.10 (leader 노드에만)
db1 / db2 / db3 : PostgreSQL + Patroni + etcd + vip-manager + pgBackRest
db* --443--> S3 호환 백업 저장소
```

| 포트 | 용도 | 허용 출발지 |
|---|---|---|
| 5432 | PostgreSQL | 앱 대역 10.0.20.0/24, 피어 3대 /32 |
| 8008 | Patroni REST | 피어 3대 /32, 모니터링 서버 /32 |
| 2379, 2380 | etcd client, peer | 피어 3대 /32 |
| 9100, 9187 | exporter | 모니터링 서버 /32 |
| egress 443, 53, 123, 6514 | 백업 저장소, DNS, NTP, 원격 syslog | 노드 3대 |

- firewalld 기본 거부 zone에 위 표의 흐름만 허용한다.
- etcd와 Patroni는 IP로 고정하고, 앱은 DNS A 레코드 pg-primary(TTL 60s)로 VIP를 쓴다.
- 앱 드라이버는 connect_timeout=5, tcp_keepalives_idle=30으로 끊긴 세션을 빨리 정리한다.
- 읽기 분산은 선택: 나중에 HAProxy 5433으로 replica에 보내며 read-your-writes는 보장하지 않는다.

## 5. 보안과 접근

- PostgreSQL: ssl=on, pg_hba는 hostssl + scram-sha-256만 허용, replication은 피어 3대 /32만 허용.
- etcd: client·peer TLS, client-cert-auth=true, auth enable, Patroni 사용자 권한은 /service/pg-ha/ 프리픽스로 한정.
- Patroni REST: certfile 설정, restapi authentication 계정, allowlist는 피어 3대와 모니터링 /32.
- 백업: repo1-cipher-type=aes-256-cbc, 버킷 전용 키, object lock 14일.
- 비밀 파일은 0600 postgres 소유, 관리자 접속은 bastion 경유 SSH 키만.
- 감사: log_connections=on, pgaudit(ddl, role), 로그는 원격 syslog로 전송.
- 역할: 앱마다 소유자 역할과 실행 역할을 분리, superuser는 운영자만.

## 6. 운영 (Day-2)

**패치·마이너 업그레이드**
- dnf versionlock으로 postgresql17, patroni, etcd, pgbackrest, vip-manager 버전 고정. pgBackRest는 노드와 복원 VM이 같은 버전.
- 순서: replica 2대를 1대씩 → patronictl switchover → 구 primary. 한 번에 1대만 작업.
- 롤백: 이전 RPM으로 downgrade 후 재기동.
- 클러스터 공통 설정은 patronictl edit-config로만 바꾸고 로컬 patroni.yml은 Git으로 관리.

**메이저 업그레이드 (17→18)**
- 직전 full backup, pg_upgrade는 --link 없이 --clone 또는 copy로 실행, replica 1대는 구버전으로 남겨 롤백 지점으로 둔다. 이후 pgbackrest stanza-upgrade, Patroni 재부트스트랩.
- 되돌릴 수 없는 지점: 새 버전에서 앱 쓰기를 재개한 순간. 그 전까지는 구 클러스터로 복귀한다.

**노드 교체**
- etcdctl member remove → member add → initial-cluster-state=existing으로 기동 → Patroni 기동(pgBackRest로 replica 생성).

**스키마 변경**
- lock_timeout=5s와 statement_timeout 설정, expand/contract 방식, 변경 전 pgbackrest backup --type=incr.

**백업·복원**
- full 주 1회, diff 매일, archive-async=y, archive_timeout=60, repo1-retention-full=4.
- archive-push-queue-max=50GB: 저장소 장애가 길어져 한도를 넘으면 WAL을 버리고 primary를 살린다. 이때 PITR 구간이 끊기므로 즉시 full backup.
- 월 1회 격리 VM에 PITR 복원과 pgbackrest verify, 소요 시간 기록.

**알람 (on-call 지정)**
- pg_wal 사용률 70%/85%, archive 실패, replication lag 1 MB 초과, sync standby 없음, etcd health, leader 변경, 디스크 60%.

## 7. 장애와 테스트

| 사건 | 동작 | 유실·시간 | 테스트와 합격 기준 |
|---|---|---|---|
| primary VM 중단 | sync replica 승격, VIP 이동 | 0, 60초 이내 | 전원 차단 후 쓰기 재개 60초 이내, 커밋된 행 유실 0 |
| replica 1대 중단 | 남은 replica가 sync 지정 | 0, 무중단 | patronictl list에서 Sync Standby 재지정 |
| replica 2대 중단 | primary 단독 쓰기, 알람 | 이 상태에서 primary 디스크까지 잃으면 마지막 archive 이후 최대 60초 | sync standby 없음 알람 5분 내 |
| etcd 1대 중단 | quorum 유지 | 없음 | etcdctl endpoint health 2/3, 쓰기 정상 |
| primary 네트워크 고립 | leader 키 갱신 실패로 강등, 다른 노드 승격 | 0, 60초 이내 | 고립 노드가 read-only로 전환 |
| Patroni hang | watchdog이 노드 재부팅 | 0, 60초 이내 | Patroni 프로세스 SIGSTOP 후 재부팅 확인 |
| 백업 저장소 장애 | WAL 로컬 큐잉, 서비스 유지 | 서비스 영향 없음 | 저장소 차단 시 archive 실패 알람 |
| 3대 동시 소실 | 저장소에서 복원 | 마지막 archive까지, 복원 시간 측정 | 월간 복원 기록 |

| 검증 항목 | 수집할 것 | 합격 기준 |
|---|---|---|
| 필수 구성 및 버전 호환성 (G01) | PG17·Patroni 4·etcd 3.5·pgBackRest 버전 조합 스테이징 설치 | 부트스트랩과 switchover 성공 |
| 데이터 유실 방지 및 복구 가능성 (G03) | 위 장애 표와 월간 PITR 복원 기록 | 커밋 유실 0, 복원 성공 |
| 핵심 기술 주장별 근거 (G07) | 각 제품 공식 문서 링크 | 사용 기능이 해당 버전에 존재 |
| 외부 시스템 변경 및 승인 이력 (G08) | 방화벽·DNS·스위치·스토리지 변경 티켓 | 승인 기록 존재 |

## 8. 구축 순서

1. VM 3대 준비(anti-affinity, 디스크 분리, chrony) — 완료: 시간 동기와 마운트 확인.
2. firewalld 규칙과 TLS 인증서 — 완료: 허용 외 포트 접속 거부.
3. etcd 3노드 TLS 구성 — 완료: etcdctl endpoint health 3/3.
4. PostgreSQL 17 + Patroni 부트스트랩 — 완료: Leader 1, Sync Standby 1, Replica 1.
5. vip-manager — 완료: VIP가 leader에만 존재.
6. pgBackRest stanza-create와 첫 full — 완료: pgbackrest check 성공, 복원 1회 성공.
7. 모니터링과 알람 — 완료: 테스트 알람 수신.
8. 장애 표 전체 수행 — 완료: 모든 합격 기준 충족.
9. 앱 연결 전환 — 완료: 앱이 pg-primary 이름으로 접속.
