# Internal API database (수정안)

## 1. 목표와 전제

| 항목 | 값 | 비고 |
|---|---|---|
| RTO | 30분 | 원안 유지. 아래 구조와 복구 훈련으로 검증한다 |
| RPO | 5분 이하 (standby 승격 시 수 초) | 원안에는 없었음. 사실상 24시간이었음 |
| 엔진 | PostgreSQL 16 | 원안 유지 |
| 데이터 크기 | **미정. 확정 필요** | 복구 시간 산정의 근거가 된다. 아래 설계는 수백 GB 이하를 가정 |

## 2. 구성

```
           ┌──────────── VM A (zone/host 1) ────────────┐
 API ──▶ VIP/DNS ──▶ PostgreSQL 16 primary
           └──────────────────┬─────────────────────────┘
                              │ streaming replication (async)
           ┌──────────── VM B (zone/host 2) ────────────┐
           │ PostgreSQL 16 hot standby                  │
           └────────────────────────────────────────────┘
 primary ──WAL archive + backups──▶ object storage (별도 계정/리전, 암호화, 버전 관리/immutable)
```

- **노드 2대**: primary 1대와 hot standby 1대. 서로 다른 물리 호스트 또는 가용 영역에 둔다.
- **접속 지점**: 애플리케이션은 VIP 또는 짧은 TTL(≤30s) DNS 이름으로만 접속한다. 장애가 나도 애플리케이션 설정을 바꾸지 않고 접속 대상을 전환할 수 있게 하기 위해서다.
- **장애 전환**: 수동 승격(`pg_ctl promote` 또는 `pg_promote()`)과 접속 지점 전환을 런북으로 문서화하고 스크립트로 만든다. 목표 소요 시간은 10분 이내다.
  - 자동 failover(Patroni + etcd 3노드)는 요구 RTO보다 운영 복잡도가 커서 지금은 넣지 않는다. RTO를 5분 이하로 줄여야 할 때 다시 검토한다.
- **복제 방식**: 비동기(async)다. 승격할 때 잃을 수 있는 데이터는 복제 지연분뿐이다. `replication lag > 30s`이면 알람을 보낸다.

## 3. 백업과 복구

- **도구**: pgBackRest(또는 WAL-G)로 object storage에 백업한다. **데이터 디스크에는 백업을 두지 않는다.**
- **WAL 아카이빙**: `archive_mode=on`, `archive_timeout=60s`로 PITR을 지원한다.
- **백업 주기**: 주 1회 full, 매일 differential. 백업은 standby에서 수행해 primary 부하를 줄인다.
- **보존 기간**: full 4주. 그 기간을 다 덮는 WAL도 함께 보존한다.
- **보호 조치**: 저장 시 암호화하고, 버킷은 별도 계정에 둔다. object lock 또는 versioning을 켜서 VM이 침해되거나 사람이 실수해도 백업을 지울 수 없게 한다.
- **논리 백업(pg_dump)**: 테이블 단위 복구용 보조 수단으로만 쓴다. 필요하면 남겨 두되, 저장 위치는 object storage다.
- **복구 훈련**: 월 1회 새 VM에 최신 백업을 PITR로 복원하고 실제 소요 시간을 기록한다. **소요 시간이 30분을 넘으면 RTO 미달로 보고 설계를 다시 검토한다.** 분기 1회는 standby 승격 훈련을 한다.

### 장애 시나리오별 복구 경로

| 시나리오 | 복구 경로 | 예상 시간 |
|---|---|---|
| primary VM 또는 디스크 손실 | standby 승격 후 접속 지점 전환 | ≤10분 |
| 두 노드 동시 손실 | 새 VM에 pgBackRest로 restore하고 WAL replay | 데이터 크기에 따라 다름. 월간 훈련으로 측정 |
| 논리적 손상(잘못된 DELETE 등) | 별도 VM에 PITR로 시점 복구한 뒤 데이터를 선별해 되돌림 | 사안별 |

## 4. 업그레이드

- **패키지 고정**: `apt-mark hold postgresql-16 postgresql-common`을 걸어 둔다. 일반 OS 패치가 PostgreSQL을 함께 올리거나 재시작하지 않게 하기 위해서다.
- **OS 및 마이너 업그레이드** (rolling):
  1. 직전 백업이 성공했는지 확인하고, 디스크 스냅샷을 생성한다.
  2. standby를 먼저 업그레이드하고 재시작한 뒤, 복제가 정상인지 확인한다.
  3. 계획된 switchover로 역할을 바꾼다. 업그레이드된 standby를 승격하고, 기존 primary는 `pg_rewind`로 standby로 재합류시킨다.
  4. 기존 primary를 업그레이드한다.
  5. 롤백 수단: 1단계의 스냅샷 또는 업그레이드하지 않은 노드다.
- **메이저 업그레이드** (예: 16 → 17): 별도 계획서로 진행한다. 다음 두 방식 중 하나를 쓴다.
  - 새 클러스터로 logical replication을 걸고 cutover한다.
  - 스냅샷을 뜬 뒤 `pg_upgrade --link`를 실행한다. 이 경우 리허설 환경에서 소요 시간을 먼저 측정한다.
- **변경 시간대**: 모든 업그레이드는 공지된 maintenance window 안에서만 한다.

## 5. 모니터링과 알람

다음 상황에서 알람을 보낸다.

- 인스턴스 다운, 접속 실패
- replication lag가 30초를 넘거나 standby 연결이 끊김
- WAL archive 실패(`pg_stat_archiver.failed_count` 증가)
- 마지막 백업 성공 후 26시간 초과
- 디스크 사용률 80% 초과, WAL 디렉터리 급증
- 커넥션 수 포화, 장시간 실행 트랜잭션

## 6. 보안 (최소 요건)

- 접속은 TLS를 필수로 하고, `pg_hba.conf`에서 API 서브넷만 허용한다. 인증은 `scram-sha-256`을 쓴다.
- 애플리케이션 계정은 최소 권한으로 만든다. superuser를 쓰지 않는다.
- 백업 버킷에 쓸 수 있는 자격 증명은 쓰기 전용으로 둔다. 삭제 권한은 분리한다.

## 7. 미결 사항

- 데이터 크기와 증가율. 백업과 복원 시간 산정에 필요하다.
- 피크 시 쓰기량. 복제 지연과 WAL 보관 비용 산정에 필요하다.
- 30분 RTO가 업무상 정말 필요한지 확인한다. 더 느슨해도 되면 standby 없이 백업과 PITR만으로 단순화할 수 있다. 더 엄격하면 자동 failover를 도입한다.
